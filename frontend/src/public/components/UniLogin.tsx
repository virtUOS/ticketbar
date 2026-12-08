// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** University login of the public form: the button that opens the login
 *  window and polls for the result, and the "Signed in as …" line. The proof
 *  is handed up and kept in React state only. */
import { useEffect, useRef, useState } from "react";
import { PublicError, claimUniLogin } from "../api";
import { useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";
import {
  POLL_INTERVAL_MS,
  isLoginMessage,
  messageOrigins,
  newPairingId,
  pollErrorRetries,
  shouldKeepPolling,
  startUrl,
  type UniProof,
} from "../lib/uniLogin";

const WINDOW_NAME = "ticketbar-uni-login";
const WINDOW_FEATURES = "popup,width=520,height=640";
const BUTTON =
  "rounded-md border border-brand-600 px-4 py-2 font-semibold text-brand-700 hover:bg-brand-50 dark:border-brand-300 dark:text-brand-300 dark:hover:bg-slate-800";

/** One login attempt; replaced (and thereby stopped) by the next click. */
type Run = { pairing: string; startedAt: number; timer?: number; busy: boolean; again: boolean };
type Status = "idle" | "waiting" | "blocked" | "timeout";

export function UniLogin({
  slug,
  note,
  error,
  onProof,
  onError,
}: {
  slug: string;
  /** Translated text above the button, if any. */
  note: string | null;
  /** Error code to show (from polling, or an expired proof on registration). */
  error: string | null;
  onProof: (proof: UniProof) => void;
  onError: (code: string | null) => void;
}) {
  const t = useT();
  const lang = useLang();
  const [status, setStatus] = useState<Status>("idle");
  const run = useRef<Run | null>(null);
  // Latest props for the timer and message callbacks.
  const latest = useRef({ slug, onProof, onError });
  useEffect(() => {
    latest.current = { slug, onProof, onError };
  });

  const stop = () => {
    if (run.current?.timer !== undefined) window.clearTimeout(run.current.timer);
    run.current = null;
  };

  // Polls are chained, never parallel: a claimed pairing answers "pending" forever.
  const poll = async (r: Run) => {
    if (run.current !== r) return;
    r.timer = undefined;
    if (!shouldKeepPolling(r.startedAt, Date.now())) {
      stop();
      setStatus("timeout");
      return;
    }
    r.busy = true;
    try {
      const res = await claimUniLogin(latest.current.slug, r.pairing);
      if (run.current !== r) return;
      r.busy = false;
      if (res === "pending") {
        if (r.again) {
          r.again = false;
          void poll(r);
        } else {
          r.timer = window.setTimeout(() => void poll(r), POLL_INTERVAL_MS);
        }
        return;
      }
      stop();
      setStatus("idle");
      latest.current.onProof(res);
    } catch (err) {
      if (run.current !== r) return;
      r.busy = false;
      if (pollErrorRetries(err instanceof PublicError ? err.status : 0)) {
        // A passing network or server failure: try again until the deadline.
        r.timer = window.setTimeout(() => void poll(r), POLL_INTERVAL_MS);
        return;
      }
      stop();
      setStatus("idle");
      latest.current.onError(err instanceof PublicError ? err.code : "network");
    }
  };

  useEffect(() => {
    const origins = messageOrigins();
    const onMessage = (e: MessageEvent) => {
      const r = run.current;
      if (!r || !isLoginMessage(e.data, e.origin, origins)) return;
      // Only a wake-up call: poll now instead of at the next tick.
      if (r.busy) {
        r.again = true;
        return;
      }
      if (r.timer !== undefined) window.clearTimeout(r.timer);
      void poll(r);
    };
    window.addEventListener("message", onMessage);
    return () => {
      window.removeEventListener("message", onMessage);
      stop();
    };
    // `poll` only reads refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function start() {
    stop();
    onError(null);
    const pairing = newPairingId();
    // Synchronously in the click handler, else the popup blocker steps in.
    // No "noopener": the window posts its wake-up call to `window.opener`.
    const win = window.open(startUrl(pairing, lang), WINDOW_NAME, WINDOW_FEATURES);
    if (!win) {
      setStatus("blocked");
      return;
    }
    const r: Run = { pairing, startedAt: Date.now(), busy: false, again: false };
    run.current = r;
    setStatus("waiting");
    r.timer = window.setTimeout(() => void poll(r), POLL_INTERVAL_MS);
  }

  return (
    <div className="mt-4 rounded-md border border-slate-400 bg-slate-50 p-3 dark:border-slate-500 dark:bg-slate-900">
      {note && <p className="mb-2">{note}</p>}
      {/* Stays usable while waiting: a new click starts a new login. */}
      <button type="button" onClick={start} className={BUTTON}>
        {t("Sign in with university login")}
      </button>
      <div aria-live="polite">
        {status === "waiting" && <p className="mt-2 text-sm">{t("Waiting for the university login …")}</p>}
        {status === "timeout" && <p className="mt-2">{t("The university login took too long. Please try again.")}</p>}
        {status === "blocked" && (
          <p className="mt-2">
            {t("The login window could not be opened.")}{" "}
            <a
              href={`/e/${encodeURIComponent(slug)}?lang=${lang}`}
              target="_blank"
              rel="noopener"
              className="text-brand-700 underline dark:text-brand-300"
            >
              {t("Sign in on ticketBAR")}
              <span className="sr-only"> ({t("Opens in a new tab")})</span>
            </a>
          </p>
        )}
        {error && (
          <p role="alert" className="mt-2 text-red-800 dark:text-red-300">
            {publicErrorText(error, t)}
          </p>
        )}
      </div>
    </div>
  );
}

export function UniSignedIn({ proof, onSignOut }: { proof: UniProof; onSignOut: () => void }) {
  const t = useT();
  return (
    <p className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-slate-400 bg-slate-50 p-3 dark:border-slate-500 dark:bg-slate-900">
      <span>{t("Signed in as {{email}} (university login)", { email: proof.email })}</span>
      <button type="button" onClick={onSignOut} className="text-brand-700 underline dark:text-brand-300">
        {t("Sign out")}
      </button>
    </p>
  );
}
