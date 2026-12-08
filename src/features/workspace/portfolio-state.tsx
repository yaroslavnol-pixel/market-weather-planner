import { createContext, useContext, useState, type ReactNode } from "react";
import type { BacktestResponse } from "@/lib/api/types";
const PortfolioContext = createContext<{
  result: BacktestResponse | null;
  setResult: (result: BacktestResponse) => void;
}>({ result: null, setResult: () => {} });
export function PortfolioProvider({ children }: { children: ReactNode }) {
  const [result, setResult] = useState<BacktestResponse | null>(null);
  return (
    <PortfolioContext.Provider value={{ result, setResult }}>{children}</PortfolioContext.Provider>
  );
}
export const usePortfolio = () => useContext(PortfolioContext);
