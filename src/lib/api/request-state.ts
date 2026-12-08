/**
 * Consistent loading / empty / error states for backend data requests, with Ukrainian
 * messages. "empty" comes from the backend's no_data error, never from a missing value.
 */
import { ApiError } from "./client";

export type RequestState<T> =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "success"; data: T }
  | { kind: "empty"; message: string }
  | { kind: "error"; message: string; code: string };

const ERROR_MESSAGES: Record<string, string> = {
  not_configured: "Адресу Python Backend не налаштовано.",
  network: "Python Backend недоступний.",
  timeout: "Сервер не відповів вчасно.",
  invalid_response: "Сервер повернув неочікувану відповідь.",
  invalid_date_range: "Некоректний діапазон дат.",
  date_range_too_large: "Діапазон дат завеликий.",
  invalid_allocation: "Ваги мають бути невід’ємними та складати 100%. Кожен актив — лише один раз.",
  insufficient_trading_sessions: "Потрібні щонайменше дві завершені торгові сесії NYSE.",
  missing_market_data: "Відсутні необхідні ціни. Розрахунок відхилено; пропуски не заповнюються.",
  missing_exchange_rate:
    "Немає історичного курсу НБУ на дату оцінки або раніше в доступному історичному вікні.",
  validation_error: "Некоректні параметри запиту.",
  unsupported_symbol: "Актив не підтримується.",
  unsupported_currency: "Валюта не підтримується.",
  provider_timeout: "Джерело даних не відповіло вчасно.",
  provider_not_configured: "Джерело даних не налаштовано на сервері.",
  stress_limit_exceeded:
    "Запит перевищує обчислювальні ліміти сервера. Зменште кількість симуляцій або горизонт; нічого не зменшується автоматично.",
  insufficient_history: "Недостатньо історичних даних для оцінки моделі. Пропуски не заповнюються.",
  zero_variance_factor:
    "Один із факторів не змінювався в історичному вікні; модель оцінити неможливо.",
  invalid_covariance: "Не вдалося оцінити коваріаційну матрицю за історичними даними.",
  numerical_instability: "Розрахунок зупинено через числову нестабільність.",
  internal_error: "Внутрішня помилка сервера. Спробуйте пізніше.",
};
const PROVIDER_FAILURE = "Джерело ринкових даних недоступне. Дані не підставляються.";
const NO_DATA = "Немає спостережень за вибраний період.";

export function toRequestState<T>(input: {
  enabled: boolean;
  isPending: boolean;
  data: T | undefined;
  error: unknown;
}): RequestState<T> {
  if (!input.enabled) return { kind: "idle" };
  if (input.error) {
    const err = input.error;
    if (err instanceof ApiError) {
      const code = err.body?.code ?? err.kind;
      if (code === "no_data") return { kind: "empty", message: NO_DATA };
      const message =
        ERROR_MESSAGES[code] ??
        (code.startsWith("provider_") ? PROVIDER_FAILURE : "Помилка запиту.");
      return { kind: "error", message, code };
    }
    return { kind: "error", message: "Помилка запиту.", code: "unknown" };
  }
  if (input.data !== undefined) return { kind: "success", data: input.data };
  return input.isPending ? { kind: "loading" } : { kind: "idle" };
}
