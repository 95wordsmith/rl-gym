"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  Boxes,
  Database,
  FlaskConical,
  FolderKanban,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  MessagesSquare,
  Moon,
  Play,
  Settings,
  PenLine,
  Sun,
  Wrench,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import * as React from "react";

import { api } from "@/lib/api";
import { helpFor } from "@/lib/help";
import { useCan, useMe } from "@/lib/hooks";
import { cn } from "@/lib/utils";

import { ErrorState, Loading } from "./common";
import { Dropdown, DropdownContent, DropdownItem, DropdownLabel, DropdownSeparator, DropdownTrigger, Tooltip } from "./ui/overlay";
import { Badge, Button } from "./ui/primitives";

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard, exact: true },
  { href: "/gyms", label: "Gyms", icon: Boxes },
  { href: "/databases", label: "Databases", icon: Database },
  { href: "/tools", label: "Tools", icon: Wrench },
  { href: "/models", label: "Models", icon: Bot },
  { href: "/chat", label: "Chat", icon: MessagesSquare },
  { href: "/tasks", label: "Tasks", icon: ListChecks },
  { href: "/sft", label: "SFT", icon: PenLine },
  { href: "/runs", label: "Runs", icon: Play },
  { href: "/batches", label: "Rollouts & Benchmarks", icon: FlaskConical },
  { href: "/projects", label: "Projects", icon: FolderKanban },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/handbook", label: "Handbook", icon: BookOpen },
  { href: "/settings", label: "Settings", icon: Settings },
];

/** What an account without the right to read the platform is shown: training data, the handbook and its own account. */
const OPEN_TO_ALL = ["/sft", "/handbook", "/settings"];

function openToAll(pathname: string) {
  return OPEN_TO_ALL.some((href) => pathname === href || pathname.startsWith(`${href}/`));
}

function SystemStatus() {
  const can = useCan();
  const { data } = useQuery({ queryKey: ["system-status"], queryFn: () => api("/system/status"), refetchInterval: 30_000, enabled: can.read });
  if (!data) return null;
  const items: Array<{ label: string; ok: boolean | null; detail: string }> = [
    { label: "Workers", ok: data.queue.workers_alive, detail: data.queue.workers_alive ? `Worker online (${data.queue.backend} queue, ${data.queue.worker_concurrency} concurrent runs)` : "No worker is running: queued runs will not start." },
    { label: "Sandbox", ok: data.sandbox.available, detail: data.sandbox.available ? "Sandbox available for uploaded gyms and Python verifiers." : data.sandbox.detail || "Sandbox unavailable." },
  ];
  return (
    <div className="flex flex-col gap-1 px-3 pb-2">
      {items.map((item) => (
        <Tooltip key={item.label} content={item.detail}>
          <div className="flex items-center gap-2 text-xs text-muted">
            <span className={cn("size-1.5 rounded-full", item.ok ? "bg-success" : item.ok === false ? "bg-warning" : "bg-subtle")} />
            {item.label}
            <span className="ml-auto text-subtle">{item.ok ? "online" : item.ok === false ? "offline" : "unknown"}</span>
          </div>
        </Tooltip>
      ))}
      {data.database.development_fallback && <Badge tone="warning">SQLite dev database</Badge>}
    </div>
  );
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const can = useCan();
  const items = can.read ? NAV : NAV.filter((item) => OPEN_TO_ALL.includes(item.href));
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-12 items-center gap-2 px-4">
        <Activity className="size-4 text-accent" />
        <span className="text-[13px] font-semibold tracking-tight">RL Gym Platform</span>
      </div>
      <nav aria-label="Main" className="flex-1 space-y-0.5 px-2 py-1">
        {items.map((item) => {
          const active = item.exact ? pathname === item.href : pathname === item.href || pathname.startsWith(`${item.href}/`);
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
      <SystemStatus />
    </div>
  );
}

function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  // False during server rendering and hydration, true afterwards (the theme is only known in the browser).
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

/** Opens the chapter about this page. In a new tab, so that a half-filled form stays as it is. */
function HelpLink() {
  const pathname = usePathname();
  if (pathname.startsWith("/handbook")) return null;
  return (
    <Tooltip content="What is this page? Opens the handbook in a new tab.">
      <Button asChild variant="ghost" size="icon">
        <a href={helpFor(pathname)} target="_blank" rel="noopener" aria-label="Help for this page">
          <BookOpen />
        </a>
      </Button>
    </Tooltip>
  );
}

function Redirect({ to }: { to: string }) {
  const router = useRouter();
  React.useEffect(() => router.replace(to), [router, to]);
  return <Loading label="Opening your trajectories…" />;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const me = useMe();
  const [menuOpen, setMenuOpen] = React.useState(false);

  const toLogin = React.useCallback(() => {
    const next = pathname && pathname !== "/" ? `?next=${encodeURIComponent(pathname)}` : "";
    router.replace(`/login${next}`);
  }, [router, pathname]);

  React.useEffect(() => {
    const handler = () => {
      queryClient.clear();
      toLogin();
    };
    window.addEventListener("rlgym:unauthenticated", handler);
    return () => window.removeEventListener("rlgym:unauthenticated", handler);
  }, [queryClient, toLogin]);

  if (me.isPending) return <Loading className="h-screen" label="Loading workspace…" />;
  if (me.error || !me.data) {
    const status = (me.error as any)?.status;
    if (status === 401) return <Loading className="h-screen" label="Redirecting to sign in…" />;
    return <ErrorState className="h-screen" error={me.error} onRetry={() => me.refetch()} />;
  }
  const user = me.data.user;
  // An annotator writes training data and has no business with the rest: they land on the SFT pages.
  const elsewhere = !me.data.capabilities.includes("read") && !openToAll(pathname);

  const signOut = async () => {
    await api("/auth/logout", { method: "POST" }).catch(() => undefined);
    queryClient.clear();
    router.replace("/login");
  };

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
        <header className="flex h-12 shrink-0 items-center gap-2 border-b border-border px-3">
          <Button variant="ghost" size="icon" className="md:hidden" aria-label={menuOpen ? "Close menu" : "Open menu"} onClick={() => setMenuOpen(!menuOpen)}>
            {menuOpen ? <X /> : <Menu />}
          </Button>
          <div className="flex-1" />
          <HelpLink />
          <ThemeToggle />
          <Dropdown>
            <DropdownTrigger asChild>
              <Button variant="ghost" size="sm" className="gap-2">
                <span className="flex size-5 items-center justify-center rounded-full bg-accent-soft text-[10px] font-semibold uppercase text-accent">{(user.name || user.email).slice(0, 1)}</span>
                <span className="hidden max-w-40 truncate sm:inline">{user.name || user.email}</span>
              </Button>
            </DropdownTrigger>
            <DropdownContent>
              <DropdownLabel>{user.email}</DropdownLabel>
              <div className="px-2 pb-1 text-xs text-muted">Role: {user.role}</div>
              <DropdownSeparator />
              <DropdownItem onSelect={() => router.push("/settings")}>
                <Settings /> Settings
              </DropdownItem>
              <DropdownItem onSelect={signOut}>
                <LogOut /> Sign out
              </DropdownItem>
            </DropdownContent>
          </Dropdown>
        </header>
        <main className="scroll-thin min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-[1400px] px-4 py-4 lg:px-6">{elsewhere ? <Redirect to="/sft/authoring" /> : children}</div>
        </main>
      </div>
    </div>
  );
}
