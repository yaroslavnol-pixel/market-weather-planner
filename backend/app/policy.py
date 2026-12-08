"""Binding model assumptions (domain rules) used by the portfolio engine and later phases."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ModelingPolicy(BaseModel):
    model_config = ConfigDict(frozen=True)

    supported_assets: tuple[str, ...] = ("SPY", "QQQ", "GLD", "TLT", "BTC-USD")
    base_currency: Literal["USD"] = "USD"
    domestic_currency: Literal["UAH"] = "UAH"
    hypothetical_tax_rate: Decimal = Decimal("0.23")
    taxable_basis: Literal["positive_uah_appreciation"] = "positive_uah_appreciation"
    deduct_tax_from_holdings: Literal[False] = False
    rebalance_frequency: Literal["monthly"] = "monthly"
    rebalance_timing: Literal["close_of_first_nyse_trading_day"] = "close_of_first_nyse_trading_day"
    transaction_commission_rate: Decimal = Decimal("0")
    capital_input_currency: Literal["UAH"] = "UAH"
    confidence_level: Decimal = Decimal("0.95")
    forecast_horizon_trading_days: int = 252
    monte_carlo_simulations: int = 1000
    correlation_method: Literal["cholesky"] = "cholesky"
    exchange_rate_source: Literal["NBU"] = "NBU"
    exchange_rate_as_correlated_factor: Literal[True] = True
    prevent_look_ahead: Literal[True] = True
    live_valuation_reruns_backtest: Literal[False] = False
    live_valuation_reruns_monte_carlo: Literal[False] = False
    identify_missing_data: Literal[True] = True
    identify_stale_quotes: Literal[True] = True
    allow_fabricated_market_results: Literal[False] = False
    # --- Version 6: historical backtesting ---
    valuation_calendar: Literal["XNYS"] = "XNYS"
    # Submitted weights must sum to 1 within this absolute tolerance; nothing wider is normalized.
    weight_sum_tolerance: float = 1e-6
    # Fetch this much prehistory initially; if no eligible initial rate exists, search an older, non-overlapping window.
    fx_prefetch_days: int = 10
    # A rate older than this is still used but reported as a stale-rate warning.
    fx_stale_after_days: int = 4
    # Annualized return is reported only for periods of at least this many calendar days.
    min_annualization_days: int = 365
    days_per_year: float = 365.25
    backtest_methodology_version: Literal["backtest-1.0"] = "backtest-1.0"
    # --- Version 8: risk & drawdown analytics (on the backtest valuation series) ---
    # Valuations are XNYS sessions, so returns are annualized with 252 sessions per year.
    risk_annualization_factor: int = 252
    # Annual risk-free rate for Sharpe; 0 by assumption (no single risk-free rate fits both USD and UAH).
    risk_free_rate: float = 0.0
    # Annual minimum acceptable return for Sortino; 0 = only losses count as downside.
    minimum_acceptable_return: float = 0.0
    # Volatility, Sharpe and Sortino need at least this many periodic returns.
    risk_min_periods: int = 20
    risk_methodology_version: Literal["risk-1.0"] = "risk-1.0"
    # --- Stress testing, phase 1: correlated Monte Carlo (defaults reuse the fields above) ---
    stress_model_version: Literal["stress-1.0"] = "stress-1.0"
    # Hard request limits; a request above them is rejected (422 stress_limit_exceeded), never reduced.
    stress_max_simulations: int = 10_000
    stress_max_horizon_sessions: int = 2_520
    # Minimum number of complete multivariate daily return observations for the estimation.
    stress_min_observations: int = 252
    # Default estimation window: this many years ending on the latest available session.
    stress_default_estimation_years: int = 5
    # Percentiles kept for the daily portfolio paths; individual paths are never returned.
    stress_path_percentiles: tuple[float, ...] = (5.0, 25.0, 50.0, 75.0, 95.0)
    # Percentiles and histogram resolution reported for the final value and loss distributions.
    stress_distribution_percentiles: tuple[float, ...] = (1.0, 5.0, 10.0, 25.0, 50.0, 75.0, 90.0, 95.0, 99.0)
    stress_histogram_bins: int = 50
    # Simulations are generated in blocks of about this many simulated factor values (memory control).
    stress_block_elements: int = 1_000_000
    # Covariance repair: eigenvalues below (largest eigenvalue * this factor) are raised to that floor.
    # 1.4901161193847656e-08 is sqrt(float64 machine epsilon).
    stress_eigenvalue_floor_factor: float = 1.4901161193847656e-08
    # Fewer simulations than this still run, with a warning that tail estimates are noisy.
    stress_noisy_tail_below_simulations: int = 1_000
    # CVaR averaged over fewer tail simulations than this is reported with a warning.
    stress_min_tail_observations: int = 20


DEFAULT_POLICY = ModelingPolicy()
NBU_EXCHANGE_URL = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange"