// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de.json";
import {
  FIELD_TEXTS,
  REASON_TEXTS,
  STATUS_TEXTS,
  draftErrors,
  draftFromItem,
  emptyContribution,
  serverFieldErrors,
  toPayload,
  type ContributionDraft,
} from "./contribution";
import { TEXTS } from "./errors";

const valid = (over: Partial<ContributionDraft> = {}): ContributionDraft => ({
  ...emptyContribution([45, 20]),
  title: "Talk",
  consent: true,
  ...over,
});

describe("contribution draft", () => {
  it("preselects the first duration, no consent, no further persons", () => {
    const d = emptyContribution([45, 20]);
    expect(d.duration).toBe(45);
    expect(d.consent).toBe(false);
    expect(d.contributors).toEqual([]);
  });

  it("reports a missing consent", () => {
    expect(draftErrors(valid({ consent: false })).consent).toBe("consent_required");
    expect(draftErrors(valid())).toEqual({});
  });

  it("checks title and duration", () => {
    const e = draftErrors(valid({ title: "  ", duration: null }));
    expect(e.title).toBe("required");
    expect(e.duration_minutes).toBe("required");
  });

  it("marks the row of a further person without a name", () => {
    const e = draftErrors(
      valid({ contributors: [{ name: "Ada", affiliation: "" }, { name: "", affiliation: "Uni" }] }),
    );
    expect(e).toEqual({ "contributor-1": "required" });
  });

  it("removes empty rows from the payload and trims", () => {
    const body = toPayload(
      valid({
        title: " Talk ",
        affiliation: " Uni ",
        contributors: [
          { name: "", affiliation: "" },
          { name: " Ada ", affiliation: "" },
        ],
      }),
    );
    expect(body.title).toBe("Talk");
    expect(body.affiliation).toBe("Uni");
    expect(body.contributors).toEqual([{ name: "Ada", affiliation: "" }]);
  });

  it("splits the submitter from the further persons when editing", () => {
    const d = draftFromItem({
      id: 1, title: "T", abstract: "", duration_minutes: 20, track: null, status: "submitted",
      contributors: [{ name: "Me", affiliation: "Uni", own: true }, { name: "Ada", affiliation: "X", own: false }],
      can_edit: true, can_withdraw: true, placement: null,
    });
    expect(d.affiliation).toBe("Uni");
    expect(d.contributors).toEqual([{ name: "Ada", affiliation: "X" }]);
    expect(d.consent).toBe(false);
  });

  it("finds the submitter by the own mark, not by position", () => {
    const item = {
      id: 1, title: "T", abstract: "", duration_minutes: 20, track: null, status: "submitted" as const,
      can_edit: true, can_withdraw: true, placement: null,
    };
    const reordered = draftFromItem({
      ...item,
      contributors: [{ name: "Ada", affiliation: "X", own: false }, { name: "Me", affiliation: "Uni", own: true }],
    });
    expect(reordered.affiliation).toBe("Uni");
    expect(reordered.contributors).toEqual([{ name: "Ada", affiliation: "X" }]);
    // The team removed the own row: nobody else is taken for the submitter or lost.
    const removed = draftFromItem({
      ...item,
      contributors: [{ name: "Ada", affiliation: "X", own: false }, { name: "Bob", affiliation: "", own: false }],
    });
    expect(removed.affiliation).toBe("");
    expect(removed.contributors).toEqual([{ name: "Ada", affiliation: "X" }, { name: "Bob", affiliation: "" }]);
  });

  it("flattens the server field errors", () => {
    expect(serverFieldErrors({ title: ["required"], contributors: ["too_many"] })).toEqual({
      title: "required",
      contributors: "too_many",
    });
  });

  it("has German texts for everything shown", () => {
    const keys = [
      ...Object.values(FIELD_TEXTS),
      ...Object.values(REASON_TEXTS),
      ...Object.values(STATUS_TEXTS),
      TEXTS.submissions_closed,
      TEXTS.not_eligible,
      TEXTS.submission_limit,
      TEXTS.not_editable,
    ];
    expect(keys.every(Boolean)).toBe(true);
    expect(keys.filter((k) => !(de as Record<string, string>)[k])).toEqual([]);
  });
});
