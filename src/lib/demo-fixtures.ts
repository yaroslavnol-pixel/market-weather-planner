/**
 * SYNTHETIC DEMO FIXTURES — illustrative values for the UI preview only.
 *
 * Nothing here is a Yahoo Finance quote, an official NBU rate, a verified
 * historical return or a Monte Carlo result. Values are static and
 * deterministic so the dashboard renders before the Python backend exists.
 * Isolated on purpose: future API responses must never be merged with these.
 * Disable the whole demo by setting DEMO_MODE_ENABLED to false.
 */
import type { AssetSymbol } from "@/config/assets";

export const DEMO_MODE_ENABLED = true;

export const demoSummary = {
  initialCapitalUah: 1_000_000,
  portfolioValueUsd: 31_850,
  portfolioValueUahGross: 1_312_400,
  portfolioValueUahNet: 1_240_548,
  hypotheticalTaxLiabilityUah: 71_852,
  cagrPct: 9.6,
  annualVolatilityPct: 14.2,
  sharpeRatio: 0.61,
  maxDrawdownPct: -18.4,
} as const;

export interface DemoAllocation {
  symbol: AssetSymbol;
  name: string;
  weightPct: number;
}

export const demoAllocation: readonly DemoAllocation[] = [
  { symbol: "SPY", name: "S&P 500", weightPct: 35 },
  { symbol: "QQQ", name: "Nasdaq-100", weightPct: 20 },
  { symbol: "GLD", name: "Золото", weightPct: 15 },
  { symbol: "TLT", name: "Облігації Казначейства США", weightPct: 20 },
  { symbol: "BTC-USD", name: "Bitcoin", weightPct: 10 },
];

const MONTHS = ["січ", "лют", "бер", "кві", "тра", "чер", "лип", "сер", "вер", "жов", "лис", "гру"];

export interface DemoPerformancePoint {
  label: string;
  usd: number;
  uahGross: number;
  uahNet: number;
}

/** Normalized index (start = 100), monthly, 36 points. Shape only, not data. */
export const demoPerformance: readonly DemoPerformancePoint[] = Array.from(
  { length: 37 },
  (_, i) => {
    const wave = Math.sin(i / 2.6) * 4 - (i > 8 && i < 15 ? 7 : 0);
    const usd = 100 + i * 0.75 + wave;
    const uahGross = usd * (1 + i * 0.0035);
    const uahNet = 100 + (uahGross - 100) * 0.77;
    return {
      label: `${MONTHS[i % 12] ?? ""} ${String(22 + Math.floor(i / 12))}`,
      usd: Math.round(usd * 10) / 10,
      uahGross: Math.round(uahGross * 10) / 10,
      uahNet: Math.round(uahNet * 10) / 10,
    };
  },
);
