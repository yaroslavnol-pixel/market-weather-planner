/**
 * Mirrors the Python backend's OpenAPI schemas (backend/app/schemas, schema_version "1").
 * Keep in sync by hand until type generation is introduced.
 */
export type ServiceState = "available" | "not_implemented" | "not_configured" | "unavailable";

export interface HealthResponse {
  schema_version: "1";
  status: "ok";
  backend: "available";
  api_version: string;
  app_version: string;
  stage: "foundation";
  financial_engine: "not_implemented" | "historical_backtesting";
}

export interface ServiceStatus {
  id: string;
  name: string;
  status: ServiceState;
}

export interface ProviderStatus {
  id: string;
  name: string;
  implemented: boolean;
  configured: boolean;
  /** From the backend's last real request; "unknown" until one was made. */
  availability: "unknown" | "available" | "unavailable";
  last_checked_at: string | null;
}

export interface SystemStatusResponse {
  schema_version: "1";
  backend: "operational";
  api_version: string;
  app_version: string;
  environment: "development" | "test" | "production";
  demo_mode: boolean;
  market_data: { status: ServiceState; providers: ProviderStatus[] };
  services: ServiceStatus[];
}

export type AssetClass = "equity_etf" | "commodity_etf" | "bond_etf" | "crypto";

export interface AssetOut {
  symbol: string;
  name: string;
  asset_class: AssetClass;
  currency: "USD";
  provider_id: string;
  provider_symbol: string;
  availability: "catalog_only" | "available" | "disabled";
}

export interface AssetCatalogResponse {
  schema_version: "1";
  count: number;
  assets: AssetOut[];
}

export interface ApiErrorBody {
  code: string;
  message: string;
  request_id: string | null;
  details: unknown;
}

export interface DateRange {
  start_date: string;
  end_date: string;
}

export interface QualityWarning {
  code:
    | "incomplete_observation"
    | "invalid_observation"
    | "duplicate_date"
    | "invalid_adjusted_close"
    | "out_of_range_observation";
  message: string;
  dates: string[];
}

export interface CacheInfo {
  hit: boolean;
  cached_at: string | null;
}

/** One daily bar on its original trading date. Missing days are absent, never filled. */
export interface PriceObservation {
  symbol: string;
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  /** Split/dividend adjusted; for total-return analysis, not an executable price. */
  adjusted_close: number | null;
  volume: number | null;
  currency: "USD";
  provider: string;
  retrieved_at: string;
}

export interface ExchangeRateObservation {
  date: string;
  currency_code: "USD";
  /** UAH per 1 USD, official NBU rate for this date. */
  rate: number;
  source: "nbu";
  retrieved_at: string;
}

interface HistoryEnvelope<T> {
  schema_version: "1";
  requested_range: DateRange;
  actual_range: DateRange;
  observation_count: number;
  data_status: "complete" | "partial";
  warnings: QualityWarning[];
  retrieved_at: string;
  cache: CacheInfo;
  observations: T[];
}

export interface MarketDataHistoryResponse extends HistoryEnvelope<PriceObservation> {
  symbol: string;
  asset: AssetOut;
  provider: string;
}

export interface ExchangeRateHistoryResponse extends HistoryEnvelope<ExchangeRateObservation> {
  currency: "USD";
  base_currency: "UAH";
  source: "nbu";
}

export interface BacktestAllocation {
  symbol: string;
  weight: number;
}

export interface BacktestRequest {
  initial_capital_uah: number;
  start_date: string;
  end_date: string;
  base_currency: "UAH";
  rebalancing_frequency: "monthly";
  allocations: BacktestAllocation[];
}

export interface MaxDrawdown {
  max_drawdown: number;
  peak_date: string | null;
  trough_date: string | null;
  recovery_date: string | null;
  recovered: boolean | null;
  peak_to_trough_sessions: number | null;
  trough_to_recovery_sessions: number | null;
  trough_to_recovery_days: number | null;
  peak_to_recovery_days: number | null;
}

export interface RiskMetrics {
  currency: "USD" | "UAH";
  period_count: number;
  volatility: number | null;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  downside_deviation: number | null;
  unavailable_reasons: Record<string, string>;
  drawdown: MaxDrawdown;
}

export interface RiskAnalysis {
  assumptions: {
    methodology_version: string;
    return_frequency: "daily_session";
    annualization_factor: number;
    risk_free_rate: number;
    minimum_acceptable_return: number;
    volatility_ddof: 1;
    min_periods: number;
  };
  usd: RiskMetrics;
  uah: RiskMetrics;
  drawdown_series: {
    date: string;
    value_usd: number;
    peak_usd: number;
    drawdown_usd: number;
    value_uah: number;
    peak_uah: number;
    drawdown_uah: number;
  }[];
}

export interface BacktestResponse {
  schema_version: "1";
  metadata: {
    backtest_id: string;
    methodology_version: string;
    calculated_at: string;
    requested_range: DateRange;
    effective_range: DateRange;
    base_currency: "UAH";
    initial_capital_uah: number;
    initial_capital_usd: number;
    initial_exchange_rate: {
      rate: number;
      rate_date: string;
      valuation_date: string;
      source: "nbu";
    };
    allocations: BacktestAllocation[];
    rebalancing: {
      frequency: "monthly";
      timing: "close_of_first_nyse_trading_day";
      calendar: "XNYS";
      commission_rate: number;
    };
    price_provider: string;
    exchange_rate_provider: string;
  };
  summary: {
    final_value_usd: number;
    final_value_uah: number;
    total_return_usd: number;
    total_return_uah: number;
    exchange_rate_change: number;
    annualized_return_usd: number | null;
    annualized_return_uah: number | null;
    annualized_return_unavailable_reason: string | null;
    valuation_count: number;
    rebalancing_count: number;
  };
  time_series: {
    date: string;
    value_usd: number;
    value_uah: number;
    daily_return_usd: number | null;
    daily_return_uah: number | null;
    cumulative_return_usd: number;
    cumulative_return_uah: number;
    exchange_rate: number;
    exchange_rate_date: string;
  }[];
  contributions: {
    symbol: string;
    target_weight: number;
    price_basis: "adjusted_close" | "close";
    initial_value_usd: number;
    ending_value_usd: number;
    ending_weight: number;
    profit_usd: number;
    contribution_to_return_usd: number;
    asset_price_return: number;
  }[];
  rebalancing_history: {
    date: string;
    value_usd_before: number;
    value_usd_after: number;
    previous_weights: BacktestAllocation[];
    target_weights: BacktestAllocation[];
  }[];
  warnings: {
    code:
      | "start_date_adjusted"
      | "end_date_adjusted"
      | "incomplete_session_excluded"
      | "adjusted_close_unavailable"
      | "stale_exchange_rate"
      | "source_data_warning"
      | "publication_time_unknown";
    severity: "info" | "warning";
    message: string;
    symbol: string | null;
    dates: string[];
  }[];
  data_sources: {
    kind: "prices" | "exchange_rate";
    symbol: string;
    provider: string;
    price_basis: "adjusted_close" | "close" | "official_rate";
    alignment: string;
    requested_range: DateRange;
    actual_range: DateRange;
    observation_count: number;
    retrieved_at: string;
    cache_hit: boolean;
  }[];
  risk?: RiskAnalysis;
}

/** POST /portfolio/stress-test request (backend/app/schemas/stress.py: StressTestRequest). */
export interface StressTestRequest {
  allocations: BacktestAllocation[];
  initial_capital_uah: number;
  estimation_start?: string;
  estimation_end?: string;
  simulations: number;
  horizon_sessions: number;
  /** Fraction strictly between 0 and 1 (0.95 = 95%). */
  confidence: number;
  /** Omitted: the backend generates a seed and returns it. */
  seed?: number;
}
