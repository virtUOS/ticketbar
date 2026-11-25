// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Einbinden" card of the event overview: copyable HTML snippets for the
 *  TYPO3 editors (this event / all events of the organizer). */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { Event } from "../../api/types";
import { Button, Card, Segmented } from "../../components/ui";
import { eventSnippet, organizerSnippet, type EmbedLang } from "../../lib/embedCode";
import { localized } from "../../lib/i18nFields";

const TOAST_MS = 2500;

function Snippet({ id, label, code, onCopy }: { id: string; label: string; code: string; onCopy: (code: string) => void }) {
  const { t } = useTranslation();
  return (
    <div>
      <label htmlFor={id} className="text-sm font-medium text-slate-700 dark:text-slate-300">{label}</label>
      <textarea id={id} readOnly rows={5} value={code} onFocus={(e) => e.currentTarget.select()}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-slate-50 p-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900" />
      <Button type="button" onClick={() => onCopy(code)}>{t("Copy code")}</Button>
    </div>
  );
}

export function EmbedCode({ event }: { event: Event }) {
  const { t } = useTranslation();
  const [lang, setLang] = useState<EmbedLang>("de");
  const [toast, setToast] = useState("");
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), TOAST_MS);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const origin = window.location.origin;
  const title = localized(event.title_de, event.title_en, lang);
  const eventCode = eventSnippet(origin, event.slug, title, lang);
  const organizerCode = organizerSnippet(origin, event.organizer.slug, event.organizer.name, lang);

  async function copy(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setToast(t("Code copied."));
    } catch {
      setToast(t("Copying failed. Select the code and copy it manually."));
    }
  }

  return (
    <Card className="space-y-4">
      <h2 className="text-base font-semibold">{t("Embed")}</h2>
      <p className="text-sm text-slate-600 dark:text-slate-300">
        {t("Paste this code as \"Plain HTML\" into the TYPO3 page. The registration form then appears directly on the page.")}
      </p>
      <Segmented label={t("Language of the embedded page")} value={lang} onChange={setLang}
                 options={[{ value: "de", label: "Deutsch" }, { value: "en", label: "English" }]} />
      <Snippet id="embed-event" label={t("This event")} code={eventCode} onCopy={copy} />
      <Snippet id="embed-organizer" label={t("All events of {{name}}", { name: event.organizer.name })}
               code={organizerCode} onCopy={copy} />
      <p className="text-sm text-slate-600 dark:text-slate-300">
        {t("The operators must allow the TYPO3 domain for embedding first (TICKETBAR_FRAME_ANCESTORS); otherwise the browser blocks the frame.")}
      </p>
      <p className="text-sm">
        <a href={`/e/${encodeURIComponent(event.slug)}`} target="_blank" rel="noopener"
           className="text-brand-700 underline dark:text-brand-300">
          {t("Open preview")}<span className="sr-only"> ({t("opens in a new tab")})</span>
        </a>
      </p>
      <div aria-live="polite" className="pointer-events-none fixed bottom-4 left-1/2 z-50 -translate-x-1/2">
        {toast && (
          <p className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white shadow-lg dark:bg-slate-100 dark:text-slate-900">
            {toast}
          </p>
        )}
      </div>
    </Card>
  );
}
