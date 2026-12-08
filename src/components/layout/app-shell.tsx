import { useEffect, useState, type ReactNode } from "react";
import {
  BarChart3,
  BookOpen,
  Boxes,
  LayoutDashboard,
  LineChart,
  Menu,
  ShieldAlert,
} from "lucide-react";

import { BackendStatusBadge } from "@/components/backend-status-badge";
import { Badge } from "@/components/ui/badge";
import { useBackendStatus } from "@/hooks/use-backend-status";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Meta } from "@/components/ui/typography";
import { cn } from "@/lib/utils";
import { demoAllocation } from "@/lib/demo-fixtures";

export const NAV_ITEMS = [
  { id: "overview", label: "Огляд портфеля", icon: LayoutDashboard },
  { id: "backtest", label: "Історичний бектест", icon: LineChart },
  { id: "history", label: "Історична аналітика", icon: LineChart },
  { id: "stress", label: "Стрес-тестування", icon: ShieldAlert },
  { id: "assets", label: "Універсум активів", icon: Boxes },
  { id: "methodology", label: "Методологія", icon: BookOpen },
] as const;

type NavId = (typeof NAV_ITEMS)[number]["id"];

function useActiveSection(): NavId {
  const [active, setActive] = useState<NavId>("overview");
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting);
        const first = visible[0];
        if (first) setActive(first.target.id as NavId);
      },
      { rootMargin: "-20% 0px -70% 0px" },
    );
    for (const item of NAV_ITEMS) {
      const el = document.getElementById(item.id);
      if (el) observer.observe(el);
    }
    return () => observer.disconnect();
  }, []);
  return active;
}

function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex size-8 shrink-0 items-center justify-center rounded-md bg-selected text-selected-foreground">
        <BarChart3 className="size-4" aria-hidden />
      </div>
      <div className="min-w-0">
        <p className="truncate text-card-title text-foreground">Portfolio Lab</p>
        <Meta>USD · UAH · стрес-тести</Meta>
      </div>
    </div>
  );
}

function NavList({ active, onNavigate }: { active: NavId; onNavigate?: () => void }) {
  return (
    <nav aria-label="Робочий простір" className="flex flex-col gap-0.5">
      <Meta className="mb-1 px-2">Робочий простір</Meta>
      {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
        <a
          key={id}
          href={`#${id}`}
          onClick={onNavigate}
          aria-current={active === id ? "location" : undefined}
          className={cn(
            "flex items-center gap-2.5 rounded-md px-2 py-1.5 text-body text-text-secondary transition-colors hover:bg-hover hover:text-foreground",
            active === id && "bg-selected text-selected-foreground",
          )}
        >
          <Icon className="size-4 shrink-0" aria-hidden />
          {label}
        </a>
      ))}
    </nav>
  );
}

function AssetList() {
  return (
    <div className="flex flex-col gap-1">
      <Meta className="mb-1 px-2">Універсум активів</Meta>
      {demoAllocation.map((a) => (
        <div key={a.symbol} className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 px-2 py-1">
          <span className="truncate text-caption text-muted-foreground">{a.name}</span>
          <span className="font-mono text-caption text-foreground">{a.symbol}</span>
        </div>
      ))}
    </div>
  );
}

function SidebarBody({ active, onNavigate }: { active: NavId; onNavigate?: () => void }) {
  return (
    <div className="flex flex-col gap-6">
      <NavList active={active} {...(onNavigate ? { onNavigate } : {})} />
      <AssetList />
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const active = useActiveSection();
  const [open, setOpen] = useState(false);
  const backend = useBackendStatus();
  const activeLabel = NAV_ITEMS.find((i) => i.id === active)?.label ?? "";

  return (
    <div className="min-h-screen bg-background text-foreground">
      <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col gap-6 overflow-y-auto border-r border-sidebar-border bg-sidebar p-4 lg:flex">
        <Brand />
        <SidebarBody active={active} />
        <div className="mt-auto rounded-md border border-border-subtle p-3">
          <Meta>Освітній прототип</Meta>
          <p className="mt-1 text-caption text-muted-foreground">Не є інвестиційною порадою.</p>
        </div>
      </aside>

      <div className="lg:pl-60">
        <header className="sticky top-0 z-20 border-b border-border bg-background/90 backdrop-blur">
          <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-4 py-2.5 sm:px-6">
            <div className="flex min-w-0 items-center gap-2">
              <Sheet open={open} onOpenChange={setOpen}>
                <SheetTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="shrink-0 lg:hidden"
                    aria-label="Відкрити навігацію"
                  >
                    <Menu className="size-4" />
                  </Button>
                </SheetTrigger>
                <SheetContent side="left" className="w-72 overflow-y-auto">
                  <SheetHeader>
                    <SheetTitle className="sr-only">Навігація</SheetTitle>
                    <Brand />
                  </SheetHeader>
                  <div className="mt-6">
                    <SidebarBody active={active} onNavigate={() => setOpen(false)} />
                  </div>
                </SheetContent>
              </Sheet>
              <div className="min-w-0">
                <Meta className="block truncate">Робочий простір / Портфель</Meta>
                <p className="truncate text-card-title text-foreground">{activeLabel}</p>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <Badge variant="warning" className="hidden sm:inline-flex">
                Демо-режим
              </Badge>
              <BackendStatusBadge connection={backend} />
            </div>
          </div>
        </header>
        <main className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-6 sm:px-6">{children}</main>
        <footer className="mx-auto max-w-6xl border-t border-border-subtle px-4 py-6 sm:px-6">
          <p className="text-caption text-muted-foreground">
            Освітній інструмент моделювання. Не є інвестиційною, податковою чи юридичною порадою.
          </p>
        </footer>
      </div>
    </div>
  );
}
