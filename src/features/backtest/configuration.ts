import { APPROVED_ASSET_SYMBOLS, type AssetSymbol } from "@/config/assets";
import type { BacktestRequest } from "@/lib/api/types";

export interface BacktestFormValues {
  capital: string;
  start: string;
  end: string;
  selected: AssetSymbol[];
  weights: Partial<Record<AssetSymbol, string>>;
}
export type FormErrors = Partial<Record<"capital" | "start" | "end" | "allocations", string>>;

function validDate(value: string): boolean {
  if (!value || !Number.isFinite(Date.parse(`${value}T00:00:00Z`))) return false;
  return (
    /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    new Date(`${value}T00:00:00Z`).toISOString().slice(0, 10) === value
  );
}

export function allocationTotal(form: BacktestFormValues): number {
  return form.selected.reduce((total, symbol) => total + Number(form.weights[symbol] ?? ""), 0);
}

/** Input usability only. Capital conversion and all returns are calculated in Python. */
export function validateBacktestForm(form: BacktestFormValues): FormErrors {
  const errors: FormErrors = {};
  const capital = Number(form.capital);
  if (!form.capital.trim() || !Number.isFinite(capital) || capital <= 0)
    errors.capital = "Капітал має бути додатним числом.";
  if (!validDate(form.start)) errors.start = "Оберіть коректну дату початку.";
  if (!validDate(form.end)) errors.end = "Оберіть коректну дату завершення.";
  if (!errors.start && !errors.end && form.start > form.end)
    errors.end = "Дата завершення не може бути раніше початку.";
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
  else if (Math.abs(allocationTotal(form) - 100) > 0.0001)
    errors.allocations = "Сума ваг має становити 100%. Ваги не нормалізуються автоматично.";
  return errors;
}

export function backtestRequest(form: BacktestFormValues): BacktestRequest {
  if (Object.keys(validateBacktestForm(form)).length)
    throw new Error("Invalid portfolio configuration");
  return {
    initial_capital_uah: Number(form.capital),
    start_date: form.start,
    end_date: form.end,
    base_currency: "UAH",
    rebalancing_frequency: "monthly",
    allocations: form.selected.map((symbol) => ({
      symbol,
      weight: Number(form.weights[symbol]) / 100,
    })),
  };
}
