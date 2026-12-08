"""Correlated multivariate-normal Monte Carlo engine. Pure NumPy: no I/O, no HTTP, no rounding.

Factors are the daily log returns of every portfolio asset (USD) and the daily log change of
USD/UAH (UAH per 1 USD), all on the same aligned historical observations.

  mu, Sigma        sample mean and sample covariance (denominator n - 1) of the factor matrix
  Sigma = L L^T    Cholesky factor; a failed factorization is repaired once and reported
  l_t = mu + L z_t z_t ~ N(0, I), independent across simulations and sessions
  P_t = P_{t-1} * exp(l_t)   for every asset price and for the exchange rate

Historical means are used as they are (no drift correction). Portfolio valuation repeats the
operations of app.domain.portfolio_engine.run_backtest for many paths at once:
value the holdings carried into session t, then rebalance at that close if t is a rebalancing
session. The exchange rate multiplies the USD portfolio value exactly once.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

# sqrt(float64 machine epsilon); see `cholesky_factor`.
DEFAULT_EIGENVALUE_FLOOR_FACTOR = float(np.sqrt(np.finfo(np.float64).eps))
_SYMMETRY_TOLERANCE = 1e-12  # relative to the largest covariance entry


class StressModelError(ValueError):
    """A model input or numerical step is invalid. `code` is a stable machine code."""

    def __init__(self, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


@dataclass(frozen=True)
class FactorStatistics:
    observations: int
    mean: np.ndarray  # (K,) mean daily log return
    covariance: np.ndarray  # (K, K) sample covariance, ddof = 1
    correlation: np.ndarray  # (K, K)
    volatility: np.ndarray  # (K,) daily standard deviation


@dataclass(frozen=True)
class CovarianceCorrection:
    """Reported whenever the covariance matrix had to be repaired before Cholesky."""

    min_eigenvalue_original: float
    min_eigenvalue_corrected: float
    max_eigenvalue: float
    eigenvalue_floor: float
    correction_norm: float  # Frobenius norm of (corrected - original)


@dataclass(frozen=True)
class SimulationResult:
    values_usd: np.ndarray  # (S, H + 1) portfolio value in USD; column 0 is the starting session
    fx_rates: np.ndarray  # (S, H + 1) UAH per 1 USD; column 0 is the starting rate


def log_returns(levels: np.ndarray, consecutive: np.ndarray | None = None) -> np.ndarray:
    """ln(level_t / level_{t-1}) for a (T, K) matrix of positive levels.

    `consecutive[t-1]` is False when rows t-1 and t are not neighbouring sessions (an observation
    between them was missing); such a row is dropped for every factor instead of being treated
    as a one-session return.
    """
    levels = np.asarray(levels, dtype=np.float64)
    if levels.ndim != 2 or levels.shape[0] < 2:
        raise StressModelError("insufficient_history", "At least two aligned observations are required")
    if not (np.isfinite(levels).all() and (levels > 0).all()):
        raise StressModelError("numerical_instability", "Historical levels must be positive and finite")
    returns = np.log(levels[1:] / levels[:-1])
    if consecutive is not None:
        consecutive = np.asarray(consecutive, dtype=bool)
        if consecutive.shape != (levels.shape[0] - 1,):
            raise ValueError("consecutive mask does not match the level matrix")
        returns = returns[consecutive]
    return returns


def estimate_statistics(
    returns: np.ndarray, min_observations: int, factor_names: list[str] | None = None
) -> FactorStatistics:
    """Sample mean, covariance, correlation and volatility of an (n, K) return matrix.

    Nothing is repaired here: non-finite values, too few rows, an asymmetric covariance matrix or
    a factor without variance raise StressModelError.
    """
    returns = np.asarray(returns, dtype=np.float64)
    if returns.ndim != 2 or returns.shape[1] < 1:
        raise ValueError("returns must be an (observations, factors) matrix")
    n, k = returns.shape
    names = factor_names or [f"factor_{i}" for i in range(k)]
    if len(names) != k:
        raise ValueError("factor_names does not match the return matrix")
    if not np.isfinite(returns).all():
        raise StressModelError("numerical_instability", "Historical returns contain non-finite values")
    if n < max(min_observations, 2):
        raise StressModelError(
            "insufficient_history",
            f"Only {n} complete daily return observations are available; at least {min_observations} are required",
            {"observations": n, "minimum_observations": min_observations},
        )
    mean = returns.mean(axis=0)
    cov = np.atleast_2d(np.cov(returns, rowvar=False, ddof=1))
    if not (np.isfinite(mean).all() and np.isfinite(cov).all()):
        raise StressModelError("invalid_covariance", "The estimated mean or covariance is not finite")
    scale = float(np.abs(cov).max())
    asymmetry = float(np.abs(cov - cov.T).max())
    if asymmetry > _SYMMETRY_TOLERANCE * scale:
        raise StressModelError(
            "invalid_covariance", "The estimated covariance matrix is not symmetric", {"max_asymmetry": asymmetry}
        )
    variance = np.diag(cov).copy()
    flat = [names[i] for i in range(k) if not variance[i] > 0.0]
    if flat:
        raise StressModelError(
            "zero_variance_factor",
            "A factor did not change during the estimation window, so its correlations are undefined; "
            "choose another estimation window",
            {"factors": flat},
        )
    volatility = np.sqrt(variance)
    correlation = cov / np.outer(volatility, volatility)
    np.fill_diagonal(correlation, 1.0)
    if not np.isfinite(correlation).all():
        raise StressModelError("invalid_covariance", "The correlation matrix is not finite")
    return FactorStatistics(n, mean, cov, correlation, volatility)


def cholesky_factor(
    covariance: np.ndarray, eigenvalue_floor_factor: float = DEFAULT_EIGENVALUE_FLOOR_FACTOR
) -> tuple[np.ndarray, CovarianceCorrection | None]:
    """Lower-triangular L with L L^T = covariance.

    If the factorization fails the matrix is repaired once, and the repair is returned so the
    caller can report it:
      1. eigen-decompose the symmetric matrix;
      2. raise every eigenvalue below floor = eigenvalue_floor_factor * largest eigenvalue to it;
      3. rebuild the matrix and rescale it so every variance equals the original variance;
      4. retry Cholesky. A second failure raises StressModelError("invalid_covariance").
    """
    cov = np.asarray(covariance, dtype=np.float64)
    if cov.ndim != 2 or cov.shape[0] != cov.shape[1] or not np.isfinite(cov).all():
        raise StressModelError("invalid_covariance", "The covariance matrix must be square and finite")
    try:
        return np.linalg.cholesky(cov), None
    except np.linalg.LinAlgError:
        pass
    variance = np.diag(cov)
    if not (variance > 0).all():
        raise StressModelError("invalid_covariance", "The covariance matrix has a non-positive variance")
    try:
        eigenvalues, eigenvectors = np.linalg.eigh(cov)
    except np.linalg.LinAlgError as exc:
        raise StressModelError("invalid_covariance", "Eigen-decomposition of the covariance matrix failed") from exc
    largest = float(eigenvalues.max())
    if not np.isfinite(eigenvalues).all() or largest <= 0:
        raise StressModelError("invalid_covariance", "The covariance matrix has no positive eigenvalue")
    floor = largest * eigenvalue_floor_factor
    repaired = (eigenvectors * np.maximum(eigenvalues, floor)) @ eigenvectors.T
    rescale = np.sqrt(variance / np.diag(repaired))
    repaired = repaired * np.outer(rescale, rescale)
    repaired = (repaired + repaired.T) / 2.0
    np.fill_diagonal(repaired, variance)  # marginal variances are exactly the original ones
    try:
        lower = np.linalg.cholesky(repaired)
    except np.linalg.LinAlgError as exc:
        raise StressModelError(
            "invalid_covariance",
            "The covariance matrix is not positive definite and could not be corrected",
            {"min_eigenvalue": float(eigenvalues.min()), "max_eigenvalue": largest},
        ) from exc
    return lower, CovarianceCorrection(
        min_eigenvalue_original=float(eigenvalues.min()),
        min_eigenvalue_corrected=float(np.linalg.eigvalsh(repaired).min()),
        max_eigenvalue=largest,
        eigenvalue_floor=floor,
        correction_norm=float(np.linalg.norm(repaired - cov)),
    )


def correlated_log_returns(
    rng: np.random.Generator, mean: np.ndarray, cholesky: np.ndarray, simulations: int, horizon: int
) -> np.ndarray:
    """(simulations, horizon, K) draws of mu + L z. Row vectors, hence z @ L^T."""
    z = rng.standard_normal((simulations, horizon, mean.shape[0]))
    return z @ cholesky.T + mean


def value_paths(
    prices: np.ndarray, weights: np.ndarray, initial_capital_usd: float, rebalance: np.ndarray
) -> np.ndarray:
    """USD portfolio value for many price paths; `prices` is (paths, T, N), result is (paths, T).

    Same arithmetic, in the same order, as portfolio_engine.run_backtest: holdings are set at the
    first close from the target weights; each later session values the carried holdings and only
    then, if `rebalance[t]`, replaces them with w * V_t / P_t. No fees, no taxes.
    """
    prices = np.asarray(prices, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    rebalance = np.asarray(rebalance, dtype=bool)
    if prices.ndim != 3 or weights.shape != (prices.shape[2],) or rebalance.shape != (prices.shape[1],):
        raise ValueError("prices must be (paths, sessions, assets) matching weights and the rebalance mask")
    paths, sessions, _ = prices.shape
    values = np.empty((paths, sessions), dtype=np.float64)
    values[:, 0] = initial_capital_usd
    holdings = (initial_capital_usd * weights) / prices[:, 0]
    for t in range(1, sessions):
        price = prices[:, t]
        value = (holdings * price).sum(axis=1)
        values[:, t] = value
        if rebalance[t]:
            holdings = weights * value[:, None] / price
    return values


def simulate_portfolio(
    *,
    mean: np.ndarray,
    cholesky: np.ndarray,
    initial_prices: np.ndarray,
    initial_fx: float,
    weights: np.ndarray,
    initial_capital_usd: float,
    rebalance: np.ndarray,
    simulations: int,
    horizon: int,
    seed: int,
    block_elements: int = 1_000_000,
) -> SimulationResult:
    """Simulate `simulations` joint paths of N asset prices and the exchange rate over `horizon` sessions.

    The last factor is USD/UAH. `rebalance` has horizon + 1 entries (index 0 is the starting
    session and is never a rebalance). Work is done in blocks of simulations so that only one
    block of factor paths is in memory; the random stream is consumed in simulation order, so
    the result does not depend on the block size. Only portfolio values and exchange rates are kept.
    """
    mean = np.asarray(mean, dtype=np.float64)
    cholesky = np.asarray(cholesky, dtype=np.float64)
    initial_prices = np.asarray(initial_prices, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    rebalance = np.asarray(rebalance, dtype=bool)
    n = initial_prices.shape[0]
    k = n + 1
    if simulations < 1 or horizon < 1:
        raise ValueError("simulations and horizon must be positive")
    if mean.shape != (k,) or cholesky.shape != (k, k) or weights.shape != (n,):
        raise ValueError("mean, cholesky and weights do not match the number of factors")
    if rebalance.shape != (horizon + 1,) or rebalance[0]:
        raise ValueError("rebalance must have horizon + 1 entries and be False at the starting session")
    if not (np.isfinite(initial_prices).all() and (initial_prices > 0).all()):
        raise StressModelError("numerical_instability", "Starting prices must be positive and finite")
    if not (np.isfinite(initial_fx) and initial_fx > 0 and np.isfinite(initial_capital_usd) and initial_capital_usd > 0):
        raise StressModelError("numerical_instability", "Starting exchange rate and capital must be positive and finite")

    rng = np.random.default_rng(seed)
    values_usd = np.empty((simulations, horizon + 1), dtype=np.float64)
    fx_rates = np.empty((simulations, horizon + 1), dtype=np.float64)
    block = max(1, block_elements // (horizon * k))
    prices = np.empty((min(block, simulations), horizon + 1, n), dtype=np.float64)
    for start in range(0, simulations, block):
        size = min(block, simulations - start)
        factors = correlated_log_returns(rng, mean, cholesky, size, horizon)
        # Overflow is not silenced: it yields non-finite values, which are rejected below.
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            np.cumsum(factors, axis=1, out=factors)
            np.exp(factors, out=factors)  # level relative to the starting session
            prices[:size, 0] = initial_prices
            np.multiply(factors[:, :, :n], initial_prices, out=prices[:size, 1:])
            values_usd[start : start + size] = value_paths(prices[:size], weights, initial_capital_usd, rebalance)
            fx_rates[start : start + size, 0] = initial_fx
            fx_rates[start : start + size, 1:] = initial_fx * factors[:, :, n]
    if not (np.isfinite(values_usd).all() and np.isfinite(fx_rates).all()):
        raise StressModelError(
            "numerical_instability",
            "The simulation produced non-finite values; shorten the horizon or choose another estimation window",
        )
    return SimulationResult(values_usd, fx_rates)


def percentile_paths(
    result: SimulationResult, percentiles: tuple[float, ...], chunk_elements: int = 1_000_000
) -> tuple[np.ndarray, np.ndarray]:
    """Per-session percentiles of the USD and UAH portfolio value: two (len(percentiles), H + 1) arrays.

    UAH values are USD value * simulated rate. Linear interpolation between order statistics
    (NumPy default), the same convention as the final distributions and VaR.
    """
    simulations, sessions = result.values_usd.shape
    usd = np.empty((len(percentiles), sessions), dtype=np.float64)
    uah = np.empty_like(usd)
    step = max(1, chunk_elements // simulations)
    for a in range(0, sessions, step):
        b = min(a + step, sessions)
        chunk = result.values_usd[:, a:b]
        usd[:, a:b] = np.percentile(chunk, percentiles, axis=0)
        uah[:, a:b] = np.percentile(chunk * result.fx_rates[:, a:b], percentiles, axis=0)
    return usd, uah
