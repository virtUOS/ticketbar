// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { PublicError, getPage, getParticipantPage } from "../api";
import { EventTabs } from "../components/EventTabs";
import { EmbedLayout, PageLayout, useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";

type InfoPageData = {
  slug: string;
  title: string;
  /** Sanitized HTML (nh3 in the backend). */
  body: string;
  event: { slug: string; title: string };
  pages: { slug: string; title: string }[];
  /** Program tab shown (published program with items). */
  program: boolean;
};

type Source = { kind: "event"; slug: string } | { kind: "participant"; token: string };

const link = "text-brand-700 underline underline-offset-2 dark:text-brand-300";

/** Personal pages must not be indexed; the tag lives only while this route is shown. */
function useNoIndex(enabled: boolean) {
  useEffect(() => {
    if (!enabled) return;
    const meta = document.createElement("meta");
    meta.name = "robots";
    meta.content = "noindex";
    document.head.appendChild(meta);
    return () => meta.remove();
  }, [enabled]);
}

/** `/e/:slug/:page`: public page of an event. */
export function InfoRoute() {
  const { slug = "", page = "" } = useParams();
  return <InfoPage source={{ kind: "event", slug }} page={page} variant="page" />;
}

/** `/r/:token/:page`: page for confirmed participants. */
export function ParticipantInfoRoute() {
  const { token = "", page = "" } = useParams();
  return <InfoPage source={{ kind: "participant", token }} page={page} variant="page" />;
}

/** `embedBack` (embed only): a link shown above the tabs, e.g. back to the organizer list. */
export function InfoPage({
  source,
  page,
  variant,
  back: embedBack,
}: {
  source: Source;
  page: string;
  variant: "page" | "embed";
  back?: ReactNode;
}) {
  const t = useT();
  const lang = useLang();
  const embed = variant === "embed";
  const participant = source.kind === "participant";
  const sourceKey = source.kind === "event" ? source.slug : source.token;
  const [data, setData] = useState<InfoPageData | null>(null);
  const [missing, setMissing] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  useNoIndex(participant);

  // GET only. Re-fetched on language or page change; the previous page stays meanwhile.
  useEffect(() => {
    let alive = true;
    setMissing(false);
    const load =
      source.kind === "event"
        ? getPage<InfoPageData>(source.slug, page, lang)
        : getParticipantPage<InfoPageData>(source.token, page, lang);
    load.then(
      (next) => {
        if (!alive) return;
        setData(next);
        setLoadError(null);
      },
      (err: unknown) => {
        if (!alive) return;
        if (err instanceof PublicError && err.code === "not_found") {
          setData(null);
          setMissing(true);
        } else {
          setLoadError(publicErrorText(err instanceof PublicError ? err.code : "network", t, err instanceof PublicError ? err.retryAfter : undefined));
        }
      },
    );
    return () => {
      alive = false;
    };
    // `source` is derived from `sourceKey`; `t` changes with `lang` only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceKey, page, lang]);

  useEffect(() => {
    document.title = `${data?.title ?? t("Page")} – ${data?.event.title ?? "ticketBAR"}`;
  }, [data, t]);

  const wrap = (children: ReactNode) =>
    embed ? <EmbedLayout>{children}</EmbedLayout> : <PageLayout>{children}</PageLayout>;

  const back =
    source.kind === "participant" ? (
      <Link to={`/r/${encodeURIComponent(source.token)}?lang=${lang}`} className={link}>
        {t("Back to My registration")}
      </Link>
    ) : (
      <Link
        to={embed ? `/embed?${new URLSearchParams({ event: source.slug, lang })}` : `/e/${encodeURIComponent(source.slug)}?lang=${lang}`}
        className={link}
      >
        {t("Event page")}
      </Link>
    );

  if (missing) {
    return wrap(
      <>
        <h1 className="text-2xl font-semibold">{t("Page not found")}</h1>
        <p className="mt-3">{back}</p>
      </>,
    );
  }
  if (!data) {
    return wrap(
      loadError ? (
        <p role="alert">{loadError}</p>
      ) : (
        <p role="status">{t("Loading …")}</p>
      ),
    );
  }

  return wrap(
    <>
      {participant ? (
        <p className="mb-3">{back}</p>
      ) : (
        <>
          {embedBack}
          <EventTabs slug={data.event.slug} pages={data.pages} active={page} embed={embed} program={data.program} />
        </>
      )}
      {participant && <p className="text-sm text-slate-600 dark:text-slate-300">{data.event.title}</p>}
      <h1 className="text-2xl font-semibold">{data.title}</h1>
      {/* Already sanitized by the backend (nh3); no extra parsing in the browser. */}
      <div className="rich-text mt-4" dangerouslySetInnerHTML={{ __html: data.body }} />
    </>,
  );
}
