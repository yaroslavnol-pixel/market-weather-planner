import { APPROVED_ASSET_SYMBOLS, type AssetSymbol } from "@/config/assets";
import type { StressTestRequest } from "@/lib/api/types";

export interface StressFormValues {
  capital: string;
  selected: AssetSymbol[];
  weights: Partial<Record<AssetSymbol, string>>;
  simulations: string;
  horizon: string;
  /** Percent, e.g. "95". */
  confidence: string;
  /** Empty: the backend generates a seed and returns it. */
  seed: string;
}
export type StressFormErrors = Partial<
  Record<"capital" | "allocations" | "simulations" | "horizon" | "confidence" | "seed", string>
>;

/**
 * Hard request limits from backend/app/policy.py (stress_max_simulations,
 * stress_max_horizon_sessions). The combined element limit is a server setting and is
 * reported by the backend (stress_limit_exceeded), not checked here.
 */
export const STRESS_INPUT_LIMITS = { maxSimulations: 10_000, maxHorizon: 2_520 } as const;
export const SIMULATION_OPTIONS = ["500", "1000", "5000", "10000"] as const;
export const CONFIDENCE_OPTIONS = ["90", "95", "99"] as const;
const MAX_SEED = 2_147_483_647;

export const STRESS_FORM_DEFAULTS: StressFormValues = {
  capital: "",
  selected: [],
  weights: {},
  simulations: "1000",
  horizon: "252",
  confidence: "95",
  seed: "42",
};

function integer(value: string): number | null {
  const n = Number(value);
  return value.trim() !== "" && Number.isInteger(n) ? n : null;
}

export function stressAllocationTotal(form: StressFormValues): number {
  return form.selected.reduce((total, symbol) => total + Number(form.weights[symbol] ?? ""), 0);
}

/** Input usability only. Every financial value is calculated by the Python backend. */
export function validateStressForm(form: StressFormValues): StressFormErrors {
  const errors: StressFormErrors = {};
  const capital = Number(form.capital);
  if (!form.capital.trim() || !Number.isFinite(capital) || capital <= 0)
    errors.capital = "Капітал має бути додатним числом.";

  if (form.selected.length === 0) errors.allocations = "Оберіть хоча б один актив.";
  else if (
    new Set(form.selected).size !== form.selected.length ||
    form.selected.some((s) => !APPROVED_ASSET_SYMBOLS.includes(s))
  )
    errors.allocations = "Оберіть підтримувані активи без повторів.";
  else if (
    form.selected.some(
      (s) =>
        !form.weights[s]?.trim() ||
        !Number.isFinite(Number(form.weights[s])) ||
        Number(form.weights[s]) < 0,
    )
  )
    errors.allocations = "Укажіть невід’ємну вагу для кожного обраного активу.";
  else if (Math.abs(stressAllocationTotal(form) - 100) > 0.0001)
    errors.allocations = "Сума ваг має становити 100%. Ваги не нормалізуються автоматично.";

  const simulations = integer(form.simulations);
  if (simulations === null || simulations < 1 || simulations > STRESS_INPUT_LIMITS.maxSimulations)
    errors.simulations = "Ціле число від 1 до 10 000";
  const horizon = integer(form.horizon);
  if (horizon === null || horizon < 1 || horizon > STRESS_INPUT_LIMITS.maxHorizon)
    errors.horizon = "Ціле число від 1 до 2520";
  const confidence = Number(form.confidence);
  if (
    !form.confidence.trim() ||
    !Number.isFinite(confidence) ||
    confidence <= 0 ||
    confidence >= 100
  )
    errors.confidence = "Число більше 0 і менше 100";
  if (form.seed.trim() !== "") {
    const seed = integer(form.seed);
    if (seed === null || seed < 0 || seed > MAX_SEED)
      errors.seed = "Ціле число від 0 до 2 147 483 647 або порожнє поле";
  }
  return errors;
}

export function stressTestRequest(form: StressFormValues): StressTestRequest {
  if (Object.keys(validateStressForm(form)).length)
    throw new Error("Invalid stress-test configuration");
  return {
    allocations: form.selected.map((symbol) => ({
      symbol,
      weight: Number(form.weights[symbol]) / 100,
    })),
    initial_capital_uah: Number(form.capital),
    simulations: Number(form.simulations),
    horizon_sessions: Number(form.horizon),
    confidence: Number(form.confidence) / 100,
    ...(form.seed.trim() !== "" ? { seed: Number(form.seed) } : {}),
  };
}
