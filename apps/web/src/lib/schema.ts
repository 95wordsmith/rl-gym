/**
 * JSON Schema → what a person needs to know before calling a tool: every parameter with its type, whether it is
 * required, the values it accepts, its limits, its default and what it means. Nested objects and lists become
 * indented rows ("address.city", "items[].sku").
 */

export interface EnumValue {
  value: unknown;
  description?: string;
}

export interface SchemaRow {
  /** Full position, e.g. `lines[].product.sku`. Unique within one schema. */
  path: string;
  name: string;
  depth: number;
  type: string;
  required: boolean;
  nullable: boolean;
  enumValues: EnumValue[];
  /** Human-readable limits: "1–255 characters", "≥ 1", "format: email". */
  limits: string[];
  hasDefault: boolean;
  default?: unknown;
  example?: unknown;
  description: string;
  hasChildren: boolean;
  /** For one of several accepted shapes: "option 1 of 2". */
  variant?: string;
}

const MAX_DEPTH = 10;
const MAX_ROWS = 600;

/** Follow `$ref`, merge `allOf`, and unwrap the common "X or null". Real alternatives stay in `anyOf`. */
export function resolveSchema(schema: any, root: any): { schema: any; nullable: boolean } {
  let current = schema && typeof schema === "object" ? schema : {};
  let nullable = false;
  for (let guard = 0; guard < 12; guard += 1) {
    if (current.$ref) {
      let target: any = root;
      for (const part of String(current.$ref).replace(/^#\/?/, "").split("/").filter(Boolean)) target = target?.[part.replace(/~1/g, "/").replace(/~0/g, "~")];
      const rest = { ...current };
      delete rest.$ref;
      current = { ...(target && typeof target === "object" ? target : {}), ...rest };
      continue;
    }
    if (Array.isArray(current.allOf)) {
      const { allOf, ...rest } = current;
      let merged: any = rest;
      for (const part of allOf) {
        const inner = resolveSchema(part, root).schema;
        merged = { ...inner, ...merged, properties: { ...inner.properties, ...merged.properties }, required: [...new Set([...(merged.required ?? []), ...(inner.required ?? [])])] };
      }
      if (!Object.keys(merged.properties ?? {}).length) delete merged.properties;
      current = merged;
      continue;
    }
    const key = current.anyOf ? "anyOf" : current.oneOf ? "oneOf" : null;
    if (key && !current.properties) {
      const branches: any[] = current[key];
      const real = branches.filter((branch) => branch?.type !== "null");
      if (real.length < branches.length) nullable = true;
      if (real.length === 1) {
        const rest = { ...current };
        delete rest[key];
        current = { ...real[0], ...rest, description: rest.description ?? real[0].description };
        continue;
      }
    }
    break;
  }
  if (Array.isArray(current.type) && current.type.includes("null")) nullable = true;
  return { schema: current, nullable };
}

function baseTypes(schema: any): string[] {
  if (Array.isArray(schema.type)) return schema.type.filter((item: string) => item !== "null");
  if (schema.type) return [schema.type];
  if (schema.properties) return ["object"];
  if (schema.items) return ["array"];
  if (schema.enum) return [...new Set(schema.enum.filter((item: unknown) => item !== null).map((item: unknown) => typeof item))] as string[];
  if (schema.const !== undefined) return [typeof schema.const];
  return [];
}

/** "string", "integer or string", "list of objects"… */
export function typeName(raw: any, root: any): string {
  const { schema } = resolveSchema(raw, root);
  const alternatives: any[] | undefined = schema.properties ? undefined : (schema.anyOf ?? schema.oneOf);
  if (alternatives?.length) return [...new Set(alternatives.filter((branch) => branch?.type !== "null").map((branch) => typeName(branch, root)))].join(" or ");
  const types = baseTypes(schema).map((type) => {
    if (type !== "array") return type;
    const item = schema.items ? typeName(schema.items, root) : "any value";
    return `list of ${item === "any value" ? "any values" : item.endsWith("s") || item.includes(" ") ? item : `${item}s`}`;
  });
  return types.length ? types.join(" or ") : "any value";
}

function range(low: number | undefined, high: number | undefined, unit: string): string | null {
  const units = (count: number) => `${count} ${unit}${count === 1 ? "" : "s"}`;
  if (low !== undefined && high !== undefined) return low === high ? `exactly ${units(low)}` : `${low}–${units(high)}`;
  if (low !== undefined) return `at least ${units(low)}`;
  return high !== undefined ? `at most ${units(high)}` : null;
}

function limitsOf(schema: any): string[] {
  const limits: string[] = [];
  const low = schema.minimum;
  const high = schema.maximum;
  if (low !== undefined && high !== undefined) limits.push(`${low} to ${high}`);
  else if (low !== undefined) limits.push(`≥ ${low}`);
  else if (high !== undefined) limits.push(`≤ ${high}`);
  if (schema.exclusiveMinimum !== undefined) limits.push(`> ${schema.exclusiveMinimum}`);
  if (schema.exclusiveMaximum !== undefined) limits.push(`< ${schema.exclusiveMaximum}`);
  if (schema.multipleOf !== undefined) limits.push(`multiple of ${schema.multipleOf}`);
  const characters = range(schema.minLength === 0 ? undefined : schema.minLength, schema.maxLength, "character");
  if (characters) limits.push(schema.minLength === 1 && schema.maxLength === undefined ? "not empty" : characters);
  const items = range(schema.minItems, schema.maxItems, "item");
  if (items) limits.push(items);
  if (schema.uniqueItems) limits.push("no duplicates");
  if (schema.format) limits.push(`format: ${schema.format}`);
  if (schema.pattern) limits.push(`must match ${schema.pattern}`);
  if (schema.additionalProperties && typeof schema.additionalProperties === "object" && !schema.properties) limits.push("free-form keys");
  return limits;
}

function enumOf(schema: any, root: any): EnumValue[] {
  const item = baseTypes(schema).includes("array") && schema.items ? resolveSchema(schema.items, root).schema : null;
  const source = schema.enum ? schema : item?.enum ? item : null;
  if (!source) return schema.const !== undefined ? [{ value: schema.const }] : [];
  const notes = source["x-enumDescriptions"];
  return source.enum.map((value: unknown) => ({
    value,
    description: Array.isArray(notes) ? notes.find((note: any) => note?.value === value)?.description : notes?.[String(value)],
  }));
}

/** The properties of an object schema, required ones first (otherwise in the schema's own order). */
export function orderedProperties(schema: any): Array<[string, any]> {
  const required = new Set<string>(schema?.required ?? []);
  const entries = Object.entries<any>(schema?.properties ?? {});
  return [...entries.filter(([name]) => required.has(name)), ...entries.filter(([name]) => !required.has(name))];
}

/** Rows for every property of an object schema, parents before their children. */
export function schemaRows(schema: any): SchemaRow[] {
  const rows: SchemaRow[] = [];
  const visit = (raw: any, path: string, name: string, depth: number, required: boolean, variant?: string) => {
    if (rows.length >= MAX_ROWS) return;
    const { schema: node, nullable } = resolveSchema(raw, schema);
    const row: SchemaRow = {
      path,
      name,
      depth,
      type: typeName(node, schema),
      required,
      nullable,
      enumValues: enumOf(node, schema),
      limits: limitsOf(node),
      hasDefault: node.default !== undefined && node.default !== null,
      default: node.default,
      example: node.example ?? node.examples?.[0],
      description: String(node.description ?? node.desc ?? ""),
      hasChildren: false,
      variant,
    };
    rows.push(row);
    const before = rows.length;
    if (depth < MAX_DEPTH) children(node, path, depth + 1);
    row.hasChildren = rows.length > before;
  };
  const children = (node: any, path: string, depth: number) => {
    const prefix = path ? `${path}.` : "";
    const required = new Set<string>(node.required ?? []);
    for (const [name, property] of orderedProperties(node)) visit(property, `${prefix}${name}`, name, depth, required.has(name));
    if (node.items) {
      const item = resolveSchema(node.items, schema).schema;
      children(item, `${path}[]`, depth);
    }
    const alternatives: any[] = node.properties ? [] : (node.anyOf ?? node.oneOf ?? []);
    const shaped = alternatives.map((branch) => resolveSchema(branch, schema).schema).filter((branch) => branch.properties || branch.items);
    shaped.forEach((branch, index) => {
      const start = rows.length;
      children(branch, shaped.length > 1 ? `${path}(${index + 1})` : path, depth);
      if (shaped.length > 1) for (let at = start; at < rows.length; at += 1) rows[at].variant ??= `shape ${index + 1} of ${shaped.length}`;
    });
  };
  children(resolveSchema(schema, schema).schema, "", 0);
  return rows;
}

/** Rules that tie parameters together, e.g. "Give at least one of: incident_id, problem_id". */
export function schemaRules(schema: any): string[] {
  const root = resolveSchema(schema, schema).schema;
  const rules: string[] = [];
  for (const [key, lead] of [
    ["anyOf", "Give at least one of"],
    ["oneOf", "Give exactly one of"],
  ] as const) {
    const branches: any[] = root[key] ?? [];
    if (branches.length && branches.every((branch) => Array.isArray(branch?.required) && branch.required.length)) rules.push(`${lead}: ${branches.map((branch) => branch.required.join(" + ")).join(", ")}`);
  }
  if (root.minProperties) rules.push(`Give at least ${root.minProperties} ${root.minProperties === 1 ? "parameter" : "parameters"}`);
  return rules;
}

const TYPE_CHECK: Record<string, (value: unknown) => boolean> = {
  string: (value) => typeof value === "string",
  integer: (value) => typeof value === "number" && Number.isInteger(value),
  number: (value) => typeof value === "number",
  boolean: (value) => typeof value === "boolean",
  array: (value) => Array.isArray(value),
  object: (value) => typeof value === "object" && value !== null && !Array.isArray(value),
};

/**
 * Problems that are certain before a call is made: missing or unknown parameters, wrong types, values outside a
 * fixed list. The server validates every call completely; this only saves a round trip.
 */
export function argumentProblems(schema: any, value: unknown): string[] {
  const problems: string[] = [];
  const check = (raw: any, current: unknown, path: string, depth: number) => {
    const { schema: node, nullable } = resolveSchema(raw, schema);
    if (current === null) {
      if (!nullable && baseTypes(node).length) problems.push(`${path} cannot be null`);
      return;
    }
    const alternatives = node.anyOf ?? node.oneOf;
    if (alternatives && !node.properties) return;
    const types = baseTypes(node);
    if (types.length && !types.some((type) => TYPE_CHECK[type]?.(current) ?? true)) {
      problems.push(`${path || "the arguments"} must be of type ${typeName(node, schema)}`);
      return;
    }
    if (node.enum && !node.enum.includes(current)) problems.push(`${path} must be one of ${node.enum.slice(0, 8).join(", ")}${node.enum.length > 8 ? ", …" : ""}`);
    if (depth > 6) return;
    if (Array.isArray(current)) {
      if (node.items) current.slice(0, 50).forEach((item, index) => check(node.items, item, `${path}[${index}]`, depth + 1));
      return;
    }
    if (typeof current === "object" && node.properties) {
      const object = current as Record<string, unknown>;
      const at = (name: string) => (path ? `${path}.${name}` : name);
      for (const name of node.required ?? []) if (!(name in object)) problems.push(`${at(name)} is required`);
      for (const [name, item] of Object.entries(object)) {
        if (name in node.properties) check(node.properties[name], item, at(name), depth + 1);
        else if (node.additionalProperties === false) problems.push(`${at(name)} is not a parameter of this tool`);
      }
    }
  };
  check(schema ?? {}, value, "", 0);
  return problems;
}

/** Rough size of tool definitions in model tokens (about four characters each): what a model has to read every turn. */
export function estimateToolTokens(tools: Array<{ name: string; description: string; input_schema: unknown }>): number {
  return Math.ceil(tools.reduce((total, tool) => total + JSON.stringify({ name: tool.name, description: tool.description, parameters: tool.input_schema }).length, 0) / 4);
}
