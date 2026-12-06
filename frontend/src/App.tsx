// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** App shell: header (navigation, account menu or sign-in + preferences),
 *  session context, confirm dialogs; the pages render in the outlet. */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, Navigate, Outlet } from "react-router-dom";
import {
  PreferencesMenu,
  setDefaultContentLang,
  setTranslationEnabled,
} from "@basicbar/ui";
import i18n from "./i18n";
import { api, loginUrl } from "./api";
import { GuestDirectory } from "./components/GuestDirectory";
import { showGuestDirectory } from "./lib/guestDirectory";
import { Logo } from "./components/Logo";
import { ConfirmProvider } from "./components/ConfirmProvider";
import { Nav } from "./components/Nav";
import { UserMenu } from "./components/UserMenu";
import { SessionContext, useSession, type Session } from "./session";

/** The "Sign in" pill of the guest header (same look in every -bar tool). */
const signInPill =
  "rounded-full bg-brand-600 px-4 py-1.5 text-sm font-semibold text-white transition-colors hover:bg-brand-700";

/** "/": signed-in users go to their events; guests see the landing card
 *  (the "login screen" of every -bar tool: centred card, tool name,
 *  one-line description, the sign-in button). */
export function Home() {
  const { t } = useTranslation();
  const session = useSession();
  if (session.state === "loading") return null;
  if (session.state === "user") return <Navigate to="/veranstaltungen" replace />;
  return (
    <>
      <div className="mx-auto max-w-xl rounded-2xl border border-slate-200 p-8 text-center dark:border-slate-800">
        <h1 className="text-3xl font-bold">
          <Logo />
        </h1>
        <p className="mt-3 text-slate-500 dark:text-slate-400">
          {"Anmeldung zu Veranstaltungen"}
        </p>
        <a
          href={loginUrl}
          className="mt-6 inline-block rounded-full bg-brand-600 px-5 py-2 text-sm font-bold text-white transition-colors hover:bg-brand-700"
        >
          {t("Sign in")}
        </a>
      </div>
      {showGuestDirectory(session.state) && <GuestDirectory />}
    </>
  );
}

export default function App() {
  const { t } = useTranslation();
  const [session, setSession] = useState<Session>({ state: "loading" });

  useEffect(() => {
    api
      .whoami()
      .then((data) => {
        setSession(data.authenticated ? { state: "user", whoami: data } : { state: "guest", whoami: data });
        // Content-i18n config for @basicbar/ui's contentLang helpers.
        setDefaultContentLang(data.content_default_language);
        setTranslationEnabled(data.content_translation_enabled);
        if (data.language) void i18n.changeLanguage(data.language);
      })
      .catch(() => setSession({ state: "error" }));
  }, []);

  return (
    <SessionContext.Provider value={session}>
      <ConfirmProvider>
        <div className="flex min-h-screen flex-col">
          <a href="#main" className="skip-link">
            {t("Skip to content")}
          </a>
          <header className="border-b border-slate-100 dark:border-slate-900">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
              <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
                <Link to="/" className="text-lg font-bold">
                  <Logo />
                </Link>
                {session.state === "user" && <Nav whoami={session.whoami} />}
              </div>
              <div className="flex items-center gap-1">
                {/* Header convention ("Kopfzeile: Anmelden und Kontomenü", @basicbar/ui README):
                    signed in → UserMenu (holds language and appearance); guests → the
                    "Sign in" pill, then PreferencesMenu. */}
                {session.state === "user" ? (
                  <UserMenu whoami={session.whoami} />
                ) : session.state === "guest" || session.state === "error" ? (
                  <>
                    <a href={loginUrl} className={signInPill}>
                      {t("Sign in")}
                    </a>
                    <PreferencesMenu />
                  </>
                ) : null}
              </div>
            </div>
          </header>
          <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
            <Outlet />
          </main>
          <footer className="border-t border-slate-100 dark:border-slate-900">
            <div className="mx-auto flex max-w-6xl flex-wrap gap-x-5 gap-y-2 px-4 py-4 text-sm">
              {/* Plain links: the public pages are a separate bundle (full page load). */}
              <a href="/datenschutz" className="underline underline-offset-2 hover:text-brand-700">
                {t("Privacy")}
              </a>
              <a href="/barrierefreiheit" className="underline underline-offset-2 hover:text-brand-700">
                {t("Accessibility")}
              </a>
            </div>
          </footer>
        </div>
      </ConfirmProvider>
    </SessionContext.Provider>
  );
}
