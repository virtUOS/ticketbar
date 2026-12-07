// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Display of a venue's details (management SPA). */
import type { Venue } from "../api/types";
import { localized } from "./i18nFields";

export interface VenueFact {
  /** English i18n key of the label. */
  label: string;
  value: string;
  /** The value is a link (map). */
  link?: boolean;
}

// t("Room") t("Address") t("Map link") t("Directions") t("Accessibility")
/** The filled-in details of a venue, in display order, texts in the UI language. */
export function venueFacts(v: Venue, lang: string): VenueFact[] {
  const city = [v.postal_code, v.city].map((s) => s.trim()).filter(Boolean).join(" ");
  const address = [v.street.trim(), city].filter(Boolean).join(", ");
  const facts: VenueFact[] = [
    { label: "Room", value: v.room.trim() },
    { label: "Address", value: address },
    { label: "Map link", value: v.map_url.trim(), link: true },
    { label: "Directions", value: localized(v.directions_de, v.directions_en, lang).trim() },
    { label: "Accessibility", value: localized(v.accessibility_de, v.accessibility_en, lang).trim() },
  ];
  return facts.filter((f) => f.value);
}
