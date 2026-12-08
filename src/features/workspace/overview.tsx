import { Link } from "@tanstack/react-router";
import {
  ArrowUpRight,
  ChartNoAxesCombined,
  CircleHelp,
  FlaskConical,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import { CartesianGrid, Area, AreaChart, XAxis, YAxis } from "recharts";
import { formatMoney, formatReturn, formatDate, formatRatio } from "@/lib/format";
import { usePortfolio } from "./portfolio-state";
const assets = [
  { symbol: "SPY", name: "SPDR S&P 500 ETF", type: "Акції США", icon: "S" },
  { symbol: "QQQ", name: "Invesco Nasdaq 100", type: "Технологічні акції", icon: "Q" },
  { symbol: "TLT", name: "iShares 20+ Year Treasury", type: "Державні облігації", icon: "T" },
  { symbol: "GLD", name: "SPDR Gold Shares", type: "Золото", icon: "G" },
  { symbol: "BTC-USD", name: "Bitcoin", type: "Криптовалюта", icon: "₿" },
];
export function Overview({ currencyOnly = false }: { currencyOnly?: boolean }) {
  const { result } = usePortfolio();
  const s = result?.summary;
  const metrics = currencyOnly
    ? [
        [
          "Дохідність активів · USD",
          s ? formatReturn(s.total_return_usd) : "—",
          "Без валютного ефекту",
        ],
        [
          "Дохідність портфеля · UAH",
          s ? formatReturn(s.total_return_uah) : "—",
          "Активи та історичний курс",
        ],
        ["Зміна USD / UAH", s ? formatReturn(s.exchange_rate_change) : "—", "Офіційний курс НБУ"],
        [
          "Кінцева вартість · USD",
          s ? formatMoney(s.final_value_usd, "USD") : "—",
          "На кінець історичного періоду",
        ],
      ]
    : [
        [
          "Вартість портфеля · UAH",
          s ? formatMoney(s.final_value_uah, "UAH") : "—",
          "На кінець історичного періоду",
        ],
        [
          "Загальна дохідність · UAH",
          s ? formatReturn(s.total_return_uah) : "—",
          "Від початкового капіталу",
        ],
        [
          "Річна волатильність",
          result?.risk ? formatReturn(result.risk.uah.volatility) : "—",
          "Денні спостереження · ×252",
        ],
        [
          "Максимальне просідання",
          result?.risk ? formatReturn(result.risk.uah.drawdown.max_drawdown) : "—",
          "Від історичного піку · UAH",
        ],
      ];
  return (
    <>
      <div className="terminal-metrics">
        {metrics.map(([label, value, note]) => (
          <div className="terminal-metric" key={label}>
            <div className="terminal-metric-label">{label}</div>
            <div className="terminal-metric-value">{value}</div>
            <div className="terminal-metric-note">{note}</div>
          </div>
        ))}
      </div>
      <div className="terminal-two-column">
        <section className="terminal-band">
          <div className="terminal-band-heading">
            <span>{currencyOnly ? "Активи та валютний ефект" : "Історична динаміка портфеля"}</span>
            <Badge variant="outline">USD / UAH</Badge>
          </div>
          {result ? (
            <ChartContainer
              config={{
                cumulative_return_uah: { label: "UAH", color: "var(--chart-1)" },
                cumulative_return_usd: { label: "USD", color: "var(--chart-2)" },
              }}
              className="h-72 w-full aspect-auto"
            >
              <AreaChart data={result.time_series}>
                <CartesianGrid vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={formatDate}
                  minTickGap={50}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis
                  tickFormatter={(v) => formatReturn(Number(v))}
                  tickLine={false}
                  axisLine={false}
                />
                <ChartTooltip
                  content={
                    <ChartTooltipContent
                      labelFormatter={(v) => formatDate(String(v))}
                      formatter={(v) => formatReturn(Number(v))}
                    />
                  }
                />
                <Area
                  dataKey="cumulative_return_uah"
                  stroke="var(--chart-1)"
                  fill="var(--chart-1)"
                  fillOpacity={0.07}
                  strokeWidth={2}
                  isAnimationActive={false}
                />
                <Area
                  dataKey="cumulative_return_usd"
                  stroke="var(--chart-2)"
                  fill="var(--chart-2)"
                  fillOpacity={0}
                  strokeWidth={1.5}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ChartContainer>
          ) : (
            <div className="terminal-chart-empty">
              <ChartNoAxesCombined />
              <p className="text-sm">Історичний аналіз ще не запущено</p>
              <Button variant="outline" size="sm" asChild>
                <Link to="/backtest">
                  Налаштувати бектест <ArrowUpRight />
                </Link>
              </Button>
            </div>
          )}
          <div className="mt-5 flex flex-wrap gap-5 text-xs text-muted-foreground">
            <span className="flex items-center gap-2">
              <span className="size-2 bg-primary rounded-full" />
              Портфель · UAH
            </span>
            <span className="flex items-center gap-2">
              <span className="size-2 bg-warning rounded-full" />
              Портфель · USD
            </span>
            <span className="ml-auto font-mono">
              {result
                ? `${result.summary.valuation_count} сесій NYSE`
                : "Очікування історичних даних"}
            </span>
          </div>
        </section>
        <section className="terminal-band">
          <div className="terminal-band-heading">
            <span>Розподіл активів</span>
            <CircleHelp
              className="size-4 text-muted-foreground"
              aria-label="Частки з останнього бектесту"
            />
          </div>
          {assets.map((a) => (
            <div className="terminal-asset" key={a.symbol}>
              <div className="terminal-asset-icon">{a.icon}</div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-medium">
                  {a.symbol}
                  <span className="float-right font-mono text-muted-foreground">
                    {result
                      ? formatReturn(
                          result.contributions.find((c) => c.symbol === a.symbol)?.ending_weight ??
                            0,
                        )
                      : "—"}
                  </span>
                </div>
                <div className="text-[11px] text-muted-foreground mt-1 truncate">{a.name}</div>
              </div>
            </div>
          ))}
          <p className="text-[11px] text-muted-foreground mt-3">
            {result
              ? "Фактичні частки після останнього закриття."
              : "Частки з’являться після розрахунку."}
          </p>
        </section>
      </div>
      {!result && (
        <div className="terminal-notice">
          <FlaskConical className="size-4 shrink-0 mt-0.5" />
          <div>
            Немає результатів розрахунку. Показники не заповнюються демонстраційними даними;
            історичні результати потребують підключеного фінансового сервісу.
          </div>
        </div>
      )}
      <div className="terminal-two-column terminal-section">
        <section className="terminal-band">
          <div className="terminal-band-heading">
            <span>Показники ризику</span>
            <ShieldCheck className="size-4 text-primary" />
          </div>
          <div className="grid grid-cols-3 gap-5">
            {[
              ["Sharpe ratio", result?.risk ? formatRatio(result.risk.uah.sharpe_ratio) : "—"],
              ["Sortino ratio", result?.risk ? formatRatio(result.risk.uah.sortino_ratio) : "—"],
              ["Ребалансувань", s ? String(s.rebalancing_count) : "—"],
            ].map(([l, v]) => (
              <div key={l}>
                <div className="text-xs text-muted-foreground">{l}</div>
                <div className="font-mono text-xl mt-3">{v}</div>
              </div>
            ))}
          </div>
          <div className="terminal-notice">
            <CircleHelp className="size-4 shrink-0 mt-0.5" />
            <span>
              Історичні результати та симуляції не гарантують майбутньої дохідності. Комісії, спреди
              та податки в історичному бектесті не враховані.
            </span>
          </div>
        </section>
        <section className="terminal-band">
          <div className="terminal-band-heading">Джерела та методика</div>
          <div className="terminal-provider">
            <span>Ціни активів</span>
            <span className="text-foreground">Yahoo Finance</span>
          </div>
          <div className="terminal-provider">
            <span>Курс USD / UAH</span>
            <span className="text-foreground">НБУ</span>
          </div>
          <div className="terminal-provider">
            <span>Торговий календар</span>
            <span className="font-mono text-primary">XNYS</span>
          </div>
          <div className="terminal-provider">
            <span>Останній розрахунок</span>
            <span>{result ? formatDate(result.metadata.calculated_at.slice(0, 10)) : "—"}</span>
          </div>
        </section>
      </div>
    </>
  );
}
