import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { LoaderCircle, Play } from "lucide-react";

import { APPROVED_ASSET_SYMBOLS, type AssetSymbol } from "@/config/assets";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Section } from "@/components/ui/section";
import { ApiError, apiClient, type ApiClient } from "@/lib/api/client";
import { toRequestState } from "@/lib/api/request-state";
import type { StressTestResponse } from "@/lib/api/stress-schema";
import type { StressTestRequest } from "@/lib/api/types";
import { formatDate } from "@/lib/format";
import {
  CONFIDENCE_OPTIONS,
  SIMULATION_OPTIONS,
  STRESS_FORM_DEFAULTS,
  stressAllocationTotal,
  stressTestRequest,
  validateStressForm,
  type StressFormErrors,
  type StressFormValues,
} from "./configuration";
import { StressResults } from "./stress-results";

const LIMIT_LABELS: Record<string, string> = {
  max_simulations: "Кількість симуляцій",
  max_horizon_sessions: "Горизонт (торгових сесій)",
  max_elements: "Обсяг розрахунку (симуляції × сесії × фактори)",
};
const group = new Intl.NumberFormat("uk-UA");

function record(v: unknown): Record<string, unknown> | null {
  return typeof v === "object" && v !== null ? (v as Record<string, unknown>) : null;
}

/** Ukrainian explanation built only from the backend's structured error details. */
function errorDetails(error: unknown): string[] {
  if (!(error instanceof ApiError) || !error.body) return [];
  const details = record(error.body.details);
  if (!details) return [];
  if (error.body.code === "stress_limit_exceeded" && Array.isArray(details["violations"])) {
    return details["violations"].flatMap((raw) => {
      const v = record(raw);
      const limit = typeof v?.["limit"] === "string" ? v["limit"] : null;
      const requested = v?.["requested"];
      const maximum = v?.["maximum"];
      if (!limit || typeof requested !== "number" || typeof maximum !== "number") return [];
      return [
        `${LIMIT_LABELS[limit] ?? limit}: запитано ${group.format(requested)}, максимум ${group.format(maximum)}.`,
      ];
    });
  }
  if (error.body.code === "insufficient_history") {
    const have = details["observations"] ?? details["sessions"];
    const need = details["minimum_observations"];
    if (typeof have === "number" && typeof need === "number")
      return [
        `Доступно спостережень: ${group.format(have)}, потрібно щонайменше ${group.format(need)}.`,
      ];
  }
  if (error.body.code === "missing_market_data" && Array.isArray(details["missing"])) {
    return details["missing"].flatMap((raw) => {
      const symbol = record(raw)?.["symbol"];
      return typeof symbol === "string" ? [`Немає цін для ${symbol}.`] : [];
    });
  }
  return [];
}

export function StressTestPanel({ client = apiClient }: { client?: ApiClient }) {
  const [form, setForm] = useState<StressFormValues>(STRESS_FORM_DEFAULTS);
  const [errors, setErrors] = useState<StressFormErrors>({});
  // The last successful backend response stays visible when a later run fails.
  const [result, setResult] = useState<StressTestResponse | null>(null);
  const running = useRef(false);
  const mutation = useMutation({
    mutationFn: (input: StressTestRequest) => client.runStressTest(input),
    retry: false,
    onSuccess: (data) => setResult(data),
    onSettled: () => {
      running.current = false;
    },
  });
  const state = toRequestState({
    enabled: true,
    isPending: mutation.isPending,
    data: undefined,
    error: mutation.error,
  });
  const failed = state.kind === "error" || state.kind === "empty";

  function update(next: StressFormValues) {
    setForm(next);
    setErrors({});
  }
  function toggle(symbol: AssetSymbol, checked: boolean) {
    update({
      ...form,
      selected: checked ? [...form.selected, symbol] : form.selected.filter((s) => s !== symbol),
    });
  }
  function submit() {
    if (running.current) return;
    const next = validateStressForm(form);
    setErrors(next);
    if (Object.keys(next).length > 0) return;
    running.current = true;
    mutation.mutate(stressTestRequest(form));
  }

  const total = stressAllocationTotal(form);
  const details = failed ? errorDetails(mutation.error) : [];

  return (
    <Section
      id="stress"
      className="scroll-mt-20"
      title="Стрес-тестування"
      description="Сценарний аналіз Монте-Карло · реальні дані Yahoo Finance та НБУ · розрахунок виконує Python Backend"
      actions={<Badge variant="info">МОНТЕ-КАРЛО</Badge>}
    >
      <Card className="p-4">
        <form
          noValidate
          aria-label="Конфігурація стрес-тесту"
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
        >
          <fieldset disabled={mutation.isPending} className="flex min-w-0 flex-col gap-5">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {APPROVED_ASSET_SYMBOLS.map((symbol) => (
                <div key={symbol} className="min-w-0">
                  <label className="mb-2 flex items-center gap-2 font-mono text-label text-foreground">
                    <Checkbox
                      checked={form.selected.includes(symbol)}
                      onCheckedChange={(v) => toggle(symbol, v === true)}
                      aria-label={`Обрати ${symbol} для стрес-тесту`}
                    />
                    {symbol}
                  </label>
                  <Field label={`Частка ${symbol}`} unit="%">
                    <Input
                      type="number"
                      inputMode="decimal"
                      disabled={!form.selected.includes(symbol)}
                      value={form.weights[symbol] ?? ""}
                      onChange={(e) =>
                        update({ ...form, weights: { ...form.weights, [symbol]: e.target.value } })
                      }
                    />
                  </Field>
                </div>
              ))}
            </div>
            <div className="text-caption text-text-secondary">
              <p>
                Сума часток:{" "}
                {Number.isFinite(total)
                  ? total.toLocaleString("uk-UA", { maximumFractionDigits: 4 })
                  : "—"}
                % / 100%
              </p>
              {errors.allocations ? (
                <p role="alert" className="mt-1 text-negative">
                  {errors.allocations}
                </p>
              ) : null}
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <Field
                label="Капітал для стрес-тесту"
                unit="UAH"
                {...(errors.capital ? { error: errors.capital } : {})}
              >
                <Input
                  type="number"
                  inputMode="decimal"
                  value={form.capital}
                  onChange={(e) => update({ ...form, capital: e.target.value })}
                />
              </Field>
              <Select
                value={form.simulations}
                onValueChange={(v) => update({ ...form, simulations: v })}
              >
                <Field
                  label="Кількість симуляцій"
                  {...(errors.simulations ? { error: errors.simulations } : {})}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                </Field>
                <SelectContent>
                  {SIMULATION_OPTIONS.map((v) => (
                    <SelectItem key={v} value={v}>
                      {Number(v).toLocaleString("uk-UA")}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Field
                label="Горизонт прогнозу"
                unit="торг. сесій"
                {...(errors.horizon ? { error: errors.horizon } : {})}
              >
                <Input
                  type="number"
                  inputMode="numeric"
                  value={form.horizon}
                  onChange={(e) => update({ ...form, horizon: e.target.value })}
                />
              </Field>
              <Select
                value={form.confidence}
                onValueChange={(v) => update({ ...form, confidence: v })}
              >
                <Field
                  label="Рівень довіри"
                  {...(errors.confidence ? { error: errors.confidence } : {})}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                </Field>
                <SelectContent>
                  {CONFIDENCE_OPTIONS.map((v) => (
                    <SelectItem key={v} value={v}>
                      {v}%
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Field
                label="Випадкове зерно (seed)"
                description="Порожнє поле — зерно згенерує сервер."
                {...(errors.seed ? { error: errors.seed } : {})}
              >
                <Input
                  type="number"
                  inputMode="numeric"
                  value={form.seed}
                  onChange={(e) => update({ ...form, seed: e.target.value })}
                />
              </Field>
            </div>
            <p className="text-meta text-muted-foreground">
              Історичне вікно оцінки — останні 5 років до останньої завершеної сесії NYSE ·
              щомісячне ребалансування · без комісій та податків
            </p>
            <div>
              <Button type="submit" disabled={mutation.isPending}>
                {mutation.isPending ? (
                  <LoaderCircle
                    className="size-4 animate-spin motion-reduce:animate-none"
                    aria-hidden
                  />
                ) : (
                  <Play className="size-4" aria-hidden />
                )}
                {mutation.isPending
                  ? "Симуляція виконується…"
                  : result
                    ? "Запустити ще раз"
                    : "Запустити стрес-тест"}
              </Button>
            </div>
          </fieldset>
        </form>
      </Card>
      {state.kind === "loading" ? (
        <p role="status" className="text-caption text-text-secondary">
          Отримання історичних даних та виконання симуляції Монте-Карло на сервері…
        </p>
      ) : null}
      {failed ? (
        <div
          role="alert"
          className="border-l-2 border-negative bg-negative-muted p-3 text-caption text-negative"
        >
          <p>{state.message}</p>
          {details.length > 0 ? (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-text-secondary">
              {details.map((d) => (
                <li key={d}>{d}</li>
              ))}
            </ul>
          ) : null}
          {result ? (
            <p className="mt-2 text-text-secondary">
              Останній запуск не вдався. Нижче показано результат попереднього успішного запуску від{" "}
              {formatDate(result.metadata.calculated_at.slice(0, 10))} — він не відповідає поточним
              параметрам форми.
            </p>
          ) : null}
        </div>
      ) : null}
      {!result && !failed && state.kind !== "loading" ? (
        <p className="text-caption text-muted-foreground">
          Симуляцію ще не запускали. Оберіть активи, частки й параметри та натисніть «Запустити
          стрес-тест» — результати з’являться тут лише після відповіді сервера.
        </p>
      ) : null}
      {result ? <StressResults data={result} stale={failed} /> : null}
    </Section>
  );
}
