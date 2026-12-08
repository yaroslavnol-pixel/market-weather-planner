import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Calculator, Plus, Trash2, CircleHelp, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";
import { apiClient } from "@/lib/api/client";
import type { TaxRequest } from "@/lib/api/analysis-schema";
import { formatMoney } from "@/lib/format";
type Disposal = TaxRequest["disposals"][number];
export function TaxPanel() {
  const empty = (id: number): Disposal => ({
    operation_id: `sale-${id}`,
    symbol: "SPY",
    acquisition_date: "",
    disposal_date: "",
    proceeds_uah: 0,
    documented_cost_uah: 0,
  });
  const [disposals, setDisposals] = useState<Disposal[]>([empty(1)]);
  const [nextId, setNextId] = useState(2);
  const [rates, setRates] = useState({ pit: "18", military: "5" });
  const mutation = useMutation({
    mutationFn: (request: TaxRequest) => apiClient.estimateTax(request),
    retry: false,
  });
  const update = (i: number, patch: Partial<Disposal>) => {
    setDisposals(disposals.map((d, j) => (i === j ? { ...d, ...patch } : d)));
    mutation.reset();
  };
  return (
    <section className="terminal-band">
      <div className="terminal-band-heading">
        <span>Оцінка реалізованого прибутку</span>
        <span className="font-mono text-xs text-warning">ПОПЕРЕДНЯ МОДЕЛЬ · 2025</span>
      </div>
      <div className="terminal-notice">
        <CircleHelp className="size-4 shrink-0 mt-1" />
        <div>
          Лише завершені продажі цінних паперів у 2025 році. Нереалізований приріст не
          оподатковується в цій оцінці. Це не декларація; дивіденди, криптоактиви, податкові пільги
          та іноземні податкові заліки не враховані.
        </div>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          mutation.mutate({
            tax_year: 2025,
            personal_income_rate: Number(rates.pit) / 100,
            military_rate: Number(rates.military) / 100,
            disposals,
          });
        }}
      >
        <fieldset disabled={mutation.isPending}>
          <div className="grid sm:grid-cols-3 gap-4 mb-6">
            <Field label="Податковий рік">
              <Input value="2025" readOnly />
            </Field>
            <Field label="ПДФО" unit="%">
              <Input
                type="number"
                min="0"
                max="100"
                step="0.01"
                required
                value={rates.pit}
                onChange={(e) => {
                  setRates({ ...rates, pit: e.target.value });
                  mutation.reset();
                }}
              />
            </Field>
            <Field label="Військовий збір" unit="%">
              <Input
                type="number"
                min="0"
                max="100"
                step="0.01"
                required
                value={rates.military}
                onChange={(e) => {
                  setRates({ ...rates, military: e.target.value });
                  mutation.reset();
                }}
              />
            </Field>
          </div>
          {disposals.map((d, i) => (
            <div className="border-t border-border py-5" key={d.operation_id}>
              <div className="flex justify-between items-center mb-4">
                <h2 className="text-sm">Продаж {i + 1}</h2>
                {disposals.length > 1 && (
                  <Button
                    variant="ghost"
                    size="icon"
                    type="button"
                    aria-label={`Видалити продаж ${i + 1}`}
                    onClick={() => {
                      setDisposals(disposals.filter((_, j) => i !== j));
                      mutation.reset();
                    }}
                  >
                    <Trash2 />
                  </Button>
                )}
              </div>
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
                <Select
                  value={d.symbol}
                  onValueChange={(v) => {
                    if (v === "SPY" || v === "QQQ" || v === "GLD" || v === "TLT")
                      update(i, { symbol: v });
                  }}
                >
                  <Field label="Актив">
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                  </Field>
                  <SelectContent>
                    {["SPY", "QQQ", "GLD", "TLT"].map((s) => (
                      <SelectItem value={s} key={s}>
                        {s}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Field label="Дата придбання">
                  <Input
                    required
                    type="date"
                    max={d.disposal_date || "2025-12-31"}
                    value={d.acquisition_date}
                    onChange={(e) => update(i, { acquisition_date: e.target.value })}
                  />
                </Field>
                <Field label="Дата продажу">
                  <Input
                    required
                    type="date"
                    min="2025-01-01"
                    max="2025-12-31"
                    value={d.disposal_date}
                    onChange={(e) => update(i, { disposal_date: e.target.value })}
                  />
                </Field>
                <Field label="Виручка" unit="UAH">
                  <Input
                    required
                    type="number"
                    min="0"
                    step="0.01"
                    value={d.proceeds_uah || ""}
                    onChange={(e) => update(i, { proceeds_uah: Number(e.target.value) })}
                  />
                </Field>
                <Field label="Документовані витрати" unit="UAH">
                  <Input
                    required
                    type="number"
                    min="0"
                    step="0.01"
                    value={d.documented_cost_uah || ""}
                    onChange={(e) => update(i, { documented_cost_uah: Number(e.target.value) })}
                  />
                </Field>
              </div>
            </div>
          ))}
          <p className="text-xs text-muted-foreground leading-6 my-4">
            Виручку й витрати введіть у гривні за курсами на відповідні дати операцій. Ураховуйте
            лише витрати проданої кількості активу та всі реалізовані продажі року, включно з
            фактичним ребалансуванням. Документи та курси цією моделлю не перевіряються.
          </p>
          <div className="flex gap-3 flex-wrap">
            <Button type="submit" loading={mutation.isPending}>
              <Calculator />
              Розрахувати оцінку
            </Button>
            <Button
              variant="outline"
              type="button"
              onClick={() => {
                setDisposals([...disposals, empty(nextId)]);
                setNextId(nextId + 1);
                mutation.reset();
              }}
            >
              <Plus />
              Додати продаж
            </Button>
          </div>
        </fieldset>
      </form>
      {mutation.error && (
        <p role="alert" className="terminal-notice">
          {mutation.error.message}
        </p>
      )}
      {mutation.data && (
        <div className="mt-6">
          <div className="terminal-metrics">
            {[
              ["Реалізований прибуток", mutation.data.realized_profit_uah],
              ["Податкова база", mutation.data.taxable_profit_uah],
              ["ПДФО", mutation.data.personal_income_tax_uah],
              ["Військовий збір", mutation.data.military_levy_uah],
            ].map(([label, value]) => (
              <div className="terminal-metric" key={label}>
                <div className="terminal-metric-label">{label}</div>
                <div className="text-xl font-mono mt-3">{formatMoney(Number(value), "UAH")}</div>
              </div>
            ))}
          </div>
          <p className="text-sm">
            Загальна оцінка податку:{" "}
            <strong className="font-mono text-warning">
              {formatMoney(mutation.data.total_tax_uah, "UAH")}
            </strong>
          </p>
        </div>
      )}
      <div className="terminal-section terminal-band">
        <div className="terminal-band-heading">Правові джерела та межі</div>
        <p className="text-xs text-muted-foreground leading-6">
          Офіційна ДПС підтверджує для доходів 2025 року 18% ПДФО та 5% військового збору. Змінені
          ставки — ваші припущення, а не підтверджений закон. Прибутки та збитки наведених продажів
          підсумовуються за рік; збиток не породжує податок або відшкодування в моделі. Перенесення
          збитків, облік лотів і перевірка витрат не реалізовані.
        </p>
        {[
          [
            "Ставки для доходів 2025 року",
            "https://tax.gov.ua/deklaratsiyna-kampaniya-2026/stavki-podatku-na-dohodi-fizichnih-osib-ta-viyskovogo-zboru",
          ],
          ["ДПС: інвестиційний прибуток", "https://tr.tax.gov.ua/media-ark/news-ark/930994.html"],
        ].map(([title, url]) => (
          <a
            key={url}
            href={url}
            className="text-xs text-primary inline-flex gap-2 items-center mt-4 mr-6"
            target="_blank"
            rel="noreferrer"
          >
            {title}
            <ExternalLink className="size-3" />
          </a>
        ))}
      </div>
    </section>
  );
}
