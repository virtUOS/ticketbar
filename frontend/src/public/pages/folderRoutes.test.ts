// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { matchRoutes } from "react-router-dom";
import { routes } from "../router";
import { EventRoute, PreviewRoute } from "./EventPage";
import { FolderRoute } from "./FolderPage";
import { OrganizerRoute } from "./OrganizerList";

const leaf = (path: string) => {
  const matches = matchRoutes(routes, path) ?? [];
  const el = matches[matches.length - 1]?.route.element as { type?: unknown } | undefined;
  return el?.type;
};

describe("folder and organizer routes", () => {
  it("/f/<slug> goes to the folder page", () => expect(leaf("/f/x")).toBe(FolderRoute));
  it("/o/<slug> goes to the organizer page", () => expect(leaf("/o/x")).toBe(OrganizerRoute));
  it("/vorschau/<token> goes to the preview page", () => expect(leaf("/vorschau/abc")).toBe(PreviewRoute));
  it("/e/<slug> still goes to the event", () => expect(leaf("/e/x")).toBe(EventRoute));
});
