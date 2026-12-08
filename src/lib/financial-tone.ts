/**
 * Visual conventions for financial values. Presentation only: callers pass a
 * direction already decided by backend data; nothing here computes values.
 * Color is never the only signal — pair it with an explicit sign or label.
 */
export type FinancialTone = "positive" | "negative" | "neutral";

export const financialToneClass: Record<FinancialTone, string> = {
  positive: "text-positive",
  negative: "text-negative",
  neutral: "text-neutral",
};

/** Explicit sign prefix for a tone ("+" / "−" U+2212 / ""). */
export const financialToneSign: Record<FinancialTone, string> = {
  positive: "+",
  negative: "\u2212",
  neutral: "",
};
