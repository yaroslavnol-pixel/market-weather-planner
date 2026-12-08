import type { BacktestResponse } from "@/lib/api/types";
/** Comparison uses a common asset union (zero weights retained), identical session and FX paths. */
export function assertComparable(results: BacktestResponse[]) {
  const first = results[0];
  if (!first) throw new Error("No comparison results");
  const signature = (r: BacktestResponse) =>
    JSON.stringify({
      capital: r.metadata.initial_capital_uah,
      range: r.metadata.requested_range,
      methodology: r.metadata.methodology_version,
      rebalancing: r.metadata.rebalancing,
      prices: r.metadata.price_provider,
      fx: r.metadata.exchange_rate_provider,
      sessions: r.time_series.map((p) => [p.date, p.exchange_rate, p.exchange_rate_date]),
      basis: r.contributions.map((c) => [c.symbol, c.price_basis, c.asset_price_return]),
    });
  for (const r of results.slice(1))
    if (signature(r) !== signature(first))
      throw new Error(
        "Стратегії мають різні історичні умови. Порівняння відхилено; повторіть розрахунок.",
      );
}
