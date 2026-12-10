/**
 * Same-origin API client. Authentication is an HttpOnly session cookie set by Django —
 * no tokens are ever stored in localStorage/sessionStorage. Unsafe requests carry the CSRF token.
 */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fields: Record<string, string[]> = {},
  ) {
    super(message);
  }
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split("=")[1] ?? "") : null;
}

let csrfPromise: Promise<void> | null = null;
async function ensureCsrf(): Promise<string> {
  if (!readCookie("yb_csrftoken")) {
    csrfPromise ??= fetch("/api/auth/csrf/", { credentials: "same-origin" }).then(() => undefined);
    await csrfPromise;
    csrfPromise = null;
  }
  return readCookie("yb_csrftoken") ?? "";
}

function toError(status: number, body: unknown): ApiError {
  if (status === 429) return new ApiError(429, "throttled", "Demasiados intentos. Espera un minuto e inténtalo de nuevo.");
  if (body && typeof body === "object") {
    const b = body as Record<string, unknown>;
    if (typeof b.detail === "string") return new ApiError(status, String(b.code ?? "error"), b.detail);
    const fields: Record<string, string[]> = {};
    for (const [k, v] of Object.entries(b)) if (Array.isArray(v)) fields[k] = v.map(String);
    const first = fields.non_field_errors?.[0] ?? Object.values(fields)[0]?.[0] ?? "Revisa el formulario.";
    return new ApiError(status, "validation_error", first, fields);
  }
  return new ApiError(status, "error", status >= 500 ? "Algo salió mal. Inténtalo de nuevo." : "La solicitud falló.");
}

type Options = { method?: string; body?: unknown; signal?: AbortSignal };

export async function api<T = unknown>(path: string, { method = "GET", body, signal }: Options = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const unsafe = !["GET", "HEAD", "OPTIONS"].includes(method);
  if (unsafe) headers["X-CSRFToken"] = await ensureCsrf();
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(`/api${path}`, { method, headers, body: payload, credentials: "same-origin", signal, cache: "no-store" });
  if (res.status === 204) return undefined as T;
  const ctype = res.headers.get("content-type") ?? "";
  const data = ctype.includes("application/json") ? await res.json().catch(() => null) : null;
  if (!res.ok) throw toError(res.status, data);
  return data as T;
}

/** Downloads a binary response (PDF/XLSX) produced by the API. */
export async function download(path: string, fallbackName: string): Promise<void> {
  const res = await fetch(`/api${path}`, { credentials: "same-origin" });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw toError(res.status, data);
  }
  const blob = await res.blob();
  const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? fallbackName;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };
