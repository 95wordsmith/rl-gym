"use client";

import * as React from "react";

import { Input } from "./ui/primitives";

const parse = (text: string) => text.split(",").map((item) => item.trim()).filter(Boolean);

/** A list typed as "a, b, c". It keeps the text as typed, so a comma or space does not vanish under the cursor. */
export function ListInput({ value, onChange, ...props }: { value: string[]; onChange: (value: string[]) => void } & Omit<React.ComponentProps<typeof Input>, "value" | "onChange">) {
  const incoming = value.join(", ");
  const [state, setState] = React.useState({ text: incoming, known: incoming });
  // Replaced from outside: follow it.
  if (incoming !== state.known) setState({ text: incoming, known: incoming });
  return (
    <Input
      {...props}
      value={state.text}
      onChange={(event) => {
        const items = parse(event.target.value);
        setState({ text: event.target.value, known: items.join(", ") });
        onChange(items);
      }}
    />
  );
}
