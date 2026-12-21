"use client";

import * as React from "react";

import { Select } from "@/components/ui/primitives";
import { useCatalog } from "@/lib/demo-data";

export function GymPicker({ value, onChange, className }: { value: string; onChange: (id: string) => void; className?: string }) {
  const catalog = useCatalog();
  return (
    <Select aria-label="Gym" className={className} value={value} onChange={(e) => onChange(e.target.value)}>
      {(catalog.data?.gyms ?? []).map((g) => (
        <option key={g.id} value={g.id}>
          {g.name}
        </option>
      ))}
    </Select>
  );
}

const URL_EVENT = "demo:url";

function subscribe(callback: () => void) {
  window.addEventListener("popstate", callback);
  window.addEventListener(URL_EVENT, callback);
  return () => {
    window.removeEventListener("popstate", callback);
    window.removeEventListener(URL_EVENT, callback);
  };
}

/** Read and write a search parameter without a server (static export). */
export function useQueryParam(name: string, fallback: string): [string, (value: string) => void] {
  const value = React.useSyncExternalStore(
    subscribe,
    () => new URLSearchParams(window.location.search).get(name) ?? fallback,
    () => fallback,
  );
  const update = React.useCallback(
    (next: string) => {
      const url = new URL(window.location.href);
      url.searchParams.set(name, next);
      window.history.replaceState(null, "", url.toString());
      window.dispatchEvent(new Event(URL_EVENT));
    },
    [name],
  );
  return [value, update];
}
