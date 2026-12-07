// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Einbinden" card of the event overview: copyable HTML snippets for the
 *  TYPO3 editors (this event / all events of the organizer). */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { listPages } from "../../api/manage";
import type { Event, ManagedPage } from "../../api/types";
import { FormPreviewButton } from "../../components/FormPreviewButton";
import { Toast, useToast } from "../../components/Toast";
import { Button, Card, Segmented } from "../../components/ui";
import { eventSnippet, organizerSnippet, pageSnippet, programSnippet, type EmbedLang } from "../../lib/embedCode";
import { localized } from "../../lib/i18nFields";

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
  const [toast, setToast] = useToast();

  const [pages, setPages] = useState<ManagedPage[]>([]);

  // Only published, public pages can be embedded; a failed load just offers no page snippets.
  useEffect(() => {
    let alive = true;
    listPages(event.id).then(
      (list) => alive && setPages(list.filter((p) => p.is_published && p.visibility === "public")),
      () => alive && setPages([]),
    );
    return () => {
      alive = false;
    };
  }, [event.id]);

  const origin = window.location.origin;
  const title = localized(event.title_de, event.title_en, lang);
  const eventCode = eventSnippet(origin, event.slug, title, lang);
  const programCode = programSnippet(origin, event.slug, title, lang);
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
      {event.status !== "published" && (
        <p className="text-sm font-medium text-amber-800 dark:text-amber-300">{t("Visible only after publishing.")}</p>
      )}
      <Segmented label={t("Language of the embedded page")} value={lang} onChange={setLang}
                 options={[{ value: "de", label: "Deutsch" }, { value: "en", label: "English" }]} />
      <Snippet id="embed-event" label={t("This event")} code={eventCode} onCopy={copy} />
      <Snippet id="embed-program" label={t("Program")} code={programCode} onCopy={copy} />
      <p className="text-sm text-slate-600 dark:text-slate-300">{t("Shows the program once it is published.")}</p>
      <Snippet id="embed-organizer" label={t("All events of {{name}}", { name: event.organizer.name })}
               code={organizerCode} onCopy={copy} />
      {pages.map((p) => (
        <Snippet key={p.id} id={`embed-page-${p.id}`}
                 label={t("Page: {{title}}", { title: localized(p.title_de, p.title_en, lang) })}
                 code={pageSnippet(origin, event.slug, p.slug, localized(p.title_de, p.title_en, lang), lang)}
                 onCopy={copy} />
      ))}
      <p className="text-sm text-slate-600 dark:text-slate-300">
        {t("The operators must allow the TYPO3 domain for embedding first (TICKETBAR_FRAME_ANCESTORS); otherwise the browser blocks the frame.")}
      </p>
      <p className="text-sm">
        <a href={`/e/${encodeURIComponent(event.slug)}`} target="_blank" rel="noopener"
           className="text-brand-700 underline dark:text-brand-300">
          {t("Open preview")}<span className="sr-only"> ({t("opens in a new tab")})</span>
        </a>
      </p>
      <div>
        <FormPreviewButton eventId={event.id} />
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          {t("Shows the registration form as the public page would, also before publishing.")}
        </p>
      </div>
      <Toast message={toast} />
    </Card>
  );
}
