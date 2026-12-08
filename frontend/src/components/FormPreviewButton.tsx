// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "View registration form": a real link to the public preview page. The
 *  short-lived token is fetched on display and renewed after 50 minutes, so the
 *  link is a plain <a target="_blank"> (no popup blocker). */
import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Eye } from "lucide-react";
import { getPreviewToken } from "../api/manage";
import { previewTokenStale } from "../lib/previewToken";
import { ErrorNote } from "./ui";

const LINK_CLASS =
  "inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-900/60";

export function FormPreviewButton({ eventId }: { eventId: number }) {
  const { t } = useTranslation();
  const [token, setToken] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const fetchedAt = useRef(0);
  const loading = useRef(false);

  const refresh = useCallback((force: boolean) => {
    if (loading.current) return;
    if (!force && !previewTokenStale(fetchedAt.current, Date.now())) return;
    loading.current = true;
    getPreviewToken(eventId).then(
      (r) => { fetchedAt.current = Date.now(); setToken(r.token); setError(null); },
      (err) => setError(err),
    ).finally(() => { loading.current = false; });
  }, [eventId]);

  useEffect(() => {
    setToken(null);
    fetchedAt.current = 0;
    refresh(true);
    const id = window.setInterval(() => refresh(false), 60 * 1000);
    return () => window.clearInterval(id);
  }, [eventId, refresh]);

  const label = t("View registration form");
  return (
    <span className="inline-flex flex-col items-start gap-2">
      {token ? (
        <a href={`/vorschau/${encodeURIComponent(token)}`} target="_blank" rel="noopener" className={LINK_CLASS}
           onFocus={() => refresh(false)} onMouseEnter={() => refresh(false)}>
          <Eye aria-hidden="true" className="h-4 w-4" />
          {label}<span className="sr-only"> ({t("opens in a new tab")})</span>
        </a>
      ) : (
        <span role="link" aria-disabled="true" className={`${LINK_CLASS} cursor-not-allowed opacity-50`}>
          <Eye aria-hidden="true" className="h-4 w-4" />
          {label}
        </span>
      )}
      <ErrorNote error={error} />
    </span>
  );
}
