// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Structure of the event editor navigation (sections and tabs) and the
 *  remembered tab per event. Storage access never throws. */

export type SectionKey = "setup" | "inform" | "run";
type Store = Pick<Storage, "getItem" | "setItem">;

// t("Overview") t("Participants") t("Messages") t("Quotas & codes") t("Questions") t("Pages") t("Contributions") t("Program") t("Team") t("Settings")
// t("Set up") t("Inform") t("Run")
export const EVENT_SECTIONS: readonly {
  key: SectionKey;
  label: string;
  tabs: readonly { path: string; label: string }[];
}[] = [
  {
    key: "setup", label: "Set up",
    tabs: [
      { path: "", label: "Overview" },
      { path: "kontingente", label: "Quotas & codes" },
      { path: "fragen", label: "Questions" },
      { path: "team", label: "Team" },
      { path: "einstellungen", label: "Settings" },
    ],
  },
  {
    key: "inform", label: "Inform",
    tabs: [
      { path: "seiten", label: "Pages" },
      { path: "mitteilungen", label: "Messages" },
    ],
  },
  {
    key: "run", label: "Run",
    tabs: [
      { path: "teilnehmende", label: "Participants" },
      { path: "beitraege", label: "Contributions" },
      { path: "programm", label: "Program" },
    ],
  },
];

const firstSegment = (subpath: string) => subpath.replace(/^\/+/, "").split("/")[0];
const isKnownTab = (path: string) => EVENT_SECTIONS.some((s) => s.tabs.some((x) => x.path === path));

/** Section of a path below `/veranstaltungen/:id/` (sub-page IDs ignored). */
export function sectionOf(subpath: string): SectionKey {
  const first = firstSegment(subpath);
  return EVENT_SECTIONS.find((s) => s.tabs.some((x) => x.path === first))?.key ?? "setup";
}

/** The tab path (no sub-page) of a path below `/veranstaltungen/:id/`. */
export const tabOf = firstSegment;

const key = (eventId: number) => `ticketbar:event-tab:${eventId}`;

function defaultStore(): Store | undefined {
  try { return globalThis.localStorage; } catch { return undefined; }
}

export function rememberTab(eventId: number, tab: string, storage: Store | undefined = defaultStore()): void {
  if (!isKnownTab(tab)) return;
  try { storage?.setItem(key(eventId), tab); } catch { /* remembering is optional */ }
}

export function rememberedTab(eventId: number, storage: Store | undefined = defaultStore()): string | null {
  try {
    const value = storage?.getItem(key(eventId));
    return value != null && isKnownTab(value) ? value : null;
  } catch {
    return null;
  }
}

/** Link that opens an event on the tab last used there. */
export function eventHref(eventId: number, storage: Store | undefined = defaultStore()): string {
  const tab = rememberedTab(eventId, storage);
  return `/veranstaltungen/${eventId}${tab ? `/${tab}` : ""}`;
}
