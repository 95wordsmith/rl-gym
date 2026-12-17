import { describe, expect, it } from "vitest";

import { dependants, linkGenerated, moved, rearrange, referencedSteps, setupKey, type SolutionStep } from "./solution";

const steps: SolutionStep[] = [
  { tool_name: "get_ticket", arguments: { ticket_id: "T-1" } },
  { tool_name: "create_ticket", arguments: { subject: "Refund" } },
  { tool_name: "add_note", arguments: { ticket_id: "${steps.1.data.id}", body: "From ${steps.0.data.subject} (${steps.1.data.id})" } },
];

describe("references between steps", () => {
  it("finds which steps depend on which", () => {
    expect(referencedSteps(steps[2].arguments)).toEqual([0, 1]);
    expect(dependants(steps, 1)).toEqual([2]);
    expect(dependants(steps, 2)).toEqual([]);
  });

  it("keeps pointing at the same step when steps move or go", () => {
    const swapped = rearrange(steps, moved(3, 0, 1))!;
    expect(swapped.map((step) => step.tool_name)).toEqual(["create_ticket", "get_ticket", "add_note"]);
    expect(swapped[2].arguments).toEqual({ ticket_id: "${steps.0.data.id}", body: "From ${steps.1.data.subject} (${steps.0.data.id})" });
    expect(steps[2].arguments.ticket_id).toBe("${steps.1.data.id}"); // the original is untouched
  });

  it("refuses an order in which a step would use a result that is not there yet", () => {
    expect(rearrange(steps, moved(3, 2, 1))).toBeNull();
    expect(rearrange(steps, [0, 2])).toBeNull();
    expect(rearrange(steps, [0, 1])).toHaveLength(2);
  });
});

describe("linkGenerated", () => {
  const created = { step: { tool_name: "create_ticket", arguments: { customer_id: "C-77", subject: "Refund" } }, changesData: true, result: { ok: true, data: { ticket: { id: "T-9001", number: 9001, customer_id: "C-77", created_at: "2026-01-01T00:00:00Z" } } } };

  it("turns a generated id into a reference", () => {
    const linked = linkGenerated({ ticket_id: "T-9001", tags: ["vip", "T-9001"] }, [created]);
    expect(linked.arguments).toEqual({ ticket_id: "${steps.0.data.ticket.id}", tags: ["vip", "${steps.0.data.ticket.id}"] });
    expect(linked.links).toEqual(["ticket_id", "tags"]);
  });

  it("leaves alone what was known before, what only looked the record up, and plain values", () => {
    expect(linkGenerated({ customer_id: "C-77" }, [created]).links).toEqual([]);
    expect(linkGenerated({ ticket_id: "T-9001" }, [{ ...created, changesData: false }]).links).toEqual([]);
    expect(linkGenerated({ since: "2026-01-01T00:00:00Z", quantity: 9001 }, [created]).links).toEqual([]);
  });

  it("links numeric ids only between fields that are ids", () => {
    const order = { step: { tool_name: "create_order", arguments: {} }, changesData: true, result: { ok: true, data: { id: 412, total: 3 } } };
    expect(linkGenerated({ order_id: 412, quantity: 3 }, [order]).arguments).toEqual({ order_id: "${steps.0.data.id}", quantity: 3 });
  });

  it("does not treat a value an earlier look-up showed as generated", () => {
    const lookup = { step: { tool_name: "get", arguments: {} }, changesData: false, result: { ok: true, data: { id: "T-9001" } } };
    expect(linkGenerated({ ticket_id: "T-9001" }, [lookup, created]).links).toEqual([]);
  });
});

describe("setupKey", () => {
  it("changes with the starting database, not with the prompt", () => {
    const task = { gym: { id: "crm", version: null }, initial_state: { type: "gym_default" }, episode: { seed: 0 }, tool_policy: { allow_writes: true }, user_prompt: "a" };
    expect(setupKey({ ...task, user_prompt: "b" })).toBe(setupKey(task));
    expect(setupKey({ ...task, initial_state: { type: "seed_database", seed_id: "small" } })).not.toBe(setupKey(task));
  });
});
