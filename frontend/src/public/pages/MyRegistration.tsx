// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { PublicError, answer, attend, calendarUrl, cancel, verify } from "../api";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ContributionList } from "../components/ContributionList";
import { PageLayout, useLang, useT } from "../layout";
import { QuestionField } from "../components/QuestionField";
import { answerLabel, initialDrafts, resetSavedDraft, isEmptyAnswer, questionIntent, submitValue } from "../lib/answers";
import { publicErrorText } from "../lib/errors";
import type { AnswerValue, Question } from "../lib/form";
import { formatDateTime, formatEventWhen } from "../lib/format";
import { MessageList } from "../components/MessageList";
import { WhenList } from "../components/WhenList";
import { actionsFor, attendIntent, calendarLinkLabel, formatAnswer, loadRegistration, mailUnverified, statusHeading, type MyRegistration } from "../lib/registration";

const link = "text-brand-700 underline dark:text-brand-300";
const primary = "rounded-md bg-brand-600 px-5 py-2.5 font-semibold text-white hover:bg-brand-700 disabled:opacity-60";

/** Personal pages must not be indexed; the tag lives only while this route is shown. */
function useNoIndex() {
  useEffect(() => {
    const meta = document.createElement("meta");
    meta.name = "robots";
    meta.content = "noindex";
    document.head.appendChild(meta);
    return () => meta.remove();
  }, []);
}

export function MyRegistrationRoute() {
  const { token = "" } = useParams();
  return <MyRegistrationPage token={token} />;
}

export function MyRegistrationPage({ token }: { token: string }) {
  const t = useT();
  const lang = useLang();
  const [params] = useSearchParams();
  const wantsVerify = params.get("verify") === "1";
  const intent = attendIntent(params);
  const qIntent = questionIntent(params.toString());
  useNoIndex();

  const [reg, setReg] = useState<MyRegistration | null>(null);
  const [missing, setMissing] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [action, setAction] = useState<"verify" | "cancel" | "attend" | null>(null);
  const [actionError, setActionError] = useState<{ code: string; text: string } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  // Follow-up answers: field values per question id, questions being changed, errors, busy question.
  const [drafts, setDrafts] = useState<Record<number, AnswerValue | null>>({});
  const [editing, setEditing] = useState<number[]>([]);
  const [answerErrors, setAnswerErrors] = useState<Record<number, string>>({});
  const [answering, setAnswering] = useState<number | null>(null);
  const draftsReady = useRef(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const verifyRef = useRef<HTMLElement>(null);
  const attendRef = useRef<HTMLElement>(null);
  const statusRef = useRef<HTMLDivElement>(null);
  const cancelTrigger = useRef<HTMLButtonElement>(null);
  const focused = useRef(false);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const [errorTick, setErrorTick] = useState(0);

  // After a failed action the error message takes the focus.
  useEffect(() => {
    if (errorTick > 0) errorRef.current?.focus();
  }, [errorTick]);

  // GET only. Re-fetched on language change; the old data stays meanwhile.
  useEffect(() => {
    let alive = true;
    loadRegistration(token, lang).then(
      (data) => {
        if (!alive) return;
        setReg(data);
        setLoadError(null);
        // Once: fields start with the saved answer or the mail preselection (never saved by this).
        if (!draftsReady.current) {
          draftsReady.current = true;
          setDrafts(initialDrafts(data.questions, qIntent));
        }
      },
      (err: unknown) => {
        if (!alive) return;
        if (err instanceof PublicError && err.code === "not_found") setMissing(true);
        else setLoadError(publicErrorText(err instanceof PublicError ? err.code : "network", t, err instanceof PublicError ? err.retryAfter : undefined));
      },
    );
    return () => {
      alive = false;
    };
    // `t` changes with `lang` only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, lang]);

  useEffect(() => {
    document.title = `${t("My registration")} – ticketBAR`;
  }, [t]);

  // Focus once: the verify block for ?verify=1, otherwise nothing (the page starts at the top).
  useEffect(() => {
    if (!reg || focused.current) return;
    focused.current = true;
    const target = qIntent ? document.getElementById(`ask-${qIntent.questionId}`) : null;
    if (target) {
      // From the follow-up mail: only look at the question, nothing is saved.
      target.scrollIntoView?.({ block: "start" });
      target.focus();
    } else if (wantsVerify && mailUnverified(reg)) verifyRef.current?.focus();
    // From the mail buttons: only look at the block / open the dialog, never save anything.
    else if (intent === "yes" && actionsFor(reg).attend) {
      attendRef.current?.scrollIntoView?.({ block: "start" });
      attendRef.current?.focus();
    } else if (intent === "no" && actionsFor(reg).cancel) setConfirmOpen(true);
  }, [reg, wantsVerify, intent]);

  const wrap = (children: ReactNode) => <PageLayout>{children}</PageLayout>;

  if (missing) {
    return wrap(
      <>
        <h1 className="text-2xl font-semibold">{t("This registration does not exist (any more)")}</h1>
        <p className="mt-3">
          {t("The link may be incorrect, or the data has been removed after the retention period.")}
        </p>
      </>,
    );
  }
  if (!reg) {
    return wrap(
      loadError ? (
        <>
          <h1 className="text-2xl font-semibold">{t("My registration")}</h1>
          <p role="alert" className="mt-3">{loadError}</p>
        </>
      ) : (
        <p role="status">{t("Loading …")}</p>
      ),
    );
  }

  const actions = actionsFor(reg);
  const heading = statusHeading(reg, lang);
  const ev = reg.event;

  async function run(kind: "verify" | "cancel" | "attend") {
    setAction(kind);
    setActionError(null);
    try {
      const call = kind === "verify" ? verify : kind === "attend" ? attend : cancel;
      const next = await call<MyRegistration>(token, lang);
      setReg(next);
      setNotice(
        kind === "verify"
          ? t("Thank you, your e-mail address is confirmed.")
          : kind === "attend"
            ? t("Thank you, we are looking forward to seeing you.")
            : t("Your registration has been cancelled. Your place becomes available for others."),
      );
      setConfirmOpen(false);
      // After the update the status block takes the focus (the trigger may be gone).
      setTimeout(() => statusRef.current?.focus(), 0);
    } catch (err) {
      const code = err instanceof PublicError ? err.code : "network";
      setActionError({ code, text: publicErrorText(code, t, err instanceof PublicError ? err.retryAfter : undefined) });
      setConfirmOpen(false);
      setErrorTick((n) => n + 1);
    } finally {
      setAction(null);
    }
  }

  async function saveAnswer(question: Question) {
    const value = submitValue(question, drafts[question.id]);
    if (value === null) {
      setAnswerErrors((e) => ({ ...e, [question.id]: t("Please answer this question.") }));
      return;
    }
    setAnswering(question.id);
    setAnswerErrors((e) => ({ ...e, [question.id]: "" }));
    try {
      const next = await answer<MyRegistration>(token, lang, question.id, value);
      setReg(next);
      setDrafts((d) => resetSavedDraft(d, next.questions.find((q) => q.id === question.id)));
      setEditing((ids) => ids.filter((id) => id !== question.id));
      setActionError(null);
      setNotice(t("Thank you, your answer has been saved."));
      setTimeout(() => statusRef.current?.focus(), 0);
    } catch (err) {
      const code = err instanceof PublicError ? err.code : "network";
      setAnswerErrors((e) => ({
        ...e,
        [question.id]: publicErrorText(code, t, err instanceof PublicError ? err.retryAfter : undefined),
      }));
    } finally {
      setAnswering(null);
    }
  }

  const askField = (question: Question, onCancel?: () => void) => (
    <div key={question.id} id={`ask-${question.id}`} tabIndex={-1}>
      <QuestionField
        question={question}
        value={drafts[question.id] ?? (question.kind === "multi" ? [] : question.kind === "bool" ? null : "")}
        error={answerErrors[question.id] || undefined}
        onChange={(v) => setDrafts((d) => ({ ...d, [question.id]: v }))}
      />
      <div className="mt-3 flex flex-wrap gap-3">
        <button type="button" onClick={() => saveAnswer(question)} disabled={answering !== null} className={primary}>
          {answering === question.id ? t("Sending …") : t("Submit")}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel} disabled={answering !== null} className="rounded-md border border-slate-400 px-5 py-2.5 font-semibold hover:bg-slate-100 disabled:opacity-60 dark:border-slate-500 dark:hover:bg-slate-800">
            {t("Cancel")}
          </button>
        )}
      </div>
    </div>
  );

  const openQuestions = reg.can_answer ? reg.questions.filter((q) => q.open) : [];
  const askBlock = openQuestions.length > 0 && (
    <section
      aria-labelledby="ask-h"
      className="mb-6 rounded-md border-2 border-brand-600 bg-brand-50 p-4 text-slate-900 dark:border-brand-400 dark:bg-slate-900 dark:text-slate-100"
    >
      <h2 id="ask-h" className="text-lg font-semibold">{t("Please answer")}</h2>
      {openQuestions.map((q) => askField(q))}
    </section>
  );

  // Answered questions can be changed while answering is still possible; they replace the static list entry.
  const changeable = reg.can_answer ? reg.questions.filter((q) => !q.open && !isEmptyAnswer(q.answer)) : [];
  const changeableIds = new Set(changeable.map((q) => q.id));

  const row = (label: string, value: ReactNode) => (
    <div className="sm:flex sm:gap-3">
      <dt className="font-semibold sm:w-40 sm:shrink-0">{label}</dt>
      <dd>{value}</dd>
    </div>
  );

  const verifyBlock = actions.verify && (
    <section
      ref={verifyRef}
      tabIndex={-1}
      aria-labelledby="verify-h"
      className="mb-6 rounded-md border-2 border-brand-600 bg-brand-50 p-4 text-slate-900 dark:border-brand-400 dark:bg-slate-900 dark:text-slate-100"
    >
      <h2 id="verify-h" className="text-lg font-semibold">{t("Please confirm your e-mail address")}</h2>
      <p className="mt-1">{t("Your registration only counts once you have confirmed your e-mail address.")}</p>
      <button type="button" onClick={() => run("verify")} disabled={action !== null} className={`mt-3 ${primary}`}>
        {action === "verify" ? t("Sending …") : t("Confirm registration")}
      </button>
      {actionError?.code === "expired" && (
        <p role="alert" className="mt-3">
          {t("The deadline for confirmation has expired. Please register again.")}{" "}
          <a href={`/e/${encodeURIComponent(ev.slug)}?lang=${lang}`} className={link}>
            {t("Register again")}
          </a>
        </p>
      )}
    </section>
  );

  const attendBlock = actions.attend && reg.attendance.due_at && (
    <section
      ref={attendRef}
      tabIndex={-1}
      aria-labelledby="attend-h"
      className="mb-6 rounded-md border-2 border-brand-600 bg-brand-50 p-4 text-slate-900 dark:border-brand-400 dark:bg-slate-900 dark:text-slate-100"
    >
      <h2 id="attend-h" className="text-lg font-semibold">{t("Are you still coming?")}</h2>
      <p className="mt-1">
        {t("Please let us know by {{date}} whether you will attend, so that places you do not need can go to others.", {
          date: formatDateTime(reg.attendance.due_at, lang),
        })}
      </p>
      <div className="mt-3 flex flex-wrap gap-3">
        <button type="button" onClick={() => run("attend")} disabled={action !== null} className={primary}>
          {action === "attend" ? t("Sending …") : t("I am coming")}
        </button>
        <button
          type="button"
          onClick={() => setConfirmOpen(true)}
          disabled={action !== null || !actions.cancel}
          className="rounded-md border border-red-700 px-5 py-2.5 font-semibold text-red-800 hover:bg-red-50 disabled:opacity-60 dark:border-red-400 dark:text-red-200 dark:hover:bg-red-950"
        >
          {t("I am not coming")}
        </button>
      </div>
    </section>
  );

  return wrap(
    <>
      {verifyBlock}
      {attendBlock}
      {askBlock}
      <p className="text-sm text-slate-600 dark:text-slate-300">{t("My registration")}</p>
      <div ref={statusRef} tabIndex={-1} role="status" aria-live="polite" className="mt-1">
        <h1 className="text-3xl font-bold">{t(heading.key, heading.vars)}</h1>
        {notice && <p className="mt-2 font-medium">{notice}</p>}
      </div>
      {actionError && actionError.code !== "expired" && (
        <p ref={errorRef} tabIndex={-1} role="alert" className="mt-3 rounded-md border border-red-700 bg-red-50 p-3 text-red-900 dark:border-red-400 dark:bg-red-950 dark:text-red-100">
          {actionError.text}
        </p>
      )}
      {reg.status === "cancelled" && reg.email_unverified && (
        <p className="mt-3">
          {t("This registration was never confirmed and is no longer valid.")}{" "}
          <a href={`/e/${encodeURIComponent(ev.slug)}?lang=${lang}`} className={link}>
            {t("Register again")}
          </a>
        </p>
      )}
      {reg.status === "waitlisted" && !mailUnverified(reg) && (
        <p className="mt-2">{t("You will be notified by e-mail if a place becomes free.")}</p>
      )}

      <section aria-labelledby="event-h" className="mt-6">
        <h2 id="event-h" className="text-xl font-semibold">{ev.title}</h2>
        {ev.summary && <p className="mt-1 text-slate-600 dark:text-slate-300">{ev.summary}</p>}
        <dl className="mt-3 space-y-2">
          {row(t("Date"), <WhenList lines={formatEventWhen(ev, lang)} />)}
          {ev.location_line && row(t("Location"), <span className="whitespace-pre-line">{ev.location_line}</span>)}
          {ev.directions && row(t("Directions"), <span className="whitespace-pre-line">{ev.directions}</span>)}
          {ev.accessibility && row(t("Accessibility"), <span className="whitespace-pre-line">{ev.accessibility}</span>)}
          {ev.map_url &&
            row(
              t("Map"),
              <a href={ev.map_url} target="_blank" rel="noopener" className={link}>
                {t("Show on map")}
                <span className="sr-only"> ({t("Opens in a new tab")})</span>
              </a>,
            )}
          {actions.onlineLink &&
            row(
              t("Online"),
              <a href={ev.online_url} target="_blank" rel="noopener" className={link}>
                {t("Join online")}
                <span className="sr-only"> ({t("Opens in a new tab")})</span>
              </a>,
            )}
          {ev.contact_email &&
            row(
              t("Contact"),
              <a href={`mailto:${ev.contact_email}`} className={link}>
                {ev.contact_email}
              </a>,
            )}
        </dl>
        <p className="mt-3">
          <a href={`/e/${encodeURIComponent(ev.slug)}?lang=${lang}`} className={link}>
            {t("Event page")}
          </a>
        </p>
      </section>

      {reg.pages.length > 0 && (
        <section aria-labelledby="pages-h" className="mt-6">
          <h2 id="pages-h" className="text-xl font-semibold">{t("Information for participants")}</h2>
          <ul className="mt-3 list-disc space-y-1 pl-5">
            {reg.pages.map((p) => (
              <li key={p.slug}>
                <Link to={`/r/${encodeURIComponent(token)}/${encodeURIComponent(p.slug)}?lang=${lang}`} className={link}>
                  {p.title}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      {reg.submissions && (
        <ContributionList
          token={token}
          eventSlug={ev.slug}
          submissions={reg.submissions}
          onChange={setReg}
          onStale={() => {
            loadRegistration(token, lang).then(setReg, () => undefined);
          }}
        />
      )}

      <MessageList messages={reg.messages} t={t} lang={lang} />

      <section aria-labelledby="mine-h" className="mt-6">
        <h2 id="mine-h" className="text-xl font-semibold">{t("Your details")}</h2>
        <dl className="mt-3 space-y-2">
          {row(t("Name"), reg.name)}
          {row(t("E-mail"), reg.email)}
          {reg.companions > 0 &&
            row(
              t("Companions"),
              <>
                {reg.companions}
                {reg.companion_names && <span className="block whitespace-pre-line">{reg.companion_names}</span>}
              </>,
            )}
          {reg.answers.filter((a) => !changeableIds.has(a.question_id)).map((a) => (
            <div key={a.question_id} className="sm:flex sm:gap-3">
              <dt className="font-semibold sm:w-40 sm:shrink-0">{a.label}</dt>
              <dd className="whitespace-pre-line">{formatAnswer(a.value, t)}</dd>
            </div>
          ))}
        </dl>
        {changeable.map((q) =>
          editing.includes(q.id) ? (
            <div key={q.id} className="mt-3">
              {askField(q, () => setEditing((ids) => ids.filter((id) => id !== q.id)))}
            </div>
          ) : (
            <p key={q.id} id={`ask-${q.id}`} tabIndex={-1} className="mt-2">
              <span className="font-semibold">{q.label}</span>: {answerLabel(q, q.answer, t("Yes"), t("No"))}{" "}
              <button type="button" onClick={() => setEditing((ids) => [...ids, q.id])} className={link}>
                {t("Change")}
                <span className="sr-only">: {q.label}</span>
              </button>
            </p>
          ),
        )}
      </section>

      {actions.calendar && (
        <section aria-labelledby="cal-h" className="mt-6">
          <h2 id="cal-h" className="text-xl font-semibold">{t("Add to your calendar")}</h2>
          <ul className="mt-3 space-y-2">
            {reg.calendar_links.flatMap((l) =>
              [
                ["Google Calendar", l.google],
                ["Outlook / Microsoft 365", l.outlook],
              ].map(([label, href]) => (
                <li key={`${l.day}-${label}`}>
                  <a href={href} target="_blank" rel="noopener noreferrer" className={link}>
                    {calendarLinkLabel(t(label), l, t)}
                    <span className="sr-only"> ({t("Opens in a new tab")})</span>
                  </a>
                </li>
              )),
            )}
            <li>
              <a href={calendarUrl(token)} className={link}>
                {t("Calendar file (Apple, SOGo, Thunderbird …)")}
              </a>
            </li>
          </ul>
        </section>
      )}

      {actions.cancel && (
        <div className="mt-6 flex flex-wrap gap-3">
          {actions.cancel && (
            <button
              ref={cancelTrigger}
              type="button"
              onClick={() => setConfirmOpen(true)}
              disabled={action !== null}
              className="rounded-md border border-red-700 px-5 py-2.5 font-semibold text-red-800 hover:bg-red-50 disabled:opacity-60 dark:border-red-400 dark:text-red-200 dark:hover:bg-red-950"
            >
              {t("Cancel registration")}
            </button>
          )}
        </div>
      )}

      {confirmOpen && (
        <ConfirmDialog
          title={t("Cancel registration?")}
          confirmLabel={t("Yes, cancel registration")}
          safeLabel={t("Do not cancel")}
          busy={action === "cancel"}
          onConfirm={() => run("cancel")}
          onClose={() => {
            if (action === "cancel") return;
            setConfirmOpen(false);
            cancelTrigger.current?.focus();
          }}
        >
          <p>{t("Your place will be released for other people. This cannot be undone.")}</p>
        </ConfirmDialog>
      )}
    </>,
  );
}
