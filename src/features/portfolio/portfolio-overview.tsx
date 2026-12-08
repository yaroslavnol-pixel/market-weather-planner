import { Card } from "@/components/ui/card";
import { Section } from "@/components/ui/section";
import { Description, Meta } from "@/components/ui/typography";
import { DemoLabel } from "@/components/demo-label";
import { demoAllocation, demoSummary } from "@/lib/demo-fixtures";
import { financialToneClass, financialToneSign, type FinancialTone } from "@/lib/financial-tone";
import { formatMoney, formatPct } from "@/lib/format";

function MetricCard({
  label,
  value,
  hint,
  tone = "neutral",
  emphasis = false,
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: FinancialTone;
  emphasis?: boolean;
}) {
  return (
    <Card variant={emphasis ? "elevated" : "default"} className="flex min-w-0 flex-col gap-2 p-4">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-2">
        <Meta className="min-w-0">{label}</Meta>
        <DemoLabel />
      </div>
      <p className={`text-value-lg break-words ${financialToneClass[tone]}`}>{value}</p>
      {hint ? <Description>{hint}</Description> : null}
    </Card>
  );
}

export function PortfolioOverview() {
  const s = demoSummary;
  return (
    <Section
      id="overview"
      className="scroll-mt-20"
      title="Огляд портфеля"
      description="Ілюстративна конфігурація: вартість у USD та UAH до і після умовного оподаткування."
    >
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <MetricCard
          label="Початковий капітал · UAH"
          value={formatMoney(s.initialCapitalUah, "UAH")}
          hint="Сума на дату старту"
        />
        <MetricCard
          label="Вартість портфеля · USD"
          value={formatMoney(s.portfolioValueUsd, "USD")}
          hint="Валюта активів"
        />
        <MetricCard
          label="Умовне податкове зобов'язання · UAH"
          value={formatMoney(s.hypotheticalTaxLiabilityUah, "UAH")}
          hint="Гіпотетичне — податок не сплачено"
          tone="negative"
        />
        <MetricCard
          label="Вартість портфеля · UAH до податків"
          value={formatMoney(s.portfolioValueUahGross, "UAH")}
          hint="Брутто, з урахуванням курсу"
          emphasis
        />
        <MetricCard
          label="Вартість портфеля · UAH після податків"
          value={formatMoney(s.portfolioValueUahNet, "UAH")}
          hint="Нетто, після умовного податку"
          emphasis
        />
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          {
            label: "CAGR",
            value: `${financialToneSign.positive}${formatPct(s.cagrPct)}`,
            tone: "positive" as const,
          },
          {
            label: "Річна волатильність",
            value: formatPct(s.annualVolatilityPct),
            tone: "neutral" as const,
          },
          {
            label: "Коефіцієнт Шарпа",
            value: s.sharpeRatio.toFixed(2).replace(".", ","),
            tone: "neutral" as const,
          },
          {
            label: "Макс. просідання",
            value: `${financialToneSign.negative}${formatPct(Math.abs(s.maxDrawdownPct))}`,
            tone: "negative" as const,
          },
        ].map((m) => (
          <Card key={m.label} variant="subtle" className="flex min-w-0 flex-col gap-1 p-3">
            <div className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-2">
              <Meta className="min-w-0">{m.label}</Meta>
              <DemoLabel />
            </div>
            <p className={`text-value ${financialToneClass[m.tone]}`}>{m.value}</p>
          </Card>
        ))}
      </div>
    </Section>
  );
}

export function AllocationSection() {
  return (
    <Section
      id="assets"
      className="scroll-mt-20"
      title="Універсум активів і розподіл"
      description="П'ять затверджених активів. Ваги — ілюстративний приклад, а не рекомендація."
      actions={<DemoLabel />}
    >
      <Card className="divide-y divide-border-subtle">
        {demoAllocation.map((a) => (
          <div
            key={a.symbol}
            className="grid grid-cols-[5.5rem_minmax(0,1fr)_3.5rem] items-center gap-3 px-4 py-3 sm:grid-cols-[6rem_minmax(0,14rem)_minmax(0,1fr)_3.5rem]"
          >
            <span className="font-mono text-card-title text-foreground">{a.symbol}</span>
            <span className="truncate text-body text-text-secondary">{a.name}</span>
            <div className="col-span-3 row-start-2 h-1.5 overflow-hidden rounded-full bg-muted sm:col-span-1 sm:row-start-auto">
              <div
                className="h-full rounded-full bg-primary"
                style={{ width: `${String(a.weightPct)}%` }}
              />
            </div>
            <span className="num col-start-3 row-start-1 text-right text-body text-foreground sm:col-start-auto sm:row-start-auto">
              {a.weightPct}%
            </span>
          </div>
        ))}
      </Card>
    </Section>
  );
}
