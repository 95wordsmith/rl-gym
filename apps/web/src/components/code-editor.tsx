"use client";

import { loader, type OnMount } from "@monaco-editor/react";
import dynamic from "next/dynamic";
import { useTheme } from "next-themes";
import * as React from "react";

import { cn } from "@/lib/utils";

// Monaco is served from this application (see scripts/copy-monaco.mjs), never from a CDN.
loader.config({ paths: { vs: "/monaco/vs" } });

const Monaco = dynamic(() => import("@monaco-editor/react").then((module) => module.default), {
  ssr: false,
  loading: () => <div className="flex h-full items-center justify-center text-xs text-muted">Loading editor…</div>,
});

export interface CodeEditorProps {
  value: string;
  onChange?: (value: string) => void;
  language?: "json" | "sql" | "python" | "markdown" | "plaintext";
  height?: number | string;
  readOnly?: boolean;
  className?: string;
  /** Called with Ctrl/Cmd+Enter (run query, submit…). */
  onSubmit?: () => void;
  ariaLabel?: string;
  wrap?: boolean;
  /** JSON only: the schema the text should follow. Mistakes are underlined; hovering a key explains it. */
  schema?: object;
}

const schemas = new Map<string, object>();

function registerSchema(monaco: any, uri: string, schema: object) {
  // The namespace moved between Monaco versions; without it the editor still works, only without hints.
  const defaults = monaco.json?.jsonDefaults ?? monaco.languages?.json?.jsonDefaults;
  if (!defaults) return;
  schemas.set(uri, schema);
  for (const known of schemas.keys()) if (known !== uri && !monaco.editor.getModel(monaco.Uri.parse(known))) schemas.delete(known);
  defaults.setDiagnosticsOptions({
    validate: true,
    allowComments: false,
    enableSchemaRequest: false,
    schemas: [...schemas].map(([file, document]) => ({ uri: `${file}#schema`, fileMatch: [file], schema: document })),
  });
}

export function CodeEditor({ value, onChange, language = "plaintext", height = 200, readOnly, className, onSubmit, ariaLabel, wrap = true, schema }: CodeEditorProps) {
  const { resolvedTheme } = useTheme();
  const uri = `inmemory://rlgym/${React.useId().replace(/[^A-Za-z0-9]/g, "")}.json`;
  const submit = React.useRef(onSubmit);
  React.useEffect(() => {
    submit.current = onSubmit;
  });

  const handleMount: OnMount = (editor, monaco) => {
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => submit.current?.());
    if (schema) registerSchema(monaco, uri, schema);
  };

  return (
    <div className={cn("overflow-hidden rounded-md border border-border", className)} style={{ height }}>
      <Monaco
        path={schema ? uri : undefined}
        value={value}
        language={language}
        theme={resolvedTheme === "dark" ? "vs-dark" : "light"}
        onChange={(next) => onChange?.(next ?? "")}
        onMount={handleMount}
        options={{
          readOnly,
          minimap: { enabled: false },
          fontSize: 12.5,
          lineNumbers: language === "plaintext" || language === "markdown" ? "off" : "on",
          lineNumbersMinChars: 3,
          folding: language === "json",
          scrollBeyondLastLine: false,
          wordWrap: wrap ? "on" : "off",
          tabSize: 2,
          automaticLayout: true,
          renderLineHighlight: "none",
          overviewRulerLanes: 0,
          padding: { top: 8, bottom: 8 },
          scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
          ariaLabel,
          contextmenu: false,
        }}
      />
    </div>
  );
}

/** JSON editor that reports parse errors and hands back the parsed value. */
export function JsonEditor({ value, onChange, height = 180, ariaLabel, schema }: { value: unknown; onChange: (value: any) => void; height?: number; ariaLabel?: string; schema?: object }) {
  const [text, setText] = React.useState(() => JSON.stringify(value ?? null, null, 2));
  const [error, setError] = React.useState<string | null>(null);
  const lastEmitted = React.useRef(text);

  // Follow external changes (e.g. "load from recording") without fighting the user's typing.
  React.useEffect(() => {
    const incoming = JSON.stringify(value ?? null, null, 2);
    let current: string | undefined;
    try {
      current = JSON.stringify(JSON.parse(lastEmitted.current), null, 2);
    } catch {
      current = undefined;
    }
    if (incoming !== current) {
      setText(incoming);
      lastEmitted.current = incoming;
      setError(null);
    }
  }, [value]);

  return (
    <div>
      <CodeEditor
        language="json"
        height={height}
        value={text}
        ariaLabel={ariaLabel}
        schema={schema}
        onChange={(next) => {
          setText(next);
          try {
            const parsed = JSON.parse(next);
            lastEmitted.current = next;
            setError(null);
            onChange(parsed);
          } catch (parseError) {
            setError(parseError instanceof Error ? parseError.message : "Invalid JSON");
          }
        }}
      />
      {error && <p className="mt-1 text-xs text-danger">Not valid JSON yet: {error}</p>}
    </div>
  );
}
