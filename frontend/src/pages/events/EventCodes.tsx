// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Invitation codes, per quota with access by code (part of the tab "Kontingente & Codes"):
 *  list, generate (shared or personal), send personal codes by e-mail, copy the link, withdraw. */
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link2 } from "lucide-react";
import { createCodes, deleteCode, listCodes, sendCodes } from "../../api/manage";
import type { InviteCode, InviteCodeInput, InviteKind, Quota } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { ResultList } from "../../components/ResultList";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, Segmented, Table, TextArea, TextInput,
} from "../../components/ui";
import { fromLocalInput } from "../../lib/datetime";
import { errorFields, fieldError } from "../../lib/errors";
import { parseEmails } from "../../lib/emails";
import { formatDateTime } from "../../lib/format";
import { codeSendRows, type ResultRow } from "../../lib/participants";
import { useApi } from "../../lib/useApi";

/** Same limit as the backend (`events/codes.MAX_COUNT`). */
const MAX_COUNT = 500;
const TOAST_MS = 2500;

const sendable = (c: InviteCode) => c.kind === "personal" && !!c.email;
const isExpired = (c: InviteCode) => c.expires_at !== null && new Date(c.expires_at).getTime() <= Date.now();

export function EventCodes({ eventId, quotas, readOnly }: { eventId: number; quotas: Quota[]; readOnly: boolean }) {
  const { t } = useTranslation();
  const codeQuotas = quotas.filter((q) => q.access === "code");
  const { data, error, loading, reload } = useApi(() => listCodes(eventId), [eventId]);
  const [toast, setToast] = useState("");
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), TOAST_MS);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const byQuota = useMemo(() => {
    const map = new Map<number, InviteCode[]>();
    for (const c of data ?? []) map.set(c.quota_id, [...(map.get(c.quota_id) ?? []), c]);
    return map;
  }, [data]);

  return (
    <section className="space-y-3">
      <h2 className="text-base font-semibold">{t("Invitation codes")}</h2>
      <p className="max-w-3xl text-sm text-slate-600 dark:text-slate-300">
        {t("Quotas with access \"Invitation code only\" can only be booked with a code. A shared code can be used several times (e.g. for a group); a personal code once, by the person it is meant for.")}
      </p>
      {codeQuotas.length === 0 && (
        <EmptyState>{t("No quota uses invitation codes. Set a quota's access to \"Invitation code only\" to create codes for it.")}</EmptyState>
      )}
      <ErrorNote error={error} />
      {loading && !data && codeQuotas.length > 0 && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {data && codeQuotas.map((q) => (
        <QuotaCodes key={q.id} eventId={eventId} quota={q} codes={byQuota.get(q.id) ?? []}
                    readOnly={readOnly} onChanged={reload} onToast={setToast} />
      ))}
      <div aria-live="polite" className="pointer-events-none fixed bottom-4 left-1/2 z-50 -translate-x-1/2">
        {toast && (
          <p className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-lg dark:bg-slate-100 dark:text-slate-900">
            {toast}
          </p>
        )}
      </div>
    </section>
  );
}

function QuotaCodes({ eventId, quota, codes, readOnly, onChanged, onToast }: {
  eventId: number; quota: Quota; codes: InviteCode[]; readOnly: boolean;
  onChanged: () => void; onToast: (text: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const [creating, setCreating] = useState(false);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [resend, setResend] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);
  const [results, setResults] = useState<ResultRow[] | null>(null);

  const candidates = codes.filter(sendable);
  // Only codes still listed count (a withdrawn one drops out; freshly created ones appear after the reload).
  const chosen = candidates.filter((c) => selected.has(c.id));
  const allSelected = candidates.length > 0 && chosen.length === candidates.length;
  const toggle = (id: number) => setSelected((s) => {
    const next = new Set(s);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });

  async function copy(c: InviteCode) {
    try {
      await navigator.clipboard.writeText(c.link);
      onToast(t("Link copied."));
    } catch {
      setActionError(t("The link could not be copied. Please copy it by hand: {{link}}", { link: c.link }));
    }
  }

  async function withdraw(c: InviteCode) {
    const ok = await confirm({
      title: t("Withdraw the code {{code}}?", { code: c.code }),
      body: c.uses > 0
        ? t("The code has already been used. It is stopped now and cannot be used any more; existing registrations stay.")
        : t("The code is deleted and can no longer be used."),
      confirmLabel: t("Withdraw"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteCode(eventId, c.id);
      setActionError(null);
      onChanged();
    } catch (err) {
      setActionError(err);
    }
  }

  async function send() {
    const ids = chosen.map((c) => c.id);
    if (!ids.length) return;
    const names = new Map(codes.map((c) => [c.id, c.email || c.code]));
    setBusy(true);
    try {
      const response = await sendCodes(eventId, ids, resend);
      setResults(codeSendRows(ids, response, names, t));
      setActionError(null);
      setSelected(new Set());
      onChanged();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  }

  const date = (value: string | null) => (value ? formatDateTime(value, i18n.language) : "–");

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-semibold">{quota.name}</h3>
        {!readOnly && (
          <Button variant="primary" onClick={() => setCreating(true)}><AddLabel>{t("Create codes")}</AddLabel></Button>
        )}
      </div>
      <ErrorNote error={actionError} />
      {results && <ResultList title={t("Send by e-mail")} rows={results} onClose={() => setResults(null)} />}
      {!readOnly && chosen.length > 0 && (
        <div role="toolbar" aria-label={t("Send codes")}
             className="flex flex-wrap items-center gap-3 rounded-xl bg-brand-50 p-3 text-sm dark:bg-brand-900/40">
          <span className="font-medium">{t("{{n}} selected", { n: chosen.length })}</span>
          <label className="inline-flex items-center gap-2">
            <input type="checkbox" className="h-4 w-4" checked={resend} onChange={(e) => setResend(e.target.checked)} />
            {t("Send again to people who already received their code")}
          </label>
          <Button variant="primary" disabled={busy} onClick={() => void send()}>{t("Send by e-mail")}</Button>
          <Button variant="ghost" onClick={() => setSelected(new Set())}>{t("Clear selection")}</Button>
        </div>
      )}
      {codes.length === 0 ? (
        <EmptyState>{t("No codes yet.")}</EmptyState>
      ) : (
        <Table head={[
          ...(readOnly ? [] : [
            <input key="all" type="checkbox" className="h-4 w-4" disabled={candidates.length === 0} checked={allSelected}
                   aria-label={t("Select all personal codes")}
                   onChange={() => setSelected(allSelected ? new Set() : new Set(candidates.map((c) => c.id)))} />,
          ]),
          t("Code"), t("Kind"), t("E-mail"), t("Used"), t("Valid until"), t("Sent"),
          <span key="a" className="sr-only">{t("Actions")}</span>,
        ]}>
          {codes.map((c) => (
            <tr key={c.id}>
              {!readOnly && (
                <td className="px-3 py-2">
                  {sendable(c) && (
                    <input type="checkbox" className="h-4 w-4" checked={selected.has(c.id)} onChange={() => toggle(c.id)}
                           aria-label={t("Select the code for {{email}}", { email: c.email })} />
                  )}
                </td>
              )}
              <td className="px-3 py-2 font-mono text-xs">{c.code}</td>
              <td className="px-3 py-2">{c.kind === "personal" ? t("Personal") : t("Shared")}</td>
              <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{c.email || "–"}</td>
              <td className="px-3 py-2 tabular-nums">{c.uses} / {c.max_uses}</td>
              <td className="whitespace-nowrap px-3 py-2">
                {isExpired(c) ? <Badge tone="muted">{t("Expired")}</Badge> : date(c.expires_at)}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-slate-600 dark:text-slate-300">{date(c.sent_at)}</td>
              <td className="px-3 py-2">
                <RowActions onDelete={readOnly || (isExpired(c) && c.uses > 0) ? undefined : () => void withdraw(c)} deleteLabel={t("Withdraw")}>
                  <button type="button" onClick={() => void copy(c)} title={t("Copy link")} aria-label={t("Copy link")}
                          className="inline-flex items-center justify-center rounded-md p-2 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100">
                    <Link2 aria-hidden className="h-4 w-4" />
                  </button>
                </RowActions>
              </td>
            </tr>
          ))}
        </Table>
      )}
      {creating && (
        <CreateCodesDialog eventId={eventId} quota={quota} onClose={() => setCreating(false)}
                           onCreated={(created) => {
                             setCreating(false);
                             // Ready to send: the new personal codes with an address.
                             setSelected(new Set(created.filter(sendable).map((c) => c.id)));
                             onChanged();
                           }} />
      )}
    </Card>
  );
}

type PersonalSource = "emails" | "count";

function CreateCodesDialog({ eventId, quota, onClose, onCreated }: {
  eventId: number; quota: Quota; onClose: () => void; onCreated: (codes: InviteCode[]) => void;
}) {
  const { t } = useTranslation();
  const [kind, setKind] = useState<InviteKind>("shared");
  const [source, setSource] = useState<PersonalSource>("emails");
  const [count, setCount] = useState("1");
  const [maxUses, setMaxUses] = useState("10");
  const [emailText, setEmailText] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const fields = errorFields(error);
  const parsed = useMemo(() => parseEmails(emailText), [emailText]);
  const useEmails = kind === "personal" && source === "emails";
  const tooMany = useEmails && parsed.emails.length > MAX_COUNT;
  const canSubmit = useEmails
    ? parsed.emails.length > 0 && parsed.invalid.length === 0 && !tooMany
    : count.trim() !== "";

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    const input: InviteCodeInput = { quota_id: quota.id, kind, expires_at: fromLocalInput(expiresAt) };
    if (useEmails) input.emails = parsed.emails;
    else {
      input.count = Number(count);
      if (kind === "shared") input.max_uses = Number(maxUses);
    }
    setSaving(true);
    try {
      onCreated(await createCodes(eventId, input));
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={t("Create codes for \"{{name}}\"", { name: quota.name })} onClose={onClose}>
      <form className="space-y-4" onSubmit={submit} noValidate>
        <ErrorNote error={error} shownFields={["count", "max_uses", "emails", "expires_at"]} />
        <Segmented label={t("Kind of code")} value={kind} onChange={setKind}
                   options={[{ value: "shared", label: t("Shared code") }, { value: "personal", label: t("Personal codes") }]} />
        {kind === "shared" ? (
          <>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              {t("A shared code can be passed on, e.g. to a group, and used up to the given number of times.")}
            </p>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("Number of codes")} error={fieldError(fields, "count", t)}>
                <TextInput type="number" min={1} max={MAX_COUNT} value={count} onChange={(e) => setCount(e.target.value)} />
              </Field>
              <Field label={t("Uses per code")} error={fieldError(fields, "max_uses", t)}>
                <TextInput type="number" min={1} max={10000} value={maxUses} onChange={(e) => setMaxUses(e.target.value)} />
              </Field>
            </div>
          </>
        ) : (
          <>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              {t("A personal code can be used once. With an e-mail address it only works for that address and can be sent from here.")}
            </p>
            <Segmented label={t("Personal codes from")} value={source} onChange={setSource}
                       options={[{ value: "emails", label: t("E-mail addresses") }, { value: "count", label: t("Number without address") }]} />
            {source === "emails" ? (
              <Field label={t("E-mail addresses")} error={fieldError(fields, "emails", t)}
                     hint={t("One per line (commas and semicolons work too). One code per address; duplicates are ignored.")}>
                <TextArea rows={6} value={emailText} onChange={(e) => setEmailText(e.target.value)} />
              </Field>
            ) : (
              <Field label={t("Number of codes")} error={fieldError(fields, "count", t)}>
                <TextInput type="number" min={1} max={MAX_COUNT} value={count} onChange={(e) => setCount(e.target.value)} />
              </Field>
            )}
            {useEmails && (parsed.emails.length > 0 || parsed.invalid.length > 0) && (
              <div className="text-sm">
                <p>{t("Recognised addresses: {{n}}", { n: parsed.emails.length })}</p>
                {parsed.invalid.length > 0 && (
                  <div role="alert" className="mt-1 text-red-700 dark:text-red-400">
                    {t("Not valid e-mail addresses (please correct or remove):")}
                    <ul className="list-disc pl-5">
                      {parsed.invalid.map((x) => <li key={x} className="break-all">{x}</li>)}
                    </ul>
                  </div>
                )}
                {tooMany && (
                  <p role="alert" className="mt-1 text-red-700 dark:text-red-400">
                    {t("At most {{max}} addresses at once.", { max: MAX_COUNT })}
                  </p>
                )}
              </div>
            )}
          </>
        )}
        <Field label={t("Valid until")} error={fieldError(fields, "expires_at", t)} hint={t("Optional. Without a date the code stays valid.")}>
          <TextInput type="datetime-local" value={expiresAt} onChange={(e) => setExpiresAt(e.target.value)} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving || !canSubmit}>{t("Create codes")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
