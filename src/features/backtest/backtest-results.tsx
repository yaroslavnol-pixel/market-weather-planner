import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts";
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { BacktestResponse } from "@/lib/api/types";
import { formatDate, formatMoney, formatReturn } from "@/lib/format";
import { RiskAnalysisSection } from "./risk-analysis";

const chartConfig = {
  cumulative_return_usd: { label: "Дохідність · USD", color: "var(--chart-1)" },
  cumulative_return_uah: { label: "Дохідність · UAH", color: "var(--chart-2)" },
} satisfies ChartConfig;

const warningLabels: Record<BacktestResponse["warnings"][number]["code"], string> = {
  publication_time_unknown:
    "НБУ надає дату чинності курсу, але не перевірений історичний час публікації. Вибір курсу — за датою.",
  start_date_adjusted: "Початок зміщено до першої торгової сесії NYSE.",
  end_date_adjusted: "Завершення зміщено до останньої завершеної сесії NYSE.",
  incomplete_session_excluded: "Незавершену торгову сесію виключено.",
  adjusted_close_unavailable:
    "Скоригована ціна відсутня: весь ряд цього активу використовує звичайну ціну закриття, без урахування дивідендів.",
  stale_exchange_rate: "Курс НБУ старший за 4 календарні дні.",
  source_data_warning:
    "Джерело повідомило про відсутні, некоректні, повторні або зайві спостереження; вони не заповнювалися.",
};

export function BacktestResults({ data }: { data: BacktestResponse }) {
  const { metadata: m, summary: s } = data;
  return (
    <div className="flex min-w-0 flex-col gap-5" aria-label="Результат історичного бектесту">
      <div className="flex flex-col gap-1 border-l-2 border-positive pl-3">
        <Heading level="card">Результат історичного бектесту</Heading>
        <p className="text-caption text-text-secondary">
          {formatDate(m.effective_range.start_date)} — {formatDate(m.effective_range.end_date)} ·{" "}
          {s.valuation_count} сесій · {s.rebalancing_count} ребалансувань
        </p>
        <p className="text-meta text-muted-foreground break-all">
          ID: {m.backtest_id} · {m.methodology_version}
        </p>
      </div>
      {data.warnings.length > 0 ? (
        <div role="note" className="border-l-2 border-warning bg-warning-muted p-3">
          <Heading level="card" className="text-warning">
            Якість даних
          </Heading>
          <ul className="mt-2 space-y-2 text-caption text-text-secondary">
            {data.warnings.map((w, i) => (
              <li key={i}>
                {w.symbol ? `${w.symbol}: ` : ""}
                {warningLabels[w.code]} {w.dates.map(formatDate).join(", ")}
                <details className="mt-1 text-meta text-muted-foreground">
                  <summary>Діагностика джерела</summary>
                  {w.message}
                </details>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Кінцева вартість · USD", formatMoney(s.final_value_usd, "USD")],
          ["Кінцева вартість · UAH", formatMoney(s.final_value_uah, "UAH")],
          ["Загальна дохідність · USD", formatReturn(s.total_return_usd)],
          ["Загальна дохідність · UAH", formatReturn(s.total_return_uah)],
        ].map(([label, value]) => (
          <Card key={label} className="min-w-0 p-3">
            <Meta>{label}</Meta>
            <p className="mt-2 text-value break-words text-foreground">{value}</p>
          </Card>
        ))}
      </div>
      <dl className="grid gap-3 text-caption text-text-secondary sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <dt className="text-muted-foreground">Початковий капітал</dt>
          <dd>
            {formatMoney(m.initial_capital_uah, "UAH")} /{" "}
            {formatMoney(m.initial_capital_usd, "USD")}
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Початковий курс НБУ · UAH/USD</dt>
          <dd>
            {m.initial_exchange_rate.rate.toLocaleString("uk-UA", { maximumFractionDigits: 4 })} ·{" "}
            {formatDate(m.initial_exchange_rate.rate_date)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Зміна курсу USD/UAH</dt>
          <dd>{formatReturn(s.exchange_rate_change)}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Річна дохідність · USD / UAH</dt>
          <dd>
            {formatReturn(s.annualized_return_usd)} / {formatReturn(s.annualized_return_uah)}
          </dd>
          {s.annualized_return_unavailable_reason ? (
            <dd className="mt-1 text-meta text-muted-foreground">
              Період коротший за 365 календарних днів.
            </dd>
          ) : null}
        </div>
        <div>
          <dt className="text-muted-foreground">Ціни / курс</dt>
          <dd>
            {m.price_provider} / {m.exchange_rate_provider}
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Ребалансування</dt>
          <dd>Закриття першої сесії NYSE місяця · без комісій</dd>
        </div>
      </dl>
      <div>
        <Heading level="card">Накопичена дохідність</Heading>
        <ChartContainer config={chartConfig} className="mt-3 aspect-auto h-72 w-full">
          <LineChart data={data.time_series} margin={{ left: 0, right: 12, top: 8 }}>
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
            <Line
              dataKey="cumulative_return_usd"
              stroke="var(--color-cumulative_return_usd)"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="cumulative_return_uah"
              stroke="var(--color-cumulative_return_uah)"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ChartContainer>
      </div>
      <div>
        <Heading level="card" className="mb-2">
          Внесок активів · USD
        </Heading>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Актив</TableHead>
              <TableHead>Ціновий ряд</TableHead>
              <TableHead className="text-right">Прибуток · USD</TableHead>
              <TableHead className="text-right">Внесок у дохідність</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.contributions.map((a) => (
              <TableRow key={a.symbol}>
                <TableCell className="font-mono">{a.symbol}</TableCell>
                <TableCell>
                  {a.price_basis === "adjusted_close" ? "Скоригована ціна" : "Ціна закриття"}
                </TableCell>
                <TableCell className="text-right num">{formatMoney(a.profit_usd, "USD")}</TableCell>
                <TableCell className="text-right num">
                  {formatReturn(a.contribution_to_return_usd)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <RiskAnalysisSection risk={data.risk} />
      <details className="min-w-0 text-caption text-text-secondary">
        <summary className="cursor-pointer py-2">
          Історія ребалансувань ({data.rebalancing_history.length})
        </summary>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Дата</TableHead>
              <TableHead>Вартість до / після · USD</TableHead>
              <TableHead>Попередні → цільові ваги</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.rebalancing_history.map((e) => (
              <TableRow key={e.date}>
                <TableCell>{formatDate(e.date)}</TableCell>
                <TableCell className="num">
                  {formatMoney(e.value_usd_before, "USD")} / {formatMoney(e.value_usd_after, "USD")}
                </TableCell>
                <TableCell>
                  {e.previous_weights
                    .map((w) => `${w.symbol}: ${formatReturn(w.weight)}`)
                    .join(" · ")}{" "}
                  →{" "}
                  {e.target_weights
                    .map((w) => `${w.symbol}: ${formatReturn(w.weight)}`)
                    .join(" · ")}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </details>
      <details className="min-w-0 text-caption text-text-secondary">
        <summary className="cursor-pointer py-2">
          Денні оцінки та історичний курс ({data.time_series.length})
        </summary>
        <div className="max-h-80 overflow-y-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Дата</TableHead>
                <TableHead>USD</TableHead>
                <TableHead>UAH</TableHead>
                <TableHead>Денна · USD / UAH</TableHead>
                <TableHead>Курс НБУ / дата</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.time_series.map((p) => (
                <TableRow key={p.date}>
                  <TableCell>{formatDate(p.date)}</TableCell>
                  <TableCell className="num">{formatMoney(p.value_usd, "USD")}</TableCell>
                  <TableCell className="num">{formatMoney(p.value_uah, "UAH")}</TableCell>
                  <TableCell className="num">
                    {formatReturn(p.daily_return_usd)} / {formatReturn(p.daily_return_uah)}
                  </TableCell>
                  <TableCell>
                    {p.exchange_rate.toLocaleString("uk-UA")} / {formatDate(p.exchange_rate_date)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </details>
      <details className="text-caption text-text-secondary">
        <summary className="cursor-pointer py-2">Джерела та методика</summary>
        <p className="mt-2">
          Скориговані історичні ціни — проксі повної дохідності, не ціни виконання угод. Bitcoin:
          попередня завершена UTC-свічка. НБУ: останній курс на дату оцінки або раніше. Податок не
          розраховано.
        </p>
        <ul className="mt-3 space-y-2">
          {data.data_sources.map((d, i) => (
            <li key={`${d.kind}-${d.symbol}-${i}`}>
              {d.symbol} · {d.provider} · {d.observation_count} спостережень ·{" "}
              {formatDate(d.actual_range.start_date)} — {formatDate(d.actual_range.end_date)} ·{" "}
              {d.cache_hit ? "кеш" : "джерело"}
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}
