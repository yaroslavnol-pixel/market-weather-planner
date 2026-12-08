import { useState, type ReactNode } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  XAxis,
  YAxis,
} from "recharts";

import { Card } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Heading, Description, Meta } from "@/components/ui/typography";
import type { StressDistribution, StressTestResponse } from "@/lib/api/stress-schema";
import { formatDate, formatMoney } from "@/lib/format";

type Currency = "USD" | "UAH";

const compact = new Intl.NumberFormat("uk-UA", { notation: "compact", maximumFractionDigits: 1 });
const distConfig = { count: { label: "Сценаріїв", color: "var(--chart-1)" } } satisfies ChartConfig;

function ChartCard({
  title,
  children,
  note,
}: {
  title: string;
  children: ReactNode;
  note: string;
}) {
  return (
    <Card className="flex min-w-0 flex-col gap-3 p-4">
      <Heading level="card" className="min-w-0">
        {title}
      </Heading>
      {children}
      <Description>{note}</Description>
    </Card>
  );
}

/** Index of the histogram bin that contains a backend value (chart placement only). */
function binIndex(edges: number[], value: number): number | null {
  for (let i = 0; i < edges.length - 1; i += 1) {
    const lo = edges[i];
    const hi = edges[i + 1];
    if (lo === undefined || hi === undefined) continue;
    if (value >= lo && (value < hi || (i === edges.length - 2 && value <= hi))) return i;
  }
  return null;
}

function percentileValue(d: StressDistribution, p: number): number | null {
  return d.percentiles.find((x) => x.percentile === p)?.value ?? null;
}

/** Percentile fan and final-value histogram, drawn only from the backend response. */
export function ScenarioCharts({ data }: { data: StressTestResponse }) {
  const [currency, setCurrency] = useState<Currency>("USD");
  const key = currency === "USD" ? "usd" : "uah";
  const { percentile_paths: paths } = data.results;
  const final = currency === "USD" ? data.results.final_value_usd : data.results.final_value_uah;
  const risk = currency === "USD" ? data.results.tail_risk_usd : data.results.tail_risk_uah;
  const confidence = `${String(Math.round(risk.confidence * 1000) / 10).replace(".", ",")}%`;

  const levels = paths.series.map((s) => s.percentile).sort((a, b) => a - b);
  const series = (p: number | undefined) => paths.series.find((s) => s.percentile === p)?.[key];
  const median = series(50);
  const outer = levels.length >= 2 ? ([levels[0], levels[levels.length - 1]] as const) : null;
  const inner = levels.length >= 4 ? ([levels[1], levels[levels.length - 2]] as const) : null;
  const band = (pair: readonly [number | undefined, number | undefined] | null, i: number) => {
    const lo = series(pair?.[0])?.[i];
    const hi = series(pair?.[1])?.[i];
    return lo !== undefined && hi !== undefined ? [lo, hi] : undefined;
  };
  const fanData = paths.dates.map((date, i) => ({
    date,
    p50: median?.[i],
    outer: band(outer, i),
    inner: band(inner, i),
  }));
  const fanConfig = {
    outer: { label: outer ? `P${outer[0]}–P${outer[1]}` : "", color: "var(--chart-1)" },
    inner: { label: inner ? `P${inner[0]}–P${inner[1]}` : "", color: "var(--chart-1)" },
    p50: { label: "Медіана (P50)", color: "var(--chart-1)" },
  } satisfies ChartConfig;

  const edges = final.histogram.bin_edges;
  const bins = final.histogram.counts.map((count, i) => ({
    bin: i,
    count,
    from: edges[i] ?? 0,
    to: edges[i + 1] ?? 0,
  }));
  const medianValue = percentileValue(final, 50);
  const medianBin = medianValue === null ? null : binIndex(edges, medianValue);
  const startBin = binIndex(edges, risk.initial_value);
  const lowTail = percentileValue(final, 5);
  const markers = [
    { label: "Медіана", value: medianValue, tone: "text-foreground" },
    { label: "5-й перцентиль", value: lowTail, tone: "text-foreground" },
    { label: `VaR ${confidence}`, value: risk.var, tone: "text-negative" },
    { label: `CVaR ${confidence}`, value: risk.cvar, tone: "text-negative" },
  ];
  const money = (v: unknown) => (typeof v === "number" ? formatMoney(v, currency) : "—");

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex items-center justify-between gap-3">
        <Heading level="card">Графіки симуляції</Heading>
        <ToggleGroup
          type="single"
          size="sm"
          variant="outline"
          value={currency}
          aria-label="Валюта графіків"
          onValueChange={(v) => {
            if (v === "USD" || v === "UAH") setCurrency(v);
          }}
        >
          <ToggleGroupItem value="USD">USD</ToggleGroupItem>
          <ToggleGroupItem value="UAH">UAH</ToggleGroupItem>
        </ToggleGroup>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard
          title={`Сценарії Монте-Карло · ${currency}`}
          note="Перцентилі вартості портфеля за кожну сесію горизонту, розраховані сервером. Окремі траєкторії сервер не повертає."
        >
          <ChartContainer config={fanConfig} className="aspect-auto h-64 w-full">
            <ComposedChart data={fanData} margin={{ left: 4, right: 8, top: 8 }}>
              <CartesianGrid vertical={false} />
              <XAxis
                dataKey="date"
                tickFormatter={formatDate}
                minTickGap={40}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                tickLine={false}
                axisLine={false}
                width={56}
                tickFormatter={(v: number) => compact.format(v)}
                domain={["auto", "auto"]}
              />
              <ChartTooltip
                content={
                  <ChartTooltipContent
                    labelFormatter={(v) => (typeof v === "string" ? formatDate(v) : "")}
                    formatter={(value, name) => (
                      <span className="num">
                        {fanConfig[name as keyof typeof fanConfig]?.label ?? String(name)}:{" "}
                        {Array.isArray(value) ? value.map(money).join(" – ") : money(value)}
                      </span>
                    )}
                  />
                }
              />
              <ReferenceLine
                y={risk.initial_value}
                stroke="var(--border-strong)"
                strokeDasharray="4 4"
                label={{
                  value: "Старт",
                  position: "insideTopLeft",
                  fontSize: 10,
                  fill: "var(--muted-foreground)",
                }}
              />
              {outer ? (
                <Area dataKey="outer" stroke="none" fill="var(--color-outer)" fillOpacity={0.15} />
              ) : null}
              {inner ? (
                <Area dataKey="inner" stroke="none" fill="var(--color-inner)" fillOpacity={0.3} />
              ) : null}
              {median ? (
                <Line dataKey="p50" stroke="var(--color-p50)" strokeWidth={2} dot={false} />
              ) : null}
            </ComposedChart>
          </ChartContainer>
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            {outer ? <Meta>{`P${outer[0]} / P${outer[1]} — зовнішня смуга`}</Meta> : null}
            {inner ? <Meta>{`P${inner[0]} / P${inner[1]} — внутрішня смуга`}</Meta> : null}
            {median ? <Meta>P50 — медіана</Meta> : null}
          </div>
        </ChartCard>
        <ChartCard
          title={`Розподіл кінцевої вартості · ${currency}`}
          note="Гістограма кінцевих вартостей усіх симуляцій із відповіді сервера. VaR і CVaR не розраховуються у браузері."
        >
          <ChartContainer config={distConfig} className="aspect-auto h-64 w-full">
            <BarChart data={bins} margin={{ left: 0, right: 8, top: 16 }}>
              <CartesianGrid vertical={false} />
              <XAxis
                dataKey="bin"
                tickLine={false}
                axisLine={false}
                minTickGap={28}
                tickFormatter={(i: number) => compact.format(edges[i] ?? 0)}
              />
              <YAxis tickLine={false} axisLine={false} width={36} />
              <ChartTooltip
                content={
                  <ChartTooltipContent
                    hideLabel
                    formatter={(value, _name, item) => {
                      const row = item.payload as { from: number; to: number };
                      return (
                        <span className="num">
                          {money(row.from)} – {money(row.to)}: {String(value)} сценаріїв
                        </span>
                      );
                    }}
                  />
                }
              />
              <Bar
                dataKey="count"
                fill="var(--color-count)"
                fillOpacity={0.75}
                radius={[2, 2, 0, 0]}
              />
              {startBin !== null ? (
                <ReferenceLine
                  x={startBin}
                  stroke="var(--border-strong)"
                  strokeDasharray="4 3"
                  label={{
                    value: "Старт",
                    position: "insideTopRight",
                    fontSize: 10,
                    fill: "var(--muted-foreground)",
                  }}
                />
              ) : null}
              {medianBin !== null ? (
                <ReferenceLine
                  x={medianBin}
                  stroke="var(--foreground)"
                  strokeDasharray="4 3"
                  label={{
                    value: "Медіана",
                    position: "top",
                    fontSize: 10,
                    fill: "var(--foreground)",
                  }}
                />
              ) : null}
            </BarChart>
          </ChartContainer>
          <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {markers.map((m) =>
              m.value === null ? null : (
                <div key={m.label} className="min-w-0 rounded-md border border-border-subtle p-2">
                  <dt className="text-meta text-muted-foreground">{m.label}</dt>
                  <dd className={`num text-caption font-semibold ${m.tone}`}>{money(m.value)}</dd>
                </div>
              ),
            )}
          </dl>
        </ChartCard>
      </div>
    </div>
  );
}
