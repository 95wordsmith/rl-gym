/**
 * API client. The browser talks to the FastAPI service directly (CORS with credentials); the session lives in
 * an HttpOnly cookie that this code can neither read nor leak. Server-sent event streams use the same origin.
 */

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: any,
    public requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Params = Record<string, string | number | boolean | null | undefined | Array<string | number>>;

export function apiUrl(path: string, params?: Params): string {
  const url = new URL(`${API_URL}/api${path}`);
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((item) => url.searchParams.append(key, String(item)));
    else url.searchParams.set(key, String(value));
  }
  return url.toString();
}

interface Options {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  params?: Params;
  body?: unknown;
  form?: FormData;
  signal?: AbortSignal;
}

export async function api<T = any>(path: string, options: Options = {}): Promise<T> {
  const init: RequestInit = {
    method: options.method ?? (options.body !== undefined || options.form ? "POST" : "GET"),
    credentials: "include",
    signal: options.signal,
  };
  if (options.form) {
    init.body = options.form;
  } else if (options.body !== undefined) {
    init.body = JSON.stringify(options.body);
    init.headers = { "Content-Type": "application/json" };
  }

  let response: Response;
  try {
    response = await fetch(apiUrl(path, options.params), init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "NETWORK", `The API at ${API_URL} is not reachable.`);
  }
  const isJson = (response.headers.get("content-type") ?? "").includes("json");
  const payload = isJson ? await response.json().catch(() => null) : await response.text();
  if (!response.ok) {
    const error = isJson ? payload?.error : null;
    if (response.status === 401 && typeof window !== "undefined" && !window.location.pathname.startsWith("/login") && !path.startsWith("/auth/login")) {
      window.dispatchEvent(new CustomEvent("rlgym:unauthenticated"));
    }
    throw new ApiError(response.status, error?.code ?? `HTTP_${response.status}`, error?.message ?? `The request failed (${response.status}).`, error?.details, error?.request_id);
  }
  return payload as T;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}

/** Field name → message for validation errors (422), when the API reported which field was wrong. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || !error.details) return {};
  const out: Record<string, string> = {};
  if (typeof error.details.field === "string") out[error.details.field] = error.message;
  for (const item of error.details.fields ?? []) {
    if (item?.field) out[String(item.field).replace(/^body\./, "")] = item.message ?? error.message;
  }
  return out;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}
