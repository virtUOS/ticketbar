// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Participants tab: filters in the URL, export file names, result lists of bulk requests. */
import type {
  AttendanceFilter, BulkResults, CodeSendResult, RegistrationFilter, RegistrationListEntry, RegistrationStatus,
} from "../api/types";
import { errorText, type Translate } from "./errors";

export const REGISTRATION_STATUSES: readonly RegistrationStatus[] = [
  "pending", "confirmed", "waitlisted", "rejected", "cancelled",
];

export const ATTENDANCE_FILTERS: readonly AttendanceFilter[] = ["open", "confirmed"];

const positiveInt = (value: string | null): number | undefined => {
  if (!value || !/^\d+$/.test(value)) return undefined;
  const n = Number(value);
  return n >= 1 ? n : undefined;
};

/** The list filter from the page's query string; invalid values are dropped (the API would answer 400). */
export function filterFromQuery(params: URLSearchParams): RegistrationFilter {
  const filter: RegistrationFilter = {};
  const status = params.get("status");
  if (status && (REGISTRATION_STATUSES as readonly string[]).includes(status)) filter.status = status as RegistrationStatus;
  const attendance = params.get("attendance");
  if (attendance && (ATTENDANCE_FILTERS as readonly string[]).includes(attendance)) filter.attendance = attendance as AttendanceFilter;
  const quota = positiveInt(params.get("quota"));
  if (quota !== undefined) filter.quota = quota;
  const q = params.get("q")?.trim();
  if (q) filter.q = q;
  const page = positiveInt(params.get("page"));
  if (page !== undefined && page > 1) filter.page = page;
  return filter;
}

/** Query string (without "?") for the filter; page 1 and empty values are left out. */
export function queryFromFilter(filter: RegistrationFilter): string {
  const params = new URLSearchParams();
  if (filter.status) params.set("status", filter.status);
  if (filter.attendance) params.set("attendance", filter.attendance);
  if (filter.quota) params.set("quota", String(filter.quota));
  if (filter.q?.trim()) params.set("q", filter.q.trim());
  if (filter.page && filter.page > 1) params.set("page", String(filter.page));
  return params.toString();
}

/** File name from a Content-Disposition header (`filename*=` wins), or null. Path parts are refused. */
export function filenameFromDisposition(header: string | null): string | null {
  if (!header) return null;
  let name: string | null = null;
  const star = /filename\*\s*=\s*(?:UTF-8|utf-8)''([^;]+)/.exec(header);
  if (star) {
    try { name = decodeURIComponent(star[1].trim()); } catch { name = null; }
  }
  if (!name) {
    const plain = /filename\s*=\s*(?:"([^"]*)"|([^;\s]+))/.exec(header);
    name = plain ? (plain[1] ?? plain[2]) : null;
  }
  if (!name || /[/\\]/.test(name) || name.startsWith(".")) return null;
  return name;
}

export function exportFilename(header: string | null, slug: string, ext: "csv" | "xlsx"): string {
  return filenameFromDisposition(header) ?? `${slug}-teilnehmende.${ext}`;
}

export interface ResultRow {
  id: number;
  name: string;
  ok: boolean;
  text: string;
}

/** One row per requested id (in request order): its name (or "#id") and "OK" or the error's text. */
export function bulkResultRows(ids: number[], response: BulkResults, names: Map<number, string>, t: Translate): ResultRow[] {
  return ids.map((id) => {
    const code = response.results[String(id)] ?? "not_found";
    return { id, name: names.get(id) ?? `#${id}`, ok: code === "ok", text: code === "ok" ? t("OK") : errorText(code, t) };
  });
}

// t("Sent") t("Already sent (choose \"Send again\" to resend)") t("No e-mail address stored") t("Not found")
// t("Code expired, not sent")
const SEND_TEXTS: Record<CodeSendResult, string> = {
  sent: "Sent",
  already_sent: "Already sent (choose \"Send again\" to resend)",
  no_email: "No e-mail address stored",
  not_found: "Not found",
  expired: "Code expired, not sent",
};

export function codeSendRows(ids: number[], response: BulkResults<CodeSendResult>, names: Map<number, string>, t: Translate): ResultRow[] {
  return ids.map((id) => {
    const result = response.results[String(id)] ?? "not_found";
    const text = SEND_TEXTS[result] ? t(SEND_TEXTS[result]) : errorText(result, t);
    return { id, name: names.get(id) ?? `#${id}`, ok: result === "sent", text };
  });
}

/** "Platz n" only for waiting entries whose address is confirmed; otherwise "–" (the status badge
 *  already says "Mail unbestätigt"). */
export function waitlistPlace(
  r: Pick<RegistrationListEntry, "status" | "email_unverified" | "waitlist_position">, t: Translate,
): string {
  return r.status === "waitlisted" && !r.email_unverified && r.waitlist_position != null
    ? t("Position {{n}}", { n: r.waitlist_position })
    : "–";
}
