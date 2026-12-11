"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Activity } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";

import { InlineError } from "@/components/common";
import { Button, Field, Input } from "@/components/ui/primitives";
import { API_URL, api } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const search = useSearchParams();
  const queryClient = useQueryClient();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<unknown>(null);
  const [busy, setBusy] = React.useState(false);

  // Only same-site paths are accepted as a return target.
  const requested = search.get("next") ?? "/";
  const next = requested.startsWith("/") && !requested.startsWith("//") ? requested : "/";

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/auth/login", { body: { email, password } });
      queryClient.clear();
      router.replace(next);
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <Field label="Email">
        <Input type="email" autoComplete="username" required autoFocus value={email} onChange={(event) => setEmail(event.target.value)} />
      </Field>
      <Field label="Password">
        <Input type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} />
      </Field>
      <InlineError error={error} />
      <Button type="submit" variant="primary" loading={busy} className="mt-1">
        Sign in
      </Button>
    </form>
  );
}

export default function LoginPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-surface px-4">
      <div className="w-full max-w-sm rounded-lg border border-border bg-background p-6">
        <div className="mb-5 flex items-center gap-2">
          <Activity className="size-5 text-accent" />
          <h1 className="text-base font-semibold tracking-tight">RL Gym Platform</h1>
        </div>
        <React.Suspense fallback={null}>
          <LoginForm />
        </React.Suspense>
        <p className="mt-4 text-xs text-subtle">
          Accounts are created by an administrator. The first administrator is set with <code className="font-mono">RLGYM_ADMIN_EMAIL</code> /{" "}
          <code className="font-mono">RLGYM_ADMIN_PASSWORD</code> or the <code className="font-mono">create-admin</code> command.
        </p>
        <p className="mt-2 font-mono text-[11px] text-subtle">API: {API_URL}</p>
      </div>
    </div>
  );
}
