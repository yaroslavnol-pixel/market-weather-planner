/** Display formatting only; values arrive pre-computed. */
const grouped = new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 0 });

export function formatMoney(value: number, currency: "USD" | "UAH"): string {
  return `${grouped.format(value)} ${currency}`;
}

export function formatPct(value: number): string {
  return `${value.toFixed(1).replace(".", ",")}%`;
}

/** API return fractions formatted as percentages, never recalculated performance. */
export function formatReturn(value: number | null): string {
  return value === null
    ? "—"
    : new Intl.NumberFormat("uk-UA", {
        style: "percent",
        minimumFractionDigits: 1,
        maximumFractionDigits: 2,
      }).format(value);
}

export function formatDate(value: string): string {
  const [year, month, day] = value.split("-");
  return year && month && day ? `${day}.${month}.${year}` : value;
}

/** Dimensionless API ratio (Sharpe, Sortino) for display; null shows a dash. */
export function formatRatio(value: number | null): string {
  return value === null ? "—" : value.toFixed(2).replace(".", ",");
}
