import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { StressTestPanel } from "@/features/scenarios/stress-test-panel";
import { createApiClient } from "@/lib/api/client";
import { stressResult } from "./stress-fixture";

// jsdom has no layout observer; this is a test-only platform shim for Radix and Recharts.
vi.stubGlobal(
  "ResizeObserver",
  class {
    observe() {}
    unobserve() {}
    disconnect() {}
  },
);
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const failure = (code: string, details: unknown = null, status = 422) =>
  json({ error: { code, message: "internal text", request_id: "r1", details } }, status);

function mount(fetchImpl: typeof fetch) {
  const client = createApiClient({ baseUrl: "https://backend.test", fetchImpl });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StressTestPanel client={client} />
    </QueryClientProvider>,
  );
}
function fill() {
  fireEvent.change(screen.getByLabelText("Капітал для стрес-тесту"), { target: { value: "4000" } });
  fireEvent.click(screen.getByRole("checkbox", { name: "Обрати SPY для стрес-тесту" }));
  fireEvent.change(screen.getByLabelText("Частка SPY"), { target: { value: "100" } });
}
const submit = () => fireEvent.submit(screen.getByRole("form"));
const results = () => screen.queryByLabelText("Результат стрес-тесту");

it("sends nothing when the section is merely shown and shows no results", () => {
  const fetchImpl = vi.fn();
  mount(fetchImpl);
  expect(fetchImpl).not.toHaveBeenCalled();
  expect(results()).not.toBeInTheDocument();
  expect(screen.queryByText("DEMO")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Запустити стрес-тест" })).toBeEnabled();
});

it("blocks an allocation that does not total 100% without sending a request", () => {
  const fetchImpl = vi.fn();
  mount(fetchImpl);
  fill();
  fireEvent.change(screen.getByLabelText("Частка SPY"), { target: { value: "90" } });
  submit();
  expect(fetchImpl).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("100%");
});

it("sends the exact backend request once, shows loading, then the returned values", async () => {
  let complete: ((r: Response) => void) | undefined;
  const fetchImpl = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        complete = resolve;
      }),
  );
  mount(fetchImpl);
  fill();
  submit();
  submit(); // duplicate submission while the first is running
  await waitFor(() => expect(screen.getByRole("status")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Симуляція виконується…" })).toBeDisabled();
  submit();
  expect(fetchImpl).toHaveBeenCalledTimes(1);
  const [, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
  expect(JSON.parse(String(init.body))).toEqual({
    allocations: [{ symbol: "SPY", weight: 1 }],
    initial_capital_uah: 4000,
    simulations: 1000,
    horizon_sessions: 252,
    confidence: 0.95,
    seed: 42,
  });
  await act(async () => {
    if (complete) complete(json(stressResult));
  });
  await waitFor(() => expect(results()).toBeInTheDocument());
  expect(screen.getByText("VaR · USD").parentElement).toHaveTextContent("8 USD");
  expect(screen.getByText("VaR · UAH").parentElement).toHaveTextContent("320 UAH");
  expect(screen.getByText("CVaR · USD").parentElement).toHaveTextContent("10 USD");
  expect(screen.getByText("Ймовірність збитку · USD").parentElement).toHaveTextContent("25,0");
  expect(screen.getByText("Ймовірність збитку · UAH").parentElement).toHaveTextContent("30,0");
  expect(screen.getByRole("button", { name: "Запустити ще раз" })).toBeEnabled();
});

it("explains an exceeded simulation limit from the backend details and shows no results", async () => {
  mount(
    vi.fn().mockResolvedValue(
      failure("stress_limit_exceeded", {
        violations: [{ limit: "max_elements", requested: 151200000, maximum: 16000000 }],
      }),
    ),
  );
  fill();
  submit();
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("перевищує обчислювальні ліміти");
  expect(alert).toHaveTextContent("максимум 16 000 000");
  expect(alert).not.toHaveTextContent("internal text");
  expect(results()).not.toBeInTheDocument();
});

it.each([
  ["insufficient_history", "Недостатньо історичних даних"],
  ["missing_market_data", "Відсутні необхідні ціни"],
  ["invalid_allocation", "складати 100%"],
  ["validation_error", "Некоректні параметри запиту"],
])("shows a Ukrainian message for %s", async (code, text) => {
  mount(vi.fn().mockResolvedValue(failure(code)));
  fill();
  submit();
  expect(await screen.findByRole("alert")).toHaveTextContent(text);
  expect(results()).not.toBeInTheDocument();
});

it("reports an unreachable backend", async () => {
  mount(vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  fill();
  submit();
  expect(await screen.findByRole("alert")).toHaveTextContent("Python Backend недоступний");
});

it("keeps the previous successful result when a later run fails and marks it as old", async () => {
  const fetchImpl = vi
    .fn()
    .mockResolvedValueOnce(json(stressResult))
    .mockResolvedValueOnce(failure("internal_error", null, 500));
  mount(fetchImpl);
  fill();
  submit();
  await waitFor(() => expect(results()).toBeInTheDocument());
  submit();
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Останній запуск не вдався");
  expect(results()).toBeInTheDocument();
  expect(screen.getByText("Попередній успішний результат стрес-тесту")).toBeInTheDocument();
  expect(screen.getByText("VaR · USD").parentElement).toHaveTextContent("8 USD");
});
