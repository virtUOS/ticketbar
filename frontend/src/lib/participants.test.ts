// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import {
  bulkResultRows, codeSendRows, exportFilename, filenameFromDisposition, filterFromQuery, queryFromFilter,
  waitlistPlace,
} from "./participants";

const tDe = (key: string, opts?: Record<string, unknown>) =>
  ((de as Record<string, string>)[key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, k: string) => String(opts?.[k] ?? ""));

describe("filterFromQuery", () => {
  it("reads status, quota, q and page", () => {
    expect(filterFromQuery(new URLSearchParams("status=pending&quota=3&q=ada&page=2")))
      .toEqual({ status: "pending", quota: 3, q: "ada", page: 2 });
  });

  it("drops invalid values (the API would answer 400)", () => {
    expect(filterFromQuery(new URLSearchParams("status=bogus&quota=x&page=0&q=")))
      .toEqual({});
    expect(filterFromQuery(new URLSearchParams("quota=-1&page=1.5"))).toEqual({});
  });

  it("reads the attendance filter and drops unknown values", () => {
    expect(filterFromQuery(new URLSearchParams("attendance=open"))).toEqual({ attendance: "open" });
    expect(filterFromQuery(new URLSearchParams("attendance=confirmed"))).toEqual({ attendance: "confirmed" });
    expect(filterFromQuery(new URLSearchParams("attendance=x"))).toEqual({});
    const f = { attendance: "open" as const, status: "confirmed" as const };
    expect(filterFromQuery(new URLSearchParams(queryFromFilter(f)))).toEqual(f);
  });
});

describe("queryFromFilter", () => {
  it("round-trips and leaves out defaults", () => {
    const f = { status: "waitlisted" as const, quota: 2, q: "bob", page: 3 };
    expect(filterFromQuery(new URLSearchParams(queryFromFilter(f)))).toEqual(f);
    expect(queryFromFilter({ page: 1, q: "" })).toBe("");
  });
});

describe("filenameFromDisposition", () => {
  it("reads quoted, plain and RFC 5987 names", () => {
    expect(filenameFromDisposition('attachment; filename="sommerfest-teilnehmende-2027-02-01.csv"'))
      .toBe("sommerfest-teilnehmende-2027-02-01.csv");
    expect(filenameFromDisposition("attachment; filename=a.xlsx")).toBe("a.xlsx");
    expect(filenameFromDisposition("attachment; filename*=UTF-8''f%C3%BCr.csv; filename=\"x.csv\""))
      .toBe("für.csv");
  });

  it("is null without a usable name", () => {
    expect(filenameFromDisposition(null)).toBeNull();
    expect(filenameFromDisposition("attachment")).toBeNull();
    expect(filenameFromDisposition('attachment; filename="../x/"')).toBeNull();
  });
});

describe("exportFilename", () => {
  it("prefers the server's name, else <slug>-teilnehmende.<ext>", () => {
    expect(exportFilename('attachment; filename="s-teilnehmende-2027.csv"', "s", "csv")).toBe("s-teilnehmende-2027.csv");
    expect(exportFilename(null, "sommerfest", "xlsx")).toBe("sommerfest-teilnehmende.xlsx");
  });
});

describe("bulkResultRows", () => {
  it("maps ids to names and results to texts, in the order of the ids", () => {
    const rows = bulkResultRows([7, 9, 11], { results: { "7": "ok", "9": "not_pending", "11": "not_found" } },
      new Map([[7, "Ada"], [9, "Bob"]]), tDe);
    expect(rows).toEqual([
      { id: 7, name: "Ada", ok: true, text: "OK" },
      { id: 9, name: "Bob", ok: false, text: "Nur vorläufige Anmeldungen lassen sich annehmen oder ablehnen." },
      { id: 11, name: "#11", ok: false, text: "Der Eintrag wurde nicht gefunden. Vielleicht wurde er inzwischen gelöscht." },
    ]);
  });
});

describe("codeSendRows", () => {
  it("names each result in German", () => {
    const rows = codeSendRows([1, 2, 3, 4, 5], {
      results: { "1": "sent", "2": "already_sent", "3": "no_email", "4": "not_found", "5": "expired" },
    }, new Map([[1, "a@uos.de"], [2, "b@uos.de"], [3, "ABC"]]), tDe);
    expect(rows.map((r) => [r.name, r.ok, r.text])).toEqual([
      ["a@uos.de", true, "Gesendet"],
      ["b@uos.de", false, "Wurde schon gesendet (zum erneuten Senden „Erneut senden“ wählen)"],
      ["ABC", false, "Keine E-Mail-Adresse hinterlegt"],
      ["#4", false, "Nicht gefunden"],
      ["#5", false, "Code abgelaufen, nicht gesendet"],
    ]);
  });
});

describe("waitlistPlace", () => {
  it("shows the position only for waiting entries with a confirmed address", () => {
    expect(waitlistPlace({ status: "waitlisted", email_unverified: false, waitlist_position: 3 }, tDe)).toBe("Platz 3");
    expect(waitlistPlace({ status: "waitlisted", email_unverified: true, waitlist_position: 3 }, tDe)).toBe("–");
    expect(waitlistPlace({ status: "confirmed", email_unverified: false, waitlist_position: null }, tDe)).toBe("–");
    expect(waitlistPlace({ status: "waitlisted", email_unverified: false, waitlist_position: null }, tDe)).toBe("–");
  });
});
