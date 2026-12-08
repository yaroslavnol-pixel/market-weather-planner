import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Play, ArrowUpRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api/client";
import type { BacktestRequest } from "@/lib/api/types";
import { formatMoney, formatReturn, formatDate } from "@/lib/format";
import { usePortfolio } from "./portfolio-state";
export function ScenarioPanel() {
  const { result } = usePortfolio();
  const [shocks, setShocks] = useState<Record<string, string>>({});
  const [fx, setFx] = useState("0");
  const mutation = useMutation({
    mutationFn: (input: import("@/lib/api/analysis-schema").ScenarioRequest) =>
      apiClient.analyzeScenario(input),
    retry: false,
  });
  if (!result)
    return (
      <section className="terminal-band">
        <p className="text-sm text-muted-foreground mb-4">
          Для гіпотетичних шоків потрібен розрахований історичний портфель.
        </p>
        <Button variant="outline" asChild>
          <Link to="/backtest">
            Розрахувати портфель
            <ArrowUpRight />
          </Link>
        </Button>
      </section>
    );
  const m = result.metadata;
  const portfolio: BacktestRequest = {
    initial_capital_uah: m.initial_capital_uah,
    start_date: m.requested_range.start_date,
    end_date: m.requested_range.end_date,
    base_currency: "UAH",
    rebalancing_frequency: "monthly",
    allocations: m.allocations,
  };
  return (
    <section className="terminal-band">
      <div className="terminal-band-heading">Гіпотетичний миттєвий шок</div>
      <p className="text-xs text-muted-foreground mb-5">
        Поточні кінцеві частки портфеля · {formatDate(m.effective_range.end_date)}. Сервіс повторно
        перевіряє історичну базу; ціни та курс змінюються лише за наведеними припущеннями.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          mutation.mutate({
            portfolio,
            shocks: m.allocations.map((a) => ({
              symbol: a.symbol,
              price_change: Number(shocks[a.symbol] || "0") / 100,
            })),
            exchange_rate_change: Number(fx) / 100,
          });
        }}
      >
        <fieldset disabled={mutation.isPending}>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {m.allocations.map((a) => (
              <Field key={a.symbol} label={`Зміна ціни ${a.symbol}`} unit="%">
                <Input
                  required
                  type="number"
                  min="-100"
                  max="1000"
                  step="0.1"
                  value={shocks[a.symbol] ?? "0"}
                  onChange={(e) => {
                    setShocks({ ...shocks, [a.symbol]: e.target.value });
                    mutation.reset();
                  }}
                />
              </Field>
            ))}
            <Field label="Зміна курсу UAH за USD" unit="%">
              <Input
                required
                type="number"
                min="-99.9"
                max="1000"
                step="0.1"
                value={fx}
                onChange={(e) => {
                  setFx(e.target.value);
                  mutation.reset();
                }}
              />
            </Field>
          </div>
          <Button className="mt-5" loading={mutation.isPending}>
            <Play />
            Розрахувати сценарій
          </Button>
        </fieldset>
      </form>
      {mutation.error && (
        <p role="alert" className="terminal-notice">
          {mutation.error.message}
        </p>
      )}
      {mutation.data && (
        <>
          <div className="terminal-metrics">
            {[
              ["Базова вартість · UAH", formatMoney(mutation.data.baseline_value_uah, "UAH")],
              ["Після шоків · UAH", formatMoney(mutation.data.shocked_value_uah, "UAH")],
              ["Зміна · USD", formatReturn(mutation.data.change_usd)],
              ["Зміна · UAH", formatReturn(mutation.data.change_uah)],
            ].map(([label, value]) => (
              <div key={label} className="terminal-metric">
                <div className="terminal-metric-label">{label}</div>
                <div className="text-xl font-mono mt-3">{value}</div>
              </div>
            ))}
          </div>
          <details className="text-xs text-warning">
            <summary>Попередження джерел</summary>
            {mutation.data.source_warnings.map((w, i) => (
              <p key={i} className="mt-2">
                {w}
              </p>
            ))}
          </details>
        </>
      )}
      <div className="terminal-notice">
        Гіпотетичний сценарій, не прогноз. Без проміжних операцій, нового ребалансування, комісій
        або податків. Зміна курсу застосовується один раз до вартості активів після цінових шоків.
      </div>
    </section>
  );
}
