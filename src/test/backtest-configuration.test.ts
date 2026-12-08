import { describe, expect, it } from "vitest";
import {
  backtestRequest,
  validateBacktestForm,
  type BacktestFormValues,
} from "@/features/backtest/configuration";
const valid: BacktestFormValues = {
  capital: "100000",
  start: "2024-01-02",
  end: "2024-12-31",
  selected: ["SPY", "BTC-USD"],
  weights: { SPY: "40", "BTC-USD": "60" },
};

describe("portfolio configuration", () => {
  it("accepts a long-only 100% allocation and sends fractions without financial calculations", () => {
    expect(validateBacktestForm(valid)).toEqual({});
    expect(backtestRequest(valid)).toEqual({
      initial_capital_uah: 100000,
      start_date: "2024-01-02",
      end_date: "2024-12-31",
      base_currency: "UAH",
      rebalancing_frequency: "monthly",
      allocations: [
        { symbol: "SPY", weight: 0.4 },
        { symbol: "BTC-USD", weight: 0.6 },
      ],
    });
  });
  it("requires at least one asset, including a valid single-asset portfolio", () => {
    expect(validateBacktestForm({ ...valid, selected: [] }).allocations).toBeDefined();
    expect(validateBacktestForm({ ...valid, selected: ["SPY"], weights: { SPY: "100" } })).toEqual(
      {},
    );
  });
  it.each(["59", "61"])("rejects a total below or above 100%% (%s)", (weight) => {
    expect(
      validateBacktestForm({ ...valid, weights: { SPY: "40", "BTC-USD": weight } }).allocations,
    ).toBeDefined();
  });
  it("rejects negative weights without normalizing them", () => {
    expect(
      validateBacktestForm({ ...valid, weights: { SPY: "120", "BTC-USD": "-20" } }).allocations,
    ).toBeDefined();
    expect(() => backtestRequest({ ...valid, weights: { SPY: "10", "BTC-USD": "10" } })).toThrow();
  });
  it("rejects duplicate and blank allocation entries", () => {
    expect(validateBacktestForm({ ...valid, selected: ["SPY", "SPY"] }).allocations).toBeDefined();
    expect(validateBacktestForm({ ...valid, weights: {} }).allocations).toBeDefined();
  });
  it.each(["0", "-1", "", "NaN", "Infinity"])(
    "rejects nonpositive or invalid capital (%s)",
    (capital) => {
      expect(validateBacktestForm({ ...valid, capital }).capital).toBeDefined();
    },
  );
  it("rejects reversed and invalid calendar dates", () => {
    expect(validateBacktestForm({ ...valid, end: "2024-01-01" }).end).toBeDefined();
    expect(validateBacktestForm({ ...valid, start: "2024-02-30" }).start).toBeDefined();
    expect(validateBacktestForm({ ...valid, start: "" }).start).toBeDefined();
  });
});
