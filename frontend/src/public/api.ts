// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Client for the public API (`/api/public/`). No session, no CSRF: every
 *  request is sent with `credentials: "omit"`. */
import type { Lang } from "./i18n";
import type { Directory } from "../lib/directory";
import type { ProgramData } from "./lib/program";
import type { UniProof } from "./lib/uniLogin";

// Same origin in production (behind Caddy); only the Vite dev server needs
// the backend container's host port. Mirrors src/api/client.ts.
export const API_BASE: string =
  import.meta.env.VITE_API_BASE_URL ??
  (import.meta.env.DEV ? "http://localhost:8009" : "");
const PREFIX = `${API_BASE}/api/public`;

export class PublicError extends Error {
  status: number;
  code: string;
  retryAfter?: number;
  fields?: Record<string, string[]>;

  constructor(status: number, code: string, extra?: { retryAfter?: number; fields?: Record<string, string[]> }) {
    super(code);
    this.name = "PublicError";
    this.status = status;
    this.code = code;
    this.retryAfter = extra?.retryAfter;
    this.fields = extra?.fields;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    const headers: Record<string, string> = {
      ...(init.body ? { "Content-Type": "application/json" } : {}),
      ...(init.headers as Record<string, string> | undefined),
    };
    response = await fetch(`${PREFIX}${path}`, {
      ...init,
      credentials: "omit",
      headers: Object.keys(headers).length > 0 ? headers : undefined,
    });
  } catch {
    throw new PublicError(0, "network");
  }
  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    // Proxy error pages and the like: fall through to http_<status>.
  }
  if (!response.ok) {
    const body = (data ?? {}) as { code?: unknown; retry_after?: unknown; fields?: Record<string, string[]> };
    throw new PublicError(
      response.status,
      typeof body.code === "string" ? body.code : `http_${response.status}`,
      {
        retryAfter: typeof body.retry_after === "number" ? body.retry_after : undefined,
        fields: body.fields,
      },
    );
  }
  return data as T;
}

const enc = encodeURIComponent;
const post = (path: string, body?: unknown, headers?: Record<string, string>) =>
  request<never>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body), headers });

// Response shapes are typed where the pages consume them (Tasks 6-9).
export const getEvent = <T = unknown>(slug: string, lang: Lang) =>
  request<T>(`/events/${enc(slug)}/?lang=${lang}`);
export const getPreview = <T = unknown>(token: string, lang: Lang) =>
  request<T>(`/preview/${enc(token)}/?lang=${lang}`);
export const getPage = <T = unknown>(slug: string, page: string, lang: Lang) =>
  request<T>(`/events/${enc(slug)}/pages/${enc(page)}/?lang=${lang}`);
export const getProgram = (slug: string, lang: string): Promise<ProgramData> =>
  request<ProgramData>(`/events/${enc(slug)}/program/?lang=${enc(lang)}`);
export const getParticipantPage = <T = unknown>(token: string, page: string, lang: Lang) =>
  request<T>(`/registrations/${enc(token)}/pages/${enc(page)}/?lang=${lang}`);
export const getDirectory = (lang: Lang): Promise<Directory> =>
  request<Directory>(`/directory/?lang=${lang}`);
export const listOrganizerEvents = <T = unknown>(slug: string, lang: Lang) =>
  request<T>(`/organizers/${enc(slug)}/events/?lang=${lang}`);
export const checkCode = <T = unknown>(code: string) => request<T>(`/codes/${enc(code)}/`);
/** `proof`: university login proof, sent only as header (never a cookie). */
export const register = <T = unknown>(slug: string, body: Record<string, unknown>, proof?: string) =>
  post(`/events/${enc(slug)}/registrations/`, body, proof ? { "X-Ticketbar-Proof": proof } : undefined) as Promise<T>;
/** Fetches the result of a university login by pairing id; "pending" (202)
 *  until the login window has finished. The pairing can be claimed once. */
export async function claimUniLogin(slug: string, pairing: string): Promise<UniProof | "pending"> {
  const data = (await post(`/events/${enc(slug)}/uni-login/`, { pairing })) as UniProof | { code?: string };
  return "proof" in data ? data : "pending";
}
export const getRegistration = <T = unknown>(token: string, lang: Lang) =>
  request<T>(`/registrations/${enc(token)}/?lang=${lang}`);
export const verify = <T = unknown>(token: string, lang: Lang) =>
  post(`/registrations/${enc(token)}/verify/?lang=${lang}`) as Promise<T>;
export const cancel = <T = unknown>(token: string, lang: Lang) =>
  post(`/registrations/${enc(token)}/cancel/?lang=${lang}`) as Promise<T>;
export const answer = <T = unknown>(
  token: string,
  lang: Lang,
  questionId: number,
  value: string | string[] | boolean | null,
) => post(`/registrations/${enc(token)}/answers/?lang=${lang}`, { question_id: questionId, value }) as Promise<T>;
export const attend = <T = unknown>(token: string, lang: Lang) =>
  post(`/registrations/${enc(token)}/attend/?lang=${lang}`) as Promise<T>;

/** Plain link (a GET that only reads); the browser downloads the .ics. */
export const calendarUrl = (token: string) => `${PREFIX}/registrations/${enc(token)}/calendar.ics`;

export type ContributionBody = Record<string, unknown>;
export const submitContribution = <T = unknown>(token: string, body: ContributionBody, lang: Lang) =>
  post(`/registrations/${enc(token)}/contributions/?lang=${lang}`, body) as Promise<T>;
export const updateContribution = <T = unknown>(token: string, id: number, body: ContributionBody, lang: Lang) =>
  request<T>(`/registrations/${enc(token)}/contributions/${id}/?lang=${lang}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
export const withdrawContribution = <T = unknown>(token: string, id: number, lang: Lang) =>
  post(`/registrations/${enc(token)}/contributions/${id}/withdraw/?lang=${lang}`) as Promise<T>;
