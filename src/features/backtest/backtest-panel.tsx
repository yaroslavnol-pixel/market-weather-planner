import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { LoaderCircle, Play } from "lucide-react";
import { APPROVED_ASSET_SYMBOLS, type AssetSymbol } from "@/config/assets";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Section } from "@/components/ui/section";
import { ApiError, apiClient, type ApiClient } from "@/lib/api/client";
import type { BacktestRequest } from "@/lib/api/types";
import { toRequestState } from "@/lib/api/request-state";
import { BacktestResults } from "./backtest-results";
import {
  allocationTotal,
  backtestRequest,
  validateBacktestForm,
  type BacktestFormValues,
  type FormErrors,
} from "./configuration";

const initial: BacktestFormValues = { capital: "", start: "", end: "", selected: [], weights: {} };

export function BacktestPanel({
  client = apiClient,
  onResult,
}: {
  client?: ApiClient;
  onResult?: (result: import("@/lib/api/types").BacktestResponse) => void;
}) {
  const [form, setForm] = useState(initial);
  const [errors, setErrors] = useState<FormErrors>({});
  const mutation = useMutation({
    mutationFn: (input: BacktestRequest) => client.runBacktest(input),
    retry: false,
    onSuccess: (data) => onResult?.(data),
  });
  const state = toRequestState({
    enabled: true,
    isPending: mutation.isPending,
    data: mutation.data,
    error: mutation.error,
  });
  function update(next: BacktestFormValues) {
    setForm(next);
    setErrors({});
    mutation.reset();
  }
  function toggle(symbol: AssetSymbol, checked: boolean) {
    update({
      ...form,
      selected: checked ? [...form.selected, symbol] : form.selected.filter((s) => s !== symbol),
    });
  }
  const total = allocationTotal(form);
  return (
    <Section
      id="backtest"
      className="scroll-mt-20"
      title="Історичний бектест"
      description="Історичні ціни Yahoo Finance · офіційний курс НБУ · щомісячне ребалансування"
      actions={<Badge variant="info">БЕКТЕСТ</Badge>}
    >
      <form
        noValidate
        aria-label="Конфігурація бектесту"
        onSubmit={(e) => {
          e.preventDefault();
          const next = validateBacktestForm(form);
          setErrors(next);
          if (Object.keys(next).length === 0) mutation.mutate(backtestRequest(form));
        }}
        className="flex flex-col gap-4"
      >
        <fieldset disabled={mutation.isPending} className="flex min-w-0 flex-col gap-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <Field
              label="Початковий капітал"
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
            <Field label="Дата початку" {...(errors.start ? { error: errors.start } : {})}>
              <Input
                type="date"
                value={form.start}
                onChange={(e) => update({ ...form, start: e.target.value })}
              />
            </Field>
            <Field label="Дата завершення" {...(errors.end ? { error: errors.end } : {})}>
              <Input
                type="date"
                value={form.end}
                onChange={(e) => update({ ...form, end: e.target.value })}
              />
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {APPROVED_ASSET_SYMBOLS.map((symbol) => (
              <div key={symbol} className="min-w-0">
                <label className="mb-2 flex items-center gap-2 font-mono text-label text-foreground">
                  <Checkbox
                    checked={form.selected.includes(symbol)}
                    onCheckedChange={(v) => toggle(symbol, v === true)}
                    aria-label={`Обрати ${symbol}`}
                  />
                  {symbol}
                </label>
                <Field label={`Вага ${symbol}`} unit="%">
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
              Сума ваг:{" "}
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
          <p className="text-meta text-muted-foreground">
            Щомісячне ребалансування на закритті першої сесії NYSE · без комісій та податків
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
              {mutation.isPending ? "Розрахунок…" : "Розрахувати бектест"}
            </Button>
          </div>
        </fieldset>
      </form>
      {state.kind === "loading" ? (
        <p role="status" className="text-caption text-text-secondary">
          Отримання історичних даних та розрахунок портфеля…
        </p>
      ) : null}
      {state.kind === "error" || state.kind === "empty" ? (
        <div
          role="alert"
          className="border-l-2 border-negative bg-negative-muted p-3 text-caption text-negative"
        >
          {state.message}
          {mutation.error instanceof ApiError && mutation.error.body?.details ? (
            <details className="mt-2 text-muted-foreground">
              <summary>Деталі помилки</summary>
              <pre className="mt-2 max-h-44 whitespace-pre-wrap break-words overflow-auto">
                {JSON.stringify(mutation.error.body.details, null, 2)}
              </pre>
            </details>
          ) : null}
        </div>
      ) : null}
      {state.kind === "success" ? <BacktestResults data={state.data} /> : null}
    </Section>
  );
}
