import { Card } from "@/components/ui/card";
import { Section } from "@/components/ui/section";
import { Heading, Text } from "@/components/ui/typography";

const ITEMS = [
  {
    title: "Три серії вартості",
    body: "Портфель оцінюється окремо в USD, у UAH до податків і в UAH після умовного податку на позитивний результат.",
  },
  {
    title: "Джерела даних",
    body: "Ціни активів — Yahoo Finance, курс USD/UAH — НБУ. Запити виконуватиме лише окремий Python Backend.",
  },
  {
    title: "Стрес-тести",
    body: "Монте-Карло з корельованими сценаріями, VaR і CVaR розраховуватимуться на сервері, а не в браузері.",
  },
  {
    title: "Податок",
    body: "Податок гіпотетичний і показується як умовне зобов'язання, а не як фактично сплачена сума.",
  },
];

export function MethodologySection() {
  return (
    <Section
      id="methodology"
      className="scroll-mt-20"
      title="Методологія"
      description="Як модель працюватиме після підключення Python Backend."
    >
      <div className="grid gap-3 sm:grid-cols-2">
        {ITEMS.map((i) => (
          <Card key={i.title} variant="subtle" className="p-4">
            <Heading level="card">{i.title}</Heading>
            <Text className="mt-1">{i.body}</Text>
          </Card>
        ))}
      </div>
      <Card className="border-warning/40 p-4">
        <Heading level="card">Освітнє застереження</Heading>
        <Text className="mt-1">
          Платформа має навчальний характер і не є інвестиційною, податковою чи юридичною порадою.
          Минулі або змодельовані результати не гарантують майбутніх.
        </Text>
      </Card>
    </Section>
  );
}
