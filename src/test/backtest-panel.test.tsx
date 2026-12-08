import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { BacktestPanel } from "@/features/backtest/backtest-panel";
import { createApiClient } from "@/lib/api/client";
import { result } from "./backtest-fixture";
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
function setup(fetchImpl: typeof fetch) {
  const client = createApiClient({ baseUrl: "https://backend.test", fetchImpl });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <BacktestPanel client={client} />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByLabelText("Початковий капітал"), { target: { value: "4000" } });
  fireEvent.change(screen.getByLabelText("Дата початку"), { target: { value: "2024-01-30" } });
  fireEvent.change(screen.getByLabelText("Дата завершення"), { target: { value: "2024-01-31" } });
  fireEvent.click(screen.getByRole("checkbox", { name: "Обрати SPY" }));
  fireEvent.change(screen.getByLabelText("Вага SPY"), { target: { value: "100" } });
}
it("blocks invalid totals without sending a request", () => {
  const fetchImpl = vi.fn();
  setup(fetchImpl);
  fireEvent.change(screen.getByLabelText("Вага SPY"), { target: { value: "90" } });
  fireEvent.submit(screen.getByRole("form"));
  expect(fetchImpl).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toBeInTheDocument();
});
it("shows loading, then returned real results; editing invalidates the old result", async () => {
  let complete: ((r: Response) => void) | undefined;
  setup(
    vi.fn(
      () =>
        new Promise<Response>((resolve) => {
          complete = resolve;
        }),
    ),
  );
  fireEvent.submit(screen.getByRole("form"));
  await waitFor(() => expect(screen.getByRole("status")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Розрахунок…" })).toBeDisabled();
  await act(async () => {
    if (complete) complete(json(result));
  });
  await waitFor(() =>
    expect(screen.getByLabelText("Результат історичного бектесту")).toBeInTheDocument(),
  );
  expect(screen.getByText("Кінцева вартість · USD").parentElement).toHaveTextContent("110 USD");
  expect(screen.getByText("Кінцева вартість · UAH").parentElement).toHaveTextContent("4 620 UAH");
  fireEvent.change(screen.getByLabelText("Початковий капітал"), { target: { value: "5000" } });
  expect(screen.queryByLabelText("Результат історичного бектесту")).not.toBeInTheDocument();
});
it("shows source warnings alongside successful data", async () => {
  setup(
    vi.fn().mockResolvedValue(
      json({
        ...result,
        warnings: [
          {
            code: "adjusted_close_unavailable",
            severity: "warning",
            symbol: "SPY",
            dates: ["2024-01-30"],
            message: "Adjusted data missing",
          },
        ],
      }),
    ),
  );
  fireEvent.submit(screen.getByRole("form"));
  await waitFor(() => expect(screen.getByRole("note")).toBeInTheDocument());
  expect(screen.getByLabelText("Результат історичного бектесту")).toBeInTheDocument();
});
it("does not display any result or demo substitute on missing-data failure", async () => {
  setup(
    vi.fn().mockResolvedValue(
      json(
        {
          error: {
            code: "missing_market_data",
            message: "Missing",
            request_id: null,
            details: { missing: ["2024-01-31"] },
          },
        },
        422,
      ),
    ),
  );
  fireEvent.submit(screen.getByRole("form"));
  await waitFor(() => expect(screen.getByRole("alert")).toBeInTheDocument());
  expect(screen.queryByLabelText("Результат історичного бектесту")).not.toBeInTheDocument();
  expect(screen.queryByText("DEMO")).not.toBeInTheDocument();
});
