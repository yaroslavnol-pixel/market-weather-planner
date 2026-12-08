import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts";

import { Card } from "@/components/ui/card";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { Section } from "@/components/ui/section";
import { Description } from "@/components/ui/typography";
import { DemoLabel } from "@/components/demo-label";
import { demoPerformance } from "@/lib/demo-fixtures";

const config = {
  usd: { label: "Портфель · USD", color: "var(--chart-1)" },
  uahGross: { label: "Портфель · UAH до податків", color: "var(--chart-2)" },
  uahNet: { label: "Портфель · UAH після податків", color: "var(--chart-3)" },
} satisfies ChartConfig;

export function PerformanceChart() {
  return (
    <Section
      id="history"
      className="scroll-mt-20"
      title="Історична динаміка"
      description="Три серії нормалізовано до індексу 100 на початкову дату — грошові суми в різних валютах на одній осі не відображаються."
      actions={<DemoLabel />}
    >
      <Card className="p-4">
        <ChartContainer config={config} className="aspect-auto h-72 w-full sm:h-80">
          <LineChart data={[...demoPerformance]} margin={{ left: 0, right: 8, top: 8 }}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} minTickGap={24} />
            <YAxis
              tickLine={false}
              axisLine={false}
              width={40}
              domain={["dataMin - 5", "dataMax + 5"]}
            />
            <ChartTooltip content={<ChartTooltipContent />} />
            <ChartLegend content={<ChartLegendContent />} />
            <Line dataKey="usd" stroke="var(--color-usd)" strokeWidth={2} dot={false} />
            <Line dataKey="uahGross" stroke="var(--color-uahGross)" strokeWidth={2} dot={false} />
            <Line
              dataKey="uahNet"
              stroke="var(--color-uahNet)"
              strokeWidth={2}
              strokeDasharray="5 3"
              dot={false}
            />
          </LineChart>
        </ChartContainer>
        <Description className="mt-2">
          Синтетичні дані для демонстрації інтерфейсу, не фактична історична дохідність.
        </Description>
      </Card>
    </Section>
  );
}
