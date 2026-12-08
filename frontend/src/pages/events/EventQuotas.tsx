// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Kontingente & Codes": quotas with seats and usage, create/edit
 *  in a dialog, delete with confirmation; below, the invitation codes per code quota (`EventCodes`). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { createQuota, deleteQuota, listQuotas, patchQuota } from "../../api/manage";
import type { Quota, QuotaAcceptance, QuotaAccess, QuotaInput, QuotaWhenFull } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { DateHourInput } from "../../components/DateHourInput";
import { Dialog } from "../../components/Dialog";
import { QuotaUsageBar } from "../../components/QuotaUsageBar";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, PageIntro, Select, Table, TextArea, TextInput,
} from "../../components/ui";
import { fromLocalInput, toLocalInput } from "../../lib/datetime";
import { useSession } from "../../session";
import { errorFields, fieldError } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { parseValues, quotaRuleLabel } from "../../lib/loginRules";
import { useApi } from "../../lib/useApi";
import { EventCodes } from "./EventCodes";
import { useEventContext } from "./EventEditor";

// t("Automatic") t("After review by the team") t("Automatic up to a limit, then review")
const ACCEPTANCE: Record<QuotaAcceptance, string> = {
  auto: "Automatic",
  review: "After review by the team",
  auto_until: "Automatic up to a limit, then review",
};
// t("Waiting list") t("Closed")
const WHEN_FULL: Record<QuotaWhenFull, string> = { waitlist: "Waiting list", closed: "Closed" };

// What each choice means, shown under the select.
// t("Anyone can register on the public page of the event.")
// t("Only people with an invitation code for this quota can register. You create the codes below the list of quotas.")
const ACCESS_HINT: Record<QuotaAccess, string> = {
  public: "Anyone can register on the public page of the event.",
  code: "Only people with an invitation code for this quota can register. You create the codes below the list of quotas.",
};
// t("Registrations are confirmed at once while seats are free.")
// t("Registrations wait for a decision by the team. The person learns it by e-mail.")
// t("The first N registrations are confirmed at once, all further ones wait for a decision by the team.")
export const ACCEPTANCE_HINT: Record<QuotaAcceptance, string> = {
  auto: "Registrations are confirmed at once while seats are free.",
  review: "Registrations wait for a decision by the team. The person learns it by e-mail.",
  auto_until: "The first N registrations are confirmed at once, all further ones wait for a decision by the team.",
};
// t("Further registrations go on the waiting list and move up automatically when a seat becomes free.")
// t("Once all seats are taken, this quota accepts no further registrations.")
export const WHEN_FULL_HINT: Record<QuotaWhenFull, string> = {
  waitlist: "Further registrations go on the waiting list and move up automatically when a seat becomes free.",
  closed: "Once all seats are taken, this quota accepts no further registrations.",
};

export function EventQuotas() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { event, reload: reloadEvent, readOnly } = useEventContext();
  const { data, error, loading, reload } = useApi(() => listQuotas(event.id), [event.id]);
  const [editing, setEditing] = useState<Quota | "new" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const session = useSession();
  const groupsClaim = session.state === "user" || session.state === "guest" ? session.whoami.groups_claim : "";
  const changed = () => { reload(); reloadEvent(); };

  async function remove(q: Quota) {
    const ok = await confirm({
      title: t("Delete the quota \"{{name}}\"?", { name: q.name }),
      body: t("Quotas with registrations cannot be deleted."),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteQuota(event.id, q.id);
      setActionError(null);
      changed();
    } catch (err) {
      setActionError(err);
    }
  }

  const name = (id: number | null) => data?.find((q) => q.id === id)?.name ?? "";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <PageIntro>
          {t("Optional: quotas split the total seats, e.g. early bird, general and a reserve by invitation code. The total is the sum of all quotas.")}
        </PageIntro>
        {!readOnly && (
          <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
            <AddLabel>{t("New quota")}</AddLabel>
          </Button>
        )}
      </div>
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && <EmptyState>{t("There are no quotas yet. The total seats in the overview are enough for a simple event.")}</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Quota"), t("Usage"), t("Rules"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {data.map((q) => (
              <tr key={q.id} className={readOnly ? "" : "cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50"}
                  onClick={readOnly ? undefined : () => setEditing(q)}>
                <td className="px-3 py-2 align-top">
                  <div className="font-medium">{q.name}</div>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {q.access === "code" && <Badge tone="brand">{t("Code")}</Badge>}
                    {q.uni_only && <span title={quotaRuleLabel(q, groupsClaim, t) ?? undefined}><Badge tone="brand">{t("Uni")}</Badge></span>}
                    {q.released_at && <Badge tone="muted">{t("Released")}</Badge>}
                  </div>
                </td>
                <td className="px-3 py-2 align-top"><QuotaUsageBar quota={q} /></td>
                <td className="px-3 py-2 align-top text-xs text-slate-600 dark:text-slate-300">
                  <div>{t(ACCEPTANCE[q.acceptance])}{q.acceptance === "auto_until" && q.auto_limit !== null ? ` (${q.auto_limit})` : ""}</div>
                  <div>{t("When full")}: {t(WHEN_FULL[q.when_full])}</div>
                  {(q.opens_at || q.closes_at) && (
                    <div>
                      {q.opens_at && t("from {{date}}", { date: formatDateTime(q.opens_at, i18n.language) })}
                      {q.opens_at && q.closes_at && " "}
                      {q.closes_at && t("until {{date}}", { date: formatDateTime(q.closes_at, i18n.language) })}
                    </div>
                  )}
                  {q.release_to !== null && q.release_at && (
                    <div>
                      {t("Free seats go to \"{{name}}\" on {{date}}", { name: name(q.release_to), date: formatDateTime(q.release_at, i18n.language) })}
                    </div>
                  )}
                </td>
                <td className="px-3 py-2 align-top">
                  {!readOnly && <RowActions onEdit={() => setEditing(q)} onDelete={() => void remove(q)} />}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {data && <EventCodes eventId={event.id} quotas={data} readOnly={readOnly} />}
      {editing && data && (
        <QuotaDialog eventId={event.id} groupsClaim={groupsClaim} quota={editing === "new" ? null : editing} quotas={data}
                     onClose={() => setEditing(null)}
                     onSaved={() => { setEditing(null); changed(); }} />
      )}
    </div>
  );
}

type Form = {
  name: string; seats: string; access: QuotaAccess;
  opens_at: string; closes_at: string;
  acceptance: QuotaAcceptance; auto_limit: string; when_full: QuotaWhenFull;
  release_to: string; release_at: string;
  uni_only: boolean; uni_all_accounts: boolean; uni_claim_key: string; uni_claim_values: string;
};
const FORM_FIELDS = ["name", "seats", "access", "opens_at", "closes_at", "acceptance", "auto_limit", "when_full", "release_to", "release_at",
  "uni_only", "uni_all_accounts", "uni_claim_key", "uni_claim_values"];

function toForm(q: Quota | null, groupsClaim: string): Form {
  return {
    name: q?.name ?? "",
    seats: q ? String(q.seats) : "",
    access: q?.access ?? "public",
    opens_at: toLocalInput(q?.opens_at),
    closes_at: toLocalInput(q?.closes_at),
    acceptance: q?.acceptance ?? "auto",
    auto_limit: q?.auto_limit != null ? String(q.auto_limit) : "",
    when_full: q?.when_full ?? "waitlist",
    release_to: q?.release_to != null ? String(q.release_to) : "",
    release_at: toLocalInput(q?.release_at),
    uni_only: q?.uni_only ?? false,
    uni_all_accounts: q?.uni_all_accounts ?? true,
    uni_claim_key: q?.uni_claim_key || groupsClaim,
    uni_claim_values: (q?.uni_claim_values ?? []).join(", "),
  };
}

function toInput(f: Form): QuotaInput {
  const autoUntil = f.acceptance === "auto_until";
  const target = f.release_to ? Number(f.release_to) : null;
  return {
    name: f.name.trim(),
    // "" is sent as-is so the API names the field.
    seats: (f.seats.trim() === "" ? "" : Number(f.seats)) as number,
    access: f.access,
    opens_at: fromLocalInput(f.opens_at),
    closes_at: fromLocalInput(f.closes_at),
    acceptance: f.acceptance,
    auto_limit: autoUntil && f.auto_limit.trim() !== "" ? Number(f.auto_limit) : null,
    when_full: f.when_full,
    release_to: target,
    release_at: target === null ? null : fromLocalInput(f.release_at),
    uni_only: f.uni_only,
    uni_all_accounts: f.uni_all_accounts,
    uni_claim_key: f.uni_only && !f.uni_all_accounts ? f.uni_claim_key.trim() : "",
    uni_claim_values: f.uni_only && !f.uni_all_accounts ? parseValues(f.uni_claim_values) : [],
  };
}

function QuotaDialog({ eventId, groupsClaim, quota, quotas, onClose, onSaved }: {
  eventId: number; groupsClaim: string; quota: Quota | null; quotas: Quota[]; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState(() => toForm(quota, groupsClaim));
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);
  const set = (p: Partial<Form>) => setForm((f) => ({ ...f, ...p }));
  const targets = quotas.filter((q) => q.id !== quota?.id);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const input = toInput(form);
      if (quota) await patchQuota(eventId, quota.id, input);
      else await createQuota(eventId, { ...input, position: Math.max(0, ...quotas.map((q) => q.position + 1)) });
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={quota ? t("Edit quota") : t("New quota")} onClose={onClose} wide>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={FORM_FIELDS} />
        <div className="grid gap-4 sm:grid-cols-[1fr_10rem]">
          <Field label={t("Name")} error={fieldError(fields, "name", t)} hint={t("E.g. \"Early bird\", \"General\", \"Guests\".")}>
            <TextInput required maxLength={200} value={form.name} onChange={(e) => set({ name: e.target.value })} />
          </Field>
          <Field label={t("Seats")} error={fieldError(fields, "seats", t)}>
            <TextInput type="number" min={0} required value={form.seats} onChange={(e) => set({ seats: e.target.value })} />
          </Field>
        </div>
        <div className="space-y-3">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.access === "code"}
                   onChange={(e) => set({ access: e.target.checked ? "code" : "public" })} />
            {t("Invitation code only")}
          </label>
          <p className="text-xs text-slate-500">{t(ACCESS_HINT[form.access])}</p>
          {fieldError(fields, "access", t) && (
            <p role="alert" className="text-xs text-red-700 dark:text-red-400">{fieldError(fields, "access", t)}</p>
          )}
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.uni_only} onChange={(e) => set({ uni_only: e.target.checked })} />
            {t("University login only")}
          </label>
          <p className="text-xs text-slate-500">{t("Only people who sign in with their university account can book these places.")}</p>
          {form.uni_only && (
            <div className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
              <fieldset className="space-y-1">
                <legend className="sr-only">{t("Kind of rule")}</legend>
                <label className="flex items-center gap-2 text-sm">
                  <input type="radio" name="uni-rule" checked={form.uni_all_accounts}
                         onChange={() => set({ uni_all_accounts: true })} />
                  {t("All university accounts")}
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input type="radio" name="uni-rule" checked={!form.uni_all_accounts}
                         onChange={() => set({ uni_all_accounts: false })} />
                  {t("Attribute and values")}
                </label>
              </fieldset>
              {!form.uni_all_accounts && (
                <>
                  <Field label={t("Attribute")} error={fieldError(fields, "uni_claim_key", t)}
                         hint={t("Name of the attribute as the university login sends it, e.g. “eduPersonAffiliation”. Preset: the groups.")}>
                    <TextInput required maxLength={255} value={form.uni_claim_key} className="font-mono"
                               onChange={(e) => set({ uni_claim_key: e.target.value })} />
                  </Field>
                  <Field label={t("Values")} error={fieldError(fields, "uni_claim_values", t)}
                         hint={t("One or more values, separated by commas or line breaks. The rule applies if the attribute contains one of them.")}>
                    <TextArea rows={3} value={form.uni_claim_values} className="font-mono"
                              onChange={(e) => set({ uni_claim_values: e.target.value })} />
                  </Field>
                </>
              )}
            </div>
          )}
        </div>
        <fieldset className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
          <legend className="px-1 text-sm font-medium text-slate-700 dark:text-slate-300">{t("Registration period")}</legend>
          <p className="text-xs text-slate-500">
            {t("Only needed if this quota should open or close at a different time than registration as a whole (see Settings).")}
          </p>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("Open from")} error={fieldError(fields, "opens_at", t)}
                   hint={t("Optional. Empty: as soon as registration opens.")}>
              <DateHourInput value={form.opens_at} onChange={(v) => set({ opens_at: v })} />
            </Field>
            <Field label={t("Open until")} error={fieldError(fields, "closes_at", t)}
                   hint={t("Optional, e.g. the end of the early-bird phase. Empty: until registration closes.")}>
              <DateHourInput value={form.closes_at} onChange={(v) => set({ closes_at: v })} />
            </Field>
          </div>
        </fieldset>
        <div className="grid gap-4 sm:grid-cols-[1fr_10rem]">
          <Field label={t("Acceptance")} error={fieldError(fields, "acceptance", t)} hint={t(ACCEPTANCE_HINT[form.acceptance])}>
            <Select value={form.acceptance} onChange={(e) => set({ acceptance: e.target.value as QuotaAcceptance })}>
              {(Object.keys(ACCEPTANCE) as QuotaAcceptance[]).map((k) => <option key={k} value={k}>{t(ACCEPTANCE[k])}</option>)}
            </Select>
          </Field>
          {form.acceptance === "auto_until" && (
            <Field label={t("Automatic up to (N)")} error={fieldError(fields, "auto_limit", t)}>
              <TextInput type="number" min={1} required value={form.auto_limit} onChange={(e) => set({ auto_limit: e.target.value })} />
            </Field>
          )}
        </div>
        <Field label={t("When full")} error={fieldError(fields, "when_full", t)} hint={t(WHEN_FULL_HINT[form.when_full])}>
          <Select value={form.when_full} onChange={(e) => set({ when_full: e.target.value as QuotaWhenFull })}>
            {(Object.keys(WHEN_FULL) as QuotaWhenFull[]).map((k) => <option key={k} value={k}>{t(WHEN_FULL[k])}</option>)}
          </Select>
        </Field>
        <fieldset className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
          <legend className="px-1 text-sm font-medium text-slate-700 dark:text-slate-300">{t("Release free seats")}</legend>
          <p className="text-xs text-slate-500">
            {targets.length === 0
              ? t("Needs a second quota: seats still free here can then move there at a set time.")
              : t("At the chosen time, seats still free here move to another quota, e.g. unused reserve seats to the general quota.")}
          </p>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("Pass free seats to …")} error={fieldError(fields, "release_to", t)}>
              <Select value={form.release_to} disabled={targets.length === 0}
                      onChange={(e) => set({ release_to: e.target.value })}>
                <option value="">{t("Do not pass on")}</option>
                {targets.map((q) => <option key={q.id} value={q.id}>{q.name}</option>)}
              </Select>
            </Field>
            {form.release_to && (
              <Field label={t("… on")} error={fieldError(fields, "release_at", t)}>
                <DateHourInput required value={form.release_at} onChange={(v) => set({ release_at: v })} />
              </Field>
            )}
          </div>
          {quota?.released_at && <p className="text-xs text-slate-500">{t("The free seats of this quota have already been passed on.")}</p>}
        </fieldset>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
