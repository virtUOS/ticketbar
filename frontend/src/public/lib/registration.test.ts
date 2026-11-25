// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { afterEach, describe, expect, it, vi } from "vitest";
import de from "../locales/de.json";
import {
  actionsFor,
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
  answers: {},
  language: "de",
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
  it("has German texts for all headings", () => {
    const d = de as Record<string, string>;
    for (const k of ["Confirmed", "Provisional", "Declined", "Cancelled", "Waiting list", "Waiting list (place {{n}})", "E-mail not confirmed"]) {
      expect(d[k], k).toBeTruthy();
    }
  });
});

describe("actionsFor", () => {
  it("confirmed: calendar, online link, cancel", () => {
    expect(actionsFor(base)).toEqual({ verify: false, calendar: true, onlineLink: true, cancel: true });
  });
  it("unverified: only verify (and cancel if allowed); no calendar, no online link", () => {
    expect(actionsFor(reg({ email_unverified: true }))).toEqual({
      verify: true,
      calendar: false,
      onlineLink: false,
      cancel: true,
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
  it("cancel follows can_cancel", () => {
    expect(actionsFor(reg({ can_cancel: false })).cancel).toBe(false);
    expect(actionsFor(reg({ status: "cancelled", can_cancel: false }))).toEqual({
      verify: false,
      calendar: false,
      onlineLink: false,
      cancel: false,
    });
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

  it("only ever GETs, also for a ?verify=1 link (the URL is never part of loading)", async () => {
    const calls: { url: string; method: string }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        calls.push({ url: String(url), method: init?.method ?? "GET" });
        const body = String(url).includes("/registrations/") ? base : { questions: [] };
        return new Response(JSON.stringify(body), { status: 200 });
      }),
    );
    const result = await loadRegistration("tok", "de");
    expect(result.registration.status).toBe("confirmed");
    expect(calls.length).toBeGreaterThan(0);
    expect(calls.every((c) => c.method === "GET")).toBe(true);
    expect(calls.some((c) => c.url.includes("/verify/") || c.url.includes("/cancel/"))).toBe(false);
  });

  it("maps question ids to labels; a failing event lookup only drops the labels", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) =>
        String(url).includes("/registrations/")
          ? new Response(JSON.stringify(base), { status: 200 })
          : new Response("{}", { status: 500 }),
      ),
    );
    expect((await loadRegistration("tok", "de")).labels).toEqual({});
  });

  it("rejects with not_found for an unknown token", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ code: "not_found" }), { status: 404 })));
    await expect(loadRegistration("nope", "de")).rejects.toMatchObject({ code: "not_found" });
  });
});
