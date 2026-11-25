// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PublicError, listOrganizerEvents } from "../api";
import { EmbedLayout, useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";
import { formatDateTime, formatEventShort } from "../lib/format";
import type { EventState } from "../lib/form";

type ListItem = {
  slug: string;
  title: string;
  summary: string;
  starts_at: string;
  ends_at: string;
  days?: { starts_at: string; ends_at: string }[];
  location_line: string;
  registration_open: boolean;
  state: EventState;
  opens_at: string | null;
};
type OrganizerEvents = { organizer: { slug: string; name: string }; events: ListItem[] };

function StatusText({ item }: { item: ListItem }) {
  const t = useT();
  const lang = useLang();
  switch (item.state) {
    case "open":
      return <>{t("Registration open")}</>;
    case "waitlist":
      return <>{t("Waiting list")}</>;
    case "full":
      return <>{t("Fully booked")}</>;
    case "not_yet":
      return <>{item.opens_at ? t("Registration opens on {{date}}.", { date: formatDateTime(item.opens_at, lang) }) : t("Registration has not opened yet.")}</>;
    default:
      return <>{t("Registration closed")}</>;
  }
}

/** Embed: upcoming events of an organizer; a click opens the event in the same frame. */
export function OrganizerList({ slug }: { slug: string }) {
  const t = useT();
  const lang = useLang();
  const [data, setData] = useState<OrganizerEvents | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    listOrganizerEvents<OrganizerEvents>(slug, lang).then(
      (d) => {
        if (!alive) return;
        setData(d);
        setLoadError(null);
      },
      (err: unknown) => {
        if (!alive) return;
        const code = err instanceof PublicError ? err.code : "network";
        setLoadError(publicErrorText(code, t, err instanceof PublicError ? err.retryAfter : undefined));
      },
    );
    return () => {
      alive = false;
    };
    // `t` changes with `lang` only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug, lang]);

  useEffect(() => {
    document.title = data ? t("Events: {{name}}", { name: data.organizer.name }) : t("Events");
  }, [data?.organizer.name, t]);

  let body;
  if (loadError && !data) {
    body = <p role="alert">{loadError}</p>;
  } else if (!data) {
    body = <p role="status">{t("Loading …")}</p>;
  } else {
    body = (
      <>
        <h1 className="text-2xl font-semibold">{t("Events: {{name}}", { name: data.organizer.name })}</h1>
        {data.events.length === 0 ? (
          <p className="mt-3">{t("There are no upcoming events at the moment.")}</p>
        ) : (
          <ul className="mt-4 space-y-3">
            {data.events.map((item) => (
              <li key={item.slug} className="rounded-md border border-slate-300 p-3 focus-within:ring-2 focus-within:ring-brand-600">
                <p className="text-sm text-slate-700">{formatEventShort(item, lang)}</p>
                <h2 className="text-lg font-semibold">
                  <Link
                    to={`/embed?${new URLSearchParams({ event: item.slug, organizer: slug, lang })}`}
                    className="text-brand-700 underline underline-offset-2 focus:outline-none"
                  >
                    {item.title}
                  </Link>
                </h2>
                {item.location_line && <p className="text-sm text-slate-700 whitespace-pre-line">{item.location_line}</p>}
                {item.summary && <p className="mt-1">{item.summary}</p>}
                <p className="mt-1 text-sm font-medium">
                  <StatusText item={item} />
                </p>
              </li>
            ))}
          </ul>
        )}
      </>
    );
  }
  return <EmbedLayout>{body}</EmbedLayout>;
}
