"""Tail risk of simulated outcomes: VaR, CVaR, distribution summaries and USD/UAH attribution.

Pure NumPy, no I/O, no rounding. Losses are positive numbers:

  loss_k = initial value - final value_k          (a negative loss is a gain; never clamped)
  VaR_c  = Q_c(loss)                              empirical quantile of the LOSS distribution,
                                                  linear interpolation between order statistics
                                                  (NumPy default), so VaR_c = initial - Q_{1-c}(final)
  CVaR_c = mean(loss_k : loss_k >= VaR_c)         arithmetic mean of the tail, tail count reported

Currency attribution of the UAH result for initial capital C (UAH):
  R_A  = V_USD,T / V_USD,0 - 1      R_FX = X_T / X_0 - 1      R_UAH = (1 + R_A)(1 + R_FX) - 1
  price = C * R_A      fx = C * R_FX      interaction = C * R_A * R_FX      sum = C * R_UAH
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_CVAR_TOLERANCE = 1e-9  # relative to the scale of the losses


@dataclass(frozen=True)
class TailRisk:
    confidence: float
    initial_value: float
    var: float  # loss amount, positive = loss
    cvar: float
    var_return: float  # var / initial value
    cvar_return: float
    tail_count: int  # simulations with loss >= VaR
    simulations: int
    tail: np.ndarray  # (S,) bool mask of the tail simulations


@dataclass(frozen=True)
class Distribution:
    count: int
    mean: float
    std: float  # sample standard deviation, ddof = 1
    minimum: float
    maximum: float
    percentiles: tuple[tuple[float, float], ...]  # (percentile, value)
    bin_edges: np.ndarray  # (bins + 1,)
    bin_counts: np.ndarray  # (bins,)


@dataclass(frozen=True)
class Attribution:
    price: np.ndarray  # (S,) C * R_A
    fx: np.ndarray  # (S,) C * R_FX
    interaction: np.ndarray  # (S,) C * R_A * R_FX
    asset_return: np.ndarray  # (S,) R_A
    fx_return: np.ndarray  # (S,) R_FX
    pnl_uah: np.ndarray  # (S,) C * R_UAH, with R_UAH = (1 + R_A)(1 + R_FX) - 1

    @property
    def total(self) -> np.ndarray:
        return self.price + self.fx + self.interaction


def losses(initial_value: float, final_values: np.ndarray) -> np.ndarray:
    """Positive-loss convention: initial value minus final value."""
    final_values = np.asarray(final_values, dtype=np.float64)
    if final_values.ndim != 1 or final_values.size < 1:
        raise ValueError("final_values must be a non-empty vector")
    if not (np.isfinite(initial_value) and np.isfinite(final_values).all()):
        raise ValueError("values must be finite")
    return initial_value - final_values


def tail_risk(loss: np.ndarray, initial_value: float, confidence: float) -> TailRisk:
    loss = np.asarray(loss, dtype=np.float64)
    if loss.ndim != 1 or loss.size < 1 or not np.isfinite(loss).all():
        raise ValueError("loss must be a non-empty finite vector")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be strictly between 0 and 1")
    if not (np.isfinite(initial_value) and initial_value > 0):
        raise ValueError("initial value must be positive and finite")
    var = float(np.quantile(loss, confidence))
    tail = loss >= var
    count = int(tail.sum())
    if count == 0:  # interpolation can never exceed the largest loss; kept as a guard
        raise ArithmeticError("no simulation reaches the VaR threshold")
    cvar = float(loss[tail].mean())
    if cvar < var - _CVAR_TOLERANCE * max(1.0, float(np.abs(loss).max())):
        raise ArithmeticError("CVaR is below VaR; the tail calculation is numerically unstable")
    return TailRisk(
        confidence=confidence, initial_value=initial_value, var=var, cvar=cvar,
        var_return=var / initial_value, cvar_return=cvar / initial_value,
        tail_count=count, simulations=int(loss.size), tail=tail,
    )


def summarize(values: np.ndarray, percentiles: tuple[float, ...], bins: int) -> Distribution:
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 1 or values.size < 1 or not np.isfinite(values).all():
        raise ValueError("values must be a non-empty finite vector")
    quantiles = np.percentile(values, percentiles)
    counts, edges = np.histogram(values, bins=bins)
    return Distribution(
        count=int(values.size),
        mean=float(values.mean()),
        std=float(values.std(ddof=1)) if values.size > 1 else 0.0,
        minimum=float(values.min()),
        maximum=float(values.max()),
        percentiles=tuple((float(p), float(q)) for p, q in zip(percentiles, quantiles)),
        bin_edges=edges,
        bin_counts=counts,
    )


def currency_attribution(
    capital_uah: float,
    initial_value_usd: float,
    final_values_usd: np.ndarray,
    initial_fx: float,
    final_fx: np.ndarray,
) -> Attribution:
    """Split every simulation's UAH result into price, exchange-rate and interaction parts."""
    final_values_usd = np.asarray(final_values_usd, dtype=np.float64)
    final_fx = np.asarray(final_fx, dtype=np.float64)
    if final_values_usd.shape != final_fx.shape or final_values_usd.ndim != 1:
        raise ValueError("final USD values and final exchange rates must be vectors of the same length")
    asset_return = final_values_usd / initial_value_usd - 1.0
    fx_return = final_fx / initial_fx - 1.0
    return Attribution(
        price=capital_uah * asset_return,
        fx=capital_uah * fx_return,
        interaction=capital_uah * asset_return * fx_return,
        asset_return=asset_return,
        fx_return=fx_return,
        pnl_uah=capital_uah * ((1.0 + asset_return) * (1.0 + fx_return) - 1.0),
    )
