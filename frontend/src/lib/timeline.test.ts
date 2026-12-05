// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { TimelineEntry } from "../api/types";
import de from "../locales/de/translation.json";
import { describeTimeline } from "./timeline";

type Opts = Record<string, unknown> | undefined;
const interpolate = (text: string, opts: Opts) =>
  text.replace(/\{\{(\w+)\}\}/g, (_, k: string) => String(opts?.[k] ?? ""));
const tDe = (key: string, opts?: Opts) => interpolate((de as Record<string, string>)[key] ?? key, opts);
const tEn = (key: string, opts?: Opts) => interpolate(key, opts);

const entry = (kind: string, data: Record<string, unknown> = {}): TimelineEntry => ({
  kind, data, actor_name: null, created_at: "2027-02-12T13:00:00Z",
});

describe("describeTimeline", () => {
  it("registered names the initial status", () => {
    expect(describeTimeline(entry("registered", { status: "waitlisted" }), tDe))
      .toEqual({ title: "Angemeldet", details: ["Status: Nachrückerliste"], note: null });
    expect(describeTimeline(entry("registered", { status: "confirmed" }), tEn).details)
      .toEqual(["Status: Confirmed"]);
  });

  it("verified", () => {
    expect(describeTimeline(entry("verified"), tDe).title).toBe("E-Mail-Adresse bestätigt");
  });

  it("status_changed shows from → to with the status names", () => {
    const d = describeTimeline(entry("status_changed", { from: "pending", to: "confirmed" }), tDe);
    expect(d).toEqual({ title: "Status geändert: Vorläufig → Bestätigt", details: [], note: null });
    expect(describeTimeline(entry("status_changed", { from: "pending", to: "rejected" }), tEn).title)
      .toBe("Status changed: Provisional → Declined");
  });

  it("status_changed marks manual offers, quota moves and returned codes", () => {
    const d = describeTimeline(entry("status_changed", {
      from: "waitlisted", to: "confirmed", manual: true, quota_id: 4, code_returned: true,
    }), tDe);
    expect(d.title).toBe("Status geändert: Nachrückerliste → Bestätigt");
    expect(d.details).toEqual(["manuell", "in ein anderes Kontingent verschoben", "Einladungscode zurückgegeben"]);
  });

  it("cancelled_by_participant names the previous status", () => {
    expect(describeTimeline(entry("cancelled_by_participant", { from: "confirmed" }), tDe))
      .toEqual({ title: "Von der Person selbst abgesagt", details: ["vorher: Bestätigt"], note: null });
  });

  it("event_cancelled", () => {
    expect(describeTimeline(entry("event_cancelled", { from: "pending" }), tDe))
      .toEqual({ title: "Veranstaltung abgesagt", details: ["vorher: Vorläufig"], note: null });
  });

  it("expired", () => {
    const d = describeTimeline(entry("expired", { from: "waitlisted", code_returned: true }), tDe);
    expect(d.title).toBe("Verfallen: E-Mail-Adresse nicht rechtzeitig bestätigt");
    expect(d.details).toEqual(["vorher: Nachrückerliste", "Einladungscode zurückgegeben"]);
  });

  it("note carries the text separately", () => {
    expect(describeTimeline(entry("note", { text: "Rollstuhlplatz" }), tDe))
      .toEqual({ title: "Notiz", details: [], note: "Rollstuhlplatz" });
  });

  it("event_changed lists the changes", () => {
    expect(describeTimeline(entry("event_changed", { changes: ["time", "place"], sequence: 2 }), tDe).title)
      .toBe("Veranstaltung geändert: Zeit, Ort");
    expect(describeTimeline(entry("event_changed", { changes: ["place"] }), tEn).title)
      .toBe("Event changed: place");
    expect(describeTimeline(entry("event_changed", {}), tDe).title).toBe("Veranstaltung geändert");
  });

  it("is robust against unknown kinds and odd data", () => {
    expect(describeTimeline(entry("something_new"), tDe))
      .toEqual({ title: "something_new", details: [], note: null });
    expect(describeTimeline(entry("status_changed", { from: 3, to: "weird" }), tEn).title)
      .toBe("Status changed: ? → weird");
    expect(describeTimeline(entry("note", { text: 5 }), tEn).note).toBe("");
  });

  it("message shows the subject", () => {
    expect(describeTimeline(entry("message", { message_id: 1, subject: "Laptop" }), tEn))
      .toEqual({ title: "Message", details: ["Laptop"], note: null });
    expect(describeTimeline(entry("message", { message_id: 1, subject: "Laptop" }), tDe).title).toBe("Mitteilung");
    expect(describeTimeline(entry("message", { message_id: 1 }), tEn).details).toEqual([]);
  });

  it("labels the reminder and attendance kinds", () => {
    for (const [kind, de_, en] of [
      ["reminder", "Erinnerung", "Reminder"],
      ["attendance_requested", "Zusage angefragt", "Attendance requested"],
      ["attendance_nudged", "Zusage nachgefragt", "Attendance requested again"],
      ["attendance_confirmed", "Teilnahme zugesagt", "Attendance confirmed"],
      ["attendance_released", "Platz freigegeben (keine Zusage)", "Seat released (no confirmation)"],
    ]) {
      expect(describeTimeline(entry(kind), tDe).title).toBe(de_);
      expect(describeTimeline(entry(kind), tEn).title).toBe(en);
    }
  });

  it("contribution entries name the contribution's title", () => {
    for (const [kind, de_, en] of [
      ["contribution_submitted", "Beitrag eingereicht", "Contribution submitted"],
      ["contribution_accepted", "Beitrag angenommen (mitgeteilt)", "Contribution accepted (communicated)"],
      ["contribution_rejected", "Beitrag nicht angenommen (mitgeteilt)", "Contribution not accepted (communicated)"],
      ["contribution_scheduled", "Beitrag eingeplant", "Contribution scheduled"],
    ]) {
      expect(describeTimeline(entry(kind, { item: 4, title: "Mein Vortrag", note: "x" }), tDe))
        .toEqual({ title: de_, details: ["Mein Vortrag"], note: null });
      expect(describeTimeline(entry(kind, { item: 4 }), tEn)).toEqual({ title: en, details: [], note: null });
    }
  });

  it("inquiry and answered name the question when known", () => {
    const label = (id: number) => (id === 7 ? "Allergien?" : undefined);
    expect(describeTimeline(entry("inquiry", { inquiry_id: 3, question_id: 7 }), tDe, label))
      .toEqual({ title: "Nachfrage gesendet", details: ["Allergien?"], note: null });
    expect(describeTimeline(entry("answered", { question_id: 7 }), tEn, label))
      .toEqual({ title: "Answer given", details: ["Allergien?"], note: null });
  });

  it("inquiry and answered work without a known question", () => {
    expect(describeTimeline(entry("inquiry", { inquiry_id: 3, question_id: 9 }), tDe).details).toEqual([]);
    expect(describeTimeline(entry("answered", {}), tDe, () => "x").details).toEqual([]);
  });
});
