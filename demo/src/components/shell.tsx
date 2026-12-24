"use client";

import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  Boxes,
  Database,
  ExternalLink,
  GitFork,
  LayoutDashboard,
  ListChecks,
  Menu,
  MessagesSquare,
  Moon,
  Rocket,
  Sun,
  Wrench,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import * as React from "react";

import { GITHUB_URL } from "@/lib/demo-data";
import { helpFor } from "@/lib/help";
import { cn } from "@/lib/utils";

import { Tooltip } from "./ui/overlay";
import { Badge, Button } from "./ui/primitives";

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard, exact: true },
  { href: "/gyms", label: "Gyms", icon: Boxes },
  { href: "/databases", label: "Databases", icon: Database },
  { href: "/tools", label: "Tools", icon: Wrench },
  { href: "/models", label: "Models", icon: Bot },
  { href: "/chat", label: "Chat", icon: MessagesSquare },
  { href: "/tasks", label: "Tasks", icon: ListChecks },
  { href: "/analytics", label: "Rollouts & Analytics", icon: BarChart3 },
  { href: "/handbook", label: "Handbook", icon: BookOpen },
  { href: "/get-started", label: "Run it yourself", icon: Rocket },
];

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-12 items-center gap-2 px-4">
        <Activity className="size-4 text-accent" />
        <span className="text-[13px] font-semibold tracking-tight">RL Gym Platform</span>
        <Badge tone="violet" className="ml-auto">demo</Badge>
      </div>
      <nav aria-label="Main" className="flex-1 space-y-0.5 px-2 py-1">
        {NAV.map((item) => {
          const path = pathname.replace(/\/$/, "") || "/";
          const active = item.exact ? path === item.href : path === item.href || path.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={cn("flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] text-muted transition-colors hover:bg-surface-2 hover:text-foreground", active && "bg-surface-2 font-medium text-foreground")}
            >
              <item.icon className="size-4 shrink-0" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="flex flex-col gap-1.5 px-3 pb-3 text-xs text-muted">
        <div className="flex items-center gap-2">
          <span className="size-1.5 rounded-full bg-success" />
          Browser-only demo
          <span className="ml-auto text-subtle">no server</span>
        </div>
        <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1.5 rounded-md border border-border px-2 py-1.5 text-foreground hover:bg-surface-2">
          <GitFork className="size-3.5" /> Source &amp; full setup <ExternalLink className="ml-auto size-3 text-subtle" />
        </a>
      </div>
    </div>
  );
}

function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = React.useSyncExternalStore(
    () => () => undefined,
    () => true,
    () => false,
  );
  const dark = mounted && resolvedTheme === "dark";
  return (
    <Button variant="ghost" size="icon" aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} onClick={() => setTheme(dark ? "light" : "dark")}>
      {dark ? <Sun /> : <Moon />}
    </Button>
  );
}

function HelpLink() {
  const pathname = usePathname();
  if (pathname.startsWith("/handbook")) return null;
  return (
    <Tooltip content="What is this page? Opens the handbook chapter about it.">
      <Button asChild variant="ghost" size="icon">
        <Link href={helpFor(pathname.replace(/\/$/, "") || "/")} aria-label="Help for this page">
          <BookOpen />
        </Link>
      </Button>
    </Tooltip>
  );
}

function DemoBanner() {
  const [hidden, setHidden] = React.useState(false);
  if (hidden) return null;
  return (
    <div className="flex items-center gap-2 border-b border-violet/30 bg-violet-soft px-3 py-1.5 text-xs text-violet">
      <span className="min-w-0 flex-1">
        <strong className="font-semibold">Interactive demo.</strong> Everything runs in your browser: the gyms&apos; real seed databases, tool results and evaluations
        recorded from the real platform, and scripted chats. Live models, rollouts and uploads need the full app —{" "}
        <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" className="font-medium underline underline-offset-2">
          see the GitHub repository for the local setup
        </a>
        .
      </span>
      <Button variant="ghost" size="icon" className="size-6 text-violet" aria-label="Hide this notice" onClick={() => setHidden(true)}>
        <X />
      </Button>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [menuOpen, setMenuOpen] = React.useState(false);
  return (
    <div className="flex h-screen overflow-hidden">
      <aside className="hidden w-56 shrink-0 border-r border-border bg-surface md:block">
        <Sidebar />
      </aside>
      {menuOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMenuOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-60 border-r border-border bg-surface">
            <Sidebar onNavigate={() => setMenuOpen(false)} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <DemoBanner />
        <header className="flex h-12 shrink-0 items-center gap-2 border-b border-border px-3">
          <Button variant="ghost" size="icon" className="md:hidden" aria-label={menuOpen ? "Close menu" : "Open menu"} onClick={() => setMenuOpen(!menuOpen)}>
            {menuOpen ? <X /> : <Menu />}
          </Button>
          <div className="flex-1" />
          <HelpLink />
          <ThemeToggle />
          <Button asChild size="sm" variant="secondary">
            <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer">
              <GitFork /> <span className="hidden sm:inline">GitHub</span>
            </a>
          </Button>
          <div className="flex items-center gap-2 pl-1 text-xs text-muted">
            <span className="flex size-5 items-center justify-center rounded-full bg-accent-soft text-[10px] font-semibold uppercase text-accent">G</span>
            <span className="hidden sm:inline">Guest</span>
          </div>
        </header>
        <main className="scroll-thin min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-[1400px] px-4 py-4 lg:px-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
