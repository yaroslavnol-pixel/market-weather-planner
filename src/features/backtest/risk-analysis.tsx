import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { Card } from "@/components/ui/card";
import { Heading, Meta } from "@/components/ui/typography";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import type { RiskAnalysis, RiskMetrics } from "@/lib/api/types";
import { formatDate, formatRatio, formatReturn } from "@/lib/format";

const chartConfig = {
  drawdown_usd: { label: "Просідання · USD", color: "var(--chart-1)" },
  drawdown_uah: { label: "Просідання · UAH", color: "var(--chart-2)" },
} satisfies ChartConfig;

function recoveryText(m: RiskMetrics): string {
  const d = m.drawdown;
  if (d.recovered === null) return "Просідань не було";
  if (!d.recovered) return "Не відновився до кінця періоду";
  return `${formatDate(d.recovery_date ?? "")} · ${d.trough_to_recovery_days} дн. від дна (${d.trough_to_recovery_sessions} сесій)`;
}

function MetricsColumn({ m }: { m: RiskMetrics }) {
  const d = m.drawdown;
  const reason = (key: string) => m.unavailable_reasons[key];
  const rows: [string, string, string | undefined][] = [
    ["Річна волатильність", formatReturn(m.volatility), reason("volatility")],
    ["Коефіцієнт Шарпа", formatRatio(m.sharpe_ratio), reason("sharpe_ratio")],
    ["Коефіцієнт Сортіно", formatRatio(m.sortino_ratio), reason("sortino_ratio")],
    ["Максимальне просідання", formatReturn(d.max_drawdown), undefined],
    [
      "Пік → дно",
      d.peak_date && d.trough_date
        ? `${formatDate(d.peak_date)} → ${formatDate(d.trough_date)}`
        : "—",
      undefined,
    ],
    ["Відновлення", recoveryText(m), undefined],
  ];
  return (
    <Card className="min-w-0 p-3">
      <Meta>Ризик · {m.currency}</Meta>
      <dl className="mt-2 grid gap-2 text-caption">
        {rows.map(([label, value, why]) => (
          <div key={label} className="grid grid-cols-[minmax(0,1fr)_auto] gap-3">
            <dt className="min-w-0 text-muted-foreground">{label}</dt>
            <dd className="num text-right" title={why}>
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

export function RiskAnalysisSection({ risk }: { risk: RiskAnalysis | undefined }) {
  if (!risk) {
    return (
      <div>
        <Heading level="card">Ризик і просідання</Heading>
        <p className="mt-1 text-caption text-text-secondary">
          Поточна версія Python Backend не повертає ризикові метрики.
        </p>
      </div>
    );
  }
  const a = risk.assumptions;
  const insufficient = risk.usd.unavailable_reasons["volatility"];
  return (
    <div className="flex min-w-0 flex-col gap-3" aria-label="Ризик і просідання">
      <Heading level="card">Ризик і просідання</Heading>
      {insufficient ? (
        <p className="text-caption text-text-secondary">
          Замало спостережень для волатильності й коефіцієнтів: потрібно щонайменше {a.min_periods}{" "}
          денних доходностей.
        </p>
      ) : null}
      <div className="grid gap-3 md:grid-cols-2">
        <MetricsColumn m={risk.usd} />
        <MetricsColumn m={risk.uah} />
      </div>
      <ChartContainer config={chartConfig} className="aspect-auto h-56 w-full">
        <AreaChart data={risk.drawdown_series} margin={{ left: 0, right: 12, top: 8 }}>
          <CartesianGrid vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={formatDate}
            minTickGap={36}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            tickFormatter={(v) => formatReturn(Number(v))}
            width={56}
            tickLine={false}
            axisLine={false}
          />
          <ChartTooltip
            content={
              <ChartTooltipContent
                labelFormatter={(v) => formatDate(String(v))}
                formatter={(value) => formatReturn(Number(value))}
              />
            }
          />
          <ChartLegend content={<ChartLegendContent />} />
          <Area
            dataKey="drawdown_usd"
            stroke="var(--color-drawdown_usd)"
            fill="var(--color-drawdown_usd)"
            fillOpacity={0.15}
            dot={false}
            isAnimationActive={false}
          />
          <Area
            dataKey="drawdown_uah"
            stroke="var(--color-drawdown_uah)"
            fill="var(--color-drawdown_uah)"
            fillOpacity={0.15}
            dot={false}
            isAnimationActive={false}
          />
        </AreaChart>
      </ChartContainer>
      <p className="text-meta text-muted-foreground">
        Денні доходності сесій NYSE, річне масштабування ×{a.annualization_factor}. Безризикова
        ставка {formatReturn(a.risk_free_rate)} річних (припущення), мінімальна прийнятна дохідність
        для Сортіно {formatReturn(a.minimum_acceptable_return)}. Відновлення — перша сесія, коли
        вартість повернулася до попереднього піку.
      </p>
    </div>
  );
}
