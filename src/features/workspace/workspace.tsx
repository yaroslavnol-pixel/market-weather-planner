import { Link } from "@tanstack/react-router";
import { useState } from "react";
import {
  Activity,
  ArrowUpRight,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  FlaskConical,
  Globe2,
  LayoutDashboard,
  LineChart,
  GitCompareArrows,
  ShieldCheck,
  SlidersHorizontal,
  Wallet,
  Landmark,
  Menu,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { BackendStatusBadge } from "@/components/backend-status-badge";
import { useBackendStatus } from "@/hooks/use-backend-status";
import { BacktestPanel } from "@/features/backtest/backtest-panel";
import { StressTestPanel } from "@/features/scenarios/stress-test-panel";
import { Overview } from "./overview";
import { Comparison } from "./comparison";
import { usePortfolio } from "./portfolio-state";
import { TaxPanel } from "./tax-panel";
import { ScenarioPanel } from "./scenario-panel";
import { Settings } from "./settings";
export type WorkspaceView =
  "overview" | "backtest" | "comparison" | "currency" | "stress" | "scenarios" | "tax" | "settings";
export const navigation = [
  { id: "overview", to: "/", label: "Огляд портфеля", icon: LayoutDashboard },
  { id: "backtest", to: "/backtest", label: "Історичний бектест", icon: LineChart },
  { id: "comparison", to: "/comparison", label: "Порівняння стратегій", icon: GitCompareArrows },
  { id: "currency", to: "/currency", label: "Валютний ризик", icon: Globe2 },
  { id: "stress", to: "/stress", label: "Стрес-тестування", icon: ShieldCheck },
  { id: "scenarios", to: "/scenarios", label: "Гіпотетичні сценарії", icon: FlaskConical },
  { id: "tax", to: "/tax", label: "Податковий аналіз", icon: Landmark },
  { id: "settings", to: "/settings", label: "Дані та налаштування", icon: SlidersHorizontal },
] as const;
const descriptions: Record<WorkspaceView, string> = {
  overview: "Історична дохідність, структура та ризик вашого портфеля.",
  backtest: "Перевірте інвестиційну стратегію на реальних історичних даних.",
  comparison: "Різні портфелі. Однакові історичні умови.",
  currency: "Окремо дохідність активів та зміна купівельної спроможності гривні.",
  stress: "Корельовані сценарії Монте-Карло · оцінка потенційних втрат.",
  scenarios: "Миттєві цінові та валютні шоки — окремо від історичних спостережень.",
  tax: "Прозорі припущення для українського інвестора.",
  settings: "Джерела ринкових даних, підключення та обмеження моделі.",
};
export function workspaceHead(title: string, description: string) {
  return {
    meta: [
      { title: `${title} · Portfolio Lab` },
      { name: "description", content: description },
      { property: "og:title", content: `${title} · Portfolio Lab` },
      { property: "og:description", content: description },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  };
}
export function Workspace({ view }: { view: WorkspaceView }) {
  const backend = useBackendStatus();
  const { setResult } = usePortfolio();
  const [mobile, setMobile] = useState(false);
  const active = navigation.find((n) => n.id === view);
  const side = (
    <>
      <div className="terminal-brand">
        <Activity className="terminal-brand-mark" />
        <div>
          <div className="terminal-brand-name">
            Portfolio<span className="text-primary">Lab</span>
          </div>
          <div className="terminal-brand-sub">INVESTMENT ANALYTICS</div>
        </div>
      </div>
      <div className="terminal-nav-label">Аналітичний простір</div>
      <nav className="terminal-nav">
        {navigation.map(({ id, to, label, icon: Icon }) => (
          <Button
            asChild
            variant="ghost"
            className={`terminal-nav-link ${view === id ? "terminal-nav-active" : ""}`}
            key={id}
          >
            <Link
              to={to}
              onClick={() => setMobile(false)}
              aria-current={view === id ? "page" : undefined}
            >
              <Icon />
              {label}
            </Link>
          </Button>
        ))}
      </nav>
      <div className="mt-8 border-t border-border-subtle pt-4">
        <div className="terminal-nav-label">Базова валюта</div>
        <div className="flex items-center gap-2 px-3 text-xs">
          <span className="font-mono">UAH</span>
          <span className="text-muted-foreground">Українська гривня</span>
          <Wallet className="ml-auto size-4 text-muted-foreground" />
        </div>
      </div>
      <div className="mt-auto pt-8">
        <div className="border border-border rounded p-3">
          <div className="flex items-center gap-2 text-xs">
            <FlaskConical className="size-4 text-primary" />
            Аналітика, не торгівля
          </div>
          <p className="text-[11px] text-muted-foreground mt-2 leading-relaxed">
            Минулі результати не гарантують майбутніх.
          </p>
        </div>
        <div className="text-[10px] font-mono text-text-disabled pt-4 px-1 flex justify-between">
          <span>ENGINE v0.3</span>
          <span>USD / UAH</span>
        </div>
      </div>
    </>
  );
  return (
    <div className="terminal-shell">
      <aside className="terminal-sidebar">{side}</aside>
      {mobile && (
        <div className="fixed inset-0 z-50 bg-background p-5 flex flex-col overflow-auto">
          <Button
            variant="ghost"
            size="icon"
            className="absolute right-3 top-3"
            aria-label="Закрити навігацію"
            onClick={() => setMobile(false)}
          >
            <X />
          </Button>
          {side}
        </div>
      )}
      <div className="terminal-content">
        <header className="terminal-topbar">
          <div className="flex items-center gap-2 text-xs text-muted-foreground min-w-0">
            <Button
              variant="ghost"
              size="icon"
              className="md:hidden"
              aria-label="Відкрити навігацію"
              onClick={() => setMobile(true)}
            >
              <Menu />
            </Button>
            <span className="hidden sm:inline">Робочий простір</span>
            <ChevronRight className="size-3 hidden sm:inline" />
            <span className="text-foreground truncate">{active?.label}</span>
          </div>
          <div className="flex items-center gap-4">
            <BackendStatusBadge connection={backend} />
            <div className="hidden md:flex gap-2 items-center text-xs">
              <span className="font-mono">UAH</span>
              <ChevronDown className="size-3 text-muted-foreground" />
            </div>
            <div className="hidden sm:grid place-items-center size-7 rounded-full bg-muted text-[10px] font-mono">
              PL
            </div>
          </div>
        </header>
        <main className="terminal-main">
          <div className="terminal-heading-row">
            <div>
              <div className="terminal-eyebrow">
                <span className="size-1.5 rounded-full bg-primary" />
                PORTFOLIO LAB <span className="text-text-disabled">/</span> {view.toUpperCase()}
              </div>
              <h1 className="terminal-title">{active?.label}</h1>
              <p className="terminal-description">{descriptions[view]}</p>
            </div>
            {view === "overview" ? (
              <Button asChild size="sm" className="mt-6">
                <Link to="/backtest">
                  <FlaskConical />
                  Новий бектест
                  <ArrowUpRight />
                </Link>
              </Button>
            ) : (
              <Badge variant="outline" className="mt-6 hidden sm:inline-flex">
                {view === "stress" ? "SIMULATION" : "RESEARCH"}
              </Badge>
            )}
          </div>
          {view === "overview" && (
            <div className="terminal-tabs">
              <Button asChild variant="ghost" className="terminal-tab terminal-tab-active">
                <Link to="/">Огляд</Link>
              </Button>
              <Button asChild variant="ghost" className="terminal-tab">
                <Link to="/backtest">Історична дохідність</Link>
              </Button>
              <Button asChild variant="ghost" className="terminal-tab">
                <Link to="/currency">Валютний вплив</Link>
              </Button>
            </div>
          )}
          {view === "overview" && <Overview />}
          {view === "currency" && <Overview currencyOnly />}
          {view === "backtest" && <BacktestPanel onResult={setResult} />}{" "}
          {view === "comparison" && <Comparison />}
          {view === "stress" && <StressTestPanel />}
          {view === "settings" && <Settings />}
          {view === "tax" && <TaxPanel />}
          {view === "scenarios" && <ScenarioPanel />}
          <footer className="terminal-footer">
            <span>Не є інвестиційною, податковою чи юридичною порадою.</span>
            <span className="hidden sm:inline">YAHOO FINANCE · NBU · XNYS</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
