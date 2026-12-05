// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useRef, useState } from "react";
import { PublicError, submitContribution, updateContribution, withdrawContribution } from "../api";
import { useLang, useT } from "../layout";
import {
  REASON_TEXTS,
  STATUS_TEXTS,
  draftFromItem,
  emptyContribution,
  type ContributionDraft,
  type ContributionItem,
  type Submissions,
} from "../lib/contribution";
import { publicErrorText } from "../lib/errors";
import { formatProgramDay } from "../lib/program";
import type { MyRegistration } from "../lib/registration";
import { ConfirmDialog } from "./ConfirmDialog";
import { ContributionForm } from "./ContributionForm";

const link = "text-brand-700 underline dark:text-brand-300";
const primary = "rounded-md bg-brand-600 px-5 py-2.5 font-semibold text-white hover:bg-brand-700 disabled:opacity-60";

/** Section "Your contributions" of "My registration". */
export function ContributionList({
  token,
  eventSlug,
  submissions,
  onChange,
  onStale,
}: {
  token: string;
  /** For the link to the public program. */
  eventSlug: string;
  submissions: Submissions;
  /** Receives the updated registration returned by the API. */
  onChange: (next: MyRegistration) => void;
  onStale: () => void;
}) {
  const t = useT();
  const lang = useLang();
  // `null` = no form; `{ id: null }` = new contribution.
  const [form, setForm] = useState<{ id: number | null; draft: ContributionDraft } | null>(null);
  const [withdrawing, setWithdrawing] = useState<ContributionItem | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const noticeRef = useRef<HTMLDivElement>(null);
  const newTrigger = useRef<HTMLButtonElement>(null);
  const trackName = (id: number | null) => submissions.tracks.find((tr) => tr.id === id)?.name;

  const done = (next: MyRegistration, message: string) => {
    onChange(next);
    setForm(null);
    setError(null);
    setNotice(message);
    setTimeout(() => noticeRef.current?.focus(), 0);
  };

  async function save(body: Record<string, unknown>) {
    const id = form?.id ?? null;
    const next =
      id === null
        ? await submitContribution<MyRegistration>(token, body, lang)
        : await updateContribution<MyRegistration>(token, id, body, lang);
    done(next, id === null ? t("Your contribution has been submitted.") : t("Your changes have been saved."));
  }

  async function withdraw() {
    if (!withdrawing || busy) return;
    setBusy(true);
    try {
      done(await withdrawContribution<MyRegistration>(token, withdrawing.id, lang), t("Your contribution has been withdrawn."));
    } catch (err) {
      const code = err instanceof PublicError ? err.code : "network";
      setError(publicErrorText(code, t, err instanceof PublicError ? err.retryAfter : undefined));
      if (code !== "network") onStale();
    } finally {
      setBusy(false);
      setWithdrawing(null);
    }
  }

  const reasonText = !submissions.open && submissions.reason ? REASON_TEXTS[submissions.reason] : null;

  return (
    <section aria-labelledby="contrib-h" className="mt-6">
      <h2 id="contrib-h" className="text-xl font-semibold">{t("Your contributions")}</h2>
      <div ref={noticeRef} tabIndex={-1} role="status" aria-live="polite">
        {notice && <p className="mt-2 font-medium">{notice}</p>}
      </div>
      {submissions.hint && <p className="mt-2 whitespace-pre-line">{submissions.hint}</p>}
      {reasonText && <p className="mt-2">{t(reasonText)}</p>}
      {error && (
        <p role="alert" className="mt-3 rounded-md border border-red-700 bg-red-50 p-3 text-red-900 dark:border-red-400 dark:bg-red-950 dark:text-red-100">
          {error}
        </p>
      )}

      {submissions.items.length > 0 && (
        <ul className="mt-3 space-y-3">
          {submissions.items.map((item) => {
            const editing = form?.id === item.id;
            return (
              <li key={item.id} className="rounded-md border border-slate-300 p-3 dark:border-slate-600">
                <p className="font-semibold">{item.title}</p>
                <p className="text-sm text-slate-600 dark:text-slate-300">
                  {t(STATUS_TEXTS[item.status])} · {t("{{n}} minutes", { n: item.duration_minutes })}
                  {trackName(item.track) && <> · {trackName(item.track)}</>}
                </p>
                {item.placement && (
                  <p className="text-sm text-slate-600 dark:text-slate-300">
                    {item.placement.plenary
                      ? [formatProgramDay(item.placement.date, lang), `${item.placement.start}–${item.placement.end}`, t("Plenary")].join(" · ")
                      : [formatProgramDay(item.placement.date, lang), `${item.placement.start}–${item.placement.end}`, item.placement.room]
                          .filter(Boolean)
                          .join(" · ")}
                  </p>
                )}
                {item.contributors.length > 0 && (
                  <p className="mt-1 text-sm">
                    {item.contributors.map((p) => (p.affiliation ? `${p.name} (${p.affiliation})` : p.name)).join(", ")}
                  </p>
                )}
                {item.abstract && <p className="mt-1 whitespace-pre-line">{item.abstract}</p>}
                {!editing && (item.can_edit || item.can_withdraw) && (
                  <div className="mt-2 flex flex-wrap gap-4">
                    {item.can_edit && (
                      <button type="button" onClick={() => { setNotice(null); setError(null); setForm({ id: item.id, draft: draftFromItem(item) }); }} className={link}>
                        {t("Edit")}
                        <span className="sr-only">: {item.title}</span>
                      </button>
                    )}
                    {item.can_withdraw && (
                      <button type="button" onClick={() => setWithdrawing(item)} className={link}>
                        {t("Withdraw")}
                        <span className="sr-only">: {item.title}</span>
                      </button>
                    )}
                  </div>
                )}
                {editing && form && (
                  <ContributionForm
                    key={`edit-${item.id}`}
                    initial={form.draft}
                    submissions={submissions}
                    editing
                    onSave={save}
                    onCancel={() => setForm(null)}
                    onStale={onStale}
                  />
                )}
              </li>
            );
          })}
        </ul>
      )}

      {submissions.items.some((i) => i.placement) && (
        <p className="mt-3">
          <a href={`/e/${encodeURIComponent(eventSlug)}/program?lang=${lang}`} className={link}>{t("Full program")}</a>
        </p>
      )}

      {submissions.open && (
        <>
          {submissions.remaining !== null && (
            <p className="mt-3 text-sm text-slate-600 dark:text-slate-300">
              {t("{{n}} more possible", { n: submissions.remaining })}
            </p>
          )}
          {form?.id === null ? (
            <ContributionForm
              key="new"
              initial={form.draft}
              submissions={submissions}
              editing={false}
              onSave={save}
              onCancel={() => { setForm(null); newTrigger.current?.focus(); }}
              onStale={onStale}
            />
          ) : (
            <button
              ref={newTrigger}
              type="button"
              onClick={() => { setNotice(null); setError(null); setForm({ id: null, draft: emptyContribution(submissions.durations) }); }}
              className={`mt-3 ${primary}`}
            >
              {t("Submit a contribution")}
            </button>
          )}
        </>
      )}

      {withdrawing && (
        <ConfirmDialog
          title={t("Withdraw contribution?")}
          confirmLabel={t("Yes, withdraw")}
          safeLabel={t("Do not withdraw")}
          busy={busy}
          onConfirm={withdraw}
          onClose={() => { if (!busy) setWithdrawing(null); }}
        >
          <p>{t("“{{title}}” will be withdrawn and no longer be considered. This cannot be undone.", { title: withdrawing.title })}</p>
        </ConfirmDialog>
      )}
    </section>
  );
}
