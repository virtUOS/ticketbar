// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Collapsible details of the chosen venue in the event editor, so the organizer
 *  sees what participants already learn about the place. */
import { useTranslation } from "react-i18next";
import type { Venue } from "../../api/types";
import { venueFacts } from "../../lib/venues";

export function VenueDetails({ venue }: { venue: Venue }) {
  const { t, i18n } = useTranslation();
  const facts = venueFacts(venue, i18n.language);
  return (
    <details className="rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700">
      <summary className="cursor-pointer font-medium text-slate-700 dark:text-slate-200">
        {t("What participants learn about the venue")}
      </summary>
      {facts.length === 0 ? (
        <p className="mt-2 text-slate-600 dark:text-slate-300">
          {t("Only the name. Address, directions and accessibility are maintained under Setup → Venues.")}
        </p>
      ) : (
        <dl className="mt-2 grid gap-x-4 gap-y-1 sm:grid-cols-[max-content_1fr]">
          {facts.map((f) => (
            <div key={f.label} className="contents">
              <dt className="font-medium text-slate-600 dark:text-slate-400">{t(f.label)}</dt>
              <dd className="whitespace-pre-line text-slate-800 dark:text-slate-200">
                {f.link ? (
                  <a href={f.value} target="_blank" rel="noreferrer" className="break-all text-brand-700 underline dark:text-brand-300">
                    {f.value}
                  </a>
                ) : f.value}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </details>
  );
}
