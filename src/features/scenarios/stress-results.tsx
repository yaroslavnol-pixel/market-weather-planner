import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Heading, Meta } from "@/components/ui/typography";
import type { StressTestResponse } from "@/lib/api/stress-schema";
import { formatDate, formatMoney, formatReturn } from "@/lib/format";
import { ScenarioCharts } from "./scenario-charts";

const group = new Intl.NumberFormat("uk-UA");
const percent = new Intl.NumberFormat("uk-UA", { style: "percent", maximumFractionDigits: 2 });

/** Ukrainian wording for the warning codes the stress service emits; others show the server text. */
const warningLabels: Record<string, string> = {
  publication_time_unknown:
    "НБУ надає дату чинності курсу, але не перевірений історичний час публікації. Вибір курсу — за датою.",
  incomplete_session_excluded: "Незавершену торгову сесію виключено з історичного вікна.",
  source_data_warning:
    "Джерело повідомило про відсутні, некоректні, повторні або зайві спостереження; вони не заповнювалися.",
  few_simulations: "Мало симуляцій: VaR, CVaR і крайні перцентилі — шумні оцінки.",
  sessions_excluded:
    "Частину сесій вікна виключено для всіх факторів, бо бракувало спостереження; пропуски не заповнювалися.",
  covariance_corrected:
    "Коваріаційна матриця не була додатно визначеною; сервер скоригував її власні значення.",
  small_tail_sample:
    "CVaR — середнє лише кількох симуляцій у хвості; збільште кількість симуляцій або знизьте рівень довіри.",
  adjusted_close_unavailable:
    "Скоригована ціна відсутня: ряд цього активу використовує звичайну ціну закриття.",
  stale_exchange_rate: "Використано курс НБУ, старший за дату сесії.",
};

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <Heading level="card">{title}</Heading>
      {children}
    </div>
  );
}

function Tile({
  label,
  value,
  note,
  tone,
}: {
  label: string;
  value: string;
  note?: string;
  tone?: string;
}) {
  return (
    <Card className="min-w-0 p-3">
      <Meta>{label}</Meta>
      <p className={`mt-2 text-value break-words ${tone ?? "text-foreground"}`}>{value}</p>
      {note ? <p className="mt-1 text-meta text-muted-foreground">{note}</p> : null}
    </Card>
  );
}

function Item({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

/** Displays one backend stress-test response. Values are formatted, never recalculated. */
export function StressResults({
  data,
  stale = false,
}: {
  data: StressTestResponse;
  stale?: boolean;
}) {
  const { metadata: m, results: r, coverage } = data;
  const confidence = percent.format(m.confidence);
  const usd = r.final_value_usd;
  const uah = r.final_value_uah;
  const levels = usd.percentiles.map((p) => p.percentile);
  const at = (d: typeof usd, p: number) => d.percentiles.find((x) => x.percentile === p)?.value;
  const money = (v: number | undefined, c: "USD" | "UAH") =>
    v === undefined ? "—" : formatMoney(v, c);
  const outcomeRows: [string, number | undefined, number | undefined][] = [
    ["Середнє", usd.mean, uah.mean],
    ["Стандартне відхилення", usd.std, uah.std],
    ["Мінімум", usd.minimum, uah.minimum],
    ...levels.map((p): [string, number | undefined, number | undefined] => [
      p === 50 ? "Медіана (P50)" : `P${p}`,
      at(usd, p),
      at(uah, p),
    ]),
    ["Максимум", usd.maximum, uah.maximum],
  ];
  const lossTone = (v: number) => (v > 0 ? "text-negative" : "text-foreground");

  return (
    <div className="flex min-w-0 flex-col gap-5" aria-label="Результат стрес-тесту">
      <div
        className={`flex flex-col gap-1 border-l-2 pl-3 ${stale ? "border-warning" : "border-positive"}`}
      >
        <Heading level="card">
          {stale
            ? "Попередній успішний результат стрес-тесту"
            : "Результат стрес-тесту Монте-Карло"}
        </Heading>
        <p className="text-caption text-text-secondary">
          {group.format(m.simulations)} симуляцій · {group.format(m.horizon_sessions)} торгових
          сесій · рівень довіри {confidence}
        </p>
        <p className="text-meta text-muted-foreground break-all">
          ID: {m.stress_test_id} · {m.model_version}
        </p>
      </div>

      {data.warnings.length > 0 ? (
        <div role="note" className="border-l-2 border-warning bg-warning-muted p-3">
          <Heading level="card" className="text-warning">
            Якість даних і попередження
          </Heading>
          <ul className="mt-2 space-y-2 text-caption text-text-secondary">
            {data.warnings.map((w, i) => (
              <li key={i}>
                {w.symbol ? `${w.symbol}: ` : ""}
                {warningLabels[w.code] ?? "Попередження сервера."}{" "}
                {w.dates.map(formatDate).join(", ")}
                <details className="mt-1 text-meta text-muted-foreground">
                  <summary>Повідомлення сервера</summary>
                  {w.message}
                </details>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <Group title="Початковий капітал">
        <dl className="grid gap-3 text-caption text-text-secondary sm:grid-cols-2 lg:grid-cols-3">
          <Item label="Початкова вартість портфеля">
            {formatMoney(m.initial_capital_uah, "UAH")} /{" "}
            {formatMoney(m.initial_capital_usd, "USD")}
          </Item>
          <Item label="Курс НБУ для конвертації · UAH/USD">
            {m.initial_exchange_rate.rate.toLocaleString("uk-UA", { maximumFractionDigits: 4 })} ·{" "}
            {formatDate(m.initial_exchange_rate.rate_date)}
          </Item>
          <Item label="Цільові частки">
            {m.allocations.map((a) => `${a.symbol} ${percent.format(a.weight)}`).join(" · ")}
          </Item>
        </dl>
      </Group>

      <Group title={`Міри ризику · рівень довіри ${confidence}`}>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Tile
            label="VaR · USD"
            value={formatMoney(r.tail_risk_usd.var, "USD")}
            note={`${formatReturn(r.tail_risk_usd.var_return)} початкової вартості`}
            tone={lossTone(r.tail_risk_usd.var)}
          />
          <Tile
            label="VaR · UAH"
            value={formatMoney(r.tail_risk_uah.var, "UAH")}
            note={`${formatReturn(r.tail_risk_uah.var_return)} початкової вартості`}
            tone={lossTone(r.tail_risk_uah.var)}
          />
          <Tile
            label="CVaR · USD"
            value={formatMoney(r.tail_risk_usd.cvar, "USD")}
            note={`${formatReturn(r.tail_risk_usd.cvar_return)} · ${group.format(r.tail_risk_usd.tail_count)} симуляцій у хвості`}
            tone={lossTone(r.tail_risk_usd.cvar)}
          />
          <Tile
            label="CVaR · UAH"
            value={formatMoney(r.tail_risk_uah.cvar, "UAH")}
            note={`${formatReturn(r.tail_risk_uah.cvar_return)} · ${group.format(r.tail_risk_uah.tail_count)} симуляцій у хвості`}
            tone={lossTone(r.tail_risk_uah.cvar)}
          />
          <Tile
            label="Ймовірність збитку · USD"
            value={formatReturn(r.loss_usd.probability_of_loss)}
            note="Частка симуляцій нижче початкової вартості"
          />
          <Tile
            label="Ймовірність збитку · UAH"
            value={formatReturn(r.loss_uah.probability_of_loss)}
            note="Частка симуляцій нижче початкової вартості"
          />
        </div>
        <p className="text-meta text-muted-foreground">
          VaR і CVaR — оцінені потенційні втрати на кінець горизонту: додатне значення означає
          збиток, від’ємне — приріст. Це не максимальний можливий збиток.
        </p>
      </Group>

      <Group title="Оцінений результат портфеля на кінець горизонту">
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Показник</TableHead>
                <TableHead className="text-right">USD</TableHead>
                <TableHead className="text-right">UAH</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {outcomeRows.map(([label, a, b]) => (
                <TableRow key={label}>
                  <TableCell>{label}</TableCell>
                  <TableCell className="num text-right">{money(a, "USD")}</TableCell>
                  <TableCell className="num text-right">{money(b, "UAH")}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Group>

      <ScenarioCharts data={data} />

      <Group title="Внесок цін і курсу у результат · UAH">
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Вибірка</TableHead>
                <TableHead className="text-right">Ціни активів</TableHead>
                <TableHead className="text-right">Курс USD/UAH</TableHead>
                <TableHead className="text-right">Взаємодія</TableHead>
                <TableHead className="text-right">Разом</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {[r.attribution_average, r.attribution_tail].map((a) => (
                <TableRow key={a.scope}>
                  <TableCell>
                    {a.scope === "all_simulations"
                      ? "Усі симуляції (середнє)"
                      : "Хвіст збитків у UAH"}{" "}
                    · {group.format(a.simulation_count)}
                  </TableCell>
                  <TableCell className="num text-right">
                    {formatMoney(a.price_contribution_uah, "UAH")}
                  </TableCell>
                  <TableCell className="num text-right">
                    {formatMoney(a.fx_contribution_uah, "UAH")}
                  </TableCell>
                  <TableCell className="num text-right">
                    {formatMoney(a.interaction_contribution_uah, "UAH")}
                  </TableCell>
                  <TableCell className="num text-right">
                    {formatMoney(a.total_pnl_uah, "UAH")}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Group>

      <Group title="Припущення симуляції">
        <dl className="grid gap-3 text-caption text-text-secondary sm:grid-cols-2 lg:grid-cols-3">
          <Item label="Кількість симуляцій">{group.format(m.simulations)}</Item>
          <Item label="Горизонт">
            {group.format(m.horizon_sessions)} торгових сесій · {formatDate(m.starting_session)} —{" "}
            {formatDate(m.horizon_end_session)}
          </Item>
          <Item label="Рівень довіри">{confidence}</Item>
          <Item label="Історичне вікно оцінки">
            {formatDate(m.estimation_range.start_date)} — {formatDate(m.estimation_range.end_date)}{" "}
            · {group.format(m.observation_count)} спостережень
          </Item>
          <Item label="Випадкове зерно (seed)">
            {m.seed}
            {m.seed_generated ? " · згенеровано сервером" : " · задано користувачем"}
          </Item>
          <Item label="Ребалансування">
            Закриття першої сесії NYSE місяця · без комісій · {m.rebalancing_count} у горизонті
          </Item>
          <Item label="Модель">
            Спільно нормальні денні лог-дохідності, кореляції сталі (розклад Холецького)
          </Item>
          <Item label="Ціни / курс">
            {m.price_provider} / {m.exchange_rate_provider}
          </Item>
          <Item label="Розрахунок виконано">
            {new Date(m.calculated_at).toLocaleString("uk-UA", { timeZone: "UTC" })} UTC
          </Item>
        </dl>
      </Group>

      <Group title="Покриття історичних даних">
        <p className="text-caption text-text-secondary">
          Сесій у вікні: {group.format(coverage.candidate_sessions)} · спільних для всіх факторів:{" "}
          {group.format(coverage.common_sessions)} · виключено:{" "}
          {group.format(coverage.excluded_sessions)}
        </p>
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Фактор</TableHead>
                <TableHead className="text-right">Сесій доступно / очікувалось</TableHead>
                <TableHead className="text-right">Покриття</TableHead>
                <TableHead className="text-right">Курс із попередньої дати</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {coverage.factors.map((f) => (
                <TableRow key={f.factor}>
                  <TableCell className="font-mono">{f.factor}</TableCell>
                  <TableCell className="num text-right">
                    {group.format(f.sessions_available)} / {group.format(f.sessions_expected)}
                  </TableCell>
                  <TableCell className="num text-right">{formatReturn(f.coverage_ratio)}</TableCell>
                  <TableCell className="num text-right">
                    {f.carried_forward_sessions == null
                      ? "—"
                      : group.format(f.carried_forward_sessions)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Group>

      <p className="text-caption text-text-secondary">
        Результати ілюструють статистичну модель, оцінену за минулими даними. Це не прогноз, не
        гарантія і не максимальний можливий збиток.
      </p>
    </div>
  );
}
