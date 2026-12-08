import { describe, expect, it } from "vitest";

import {
  STRESS_FORM_DEFAULTS,
  stressTestRequest,
  validateStressForm,
  type StressFormValues,
} from "@/features/scenarios/configuration";

const base: StressFormValues = {
  ...STRESS_FORM_DEFAULTS,
  capital: "1000000",
  selected: ["SPY", "GLD"],
  weights: { SPY: "60", GLD: "40" },
};

describe("validateStressForm", () => {
  it("accepts a complete configuration", () => expect(validateStressForm(base)).toEqual({}));
  it("rejects allocations that do not total 100%", () =>
    expect(
      validateStressForm({ ...base, weights: { SPY: "60", GLD: "30" } }).allocations,
    ).toBeDefined());
  it("rejects an empty portfolio and a negative weight", () => {
    expect(validateStressForm({ ...base, selected: [] }).allocations).toBeDefined();
    expect(
      validateStressForm({ ...base, weights: { SPY: "140", GLD: "-40" } }).allocations,
    ).toBeDefined();
  });
  it("rejects non-positive capital", () => {
    expect(validateStressForm({ ...base, capital: "0" }).capital).toBeDefined();
    expect(validateStressForm({ ...base, capital: "" }).capital).toBeDefined();
  });
  it("enforces the backend horizon limits 1–2520", () => {
    expect(validateStressForm({ ...base, horizon: "1" }).horizon).toBeUndefined();
    expect(validateStressForm({ ...base, horizon: "2520" }).horizon).toBeUndefined();
    expect(validateStressForm({ ...base, horizon: "0" }).horizon).toBeDefined();
    expect(validateStressForm({ ...base, horizon: "2521" }).horizon).toBeDefined();
    expect(validateStressForm({ ...base, horizon: "10.5" }).horizon).toBeDefined();
  });
  it("enforces the backend simulation limit of 10 000", () => {
    expect(validateStressForm({ ...base, simulations: "10000" }).simulations).toBeUndefined();
    expect(validateStressForm({ ...base, simulations: "10001" }).simulations).toBeDefined();
  });
  it("requires confidence strictly between 0 and 100%", () => {
    expect(validateStressForm({ ...base, confidence: "100" }).confidence).toBeDefined();
    expect(validateStressForm({ ...base, confidence: "0" }).confidence).toBeDefined();
  });
  it("allows an empty seed but rejects an out-of-range one", () => {
    expect(validateStressForm({ ...base, seed: "" }).seed).toBeUndefined();
    expect(validateStressForm({ ...base, seed: "-1" }).seed).toBeDefined();
    expect(validateStressForm({ ...base, seed: "2147483648" }).seed).toBeDefined();
  });
});

describe("stressTestRequest", () => {
  it("serializes weights and confidence as fractions in the backend field names", () =>
    expect(stressTestRequest(base)).toEqual({
      allocations: [
        { symbol: "SPY", weight: 0.6 },
        { symbol: "GLD", weight: 0.4 },
      ],
      initial_capital_uah: 1_000_000,
      simulations: 1000,
      horizon_sessions: 252,
      confidence: 0.95,
      seed: 42,
    }));
  it("omits the seed when the field is empty", () =>
    expect(stressTestRequest({ ...base, seed: "" })).not.toHaveProperty("seed"));
  it("refuses to build a request from an invalid form", () =>
    expect(() => stressTestRequest({ ...base, capital: "-5" })).toThrow());
});
