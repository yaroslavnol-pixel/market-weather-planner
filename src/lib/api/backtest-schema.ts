import { z } from "zod";
import type { BacktestResponse } from "./types";

const number = z.number().finite();
const positive = number.positive();
const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);
const range = z.object({ start_date: day, end_date: day });
const allocation = z.object({ symbol: z.string(), weight: number.nonnegative() });
const maxDrawdown = z.object({
  max_drawdown: number.max(0),
  peak_date: day.nullable(),
  trough_date: day.nullable(),
  recovery_date: day.nullable(),
  recovered: z.boolean().nullable(),
  peak_to_trough_sessions: number.int().nullable(),
  trough_to_recovery_sessions: number.int().nullable(),
  trough_to_recovery_days: number.int().nullable(),
  peak_to_recovery_days: number.int().nullable(),
});
const riskMetrics = (currency: "USD" | "UAH") =>
  z.object({
    currency: z.literal(currency),
    period_count: number.int().nonnegative(),
    volatility: number.nullable(),
    sharpe_ratio: number.nullable(),
    sortino_ratio: number.nullable(),
    downside_deviation: number.nullable(),
    unavailable_reasons: z.record(z.string(), z.string()),
    drawdown: maxDrawdown,
  });
const risk = z.object({
  assumptions: z.object({
    methodology_version: z.string(),
    return_frequency: z.literal("daily_session"),
    annualization_factor: number.int().positive(),
    risk_free_rate: number,
    minimum_acceptable_return: number,
    volatility_ddof: z.literal(1),
    min_periods: number.int().positive(),
  }),
  usd: riskMetrics("USD"),
  uah: riskMetrics("UAH"),
  drawdown_series: z.array(
    z.object({
      date: day,
      value_usd: positive,
      peak_usd: positive,
      drawdown_usd: number.max(0),
      value_uah: positive,
      peak_uah: positive,
      drawdown_uah: number.max(0),
    }),
  ),
});
const response = z.object({
  schema_version: z.literal("1"),
  metadata: z.object({
    backtest_id: z.string(),
    methodology_version: z.string(),
    calculated_at: z.string(),
    requested_range: range,
    effective_range: range,
    base_currency: z.literal("UAH"),
    initial_capital_uah: positive,
    initial_capital_usd: positive,
    initial_exchange_rate: z.object({
      rate: positive,
      rate_date: day,
      valuation_date: day,
      source: z.literal("nbu"),
    }),
    allocations: z.array(allocation).min(1),
    rebalancing: z.object({
      frequency: z.literal("monthly"),
      timing: z.literal("close_of_first_nyse_trading_day"),
      calendar: z.literal("XNYS"),
      commission_rate: z.literal(0),
    }),
    price_provider: z.string(),
    exchange_rate_provider: z.string(),
  }),
  summary: z.object({
    final_value_usd: positive,
    final_value_uah: positive,
    total_return_usd: number,
    total_return_uah: number,
    exchange_rate_change: number,
    annualized_return_usd: number.nullable(),
    annualized_return_uah: number.nullable(),
    annualized_return_unavailable_reason: z.string().nullable(),
    valuation_count: number.int().min(2),
    rebalancing_count: number.int().nonnegative(),
  }),
  time_series: z
    .array(
      z.object({
        date: day,
        value_usd: positive,
        value_uah: positive,
        daily_return_usd: number.nullable(),
        daily_return_uah: number.nullable(),
        cumulative_return_usd: number,
        cumulative_return_uah: number,
        exchange_rate: positive,
        exchange_rate_date: day,
      }),
    )
    .min(2),
  contributions: z.array(
    z.object({
      symbol: z.string(),
      target_weight: number.nonnegative(),
      price_basis: z.enum(["adjusted_close", "close"]),
      initial_value_usd: number.nonnegative(),
      ending_value_usd: number.nonnegative(),
      ending_weight: number.nonnegative(),
      profit_usd: number,
      contribution_to_return_usd: number,
      asset_price_return: number,
    }),
  ),
  rebalancing_history: z.array(
    z.object({
      date: day,
      value_usd_before: positive,
      value_usd_after: positive,
      previous_weights: z.array(allocation),
      target_weights: z.array(allocation),
    }),
  ),
  warnings: z.array(
    z.object({
      code: z.enum([
        "start_date_adjusted",
        "end_date_adjusted",
        "incomplete_session_excluded",
        "adjusted_close_unavailable",
        "stale_exchange_rate",
        "source_data_warning",
        "publication_time_unknown",
      ]),
      severity: z.enum(["info", "warning"]),
      message: z.string(),
      symbol: z.string().nullable(),
      dates: z.array(day),
    }),
  ),
  data_sources: z.array(
    z.object({
      kind: z.enum(["prices", "exchange_rate"]),
      symbol: z.string(),
      provider: z.string(),
      price_basis: z.enum(["adjusted_close", "close", "official_rate"]),
      alignment: z.string(),
      requested_range: range,
      actual_range: range,
      observation_count: number.int().positive(),
      retrieved_at: z.string(),
      cache_hit: z.boolean(),
    }),
  ),
  // Optional: backends deployed before Version 8 omit it; the UI then says it is unavailable.
  risk: risk.optional(),
});

/** Rejects incomplete/non-finite responses rather than displaying broken results as a success. */
export function isBacktestResponse(value: unknown): value is BacktestResponse {
  const parsed = response.safeParse(value);
  if (!parsed.success) return false;
  return (
    parsed.data.summary.valuation_count === parsed.data.time_series.length &&
    parsed.data.summary.rebalancing_count === parsed.data.rebalancing_history.length &&
    (parsed.data.risk === undefined ||
      parsed.data.risk.drawdown_series.length === parsed.data.time_series.length)
  );
}
