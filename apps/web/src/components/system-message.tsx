"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil, RotateCcw } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { api, errorMessage } from "@/lib/api";
import { useCan } from "@/lib/hooks";
import { dateTime } from "@/lib/utils";

import { CodeEditor } from "./code-editor";
import { Markdown } from "./markdown";
import { Badge, Button, Card, CardBody, CardHeader } from "./ui/primitives";

/** What `GET /gyms/{id}` returns as `system_message`. */
export interface GymSystemMessage {
  content: string;
  /** Written by the gym's author, changed on this platform, or built from the gym's description. */
  source: "gym" | "platform" | "general";
  gym_default: string;
  updated_at: string | null;
}

/**
 * The system message of a task or a chat. It starts as the gym's default; the badge says whether it still is, and
 * one click brings the default back.
 */
export function SystemMessageEditor({ value, onChange, gymName, gymDefault, height = 260 }: { value: string; onChange: (value: string) => void; gymName?: string; gymDefault?: string; height?: number }) {
  const isDefault = !!gymDefault && value.trim() === gymDefault.trim();
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
        {!gymDefault ? (
          <span>Choose a gym and its default system message is filled in here.</span>
        ) : isDefault ? (
          <>
            <Badge tone="success">gym default</Badge>
            <span>The default of {gymName}. Edit it freely: this changes only this text, not the gym.</span>
          </>
        ) : (
          <>
            <Badge tone="info">{value.trim() ? "edited" : "empty"}</Badge>
            <span>Differs from the default of {gymName}.</span>
            <Button size="sm" variant="ghost" onClick={() => onChange(gymDefault)}>
              <RotateCcw /> Use the gym&apos;s default
            </Button>
          </>
        )}
      </div>
      <CodeEditor language="markdown" height={height} value={value} onChange={onChange} ariaLabel="System message" />
    </div>
  );
}

/** The gym page: read, change and restore the message that new tasks and chats start from. */
export function GymSystemMessageCard({ gymId, message }: { gymId: string; message: GymSystemMessage }) {
  const can = useCan();
  const queryClient = useQueryClient();
  const [draft, setDraft] = React.useState<string | null>(null);
  const save = useMutation({
    mutationFn: (content: string | null) => api(`/gyms/${gymId}/system-message`, { method: "PUT", body: { content } }),
    onSuccess: (_, content) => {
      setDraft(null);
      queryClient.invalidateQueries({ queryKey: ["gym", gymId] });
      toast.success(content === null ? "Restored the text that comes with the gym" : "Default system message saved");
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  return (
    <Card data-testid="gym-system-message">
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            Default system message
            {message.source === "platform" && <Badge tone="info">changed here{message.updated_at ? ` · ${dateTime(message.updated_at)}` : ""}</Badge>}
            {message.source === "general" && <Badge tone="neutral">general text</Badge>}
          </span>
        }
        description="New tasks and chats in this gym start with this text. Existing ones keep the text they were saved with."
        actions={
          can.write &&
          draft === null && (
            <>
              {message.source === "platform" && (
                <Button size="sm" variant="ghost" loading={save.isPending} onClick={() => save.mutate(null)}>
                  <RotateCcw /> Restore the original
                </Button>
              )}
              <Button size="sm" onClick={() => setDraft(message.content)}>
                <Pencil /> Edit
              </Button>
            </>
          )
        }
      />
      <CardBody>
        {draft === null ? (
          <Markdown source={message.content} />
        ) : (
          <div className="flex flex-col gap-2">
            <CodeEditor language="markdown" height={300} value={draft} onChange={setDraft} ariaLabel="Default system message" />
            <div className="flex justify-end gap-2">
              <Button size="sm" variant="ghost" onClick={() => setDraft(null)}>
                Cancel
              </Button>
              <Button size="sm" variant="primary" loading={save.isPending} disabled={!draft.trim()} onClick={() => save.mutate(draft)}>
                Save as default
              </Button>
            </div>
          </div>
        )}
      </CardBody>
    </Card>
  );
}
