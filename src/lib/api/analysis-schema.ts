import { z } from "zod";
import type { BacktestRequest } from "./types";
const n = z.number().finite();
const taxResponse = z.object({
  schema_version: z.literal("1"),
  model: z.literal("preliminary-realized-2025"),
  tax_year: z.literal(2025),
  realized_profit_uah: n,
  taxable_profit_uah: n.nonnegative(),
  personal_income_tax_uah: n.nonnegative(),
  military_levy_uah: n.nonnegative(),
  total_tax_uah: n.nonnegative(),
  after_tax_realized_profit_uah: n,
  operation_count: n.int().positive(),
  personal_income_rate: n.min(0).max(1),
  military_rate: n.min(0).max(1),
  assumptions: z.array(z.string()),
  sources: z.array(z.string().url()),
});
export type TaxResponse = z.infer<typeof taxResponse>;
export interface TaxRequest {
  tax_year: 2025;
  personal_income_rate: number;
  military_rate: number;
  disposals: {
    operation_id: string;
    symbol: "SPY" | "QQQ" | "GLD" | "TLT";
    acquisition_date: string;
    disposal_date: string;
    proceeds_uah: number;
    documented_cost_uah: number;
  }[];
}
export function isTaxResponse(v: unknown): v is TaxResponse {
  return taxResponse.safeParse(v).success;
}
const scenarioResponse = z.object({
  schema_version: z.literal("1"),
  model: z.literal("hypothetical-instant-shock"),
  baseline_date: z.string(),
  baseline_value_usd: n.positive(),
  baseline_value_uah: n.positive(),
  shocked_value_usd: n.nonnegative(),
  shocked_value_uah: n.nonnegative(),
  change_usd: n,
  change_uah: n,
  baseline_exchange_rate: n.positive(),
  shocked_exchange_rate: n.positive(),
  assumptions: z.array(z.string()),
  source_warnings: z.array(z.string()),
});
export type ScenarioResponse = z.infer<typeof scenarioResponse>;
export interface ScenarioRequest {
  portfolio: BacktestRequest;
  shocks: { symbol: string; price_change: number }[];
  exchange_rate_change: number;
}
export function isScenarioResponse(v: unknown): v is ScenarioResponse {
  return scenarioResponse.safeParse(v).success;
}
