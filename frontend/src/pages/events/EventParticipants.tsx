// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Teilnehmende": list with filters (kept in the URL), selection with bulk actions
 *  and a result list, export as CSV/XLSX. The detail is its own route (`ParticipantDetail`). */
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";
import { Download } from "lucide-react";
import { ApiError } from "../../api/client";
import { bulkInquiry, bulkRegistrations, exportRegistrations, listQuestions, listRegistrations } from "../../api/manage";
import type { AttendanceFilter, BulkAction, BulkInquiryResult, RegistrationFilter, RegistrationStatus } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { SentNote, MessageForm, type SentResult } from "./EventMessages";
import { ResultList } from "../../components/ResultList";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, EmptyState, ErrorNote, Field, PageIntro, Select, Table, TextInput } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { canSendInquiry, inquiryErrorMessage } from "../../lib/inquiries";
import {
  REGISTRATION_STATUSES, bulkResultRows, exportFilename, filterFromQuery, queryFromFilter, waitlistPlace, type ResultRow,
} from "../../lib/participants";
import { saveBlob } from "../../lib/saveFile";
import { attendanceLabel } from "../../lib/attendance";
import { statusLabel } from "../../lib/status";
import { localized } from "../../lib/i18nFields";
import { useApi } from "../../lib/useApi";
import { useEventContext } from "./EventEditor";

const PAGE_SIZE = 50;
const SEARCH_DEBOUNCE_MS = 300;

export function EventParticipants() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { event, readOnly, reload: reloadEvent } = useEventContext();
  const [params, setParams] = useSearchParams();
  const filter = useMemo(() => filterFromQuery(params), [params]);
  const queryKey = queryFromFilter(filter);
  const { data, error, loading, reload } = useApi(
    () => listRegistrations(event.id, { ...filter, page_size: PAGE_SIZE }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [event.id, queryKey],
  );
  const [search, setSearch] = useState(filter.q ?? "");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);
  const [composing, setComposing] = useState(false);
  const [sent, setSent] = useState<SentResult | null>(null);
  const [inquiring, setInquiring] = useState(false);
  const [inquirySent, setInquirySent] = useState<BulkInquiryResult | null>(null);
  const [inquiryQuestion, setInquiryQuestion] = useState("");
  const [results, setResults] = useState<{ title: string; rows: ResultRow[] } | null>(null);

  const setFilter = (patch: RegistrationFilter, replace = false) => {
    // Any filter change starts on page 1.
    setParams(queryFromFilter({ ...filter, page: undefined, ...patch }), { replace });
  };

  // Search: into the URL after a short pause (replacing the history entry).
  useEffect(() => {
    const term = search.trim();
    if (term === (filter.q ?? "")) return;
    const timer = window.setTimeout(() => setFilter({ q: term }, true), SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
    // queryKey: a filter picked meanwhile rebuilds the timer, so it is not undone.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, queryKey]);

  // Back/forward to another search: show it in the field.
  useEffect(() => {
    setSearch((current) => (current.trim() === (filter.q ?? "") ? current : filter.q ?? ""));
  }, [filter.q]);

  // The selection belongs to the visible page.
  useEffect(() => { setSelected(new Set()); }, [queryKey]);

  // A page that no longer exists (fewer entries since) → back to page 1.
  useEffect(() => {
    if (error instanceof ApiError && error.status === 404 && filter.page) setFilter({ page: undefined }, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [error]);

  const rows = data?.results ?? [];
  const pages = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1;
  const page = filter.page ?? 1;
  const detailSearch = queryKey ? `?${queryKey}` : "";
  const base = `/veranstaltungen/${event.id}/teilnehmende`;
  const allSelected = rows.length > 0 && rows.every((r) => selected.has(r.id));

  const toggle = (id: number) => setSelected((s) => {
    const next = new Set(s);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });
  const toggleAll = () => setSelected(allSelected ? new Set() : new Set(rows.map((r) => r.id)));

  // t("Accept") t("Decline") t("Cancel registration")
  const BULK_LABELS: Record<BulkAction, string> = { accept: "Accept", reject: "Decline", cancel: "Cancel registration" };

  async function bulk(action: BulkAction) {
    const ids = rows.filter((r) => selected.has(r.id)).map((r) => r.id);
    if (!ids.length) return;
    const n = ids.length;
    const questions: Record<BulkAction, { title: string; body: string }> = {
      accept: {
        title: t("Accept {{n}} selected registrations?", { n }),
        body: t("Only provisional registrations can be accepted. Each accepted person receives an e-mail."),
      },
      reject: {
        title: t("Decline {{n}} selected registrations?", { n }),
        body: t("Only provisional registrations can be declined. Each declined person receives an e-mail."),
      },
      cancel: {
        title: t("Cancel {{n}} selected registrations?", { n }),
        body: t("The seats become free and waiting people can move up. Each person receives an e-mail."),
      },
    };
    const ok = await confirm({
      ...questions[action],
      confirmLabel: t(BULK_LABELS[action]),
      destructive: action !== "accept",
    });
    if (!ok) return;
    const names = new Map(rows.map((r) => [r.id, r.name]));
    setBusy(true);
    try {
      const response = await bulkRegistrations(event.id, action, ids);
      setResults({ title: t(BULK_LABELS[action]), rows: bulkResultRows(ids, response, names, t) });
      setActionError(null);
      setSelected(new Set());
      reload();
      reloadEvent(); // usage numbers in the event (header actions, quotas)
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  }

  const canInquire = canSendInquiry(event, readOnly);
  const { data: questions } = useApi(
    () => (canInquire ? listQuestions(event.id).catch(() => []) : Promise.resolve([])),
    [event.id, canInquire],
  );

  async function sendFollowUp() {
    const ids = [...selected];
    const question = (questions ?? []).find((q) => String(q.id) === inquiryQuestion);
    if (!ids.length || !question) return;
    const ok = await confirm({
      title: t("Send the question \"{{label}}\" as a follow-up?", { label: localized(question.label_de, question.label_en, i18n.language) }),
      body: t("The question goes by e-mail to up to {{count}} selected people who have not answered it yet and cannot be withdrawn.", { count: ids.length }),
      confirmLabel: t("Send"),
      destructive: true,
    });
    if (!ok) return;
    setBusy(true);
    try {
      const result = await bulkInquiry(event.id, question.id, ids);
      setInquirySent(result);
      setActionError(null);
      setInquiring(false);
      setSelected(new Set());
      reload();
    } catch (err) {
      setActionError(inquiryErrorMessage(err, t));
    } finally {
      setBusy(false);
    }
  }

  async function exportAs(format: "csv" | "xlsx") {
    setBusy(true);
    try {
      const lang = i18n.language.toLowerCase().startsWith("en") ? "en" : "de";
      const { blob, disposition } = await exportRegistrations(event.id, format, lang);
      saveBlob(blob, exportFilename(disposition, event.slug, format));
      setActionError(null);
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  }

  const statusOptions: RegistrationStatus[] = [...REGISTRATION_STATUSES];
  const showError = error instanceof ApiError && error.status === 404 && filter.page ? null : error;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <PageIntro>
          {t("Everyone who has registered, with their status. Open a person for details, answers, history and notes. Decisions are sent to the person by e-mail.")}
        </PageIntro>
        <div className="flex gap-2">
          <Button onClick={() => void exportAs("csv")} disabled={busy}>
            <span className="inline-flex items-center gap-1"><Download aria-hidden className="h-4 w-4" />{t("CSV")}</span>
          </Button>
          <Button onClick={() => void exportAs("xlsx")} disabled={busy}>
            <span className="inline-flex items-center gap-1"><Download aria-hidden className="h-4 w-4" />{t("Excel")}</span>
          </Button>
        </div>
      </div>
      {event.personal_data_deleted_at && (
        <p role="status" className="rounded-md border border-neutral-200 p-3 text-sm">
          {t("Personal data was deleted on {{date}}. Only anonymous counts remain.", {
            date: formatDateTime(event.personal_data_deleted_at, i18n.language),
          })}
        </p>
      )}
      <div className="grid gap-3 sm:grid-cols-[1fr_12rem_12rem_12rem]">
        <Field label={t("Search")} singleLine>
          <TextInput type="search" value={search} placeholder={t("Name or e-mail")}
                     onChange={(e) => setSearch(e.target.value)} />
        </Field>
        <Field label={t("Status")} singleLine>
          <Select value={filter.status ?? ""}
                  onChange={(e) => setFilter({ status: (e.target.value || undefined) as RegistrationStatus | undefined })}>
            <option value="">{t("All statuses")}</option>
            {statusOptions.map((s) => <option key={s} value={s}>{statusLabel(s, false, t)}</option>)}
          </Select>
        </Field>
        <Field label={t("Attendance")} singleLine>
          <Select value={filter.attendance ?? ""}
                  onChange={(e) => setFilter({ attendance: (e.target.value || undefined) as AttendanceFilter | undefined })}>
            <option value="">{t("All")}</option>
            <option value="open">{t("Pending attendance")}</option>
            <option value="confirmed">{t("Confirmed attendance")}</option>
          </Select>
        </Field>
        <Field label={t("Quota")} singleLine>
          <Select value={filter.quota ?? ""}
                  onChange={(e) => setFilter({ quota: e.target.value ? Number(e.target.value) : undefined })}>
            <option value="">{t("All quotas")}</option>
            {event.quotas.map((q) => <option key={q.id} value={q.id}>{q.name}</option>)}
          </Select>
        </Field>
      </div>
      <ErrorNote error={showError ?? actionError} />
      {sent && <SentNote result={sent} />}
      {inquirySent && (
        <SentNote result={{ message: { recipient_count: inquirySent.sent }, skipped: inquirySent.skipped }}
                  skippedText={(count) => t("{{count}} people were skipped (already answered, cancelled or e-mail not confirmed).", { count })} />
      )}
      {composing && (
        <Card>
          <MessageForm eventId={event.id} target={{ kind: "selected", ids: [...selected] }}
                       onCancel={() => setComposing(false)}
                       onSent={(result) => { setSent(result); setComposing(false); }} />
        </Card>
      )}
      {inquiring && (
        <Card>
          <form className="flex flex-wrap items-end gap-3"
                onSubmit={(e) => { e.preventDefault(); void sendFollowUp(); }}>
            <div className="min-w-[16rem] flex-1">
              <Field label={t("Question")} singleLine hint={t("People who already answered will not receive a mail.")}>
                <Select value={inquiryQuestion} onChange={(e) => setInquiryQuestion(e.target.value)}>
                  <option value="">{t("Choose a question")}</option>
                  {(questions ?? []).map((q) => (
                    <option key={q.id} value={q.id}>{localized(q.label_de, q.label_en, i18n.language)}</option>
                  ))}
                </Select>
              </Field>
            </div>
            <Button onClick={() => setInquiring(false)} disabled={busy}>{t("Cancel")}</Button>
            <Button type="submit" variant="primary" disabled={busy || !inquiryQuestion}>
              {t("Send to {{count}} people", { count: selected.size })}
            </Button>
          </form>
        </Card>
      )}
      {results && <ResultList title={results.title} rows={results.rows} onClose={() => setResults(null)} />}
      {!readOnly && selected.size > 0 && (
        <div role="toolbar" aria-label={t("Bulk actions")}
             className="flex flex-wrap items-center gap-2 rounded-xl bg-brand-50 p-3 text-sm dark:bg-brand-900/40">
          <span className="font-medium">{t("{{n}} selected", { n: selected.size })}</span>
          {(Object.keys(BULK_LABELS) as BulkAction[]).map((a) => (
            <Button key={a} variant={a === "accept" ? "primary" : "secondary"} disabled={busy} onClick={() => void bulk(a)}>
              {t(BULK_LABELS[a])}
            </Button>
          ))}
          <Button variant="secondary" disabled={busy || composing} onClick={() => { setSent(null); setInquirySent(null); setComposing(true); }}>
            {t("Message to selected")}
          </Button>
          {canInquire && (questions ?? []).length > 0 && (
            <Button variant="secondary" disabled={busy || inquiring} onClick={() => { setSent(null); setInquirySent(null); setInquiring(true); }}>
              {t("Send follow-up question")}
            </Button>
          )}
          <Button variant="ghost" onClick={() => setSelected(new Set())}>{t("Clear selection")}</Button>
        </div>
      )}
      {data && rows.length === 0 && (
        <EmptyState>
          {queryKey ? t("No registrations match the filter.") : t("Nobody has registered yet.")}
        </EmptyState>
      )}
      {rows.length > 0 && (
        <Card>
          <Table head={[
            ...(readOnly ? [] : [
              <input key="all" type="checkbox" aria-label={t("Select all on this page")} checked={allSelected}
                     onChange={toggleAll} className="h-4 w-4" />,
            ]),
            t("Name"), t("E-mail"), t("Status"), t("Quota"), t("Companions"), t("Waiting list"), t("Registered on"),
          ]}>
            {rows.map((r) => (
              <tr key={r.id} className={selected.has(r.id) ? "bg-brand-50/60 dark:bg-brand-900/20" : ""}>
                {!readOnly && (
                  <td className="px-3 py-2">
                    <input type="checkbox" className="h-4 w-4" checked={selected.has(r.id)} onChange={() => toggle(r.id)}
                           aria-label={t("Select {{name}}", { name: r.name })} />
                  </td>
                )}
                <td className="px-3 py-2 font-medium">
                  <Link to={`${base}/${r.id}${detailSearch}`} className="text-brand-800 underline-offset-2 hover:underline dark:text-brand-200">
                    {r.name}
                  </Link>
                </td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{r.email}</td>
                <td className="px-3 py-2">
                  <StatusBadge status={r.status} emailUnverified={r.email_unverified} />
                  <div className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                    {attendanceLabel(r, t, (v) => formatDateTime(v, i18n.language))}
                  </div>
                </td>
                <td className="px-3 py-2">{r.quota.name}</td>
                <td className="px-3 py-2 tabular-nums">{r.companions}</td>
                <td className="px-3 py-2 tabular-nums">{waitlistPlace(r, t)}</td>
                <td className="whitespace-nowrap px-3 py-2 text-slate-600 dark:text-slate-300">
                  {formatDateTime(r.created_at, i18n.language)}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {data && data.count > PAGE_SIZE && (
        <nav aria-label={t("Pages")} className="flex items-center justify-between gap-3 text-sm">
          <Button disabled={page <= 1} onClick={() => setFilter({ ...filter, page: page - 1 })}>{t("Previous")}</Button>
          <span>{t("Page {{page}} of {{pages}} ({{n}} registrations)", { page, pages, n: data.count })}</span>
          <Button disabled={page >= pages} onClick={() => setFilter({ ...filter, page: page + 1 })}>{t("Next")}</Button>
        </nav>
      )}
      {data && data.count <= PAGE_SIZE && rows.length > 0 && (
        <p className="text-sm text-slate-500">{t("{{n}} registrations", { n: data.count })}</p>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
    </div>
  );
}
