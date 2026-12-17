"use client";

import { useParams } from "next/navigation";

import { ChatSessionList } from "@/components/chat-sessions";

/** The list of sessions stays where it is while the session beside it changes. */
export default function ChatLayout({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id?: string }>();
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[250px_minmax(0,1fr)]">
      <aside className="min-w-0 lg:sticky lg:top-4 lg:self-start">
        <ChatSessionList currentId={id} />
      </aside>
      <div className="min-w-0">{children}</div>
    </div>
  );
}
