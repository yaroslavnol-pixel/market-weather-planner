import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Plus, Play, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  ChartLegend,
  ChartLegendContent,
} from "@/components/ui/chart";
import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts";
import { apiClient } from "@/lib/api/client";
import type { BacktestResponse } from "@/lib/api/types";
import { APPROVED_ASSET_SYMBOLS, type AssetSymbol } from "@/config/assets";
import {
  backtestRequest,
  validateBacktestForm,
  type BacktestFormValues,
} from "@/features/backtest/configuration";
import { formatDate, formatMoney, formatReturn, formatRatio } from "@/lib/format";
import { assertComparable } from "./comparison-rules";
export function Comparison() {
  const [common, setCommon] = useState({
    capital: "100000",
    start: "2020-01-01",
    end: "2025-12-31",
  });
  const [strategies, setStrategies] = useState<
    { name: string; weights: Partial<Record<AssetSymbol, string>> }[]
  >([
    { name: "Стратегія A", weights: { SPY: "100" } },
    { name: "Стратегія B", weights: { SPY: "60", TLT: "40" } },
  ]);
  const [error, setError] = useState("");
  const mutation = useMutation({
    mutationFn: async (forms: BacktestFormValues[]) => {
      const responses = await apiClient.compareStrategies({
        portfolios: forms.map(backtestRequest),
      });
      assertComparable(responses);
      return responses;
    },
    retry: false,
  });
  const results = mutation.data;
  const series =
    results?.[0]?.time_series.map((p, i) =>
      Object.fromEntries([
        ["date", p.date],
        ...results.map((r, j) => [`s${j}`, r.time_series[i]?.cumulative_return_uah]),
      ]),
    ) ?? [];
  const colors = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)"];
  return (
    <section className="terminal-band">
      <div className="terminal-band-heading">Спільні умови</div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setError("");
          const union = APPROVED_ASSET_SYMBOLS.filter((s) =>
            strategies.some((st) => Number(st.weights[s] ?? 0) > 0),
          );
          const forms = strategies.map((st) => ({
            ...common,
            selected: union,
            weights: Object.fromEntries(union.map((s) => [s, st.weights[s] || "0"])),
          }));
          const invalid = forms.map(validateBacktestForm).find((e) => Object.keys(e).length);
          if (invalid) {
            setError(Object.values(invalid).join(" "));
            return;
          }
          mutation.mutate(forms);
        }}
      >
        <fieldset disabled={mutation.isPending}>
          <div className="grid sm:grid-cols-3 gap-4">
            {(
              [
                ["capital", "Початковий капітал · UAH", "number"],
                ["start", "Дата початку", "date"],
                ["end", "Дата завершення", "date"],
              ] as const
            ).map(([key, label, type]) => (
              <Field key={key} label={label}>
                <Input
                  type={type}
                  value={common[key]}
                  onChange={(e) => {
                    setCommon({ ...common, [key]: e.target.value });
                    mutation.reset();
                  }}
                />
              </Field>
            ))}
          </div>
          <div className="grid gap-4 md:grid-cols-2 mt-6">
            {strategies.map((st, i) => (
              <div className="border border-border rounded p-4" key={i}>
                <div className="flex items-center gap-2 mb-4">
                  <Input
                    aria-label={`Назва стратегії ${i + 1}`}
                    value={st.name}
                    onChange={(e) => {
                      setStrategies(
                        strategies.map((s, j) => (j === i ? { ...s, name: e.target.value } : s)),
                      );
                      mutation.reset();
                    }}
                  />
                  {strategies.length > 2 && (
                    <Button
                      variant="ghost"
                      size="icon"
                      type="button"
                      aria-label={`Видалити стратегію ${i + 1}`}
                      onClick={() => {
                        setStrategies(strategies.filter((_, j) => j !== i));
                        mutation.reset();
                      }}
                    >
                      <Trash2 />
                    </Button>
                  )}
                </div>
                <div className="grid grid-cols-3 gap-3">
                  {APPROVED_ASSET_SYMBOLS.map((symbol) => (
                    <Field key={symbol} label={symbol} unit="%">
                      <Input
                        type="number"
                        min="0"
                        max="100"
                        value={st.weights[symbol] ?? "0"}
                        onChange={(e) => {
                          setStrategies(
                            strategies.map((s, j) =>
                              j === i
                                ? { ...s, weights: { ...s.weights, [symbol]: e.target.value } }
                                : s,
                            ),
                          );
                          mutation.reset();
                        }}
                      />
                    </Field>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <div className="flex flex-wrap gap-3 mt-5">
            <Button type="submit" loading={mutation.isPending}>
              <Play />
              Порівняти стратегії
            </Button>
            <Button
              variant="outline"
              type="button"
              disabled={strategies.length >= 4}
              onClick={() => {
                setStrategies([
                  ...strategies,
                  { name: `Стратегія ${String.fromCharCode(65 + strategies.length)}`, weights: {} },
                ]);
                mutation.reset();
              }}
            >
              <Plus />
              Додати стратегію
            </Button>
          </div>
        </fieldset>
      </form>
      <p className="text-xs text-muted-foreground mt-4">
        Однаковий капітал, торгові сесії, історичні курси НБУ та щомісячне ребалансування.
        Конфігурації — приклади, не рекомендації. Податковий вплив не розраховано.
      </p>
      {(error || mutation.error) && (
        <p role="alert" className="terminal-notice">
          {error || mutation.error?.message}
        </p>
      )}
      {results && (
        <div className="mt-8">
          <ChartContainer
            config={Object.fromEntries(
              strategies.map((s, i) => [
                `s${i}`,
                { label: s.name, color: colors[i] ?? "var(--chart-1)" },
              ]),
            )}
            className="h-80 w-full aspect-auto"
          >
            <LineChart data={series}>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="date" tickFormatter={formatDate} minTickGap={50} />
              <YAxis tickFormatter={(v) => formatReturn(Number(v))} />
              <ChartTooltip
                content={<ChartTooltipContent formatter={(v) => formatReturn(Number(v))} />}
              />
              <ChartLegend content={<ChartLegendContent />} />
              {strategies.map((_, i) => (
                <Line
                  key={i}
                  dataKey={`s${i}`}
                  stroke={colors[i]}
                  dot={false}
                  strokeWidth={2}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ChartContainer>
          <div className="overflow-auto mt-5">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border">
                  <th className="text-left py-3">Показник · UAH</th>
                  {strategies.map((s, i) => (
                    <th className="text-right p-3" key={i}>
                      {s.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[
                  [
                    "Кінцева вартість",
                    (r: BacktestResponse) => formatMoney(r.summary.final_value_uah, "UAH"),
                  ],
                  [
                    "Загальна дохідність",
                    (r: BacktestResponse) => formatReturn(r.summary.total_return_uah),
                  ],
                  [
                    "Річна дохідність",
                    (r: BacktestResponse) => formatReturn(r.summary.annualized_return_uah),
                  ],
                  [
                    "Макс. просідання",
                    (r: BacktestResponse) =>
                      formatReturn(r.risk?.uah.drawdown.max_drawdown ?? null),
                  ],
                  [
                    "Волатильність",
                    (r: BacktestResponse) => formatReturn(r.risk?.uah.volatility ?? null),
                  ],
                  [
                    "Sharpe",
                    (r: BacktestResponse) => formatRatio(r.risk?.uah.sharpe_ratio ?? null),
                  ],
                  [
                    "Sortino",
                    (r: BacktestResponse) => formatRatio(r.risk?.uah.sortino_ratio ?? null),
                  ],
                  [
                    "Зміна курсу",
                    (r: BacktestResponse) => formatReturn(r.summary.exchange_rate_change),
                  ],
                ].map(
                  ([label, fn]) =>
                    typeof fn === "function" && (
                      <tr key={String(label)} className="border-b border-border-subtle">
                        <td className="py-3 text-muted-foreground">{String(label)}</td>
                        {results.map((r, i) => (
                          <td key={i} className="text-right p-3 font-mono">
                            {fn(r)}
                          </td>
                        ))}
                      </tr>
                    ),
                )}
              </tbody>
            </table>
          </div>
          <details className="mt-4 text-xs text-warning">
            <summary>Попередження якості даних</summary>
            {results.map((r, i) => (
              <ul key={i} className="my-3">
                <li>{strategies[i]?.name}</li>
                {r.warnings.map((w, j) => (
                  <li key={j}>
                    {w.symbol}: {w.message}
                  </li>
                ))}
              </ul>
            ))}
          </details>
        </div>
      )}
    </section>
  );
}
