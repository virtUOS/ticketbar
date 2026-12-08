// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { PublicError, listOrganizerEvents } from "../api";
import { organizerNotice } from "../../lib/directory";
import { Breadcrumbs } from "../components/Breadcrumbs";
import { EmbedLayout, PageLayout, useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";
import { formatDateTime, formatEventShort } from "../lib/format";
import type { EventState } from "../lib/form";
import { listStatus } from "../lib/uniLogin";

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
  uni_state?: EventState;
  opens_at: string | null;
};
type OrganizerEvents = {
  organizer: { slug: string; name: string; folders?: { slug: string; name: string }[] };
  events: ListItem[];
};

function StatusText({ item }: { item: ListItem }) {
  const t = useT();
  const lang = useLang();
  switch (listStatus(item.state, item.uni_state)) {
    case "uni_open":
      return <>{t("Registration open (university login)")}</>;
    case "uni_waitlist":
      return <>{t("Waiting list (university login)")}</>;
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

/** `/o/:slug`: the organizer's page. */
export function OrganizerRoute() {
  const { slug = "" } = useParams();
  return <OrganizerList key={slug} slug={slug} variant="page" />;
}

/** Upcoming events of an organizer. `embed`: a click opens the event in the same
 *  frame; `page`: own page with breadcrumbs, links go to `/e/<slug>`. */
export function OrganizerList({ slug, variant }: { slug: string; variant: "page" | "embed" }) {
  const t = useT();
  const lang = useLang();
  const [data, setData] = useState<OrganizerEvents | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    let alive = true;
    listOrganizerEvents<OrganizerEvents>(slug, lang).then(
      (d) => {
        if (!alive) return;
        setData(d);
        setLoadError(null);
        setNotFound(false);
      },
      (err: unknown) => {
        if (!alive) return;
        const code = err instanceof PublicError ? err.code : "network";
        setNotFound(err instanceof PublicError && err.code === "not_found");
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
    const base = data ? t("Events: {{name}}", { name: data.organizer.name }) : t("Events");
    document.title = variant === "page" ? `${base} – ticketBAR` : base;
  }, [data?.organizer.name, variant, t]);

  const page = variant === "page";
  let body;
  if (notFound && !data) {
    body = (
      <>
        <h1 className="text-2xl font-semibold">{t("Page not found")}</h1>
        <p className="mt-2 text-slate-600 dark:text-slate-300">{t("The page you are looking for does not exist.")}</p>
        <p className="mt-3">
          <a href={`/?lang=${lang}`} className="text-brand-700 underline underline-offset-2 dark:text-brand-300">
            ticketBAR
          </a>
        </p>
      </>
    );
  } else if (loadError && !data) {
    body = <p role="alert">{loadError}</p>;
  } else if (!data) {
    body = <p role="status">{t("Loading …")}</p>;
  } else {
    body = (
      <>
        {page && (
          <Breadcrumbs
            items={[
              { label: "ticketBAR", href: "/" },
              ...(data.organizer.folders ?? []).map((f) => ({ label: f.name, href: `/f/${encodeURIComponent(f.slug)}` })),
              { label: data.organizer.name },
            ]}
          />
        )}
        <h1 className="text-2xl font-semibold">{t("Events: {{name}}", { name: data.organizer.name })}</h1>
        {organizerNotice(data.events) === "empty" ? (
          <p className="mt-3">{page ? t("This organizer has no upcoming events at the moment.") : t("There are no upcoming events at the moment.")}</p>
        ) : (
          <ul className="mt-4 space-y-3">
            {data.events.map((item) => (
              <li key={item.slug} className="rounded-md border border-slate-300 p-3 focus-within:ring-2 focus-within:ring-brand-600">
                <p className="text-sm text-slate-700 dark:text-slate-300">{formatEventShort(item, lang)}</p>
                <h2 className="text-lg font-semibold">
                  <Link
                    to={
                      page
                        ? `/e/${encodeURIComponent(item.slug)}?${new URLSearchParams({ lang })}`
                        : `/embed?${new URLSearchParams({ event: item.slug, organizer: slug, lang })}`
                    }
                    className="text-brand-700 underline underline-offset-2 dark:text-brand-300 focus:outline-none"
                  >
                    {item.title}
                  </Link>
                </h2>
                {item.location_line && <p className="text-sm text-slate-700 dark:text-slate-300 whitespace-pre-line">{item.location_line}</p>}
                {item.summary && <p className="mt-1">{item.summary}</p>}
                <p className="mt-1 text-sm font-medium text-slate-700 dark:text-slate-300">
                  <StatusText item={item} />
                </p>
              </li>
            ))}
          </ul>
        )}
      </>
    );
  }
  if (page) return <PageLayout organizer={data?.organizer.name}>{body}</PageLayout>;
  return <EmbedLayout>{body}</EmbedLayout>;
}
