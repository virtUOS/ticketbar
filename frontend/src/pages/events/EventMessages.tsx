// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Mitteilungen" (`…/mitteilungen`): sent messages and the form for a new one;
 *  the detail of one message lives at `…/mitteilungen/:mid`. `MessageForm` is also used from
 *  the participants list (target: the selected people). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { TranslatableField } from "@basicbar/ui";
import { getMessage, listMessages, sendMessage } from "../../api/manage";
import type { MessageCounts, MessageEntry, MessageRecipient, MessageStatus } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, EmptyState, ErrorNote, PageHeader, PageIntro, Table } from "../../components/ui";
import { errorFields, fieldError, type Translate } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import {
  MESSAGE_STATUSES, englishIncomplete, germanComplete, progressLabel, recipientTotal,
} from "../../lib/messages";
import { statusLabel } from "../../lib/status";
import { useApi } from "../../lib/useApi";
import { errorClass, labelClass, useEventContext } from "./EventEditor";

function deliveryText(delivery: MessageRecipient["delivery"], t: Translate): string {
  if (delivery === "mailed") return t("Mailed");
  if (delivery === "pending") return t("Pending");
  return t("Not sent (registration no longer active)");
}

const INLINE_FIELDS = ["subject_de", "subject_en", "body_de", "body_en"] as const;

export type MessageTarget =
  | { kind: "statuses"; counts: MessageCounts }
  | { kind: "selected"; ids: number[] };

export interface SentResult { message: MessageEntry; skipped: number }

export function audienceText(m: Pick<MessageEntry, "audience" | "statuses" | "recipient_count">, t: (key: string, o?: Record<string, unknown>) => string): string {
  if (m.audience === "selected") return t("To {{count}} selected people", { count: m.recipient_count });
  return m.statuses.map((s) => statusLabel(s, false, t)).join(", ");
}

export function EventMessages() {
  const { t, i18n } = useTranslation();
  const { event, readOnly } = useEventContext();
  const { data, error, loading, reload } = useApi(() => listMessages(event.id), [event.id]);
  const [composing, setComposing] = useState(false);
  const [sent, setSent] = useState<SentResult | null>(null);

  return (
    <div className="max-w-4xl">
      <PageHeader
        title={t("Messages")}
        intro={t("Send a note to the people registered for this event. Everyone who later registers in a chosen group sees it on “My registration”.")}
        actions={!readOnly && data && !composing && (
          <Button variant="primary" onClick={() => { setSent(null); setComposing(true); }}>{t("New message")}</Button>
        )}
      />
      <ErrorNote error={error} />
      {sent && <SentNote result={sent} />}
      {composing && data && (
        <Card className="mb-6">
          <MessageForm eventId={event.id} target={{ kind: "statuses", counts: data.counts }}
                       onSent={(r) => { setComposing(false); setSent(r); reload(); }}
                       onCancel={() => setComposing(false)} />
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {data && data.messages.length === 0 && <EmptyState>{t("No messages sent yet.")}</EmptyState>}
      {data && data.messages.length > 0 && (
        <Card className="p-0">
          <Table head={[t("Sent on"), t("Subject"), t("Recipients"), t("Count"), t("Author")]}>
            {data.messages.map((m) => {
              const progress = progressLabel(m, t);
              return (
                <tr key={m.id}>
                  <td className="whitespace-nowrap px-3 py-2">{formatDateTime(m.created_at, i18n.language)}</td>
                  <td className="px-3 py-2">
                    <Link to={`/veranstaltungen/${event.id}/mitteilungen/${m.id}`}
                          className="font-medium text-brand-800 hover:underline dark:text-brand-200">
                      {m.subject_de}
                    </Link>
                    {progress && <div className="text-xs text-slate-500">{progress}</div>}
                  </td>
                  <td className="px-3 py-2">{audienceText(m, t)}</td>
                  <td className="px-3 py-2">{m.recipient_count}</td>
                  <td className="px-3 py-2">{m.author_name || "–"}</td>
                </tr>
              );
            })}
          </Table>
        </Card>
      )}
    </div>
  );
}

/** Confirmation after sending (also shown by the participants list). */
export function SentNote({ result, skippedText }: {
  result: { message: Pick<MessageEntry, "recipient_count">; skipped: number };
  skippedText?: (count: number) => string;
}) {
  const { t } = useTranslation();
  return (
    <div role="status" className="mb-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
      <p>{t("Will be sent to {{count}} people within the next few minutes.", { count: result.message.recipient_count })}</p>
      {result.skipped > 0 && (
        <p className="mt-1">
          {skippedText
            ? skippedText(result.skipped)
            : t("{{count}} selected people were skipped (cancelled, declined or e-mail not confirmed).", { count: result.skipped })}
        </p>
      )}
    </div>
  );
}

export function MessageForm({ eventId, target, onSent, onCancel }: {
  eventId: number;
  target: MessageTarget;
  onSent: (result: SentResult) => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const [form, setForm] = useState({ subject_de: "", subject_en: "", body_de: "", body_en: "" });
  const [statuses, setStatuses] = useState<MessageStatus[]>(["confirmed", "pending"]);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const fields = errorFields(error);

  const count = target.kind === "selected" ? target.ids.length : recipientTotal(target.counts, statuses);
  const missingEn = englishIncomplete(form);
  const canSend = count > 0 && germanComplete(form) && missingEn === null && !busy;

  const translated = (name: "subject" | "body") => ({
    values: { de: form[`${name}_de`], en: form[`${name}_en`] },
    onChange: (lang: string, value: string) => setForm((f) => ({ ...f, [`${name}_${lang}`]: value })),
  });
  const inlineError = (name: "subject" | "body") => {
    const text = [fieldError(fields, `${name}_de`, t), fieldError(fields, `${name}_en`, t)].filter(Boolean).join(" ");
    return text ? <span role="alert" className={errorClass}>{text}</span> : null;
  };
  const toggle = (s: MessageStatus) =>
    setStatuses((cur) => (cur.includes(s) ? cur.filter((x) => x !== s) : [...cur, s]));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSend) return;
    const ok = await confirm({
      title: t("Send message?"),
      body: target.kind === "selected"
        ? t("The message goes by e-mail to up to {{count}} selected people and cannot be withdrawn.", { count })
        : t("The message goes to {{count}} people by e-mail and cannot be withdrawn.", { count }),
      confirmLabel: t("Send"),
      destructive: true,
    });
    if (!ok) return;
    setBusy(true);
    try {
      const result = await sendMessage(eventId, {
        subject_de: form.subject_de,
        body_de: form.body_de,
        ...(form.subject_en.trim() ? { subject_en: form.subject_en, body_en: form.body_en } : {}),
        ...(target.kind === "selected"
          ? { audience: "selected" as const, ids: target.ids }
          : { audience: "statuses" as const, statuses }),
      });
      setError(null);
      onSent(result);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="space-y-4" onSubmit={submit} noValidate>
      <ErrorNote error={error} shownFields={INLINE_FIELDS} />
      {target.kind === "selected" && (
        <p className="text-sm">{t("To: {{count}} selected people", { count })}</p>
      )}
      {target.kind === "statuses" && (
        <fieldset>
          <legend className={labelClass}>{t("Recipients")}</legend>
          <div className="mt-1 flex flex-wrap gap-x-5 gap-y-1">
            {MESSAGE_STATUSES.map((s) => (
              <label key={s} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={statuses.includes(s)} onChange={() => toggle(s)} />
                {statusLabel(s, false, t)} ({target.counts[s]})
              </label>
            ))}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {t("Also people who join later see the message on “My registration”.")}
          </p>
        </fieldset>
      )}
      <div>
        <TranslatableField label={t("Subject")} required labelClassName={labelClass}
                           hint={t("The German subject is required.")} {...translated("subject")} />
        {inlineError("subject")}
      </div>
      <div>
        <TranslatableField label={t("Text")} required multiline rows={6} labelClassName={labelClass}
                           hint={t("The German text is required.")} {...translated("body")} />
        {inlineError("body")}
      </div>
      {missingEn && (
        <p role="status" className="text-sm text-amber-800 dark:text-amber-300">
          {missingEn === "subject_en"
            ? t("Please add the English subject too, or clear the English text.")
            : t("Please add the English text too, or clear the English subject.")}
        </p>
      )}
      <div className="flex items-center justify-end gap-3">
        <Button onClick={onCancel} disabled={busy}>{t("Cancel")}</Button>
        <Button type="submit" variant="primary" disabled={!canSend}>
          {t("Send to {{count}} people", { count })}
        </Button>
      </div>
    </form>
  );
}

export function MessageDetailPage() {
  const { t, i18n } = useTranslation();
  const { event } = useEventContext();
  const mid = Number(useParams().mid);
  const { data, error, loading } = useApi(() => getMessage(event.id, mid), [event.id, mid]);

  return (
    <div className="max-w-4xl space-y-5">
      <Link to={`/veranstaltungen/${event.id}/mitteilungen`}
            className="inline-flex items-center gap-1 text-sm text-brand-800 hover:underline dark:text-brand-200">
        <ArrowLeft aria-hidden className="h-4 w-4" />{t("Back to the list")}
      </Link>
      <PageIntro>
        {t("One message with both language versions and the people it was sent to.")}
      </PageIntro>
      <ErrorNote error={error} />
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {data && data.id === mid && (
        <>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            {formatDateTime(data.created_at, i18n.language)}
            {data.author_name && <> · {data.author_name}</>}
            {" · "}{audienceText(data, t)}
            {progressLabel(data, t) && <> · {progressLabel(data, t)}</>}
          </p>
          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <h2 className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">{t("German")}</h2>
              <p className="font-semibold">{data.subject_de}</p>
              <p className="mt-2 whitespace-pre-wrap break-words text-sm">{data.body_de}</p>
            </Card>
            <Card>
              <h2 className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">{t("English")}</h2>
              {data.subject_en || data.body_en ? (
                <>
                  <p className="font-semibold">{data.subject_en}</p>
                  <p className="mt-2 whitespace-pre-wrap break-words text-sm">{data.body_en}</p>
                </>
              ) : <p className="text-sm text-slate-500">{t("No English version.")}</p>}
            </Card>
          </div>
          <Card className="p-0">
            <Table head={[t("Name"), t("Status"), t("Delivery")]}>
              {data.recipients.map((r) => (
                <tr key={r.registration_id}>
                  <td className="px-3 py-2">
                    <Link to={`/veranstaltungen/${event.id}/teilnehmende/${r.registration_id}`}
                          className="text-brand-800 hover:underline dark:text-brand-200">{r.name}</Link>
                  </td>
                  <td className="px-3 py-2"><StatusBadge status={r.status} emailUnverified={false} waitlistPosition={null} /></td>
                  <td className="px-3 py-2">{deliveryText(r.delivery, t)}</td>
                </tr>
              ))}
            </Table>
          </Card>
        </>
      )}
    </div>
  );
}
