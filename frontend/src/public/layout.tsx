// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { createContext, useContext, useEffect, useMemo, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { startHeightReporting } from "./embed";
import { LANGUAGES, makeT, type Lang, type TFn } from "./i18n";
import { detectLanguage, withLanguage } from "./lib/language";

const LangContext = createContext<{ lang: Lang; t: TFn }>({ lang: "de", t: makeT("de") });

/** Language of the current URL (`?lang=`, else browser, else de) for all children. */
export function LangProvider({ children }: { children: ReactNode }) {
  const [params] = useSearchParams();
  const search = params.toString();
  const lang = detectLanguage(search, navigator.languages ?? [navigator.language]);
  const value = useMemo(() => ({ lang, t: makeT(lang) }), [lang]);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export const useLang = () => useContext(LangContext).lang;
export const useT = () => useContext(LangContext).t;

const LANGUAGE_NAMES: Record<Lang, string> = { de: "Deutsch", en: "English" };

/** Switches the language by setting `?lang`; keeps other parameters. */
export function LanguageSwitch() {
  const [params, setParams] = useSearchParams();
  const lang = useLang();
  const t = useT();
  return (
    <nav aria-label={t("Language")} className="flex gap-2 text-sm">
      {LANGUAGES.map((code) => (
        <a
          key={code}
          href={withLanguage(params.toString(), code)}
          lang={code}
          hrefLang={code}
          aria-current={code === lang ? "true" : undefined}
          onClick={(e) => {
            e.preventDefault();
            setParams(new URLSearchParams(withLanguage(params.toString(), code)), { replace: true });
          }}
          className={
            code === lang
              ? "font-semibold text-brand-700 underline underline-offset-4 dark:text-brand-300"
              : "text-slate-600 hover:underline dark:text-slate-300"
          }
        >
          {LANGUAGE_NAMES[code]}
        </a>
      ))}
    </nav>
  );
}

function LegalLinks({ external }: { external: boolean }) {
  const t = useT();
  const lang = useLang();
  const props = external ? { target: "_blank", rel: "noopener" } : {};
  const cls = "text-slate-600 underline underline-offset-2 hover:text-brand-700 dark:text-slate-300";
  return (
    <>
      <a href={`/datenschutz?lang=${lang}`} className={cls} {...props}>
        {t("Privacy")}
        {external && <span className="sr-only"> ({t("Opens in a new tab")})</span>}
      </a>
      <a href={`/barrierefreiheit?lang=${lang}`} className={cls} {...props}>
        {t("Accessibility")}
        {external && <span className="sr-only"> ({t("Opens in a new tab")})</span>}
      </a>
    </>
  );
}

/** Full page: header with wordmark (and organizer), footer with legal links. */
export function PageLayout({ organizer, children }: { organizer?: string; children: ReactNode }) {
  const t = useT();
  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <a href="#main" className="skip-link">{t("Skip to content")}</a>
      <header className="border-b border-slate-200 dark:border-slate-800">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <p className="flex items-baseline gap-3">
            <span className="text-lg font-bold tracking-tight">
              ticket<span className="text-brand-600 dark:text-brand-400">BAR</span>
            </span>
            {organizer && <span className="text-sm text-slate-600 dark:text-slate-300">{organizer}</span>}
          </p>
          <LanguageSwitch />
        </div>
      </header>
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-3xl flex-1 px-4 py-6">
        {children}
      </main>
      <footer className="border-t border-slate-200 dark:border-slate-800">
        <div className="mx-auto flex max-w-3xl flex-wrap gap-x-5 gap-y-2 px-4 py-4 text-sm">
          <LegalLinks external={false} />
        </div>
      </footer>
    </div>
  );
}

/** Embed: no header, slim footer, links open in a new tab; reports its height.
 *  Always the light theme with an explicit background: the host page's colours
 *  are unknown, and an OS dark mode must not produce light text on white. */
export function EmbedLayout({ children }: { children: ReactNode }) {
  useEffect(() => {
    const root = document.documentElement;
    root.classList.remove("dark");
    root.style.colorScheme = "light";
    return startHeightReporting();
  }, []);
  return (
    <div className="bg-white text-slate-900">
      <main id="main" tabIndex={-1} className="px-3 py-3">
        {children}
      </main>
      <footer className="flex flex-wrap gap-x-4 gap-y-1 px-3 pb-3 pt-1 text-xs">
        <LegalLinks external />
      </footer>
    </div>
  );
}
