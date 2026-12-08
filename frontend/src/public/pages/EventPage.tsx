// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useState, type ReactNode } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { PublicError, checkCode, getEvent, getPreview } from "../api";
import { EventTabs } from "../components/EventTabs";
import { RegistrationForm } from "../components/RegistrationForm";
import { ResultPanel } from "../components/ResultPanel";
import { EmbedLayout, PageLayout, useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";
import { formVisibility, waitlistOnly, type CodeInfo, type PublicEvent, type RegisterResult } from "../lib/form";
import { closedNotice, proofAfterError, uniOffer, type UniProof } from "../lib/uniLogin";
import { UniLogin, UniSignedIn } from "../components/UniLogin";
import { formatDateTime, formatEventWhen } from "../lib/format";
import { WhenList } from "../components/WhenList";

type Variant = "page" | "embed";
type CodeState = { code: string; info: CodeInfo | null; error: string | null };

/** Route wrapper: `/e/:slug`. The embed route renders `EventPage` through `EmbedPage`. */
export function EventRoute() {
  const { slug = "" } = useParams();
  return <EventPage slug={slug} variant="page" />;
}

/** Route wrapper: `/vorschau/:token` (the form as the organizers see it before publishing). */
export function PreviewRoute() {
  const { token = "" } = useParams();
  return <EventPage slug="" variant="page" previewToken={token} />;
}

function Notice({ tone, children }: { tone: "info" | "warn"; children: ReactNode }) {
  const cls =
    tone === "warn"
      ? "border-amber-700 bg-amber-50 text-amber-950 dark:border-amber-400 dark:bg-amber-950 dark:text-amber-100"
      : "border-slate-400 bg-slate-50 dark:border-slate-500 dark:bg-slate-900";
  return <p className={`mt-4 rounded-md border p-3 ${cls}`}>{children}</p>;
}

function Facts({ event }: { event: PublicEvent }) {
  const t = useT();
  const lang = useLang();
  const when = formatEventWhen(event, lang);
  const row = (label: string, value: ReactNode) => (
    <div className="sm:flex sm:gap-3">
      <dt className="font-semibold sm:w-40 sm:shrink-0">{label}</dt>
      <dd>{value}</dd>
    </div>
  );
  return (
    <dl className="mt-3 space-y-2">
      {row(t("Date"), when.length ? <WhenList lines={when} /> : t("Date to be announced"))}
      {event.location_line && row(t("Location"), <span className="whitespace-pre-line">{event.location_line}</span>)}
      {event.directions && row(t("Directions"), <span className="whitespace-pre-line">{event.directions}</span>)}
      {event.accessibility &&
        row(t("Accessibility"), <span className="whitespace-pre-line">{event.accessibility}</span>)}
      {event.map_url &&
        row(
          t("Map"),
          <a href={event.map_url} target="_blank" rel="noopener" className="text-brand-700 underline dark:text-brand-300">
            {t("Show on map")}
            <span className="sr-only"> ({t("Opens in a new tab")})</span>
          </a>,
        )}
      {row(t("Organizer"), event.organizer.name)}
      {event.contact_email &&
        row(
          t("Contact"),
          <a href={`mailto:${event.contact_email}`} className="text-brand-700 underline dark:text-brand-300">
            {event.contact_email}
          </a>,
        )}
    </dl>
  );
}

/** `back` (embed only): a link shown above the title, e.g. back to the organizer list. */
export function EventPage({
  slug,
  variant,
  back,
  previewToken,
}: {
  slug: string;
  variant: Variant;
  back?: ReactNode;
  /** Preview mode: load by preview token, always show the form, never register. */
  previewToken?: string;
}) {
  const t = useT();
  const lang = useLang();
  const embed = variant === "embed";
  const [params] = useSearchParams();
  const preview = previewToken !== undefined;
  // Invitation codes are ignored in the preview.
  const codeParam = preview ? "" : (params.get("code") ?? "").trim();

  const [event, setEvent] = useState<PublicEvent | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [codeState, setCodeState] = useState<CodeState | null>(null);
  const [result, setResult] = useState<RegisterResult | null>(null);
  // University login: held in state only, gone with the page.
  const [proof, setProof] = useState<UniProof | null>(null);
  const [uniError, setUniError] = useState<string | null>(null);

  // The event is re-fetched on language change; the previous one stays on screen meanwhile.
  useEffect(() => {
    let alive = true;
    const load = preview ? getPreview<PublicEvent>(previewToken, lang) : getEvent<PublicEvent>(slug, lang);
    load.then(
      (data) => {
        if (!alive) return;
        setEvent(data);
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
  }, [slug, lang, previewToken]);

  useEffect(() => {
    if (!codeParam) {
      setCodeState({ code: "", info: null, error: null });
      return;
    }
    let alive = true;
    checkCode<CodeInfo>(codeParam).then(
      (info) => {
        if (!alive) return;
        // A code of another event is as good as unknown.
        if (info.event_slug !== slug) setCodeState({ code: "", info: null, error: "code_unknown" });
        else setCodeState({ code: codeParam, info, error: null });
      },
      (err: unknown) => {
        if (!alive) return;
        setCodeState({ code: "", info: null, error: err instanceof PublicError ? err.code : "network" });
      },
    );
    return () => {
      alive = false;
    };
  }, [codeParam, slug]);

  useEffect(() => {
    if (!preview) return;
    const meta = document.createElement("meta");
    meta.name = "robots";
    meta.content = "noindex";
    document.head.appendChild(meta);
    return () => meta.remove();
  }, [preview]);

  useEffect(() => {
    document.title = embed
      ? t("Registration: {{title}}", { title: event?.title ?? t("Event") })
      : `${event?.title ?? t("Event")} – ticketBAR`;
  }, [embed, event?.title, t]);

  const wrap = (children: ReactNode) =>
    embed ? <EmbedLayout>{children}</EmbedLayout> : <PageLayout organizer={event?.organizer.name}>{children}</PageLayout>;

  if (loadError && !event) {
    return wrap(
      <>
        <h1 className="text-2xl font-semibold">{t("Event")}</h1>
        <p role="alert" className="mt-3">{loadError}</p>
      </>,
    );
  }
  if (!event || !codeState) {
    return wrap(<p role="status">{t("Loading …")}</p>);
  }

  const invited = codeState.info !== null;
  const showForm = formVisibility(
    event.state,
    invited,
    codeState.info?.registration_open ?? false,
    event.uni_state,
    proof,
    preview,
  );
  // No university login in the preview: nothing can be registered there.
  const uni = preview ? "none" : uniOffer(event, proof, codeState.info);
  const onRegisterError = (code: string) => {
    if (proof && proofAfterError(code, proof) === null) {
      setProof(null);
      // Shown once: by the form's summary, or here if the form goes away with the proof.
      const formStays = formVisibility(
        event.state,
        invited,
        codeState.info?.registration_open ?? false,
        event.uni_state,
        null,
      );
      if (!formStays) setUniError(code);
    }
  };
  const notice = closedNotice(event.state, uni);
  let uniNote: string | null = null;
  if (uni === "code") {
    uniNote = t("This invitation is for university members. Please sign in with your university login.");
  } else if (notice === "uni_reserved") {
    uniNote = t("Places for this event are reserved for university members. Please sign in with your university login.");
  } else if (notice === "uni_guests_full") {
    uniNote = t(
      "This event is fully booked for guests. There are places for university members – please sign in with your university login.",
    );
  } else if (uni !== "none") {
    uniNote = t("There are further places for university members.");
  }
  const uniLogin = uni !== "none" && (
    <UniLogin
      slug={event.slug}
      note={uniNote}
      error={uniError}
      onProof={(p) => {
        setUniError(null);
        setProof(p);
      }}
      onError={setUniError}
    />
  );
  const signedIn = proof && <UniSignedIn proof={proof} onSignOut={() => setProof(null)} />;

  let offer: ReactNode = null;
  if (result) {
    offer = <ResultPanel result={result} embed={embed} />;
  } else if (showForm) {
    offer = (
      <section aria-labelledby="register-h" className="mt-6">
        <h2 id="register-h" className="text-xl font-semibold">{t("Registration")}</h2>
        {uniLogin}
        {signedIn}
        {!invited && waitlistOnly(event.state, proof) && (
          <Notice tone="warn">{t("This event is fully booked. You will be put on the waiting list.")}</Notice>
        )}
        <RegistrationForm
          event={event}
          code={codeState.code}
          embed={embed}
          proof={proof}
          onDone={setResult}
          onError={onRegisterError}
          preview={preview}
        />
      </section>
    );
  } else if (proof) {
    // Signed in, but no place the login could take (public ones included).
    offer = (
      <>
        {signedIn}
        <Notice tone="warn">{publicErrorText("no_open_quota", t)}</Notice>
      </>
    );
  } else {
    // With only university places on offer, the login box carries the note.
    let text: string | null = null;
    if (notice === "not_yet") {
      text = event.opens_at
        ? t("Registration opens on {{date}}.", { date: formatDateTime(event.opens_at, lang) })
        : t("Registration has not opened yet.");
    } else if (notice === "full") {
      text = t("This event is fully booked.");
    } else if (notice === "ended") {
      text = t("Registration for this event has ended.");
    }
    offer = (
      <>
        {text && <Notice tone="warn">{text}</Notice>}
        {uniLogin}
      </>
    );
  }

  return wrap(
    <>
      {back}
      {preview && (
        <p
          role="note"
          className="mb-4 rounded-md border border-amber-700 bg-amber-50 p-3 font-medium text-amber-950 dark:border-amber-400 dark:bg-amber-950 dark:text-amber-100"
        >
          {t("Preview – this is how the registration form looks. Registering is not possible here.")}
        </p>
      )}
      {!preview && (
        <EventTabs slug={event.slug} pages={event.pages ?? []} active="" embed={embed} program={event.program ?? false} />
      )}
      <h1 className="text-2xl font-semibold">{event.title}</h1>
      {event.summary && <p className="mt-1 text-slate-600 dark:text-slate-300">{event.summary}</p>}
      <Facts event={event} />
      {event.description && (
        // Already sanitized by the backend (nh3); no extra parsing in the browser.
        <div className="rich-text mt-4" dangerouslySetInnerHTML={{ __html: event.description }} />
      )}
      <p className="mt-4">
        {t("Register for this event here. You will receive a confirmation by e-mail.")}
      </p>
      {codeState.info && !result && (
        <Notice tone="info">{t("Invitation for {{quota}}", { quota: codeState.info.quota_name })}</Notice>
      )}
      {codeState.error && !result && (
        <p role="alert" className="mt-4 rounded-md border border-red-700 bg-red-50 p-3 text-red-900 dark:border-red-400 dark:bg-red-950 dark:text-red-100">
          {publicErrorText(codeState.error, t)}
        </p>
      )}
      {offer}
    </>,
  );
}
