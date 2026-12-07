// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** One registration (`…/teilnehmende/:rid`): details, answers, history with notes, decisions.
 *  The back link keeps the list's filters (they travel in the query string). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { actOnRegistration, addRegistrationNote, getRegistration, listQuestions } from "../../api/manage";
import type { RegistrationAction, RegistrationDetail, RegistrationStatus, TimelineEntry } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { StatusBadge } from "../../components/StatusBadge";
import { Button, Card, ErrorNote, Field, PageIntro, TextArea } from "../../components/ui";
import { attendanceLabel, canRecordAttendance } from "../../lib/attendance";
import { formatDateTime } from "../../lib/format";
import { localized } from "../../lib/i18nFields";
import { describeTimeline } from "../../lib/timeline";
import { useApi } from "../../lib/useApi";
import { useEventContext } from "./EventEditor";

const NOTE_MAX_LENGTH = 2000;

// t("Accept") t("Decline") t("Cancel registration") t("Offer a seat") t("Record attendance confirmation")
const ACTION_LABELS: Record<RegistrationAction, string> = {
  accept: "Accept",
  reject: "Decline",
  cancel: "Cancel registration",
  offer: "Offer a seat",
  confirm_attendance: "Record attendance confirmation",
};

const ACTIONS: Record<RegistrationStatus, RegistrationAction[]> = {
  pending: ["accept", "reject", "cancel"],
  confirmed: ["cancel"],
  waitlisted: ["offer", "cancel"],
  rejected: [],
  cancelled: [],
};

export function ParticipantDetail() {
  const { t, i18n } = useTranslation();
  const { event, readOnly, isAdmin, reload: reloadEvent } = useEventContext();
  // Notes stay possible on cancelled events; only a lock stops them (for non-admins).
  const mayNote = !(event.locked_by_admin && !isAdmin);
  const rid = Number(useParams().rid);
  const { search } = useLocation();
  const { data, error, loading, reload } = useApi(() => getRegistration(event.id, rid), [event.id, rid]);
  const back = `/veranstaltungen/${event.id}/teilnehmende${search}`;

  return (
    <div className="max-w-4xl space-y-5">
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-brand-800 hover:underline dark:text-brand-200">
        <ArrowLeft aria-hidden className="h-4 w-4" />{t("Back to the list")}
      </Link>
      <PageIntro>
        {t("Details of one registration: data, answers and history. Notes are visible to the team only; decisions are sent to the person by e-mail.")}
      </PageIntro>
      <ErrorNote error={error} />
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {data && data.id === rid && (
        <Registration registration={data} readOnly={readOnly} mayNote={mayNote} eventId={event.id}
                      eventStartsAt={event.starts_at} lang={i18n.language}
                      onChanged={reload} onStatusChanged={() => { reload(); reloadEvent(); }} />
      )}
    </div>
  );
}

function Registration({ registration: r, readOnly, mayNote, eventId, eventStartsAt, lang, onChanged, onStatusChanged }: {
  registration: RegistrationDetail; readOnly: boolean; mayNote: boolean; eventId: number; eventStartsAt: string | null; lang: string;
  onChanged: () => void; onStatusChanged: () => void;
}) {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);

  async function act(action: RegistrationAction) {
    if (action === "reject" || action === "cancel") {
      const ok = await confirm({
        title: action === "reject"
          ? t("Decline the registration of {{name}}?", { name: r.name })
          : t("Cancel the registration of {{name}}?", { name: r.name }),
        body: action === "reject"
          ? t("The person receives an e-mail that the registration was declined.")
          : t("The person receives an e-mail that the registration was cancelled. The seat becomes free and waiting people can move up."),
        confirmLabel: t(ACTION_LABELS[action]),
        destructive: true,
      });
      if (!ok) return;
    }
    if (action === "confirm_attendance") {
      const ok = await confirm({
        title: t("Record the attendance confirmation of {{name}}?", { name: r.name }),
        body: t("Use this if the person confirmed attendance in another way, for example by phone. The seat stays with them."),
        confirmLabel: t(ACTION_LABELS[action]),
      });
      if (!ok) return;
    }
    setBusy(true);
    try {
      await actOnRegistration(eventId, r.id, action);
      setActionError(null);
      onStatusChanged();
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  }

  const date = (value: string | null) => (value ? formatDateTime(value, lang) : "–");
  const actions: RegistrationAction[] = readOnly ? [] : [
    ...ACTIONS[r.status],
    ...(canRecordAttendance(r, eventStartsAt) ? ["confirm_attendance" as const] : []),
  ];
  const attendance = attendanceLabel(r, t, date);

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-xl font-bold">{r.name}</h2>
          <StatusBadge status={r.status} emailUnverified={r.email_unverified} waitlistPosition={r.waitlist_position} />
        </div>
        {actions.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {actions.map((a) => (
              <Button key={a} disabled={busy} onClick={() => void act(a)}
                      variant={a === "accept" || a === "offer" ? "primary" : a === "confirm_attendance" ? "secondary" : "danger"}>
                {t(ACTION_LABELS[a])}
              </Button>
            ))}
          </div>
        )}
      </div>
      {r.status === "waitlisted" && actions.includes("offer") && (
        <p className="text-sm text-slate-600 dark:text-slate-300">
          {t("\"Offer a seat\" moves the person up out of turn if their quota has a free seat; the quota's acceptance rule decides whether the seat is confirmed or provisional. The person receives an e-mail.")}
        </p>
      )}
      <ErrorNote error={actionError} />
      <Card>
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
          <Item label={t("E-mail")}>{r.email}</Item>
          <Item label={t("Quota")}>{r.quota.name}</Item>
          <Item label={t("Companions")}>
            {r.companions}{r.companion_names ? ` (${r.companion_names})` : ""}
          </Item>
          <Item label={t("Language")}>{r.language === "en" ? "English" : r.language === "de" ? "Deutsch" : r.language}</Item>
          <Item label={t("Registered on")}>{date(r.created_at)}</Item>
          <Item label={t("Status changed on")}>{date(r.status_changed_at)}</Item>
          {attendance && <Item label={t("Attendance")}>{attendance}</Item>}
          <Item label={t("E-mail address confirmed on")}>
            {r.email_verified_at ? date(r.email_verified_at) : r.email_unverified ? t("Not yet") : "–"}
          </Item>
        </dl>
      </Card>
      {r.answers.length > 0 && (
        <Card>
          <h3 className="mb-3 text-base font-semibold">{t("Answers")}</h3>
          <dl className="space-y-3 text-sm">
            {r.answers.map((a) => <Item key={a.question_id} label={a.label}>{answerText(a.value, t)}</Item>)}
          </dl>
        </Card>
      )}
      <Card>
        <h3 className="mb-3 text-base font-semibold">{t("History")}</h3>
        <Timeline entries={r.timeline} lang={lang} eventId={eventId} />
        {mayNote && <NoteForm eventId={eventId} registrationId={r.id} onAdded={onChanged} />}
      </Card>
    </>
  );
}

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 whitespace-pre-wrap break-words">{children}</dd>
    </div>
  );
}

function answerText(value: unknown, t: (key: string) => string): string {
  if (value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0)) {
    return t("No answer");
  }
  if (typeof value === "boolean") return value ? t("Yes") : t("No");
  if (Array.isArray(value)) return value.map(String).join(", ");
  return String(value);
}

function Timeline({ entries, lang, eventId }: { entries: TimelineEntry[]; lang: string; eventId: number }) {
  const { t, i18n } = useTranslation();
  // Only for naming the questions of follow-up entries: a failure just leaves the names out.
  const { data: questions } = useApi(() => listQuestions(eventId).catch(() => []), [eventId]);
  const questionLabel = (id: number) => {
    const q = (questions ?? []).find((x) => x.id === id);
    return q ? localized(q.label_de, q.label_en, i18n.language) : undefined;
  };
  if (!entries.length) return <p className="text-sm text-slate-500">{t("No entries yet.")}</p>;
  return (
    <ol className="space-y-2">
      {entries.map((entry, i) => {
        const d = describeTimeline(entry, t, questionLabel);
        const isNote = d.note !== null;
        return (
          <li key={`${entry.created_at}-${i}`}
              className={`rounded-lg p-3 text-sm ${isNote
                ? "border-l-4 border-amber-400 bg-amber-50 dark:bg-amber-950/30"
                : "bg-slate-50 dark:bg-slate-900/50"}`}>
            <div className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="font-medium">
                {d.title}
                {entry.kind === "message" && typeof entry.data?.message_id === "number" && d.details.length > 0 ? (
                  <span className="font-normal text-slate-600 dark:text-slate-300">
                    {" ("}
                    <Link to={`/veranstaltungen/${eventId}/mitteilungen/${entry.data.message_id}`}
                          className="text-brand-800 underline-offset-2 hover:underline dark:text-brand-200">
                      {d.details.join(", ")}
                    </Link>
                    {")"}
                  </span>
                ) : d.details.length > 0 && <span className="font-normal text-slate-600 dark:text-slate-300"> ({d.details.join(", ")})</span>}
              </span>
              <span className="text-xs text-slate-500">
                <time dateTime={entry.created_at}>{formatDateTime(entry.created_at, lang)}</time>
                {entry.actor_name && <> · {entry.actor_name}</>}
              </span>
            </div>
            {isNote && <p className="mt-1 whitespace-pre-wrap break-words">{d.note}</p>}
          </li>
        );
      })}
    </ol>
  );
}

function NoteForm({ eventId, registrationId, onAdded }: { eventId: number; registrationId: number; onAdded: () => void }) {
  const { t } = useTranslation();
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!text.trim()) return;
    setSaving(true);
    try {
      await addRegistrationNote(eventId, registrationId, text);
      setText("");
      setError(null);
      onAdded();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="mt-4 space-y-2" onSubmit={submit}>
      <ErrorNote error={error} />
      <Field label={t("Add a note")} hint={t("Only the team sees notes; the person is not notified.")}>
        <TextArea rows={3} maxLength={NOTE_MAX_LENGTH} value={text} onChange={(e) => setText(e.target.value)} />
      </Field>
      <div className="flex justify-end">
        <Button type="submit" variant="primary" disabled={saving || !text.trim()}>{t("Add note")}</Button>
      </div>
    </form>
  );
}
