// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { afterEach, describe, expect, it, vi } from "vitest";
import de from "../locales/de.json";
import {
  actionsFor,
  attendIntent,
  calendarLinkLabel,
  formatAnswer,
  loadRegistration,
  statusHeading,
  type MyRegistration,
} from "./registration";

const base: MyRegistration = {
  status: "confirmed",
  email_unverified: false,
  waitlist_position: null,
  can_cancel: true,
  name: "Ada",
  email: "ada@example.org",
  companions: 0,
  companion_names: "",
  answers: [],
  questions: [],
  can_answer: false,
  language: "de",
  messages: [],
  attendance: { due_at: null, confirmed_at: null, can_confirm: false },
  calendar_links: [],
  pages: [],
  submissions: null,
  event: {
    slug: "hoi-1",
    title: "Opening",
    summary: "",
    starts_at: "2027-02-12T13:00:00Z",
    ends_at: "2027-02-12T16:00:00Z",
    location_line: "HOI",
    directions: "",
    accessibility: "",
    map_url: "",
    online_url: "https://example.org/room",
    contact_email: "hoi@example.org",
  },
};
const reg = (patch: Partial<MyRegistration>): MyRegistration => ({ ...base, ...patch });

describe("statusHeading", () => {
  it("names the statuses as in the spec", () => {
    expect(statusHeading(base).key).toBe("Confirmed");
    expect(statusHeading(reg({ status: "pending" })).key).toBe("Provisional");
    expect(statusHeading(reg({ status: "rejected" })).key).toBe("Declined");
    expect(statusHeading(reg({ status: "cancelled" })).key).toBe("Cancelled");
  });
  it("shows the waiting list place when known", () => {
    expect(statusHeading(reg({ status: "waitlisted", waitlist_position: 3 }))).toEqual({
      key: "Waiting list (place {{n}})",
      vars: { n: 3 },
    });
    expect(statusHeading(reg({ status: "waitlisted" })).key).toBe("Waiting list");
  });
  it("an unconfirmed e-mail comes first", () => {
    expect(statusHeading(reg({ status: "waitlisted", email_unverified: true })).key).toBe("E-mail not confirmed");
  });
  it("an unconfirmed e-mail does not matter once cancelled or declined", () => {
    expect(statusHeading(reg({ status: "cancelled", email_unverified: true })).key).toBe("Cancelled");
    expect(statusHeading(reg({ status: "rejected", email_unverified: true })).key).toBe("Declined");
  });
  it("has German texts for all headings", () => {
    const d = de as Record<string, string>;
    for (const k of ["Confirmed", "Provisional", "Declined", "Cancelled", "Waiting list", "Waiting list (place {{n}})", "E-mail not confirmed"]) {
      expect(d[k], k).toBeTruthy();
    }
  });
});

describe("actionsFor", () => {
  it("confirmed: calendar, online link, cancel", () => {
    expect(actionsFor(base)).toEqual({ verify: false, calendar: true, onlineLink: true, cancel: true, attend: false });
  });
  it("unverified: only verify (and cancel if allowed); no calendar, no online link", () => {
    expect(actionsFor(reg({ email_unverified: true }))).toEqual({
      verify: true,
      calendar: false,
      onlineLink: false,
      cancel: true,
      attend: false,
    });
  });
  it("online link and calendar only when confirmed", () => {
    const a = actionsFor(reg({ status: "pending" }));
    expect(a.calendar).toBe(false);
    expect(a.onlineLink).toBe(false);
  });
  it("no online link without a URL", () => {
    expect(actionsFor(reg({ event: { ...base.event, online_url: "" } })).onlineLink).toBe(false);
  });
  it("no verify button for cancelled or rejected registrations with unverified mail", () => {
    for (const status of ["cancelled", "rejected"]) {
      expect(actionsFor(reg({ status, email_unverified: true, can_cancel: false })).verify).toBe(false);
    }
  });
  it("cancel follows can_cancel", () => {
    expect(actionsFor(reg({ can_cancel: false })).cancel).toBe(false);
    expect(actionsFor(reg({ status: "cancelled", can_cancel: false }))).toEqual({
      verify: false,
      calendar: false,
      onlineLink: false,
      cancel: false,
      attend: false,
    });
  });
  it("attend follows attendance.can_confirm", () => {
    const att = { due_at: "2027-02-10T10:00:00Z", confirmed_at: null };
    expect(actionsFor(reg({ attendance: { ...att, can_confirm: true } })).attend).toBe(true);
    expect(actionsFor(reg({ attendance: { ...att, can_confirm: false } })).attend).toBe(false);
  });
});

describe("statusHeading attendance", () => {
  const due = "2027-02-10T10:00:00Z";
  it("open deadline asks for the confirmation with the date", () => {
    const h = statusHeading(reg({ attendance: { due_at: due, confirmed_at: null, can_confirm: true } }), "de");
    expect(h.key).toBe("Confirmed – please confirm your attendance by {{date}}");
    expect(h.vars?.date).toBe("10.02.2027, 11:00");
  });
  it("confirmed attendance", () => {
    expect(statusHeading(reg({ attendance: { due_at: due, confirmed_at: "2027-02-01T08:00:00Z", can_confirm: false } })).key).toBe(
      "Confirmed – attendance confirmed",
    );
  });
  it("no attendance request: plain Confirmed", () => {
    expect(statusHeading(base).key).toBe("Confirmed");
  });
  it("only for confirmed registrations", () => {
    expect(
      statusHeading(reg({ status: "cancelled", attendance: { due_at: due, confirmed_at: null, can_confirm: true } })).key,
    ).toBe("Cancelled");
  });
  it("has German texts", () => {
    const d = de as Record<string, string>;
    for (const k of ["Confirmed – please confirm your attendance by {{date}}", "Confirmed – attendance confirmed"]) {
      expect(d[k], k).toBeTruthy();
    }
    // wording of the spec (date with time, see the "open deadline" case)
    expect(d["Confirmed – please confirm your attendance by {{date}}"]).toBe("Bestätigt – Zusage ausstehend bis {{date}}");
    expect(d["Confirmed – attendance confirmed"]).toBe("Bestätigt – Teilnahme zugesagt");
  });
});

describe("attendIntent", () => {
  it("reads ?attend=1 and ?attend=0 only", () => {
    expect(attendIntent(new URLSearchParams("attend=1"))).toBe("yes");
    expect(attendIntent(new URLSearchParams("attend=0"))).toBe("no");
    expect(attendIntent(new URLSearchParams("attend=2"))).toBeNull();
    expect(attendIntent(new URLSearchParams(""))).toBeNull();
  });
});

describe("calendarLinkLabel", () => {
  it("adds the day only for multi-day events", () => {
    const t = (k: string, v?: Record<string, string | number>) => (v ? `${k}|${v.n}` : k);
    expect(calendarLinkLabel("Google Calendar", { day: null }, t)).toBe("Google Calendar");
    expect(calendarLinkLabel("Google Calendar", { day: 2 }, t)).toBe("Google Calendar (Day {{n}}|2)");
  });
});

describe("formatAnswer", () => {
  const t = (k: string) => (k === "Yes" ? "Ja" : k === "No" ? "Nein" : k);
  it("formats strings, lists and booleans", () => {
    expect(formatAnswer("x", t)).toBe("x");
    expect(formatAnswer(["a", "b"], t)).toBe("a, b");
    expect(formatAnswer(true, t)).toBe("Ja");
    expect(formatAnswer(false, t)).toBe("Nein");
  });
});

describe("loadRegistration", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("makes exactly one GET and never touches verify/cancel", async () => {
    const calls: { url: string; method: string }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        calls.push({ url: String(url), method: init?.method ?? "GET" });
        return new Response(JSON.stringify(base), { status: 200 });
      }),
    );
    const result = await loadRegistration("tok", "de");
    expect(result.status).toBe("confirmed");
    expect(calls).toHaveLength(1);
    expect(calls[0].method).toBe("GET");
    expect(calls[0].url).not.toMatch(/\/(verify|cancel)\//);
  });

  it("rejects with not_found for an unknown token", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ code: "not_found" }), { status: 404 })));
    await expect(loadRegistration("nope", "de")).rejects.toMatchObject({ code: "not_found" });
  });
});
