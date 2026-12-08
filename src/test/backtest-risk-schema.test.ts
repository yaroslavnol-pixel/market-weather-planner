import { expect, it } from "vitest";
import { isBacktestResponse } from "@/lib/api/backtest-schema";
import type { RiskAnalysis } from "@/lib/api/types";
import { result } from "./backtest-fixture";

const metrics = (currency: "USD" | "UAH") => ({
  currency,
  period_count: 1,
  volatility: null,
  sharpe_ratio: null,
  sortino_ratio: null,
  downside_deviation: null,
  unavailable_reasons: { volatility: "too few" },
  drawdown: {
    max_drawdown: 0,
    peak_date: null,
    trough_date: null,
    recovery_date: null,
    recovered: null,
    peak_to_trough_sessions: null,
    trough_to_recovery_sessions: null,
    trough_to_recovery_days: null,
    peak_to_recovery_days: null,
  },
});
const risk = (points: number): RiskAnalysis => ({
  assumptions: {
    methodology_version: "risk-1.0",
    return_frequency: "daily_session",
    annualization_factor: 252,
    risk_free_rate: 0,
    minimum_acceptable_return: 0,
    volatility_ddof: 1,
    min_periods: 20,
  },
  usd: metrics("USD"),
  uah: metrics("UAH"),
  drawdown_series: result.time_series.slice(0, points).map((p) => ({
    date: p.date,
    value_usd: p.value_usd,
    peak_usd: p.value_usd,
    drawdown_usd: 0,
    value_uah: p.value_uah,
    peak_uah: p.value_uah,
    drawdown_uah: 0,
  })),
});

it("accepts responses with and without the risk block", () => {
  expect(isBacktestResponse(result)).toBe(true);
  expect(isBacktestResponse({ ...result, risk: risk(result.time_series.length) })).toBe(true);
});

it("rejects a drawdown series that does not match the valuation series", () => {
  expect(isBacktestResponse({ ...result, risk: risk(1) })).toBe(false);
});

it("rejects a positive drawdown", () => {
  const r = risk(result.time_series.length);
  r.usd.drawdown.max_drawdown = 0.1;
  expect(isBacktestResponse({ ...result, risk: r })).toBe(false);
});
