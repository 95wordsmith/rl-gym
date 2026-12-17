"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Loader2, Plus, Search } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { api } from "@/lib/api";
import type { ChatSummary } from "@/lib/chat";
import { useCan, useDebounced } from "@/lib/hooks";
import { cn, relativeTime } from "@/lib/utils";

import { Empty, ErrorState, Loading } from "./common";
import { Button, Card, Checkbox, Input } from "./ui/primitives";

/** Every session at a glance; one click switches. It stays in place while the session beside it changes. */
export function ChatSessionList({ currentId }: { currentId?: string }) {
  const can = useCan();
  const [everyone, setEveryone] = React.useState(false);
  const [search, setSearch] = React.useState("");
  // Beside an open session the list takes a lot of room on a phone: there it opens on demand.
  const [unfolded, setUnfolded] = React.useState(false);
  const q = useDebounced(search);
  // Viewers have no sessions of their own.
  const mine = can.write && !everyone;
  const sessions = useQuery<{ items: ChatSummary[] }>({
    queryKey: ["chats", mine, q],
    queryFn: () => api("/chat/sessions", { params: { mine, q } }),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => (query.state.data?.items.some((item) => item.status !== "idle") ? 3000 : 30_000),
  });
  const items = sessions.data?.items ?? [];

  return (
    <Card className="flex flex-col lg:max-h-[calc(100dvh-5.5rem)]" data-testid="chat-sessions">
      <div className="flex items-center gap-2 p-2">
        {can.write && (
          <Button asChild size="sm" variant="primary" className="flex-1">
            <Link href="/chat">
              <Plus /> New session
            </Link>
          </Button>
        )}
        {currentId && (
          <Button size="sm" className="flex-1 lg:hidden" aria-expanded={unfolded} onClick={() => setUnfolded(!unfolded)}>
            {unfolded ? "Hide sessions" : "Switch session"}
          </Button>
        )}
      </div>
      <div className={cn("min-h-0 flex-1 flex-col", currentId && !unfolded ? "hidden lg:flex" : "flex")}>
        <div className="flex flex-col gap-1.5 border-b border-border px-2 pb-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2 top-2 size-3.5 text-subtle" />
            <Input aria-label="Search sessions" className="h-7 pl-7 text-xs" placeholder="Search by name or gym" value={search} onChange={(event) => setSearch(event.target.value)} />
          </div>
          {can.write && <Checkbox checked={everyone} onChange={setEveryone} label={<span className="text-xs text-muted">Show everyone&apos;s sessions</span>} />}
        </div>
        <nav aria-label="Chat sessions" className="scroll-thin min-h-0 flex-1 overflow-y-auto p-1">
          {sessions.error ? (
            <ErrorState error={sessions.error} onRetry={() => sessions.refetch()} className="py-6" />
          ) : !sessions.data ? (
            <Loading className="py-6" />
          ) : items.length === 0 ? (
            <Empty className="py-6" title={q ? "No session matches" : "No sessions yet"} description={q || !can.write ? undefined : "Create the first one on the right."} />
          ) : (
            <ul className="flex flex-col gap-px">
              {items.map((item) => (
                <li key={item.id}>
                  <Link
                    href={`/chat/${item.id}`}
                    aria-current={item.id === currentId ? "page" : undefined}
                    onClick={() => setUnfolded(false)}
                    className={cn("flex flex-col gap-0.5 rounded-md px-2 py-1.5 hover:bg-surface-2", item.id === currentId && "bg-surface-2")}
                  >
                    <span className="flex items-center gap-1.5">
                      <span className={cn("min-w-0 flex-1 truncate text-[13px]", item.id === currentId && "font-medium")}>{item.name || "Untitled session"}</span>
                      {item.status !== "idle" && <Loader2 className="size-3 shrink-0 animate-spin text-info" aria-label="answering" />}
                    </span>
                    <span className="flex items-center gap-1.5 text-[11px] text-subtle">
                      <span className="min-w-0 flex-1 truncate">
                        {item.gym_name} · {item.model_name ?? "model deleted"}
                        {!mine && item.created_by_name && ` · ${item.created_by_name}`}
                      </span>
                      <span className="shrink-0">{relativeTime(item.last_message_at ?? item.created_at)}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </nav>
      </div>
    </Card>
  );
}
