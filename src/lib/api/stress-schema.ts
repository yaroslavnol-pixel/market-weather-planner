/**
 * Runtime validation of POST /portfolio/stress-test responses. Mirrors
 * backend/app/schemas/stress.py (StressTestResponse); the TypeScript types are inferred
 * from it so the two can never drift apart.
 */
import { z } from "zod";

const number = z.number().finite();
const positive = number.positive();
const count = number.int().nonnegative();
const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);
const range = z.object({ start_date: day, end_date: day });
const currency = z.enum(["USD", "UAH"]);
const fraction = number.min(0).max(1);

const histogram = z.object({ bin_edges: z.array(number).min(2), counts: z.array(count).min(1) });
const distribution = z.object({
  currency,
  count: number.int().positive(),
  mean: number,
  std: number.nonnegative(),
  minimum: number,
  maximum: number,
  percentiles: z.array(z.object({ percentile: number, value: number })),
  histogram,
});
const lossDistribution = distribution.extend({ probability_of_loss: fraction });
const tailRisk = z.object({
  currency,
  confidence: number.gt(0).lt(1),
  initial_value: positive,
  var: number,
  cvar: number,
  var_return: number,
  cvar_return: number,
  tail_count: count,
});
const attribution = z.object({
  scope: z.enum(["all_simulations", "uah_tail"]),
  simulation_count: count,
  price_contribution_uah: number,
  fx_contribution_uah: number,
  interaction_contribution_uah: number,
  total_pnl_uah: number,
  mean_asset_return: number,
  mean_fx_return: number,
});

const response = z.object({
  schema_version: z.literal("1"),
  metadata: z.object({
    stress_test_id: z.string(),
    model_version: z.string(),
    calculated_at: z.string(),
    seed: count,
    seed_generated: z.boolean(),
    simulations: number.int().positive(),
    horizon_sessions: number.int().positive(),
    confidence: number.gt(0).lt(1),
    requested_estimation_range: range,
    estimation_range: range,
    observation_count: number.int().positive(),
    starting_session: day,
    horizon_end_session: day,
    initial_capital_uah: positive,
    initial_capital_usd: positive,
    initial_exchange_rate: z.object({
      rate: positive,
      rate_date: day,
      valuation_date: day,
      source: z.literal("nbu"),
    }),
    allocations: z.array(z.object({ symbol: z.string(), weight: number.nonnegative() })).min(1),
    rebalancing: z.object({
      frequency: z.literal("monthly"),
      timing: z.literal("close_of_first_nyse_trading_day"),
      calendar: z.literal("XNYS"),
      commission_rate: number,
    }),
    rebalancing_count: count,
    price_provider: z.string(),
    exchange_rate_provider: z.string(),
    limits: z.object({
      max_simulations: count,
      max_horizon_sessions: count,
      min_observations: count,
      max_elements: count,
      requested_elements: count,
    }),
  }),
  coverage: z.object({
    candidate_sessions: count,
    common_sessions: count,
    excluded_sessions: count,
    excluded_dates: z.array(day),
    return_observations: count,
    factors: z.array(
      z.object({
        factor: z.string(),
        kind: z.enum(["asset_price", "exchange_rate"]),
        price_basis: z.enum(["adjusted_close", "close", "official_rate"]),
        alignment: z.string(),
        sessions_expected: count,
        sessions_available: count,
        missing_count: count,
        missing_dates: z.array(day),
        coverage_ratio: fraction,
        first_available_session: day.nullable(),
        last_available_session: day.nullable(),
        carried_forward_sessions: count.nullish(),
      }),
    ),
  }),
  model: z.object({
    distribution: z.string(),
    correlation_method: z.string(),
    random_generator: z.string(),
    covariance_ddof: number,
    factors: z.array(z.string()),
    mean_daily_log_return: z.array(number),
    daily_volatility: z.array(number),
    correlation: z.array(z.array(number)),
    covariance_correction: z
      .object({
        min_eigenvalue_original: number,
        min_eigenvalue_corrected: number,
        max_eigenvalue: number,
        eigenvalue_floor: number,
        correction_norm: number,
      })
      .nullish(),
  }),
  results: z.object({
    percentile_paths: z.object({
      dates: z.array(day).min(2),
      series: z.array(
        z.object({ percentile: number, usd: z.array(positive), uah: z.array(positive) }),
      ),
    }),
    final_value_usd: distribution,
    final_value_uah: distribution,
    loss_usd: lossDistribution,
    loss_uah: lossDistribution,
    tail_risk_usd: tailRisk,
    tail_risk_uah: tailRisk,
    attribution_average: attribution,
    attribution_tail: attribution,
  }),
  warnings: z.array(
    z.object({
      code: z.string(),
      severity: z.enum(["info", "warning"]),
      message: z.string(),
      symbol: z.string().nullish(),
      dates: z.array(day),
      details: z.record(z.string(), number).nullish(),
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
      observation_count: count,
      retrieved_at: z.string(),
      cache_hit: z.boolean(),
    }),
  ),
  methodology: z.object({
    summary: z.string(),
    quantile_method: z.string(),
    loss_convention: z.string(),
    limitations: z.array(z.object({ code: z.string(), message: z.string() })),
  }),
});

export type StressTestResponse = z.infer<typeof response>;
export type StressDistribution = z.infer<typeof distribution>;

/** Rejects incomplete, non-finite or internally inconsistent responses instead of showing them. */
export function isStressTestResponse(value: unknown): value is StressTestResponse {
  const parsed = response.safeParse(value);
  if (!parsed.success) return false;
  const r = parsed.data.results;
  const histogramsOk = [r.final_value_usd, r.final_value_uah, r.loss_usd, r.loss_uah].every(
    (d) => d.histogram.bin_edges.length === d.histogram.counts.length + 1,
  );
  const dates = r.percentile_paths.dates.length;
  const pathsOk = r.percentile_paths.series.every(
    (s) => s.usd.length === dates && s.uah.length === dates,
  );
  return (
    histogramsOk &&
    pathsOk &&
    r.final_value_usd.currency === "USD" &&
    r.final_value_uah.currency === "UAH" &&
    r.tail_risk_usd.currency === "USD" &&
    r.tail_risk_uah.currency === "UAH"
  );
}
