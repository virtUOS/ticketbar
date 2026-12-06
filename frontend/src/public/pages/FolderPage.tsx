// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { folderView, type Directory } from "../../lib/directory";
import { PublicError, getDirectory } from "../api";
import { Breadcrumbs } from "../components/Breadcrumbs";
import { DirectoryList } from "../components/DirectoryList";
import { PageLayout, useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";

/** `/f/:slug`: a folder of organizers (subfolders and organizers with upcoming events). */
export function FolderRoute() {
  const { slug = "" } = useParams();
  return <FolderPage key={slug} slug={slug} />;
}

export function FolderPage({ slug }: { slug: string }) {
  const t = useT();
  const lang = useLang();
  const [dir, setDir] = useState<Directory | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getDirectory(lang).then(
      (d) => {
        if (!alive) return;
        setDir(d);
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
  }, [lang]);

  const view = useMemo(() => (dir ? folderView(dir, slug) : null), [dir, slug]);

  useEffect(() => {
    document.title =
      view?.kind === "folder"
        ? `${view.name} – ticketBAR`
        : view?.kind === "missing"
          ? `${t("Page not found")} – ticketBAR`
          : "ticketBAR";
  }, [view, t]);

  let body;
  if (loadError && !dir) {
    body = <p role="alert">{loadError}</p>;
  } else if (!view) {
    body = <p role="status">{t("Loading …")}</p>;
  } else if (view.kind === "missing") {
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
  } else {
    body = (
      <>
        <Breadcrumbs
          items={[
            { label: "ticketBAR", href: "/" },
            ...view.path.map((p, i) => ({ label: p.name, href: i === view.path.length - 1 ? undefined : `/f/${encodeURIComponent(p.slug)}` })),
          ]}
        />
        <h1 className="text-2xl font-semibold">{view.name}</h1>
        {view.entries.length === 0 ? (
          <p className="mt-3">{t("Nothing to show here at the moment.")}</p>
        ) : (
          <DirectoryList entries={view.entries} />
        )}
      </>
    );
  }
  return <PageLayout>{body}</PageLayout>;
}
