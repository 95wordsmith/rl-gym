import { describe, expect, it } from "vitest";

import { argumentProblems, estimateToolTokens, schemaRows, schemaRules, typeName } from "./schema";

const schema = {
  type: "object",
  properties: {
    ticket_id: { type: "string", description: "The ticket.", pattern: "^T-\\d+$" },
    status: { type: "string", enum: ["open", "solved"], "x-enumDescriptions": { open: "Being worked on." } },
    priority: { anyOf: [{ type: "string", enum: ["low", "high"] }, { type: "null" }], default: null },
    page_size: { type: "integer", minimum: 1, maximum: 50, default: 20 },
    tags: { type: "array", items: { type: "string" }, maxItems: 5 },
    lines: { type: "array", minItems: 1, items: { $ref: "#/$defs/Line" } },
    value: { oneOf: [{ type: "string" }, { type: "number" }] },
  },
  required: ["ticket_id", "lines"],
  additionalProperties: false,
  $defs: { Line: { type: "object", properties: { sku: { type: "string" }, quantity: { type: "integer", exclusiveMinimum: 0 } }, required: ["sku"] } },
};

describe("schemaRows", () => {
  const rows = schemaRows(schema);
  const row = (path: string) => rows.find((item) => item.path === path)!;

  it("lists required parameters first and nested ones after their parent", () => {
    expect(rows.map((item) => item.path)).toEqual(["ticket_id", "lines", "lines[].sku", "lines[].quantity", "status", "priority", "page_size", "tags", "value"]);
    expect(row("lines")).toMatchObject({ type: "list of objects", required: true, hasChildren: true, limits: ["at least 1 item"], depth: 0 });
    expect(row("lines[].sku")).toMatchObject({ depth: 1, required: true, hasChildren: false });
  });

  it("states allowed values, limits, defaults and null", () => {
    expect(row("status").enumValues).toEqual([{ value: "open", description: "Being worked on." }, { value: "solved", description: undefined }]);
    expect(row("priority")).toMatchObject({ type: "string", nullable: true, hasDefault: false });
    expect(row("page_size")).toMatchObject({ limits: ["1 to 50"], hasDefault: true, default: 20 });
    expect(row("ticket_id").limits).toEqual(["must match ^T-\\d+$"]);
    expect(row("value").type).toBe("string or number");
  });

  it("stops at recursive definitions", () => {
    const tree = { type: "object", properties: { node: { $ref: "#/$defs/Node" } }, $defs: { Node: { type: "object", properties: { child: { $ref: "#/$defs/Node" } } } } };
    expect(schemaRows(tree).length).toBeLessThan(20);
  });
});

describe("schemaRules", () => {
  it("explains combinations of parameters", () => {
    expect(schemaRules({ type: "object", properties: { a: {}, b: {} }, anyOf: [{ required: ["a"] }, { required: ["b"] }] })).toEqual(["Give at least one of: a, b"]);
  });
});

describe("argumentProblems", () => {
  it("accepts a correct call", () => {
    expect(argumentProblems(schema, { ticket_id: "T-1", lines: [{ sku: "A", quantity: 2 }], priority: null })).toEqual([]);
  });
  it("names what is missing, unknown or of the wrong kind", () => {
    expect(argumentProblems(schema, { ticket: "T-1", status: "closed", lines: [{ quantity: "2" }] })).toEqual([
      "ticket_id is required",
      "ticket is not a parameter of this tool",
      "status must be one of open, solved",
      "lines[0].sku is required",
      "lines[0].quantity must be of type integer",
    ]);
  });
});

it("names types in words", () => {
  expect(typeName({ type: "array", items: { type: "integer" } }, {})).toBe("list of integers");
  expect(typeName({}, {})).toBe("any value");
});

it("estimates the size of tool definitions", () => {
  expect(estimateToolTokens([{ name: "a", description: "b".repeat(400), input_schema: {} }])).toBeGreaterThan(100);
});
