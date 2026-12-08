import { describe, it, expect } from "vitest";
import { assertComparable } from "@/features/workspace/comparison-rules";
import { result } from "./backtest-fixture";
describe("Historical comparison consistency", () => {
  it("accepts the same 4000 UAH capital, sessions and FX history", () => {
    expect(() => assertComparable([result, structuredClone(result)])).not.toThrow();
  });
  it("rejects different initial capital", () => {
    const changed = structuredClone(result);
    changed.metadata.initial_capital_uah = 5000;
    expect(() => assertComparable([result, changed])).toThrow();
  });
  it("rejects a changed historical FX observation", () => {
    const changed = structuredClone(result);
    const point = changed.time_series[0];
    if (!point) throw new Error("missing fixture");
    point.exchange_rate = 41;
    expect(() => assertComparable([result, changed])).toThrow();
  });
  it("rejects different trading sessions", () => {
    const changed = structuredClone(result);
    changed.time_series = changed.time_series.slice(1);
    expect(() => assertComparable([result, changed])).toThrow();
  });
  it("rejects incompatible price adjustment basis", () => {
    const changed = structuredClone(result);
    const contribution = changed.contributions[0];
    if (!contribution) throw new Error("missing fixture");
    contribution.price_basis = "close";
    expect(() => assertComparable([result, changed])).toThrow();
  });
});
