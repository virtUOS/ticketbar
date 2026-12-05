// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** HTML snippets for embedding an event (or all events of an organizer) in a
 *  TYPO3 page: an iframe on `/embed` plus the resizer script. */

export type EmbedLang = "de" | "en";

const ESCAPES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

/** Escape text for use in element content or a quoted attribute value. */
export const escapeHtml = (text: string): string => text.replace(/[&<>"']/g, (c) => ESCAPES[c]);

/** `origin` comes from window.location and `query` is URL-encoded, so only the title needs escaping. */
function snippet(origin: string, query: string, title: string): string {
  const base = origin.replace(/\/+$/, "");
  return (
    `<iframe src="${base}/embed?${query}" title="${escapeHtml(title)}" ` +
    `style="width:100%;border:0;min-height:640px" loading="lazy"></iframe>` +
    `<script src="${base}/embed-resizer.js" async></script>`
  );
}

/** Registration form of one event. */
export function eventSnippet(origin: string, slug: string, title: string, lang: EmbedLang): string {
  const label = lang === "en" ? "Registration" : "Anmeldung";
  return snippet(origin, `event=${encodeURIComponent(slug)}&lang=${lang}`, `${label}: ${title}`);
}

/** Public program of one event (shows a note until the program is published). */
export function programSnippet(origin: string, slug: string, title: string, lang: EmbedLang): string {
  const label = lang === "en" ? "Program" : "Programm";
  return snippet(origin, `event=${encodeURIComponent(slug)}&view=program&lang=${lang}`, `${label}: ${title}`);
}

/** List of the upcoming events of an organizer. */
export function organizerSnippet(origin: string, slug: string, name: string, lang: EmbedLang): string {
  const label = lang === "en" ? "Events" : "Veranstaltungen";
  return snippet(origin, `organizer=${encodeURIComponent(slug)}&lang=${lang}`, `${label}: ${name}`);
}

/** One info page of an event (the title is the page's own, in the snippet language). */
export function pageSnippet(origin: string, eventSlug: string, pageSlug: string, title: string, lang: EmbedLang): string {
  return snippet(
    origin,
    `event=${encodeURIComponent(eventSlug)}&page=${encodeURIComponent(pageSlug)}&lang=${lang}`,
    title,
  );
}
