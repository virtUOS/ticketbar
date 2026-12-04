// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** API client: session state + CSRF, and errors as `ApiError`.
 *
 *  The management API answers errors as `{"code": ..., "fields"?: {...}}`;
 *  other endpoints may answer DRF's `{"detail": ...}` (→ `http_<status>`),
 *  proxies a non-JSON body (→ `http_<status>`); a failed request without
 *  response gets `code = "network"` and `status = 0`. */
import type { Whoami } from "./types";

export type { Whoami };

// Same origin in production (the SPA is served next to the API behind Caddy);
// only the Vite dev server needs the backend container's host port.
export const API_BASE: string =
  import.meta.env.VITE_API_BASE_URL ??
  (import.meta.env.DEV ? "http://localhost:8009" : "");

export const loginUrl = `${API_BASE}/oidc/authenticate/`;
export const silentLoginUrl = `${API_BASE}/oidc/silent/`;
export const logoutUrl = `${API_BASE}/oidc/logout-redirect/`;

/** Login URL that returns to `next` (an absolute URL) afterwards. The backend
 *  only follows it to allowed hosts (same origin in production); otherwise it
 *  falls back to its LOGIN_REDIRECT_URL. */
export function loginUrlFor(next: string): string {
  return `${loginUrl}?next=${encodeURIComponent(next)}`;
}

export class ApiError extends Error {
  status: number;
  code: string;
  fields?: Record<string, string[]>;

  constructor(status: number, code: string, fields?: Record<string, string[]>) {
    super(code);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    if (fields) this.fields = fields;
  }
}

let csrfToken = "";

export function setCsrfToken(token: string) {
  csrfToken = token;
}

async function send(path: string, init: RequestInit = {}): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      credentials: "include",
      ...init,
      headers: {
        // FormData bodies get their multipart boundary from the browser.
        ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
        ...init.headers,
      },
    });
  } catch {
    throw new ApiError(0, "network");
  }
  if (!response.ok) throw await toError(response);
  return response;
}

async function toError(response: Response): Promise<ApiError> {
  const fallback = `http_${response.status}`;
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && typeof (body as { code?: unknown }).code === "string") {
      const { code, fields } = body as { code: string; fields?: Record<string, string[]> | string[] };
      // Some conflicts name the offending fields as a list: read it as `{field: [code]}`.
      const byField = Array.isArray(fields) ? Object.fromEntries(fields.map((f) => [f, [code]])) : fields;
      return new ApiError(response.status, code, byField);
    }
  } catch {
    /* non-JSON error body */
  }
  return new ApiError(response.status, fallback);
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await send(path, init);
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

/** GET a file (e.g. an export) as Blob. */
export async function download(path: string): Promise<Blob> {
  const response = await send(path);
  return response.blob();
}

/** Like `download`, plus the Content-Disposition header (null when missing or, cross-origin,
 *  not exposed by CORS). */
export async function downloadFile(path: string): Promise<{ blob: Blob; disposition: string | null }> {
  const response = await send(path);
  return { blob: await response.blob(), disposition: response.headers.get("Content-Disposition") };
}

/** JSON body helper: `request(path, json("POST", data))`. */
export function json(method: string, body?: unknown): RequestInit {
  return body === undefined ? { method } : { method, body: JSON.stringify(body) };
}

export const api = {
  whoami: async (): Promise<Whoami> => {
    const data = await request<Whoami>("/api/whoami/");
    csrfToken = data.csrf_token;
    return data;
  },
  setLanguage: (language: string) =>
    request<{ language: string }>("/api/whoami/language/", json("POST", { language })),
};
