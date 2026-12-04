// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import { ApiError } from "../api/client";
import { ERROR_TEXTS, FIELD_ERROR_TEXTS, errorMessage, errorText, fieldError } from "./errors";

type Opts = Record<string, unknown> | undefined;
const interpolate = (text: string, opts: Opts) =>
  text.replace(/\{\{(\w+)\}\}/g, (_, k: string) => String(opts?.[k] ?? ""));
const tDe = (key: string, opts?: Opts) => interpolate((de as Record<string, string>)[key] ?? key, opts);
const tEn = (key: string, opts?: Opts) => interpolate(key, opts);

describe("errorText", () => {
  it.each([
    ["organizer_in_use", "Der Veranstalter hat noch Veranstaltungen"],
    ["venue_in_use", "Der Ort wird noch von Veranstaltungen genutzt"],
    ["last_admin", "letzte Admin"],
    ["already_member", "Diese Adresse gehört bereits zu einem Mitglied."],
    ["already_invited", "Diese Adresse wurde bereits von jemand anderem eingeladen."],
    ["query_too_short", "mindestens 3 Zeichen"],
    ["forbidden", "keine Berechtigung"],
    ["not_found", "nicht gefunden"],
    ["network", "Server ist nicht erreichbar"],
    ["http_429", "Zu viele Anfragen"],
    ["too_long", "zu lang"],
  ])("%s → German text", (code, part) => {
    expect(errorText(code, tDe)).toContain(part);
  });

  it("covers every code the management API returns", () => {
    for (const code of [
      "forbidden", "not_found", "invalid_json", "invalid", "duplicate", "blank", "organizer_in_use",
      "venue_in_use", "last_admin", "query_too_short", "event_locked", "event_cancelled",
      "invalid_transition", "not_publishable", "confirmation_required", "seats_below_held",
      "quota_in_use", "question_in_use", "quota_not_code", "last_member", "invitation_expired",
      "invitation_used", "unverified", "no_seat", "not_pending", "not_waitlisted", "event_started",
      "not_cancellable", "invalid_note", "network", "method_not_allowed", "throttled",
      "code_unknown", "code_expired", "code_used_up", "code_email_mismatch", "slug_conflict",
      "already_member", "already_invited", "no_recipients", "question_has_inquiries",
    ]) {
      expect(ERROR_TEXTS[code], code).toBeDefined();
    }
  });

  it("explains the page slug errors in German", () => {
    expect(errorText("page_slug_taken", tDe)).toContain("schon");
    expect(fieldError({ slug: ["slug_reserved"] }, "slug", tDe)).toContain("reserviert");
    expect(fieldError({ slug: ["page_slug_taken"] }, "slug", tDe)).toContain("schon");
    expect(errorMessage(new ApiError(409, "page_slug_taken", { slug: ["page_slug_taken"] }), tDe, ["slug"]))
      .not.toContain("page_slug_taken");
  });

  it("explains the follow-up question codes without the raw code", () => {
    for (const code of ["no_recipients", "event_started", "question_has_inquiries"]) {
      expect(errorText(code, tDe), code).not.toContain(code);
      expect(errorText(code, tEn), code).not.toContain(code);
    }
    expect(errorText("question_has_inquiries", tDe)).toContain("Nachfrage");
    expect(fieldError({ allow_other: ["allow_other_kind"] }, "allow_other", tDe)).toContain("Einfach- oder Mehrfachauswahl");
  });

  it("explains the organizer member codes in English", () => {
    expect(errorText("already_member", tEn)).toBe("This address already belongs to a member.");
    expect(errorText("already_invited", tEn)).toBe("This address has already been invited by someone else.");
    expect(errorText("last_admin", tEn)).toBe(
      "The last admin cannot be removed or changed. Please make someone else an admin first.",
    );
    expect(errorText("last_admin", tDe)).toBe(
      "Die letzte Admin-Person kann nicht entfernt oder herabgestuft werden. Bitte zuerst jemand anderen zum Admin machen.",
    );
  });

  it("maps http_* by status", () => {
    expect(errorText("http_500", tEn)).toBe("The server reported an error. Please try again later.");
    expect(errorText("http_503", tDe)).toBe("Der Server hat einen Fehler gemeldet. Bitte versuchen Sie es später erneut.");
    expect(errorText("http_404", tEn)).toBe(errorText("not_found", tEn));
    expect(errorText("http_403", tEn)).toBe(errorText("forbidden", tEn));
    expect(errorText("http_418", tEn)).toBe("The request failed (HTTP 418).");
    expect(errorText("http_418", tDe)).toBe("Die Anfrage ist fehlgeschlagen (HTTP 418).");
  });

  it("falls back to a generic text that keeps the code", () => {
    expect(errorText("something_new", tEn)).toBe("Something went wrong (something_new).");
    expect(errorText("something_new", tDe)).toBe("Etwas ist schiefgegangen (something_new).");
    expect(errorText("", tEn)).toBe("Something went wrong ().");
  });

  it("does not treat inherited object keys as codes", () => {
    expect(errorText("constructor", tEn)).toBe("Something went wrong (constructor).");
    expect(fieldError({ x: ["toString"] }, "x", tEn)).toBe("Something went wrong (toString).");
  });

  it("has a German translation for every text", () => {
    const missing = [...Object.values(ERROR_TEXTS), ...Object.values(FIELD_ERROR_TEXTS)].filter(
      (key) => !(key in de),
    );
    expect(missing).toEqual([]);
  });
});

describe("fieldError", () => {
  it("is undefined without errors for the field", () => {
    expect(fieldError(undefined, "name", tEn)).toBeUndefined();
    expect(fieldError({ slug: ["unique"] }, "name", tEn)).toBeUndefined();
    expect(fieldError({ name: [] }, "name", tEn)).toBeUndefined();
  });

  it("uses field wording and joins several codes", () => {
    expect(fieldError({ name: ["required"] }, "name", tEn)).toBe("This field is required.");
    expect(fieldError({ slug: ["unique"] }, "slug", tDe)).toBe("Dieser Wert ist bereits vergeben.");
    expect(fieldError({ group: ["blank", "duplicate"] }, "group", tEn)).toBe(
      "This field is required. This entry already exists.",
    );
  });

  it("explains the attendance codes without raw codes", () => {
    expect(errorText("not_confirmable", tDe)).not.toContain("not_confirmable");
    expect(errorText("not_confirmable", tDe)).toContain("Zusage");
    expect(fieldError({ attendance_deadline_days: ["not_before_request"] }, "attendance_deadline_days", tDe))
      .toBe("Die Frist muss nach der Anfrage liegen (in Tagen vor Beginn gezählt).");
    expect(fieldError({ attendance_request_days: ["min_value"] }, "attendance_request_days", tDe)).toBe("Der Wert ist zu klein.");
    expect(fieldError({ attendance_request_days: ["max_value"] }, "attendance_request_days", tDe)).toBe("Der Wert ist zu groß.");
    expect(fieldError({ reminder_days: ["invalid"] }, "reminder_days", tDe)).toBe("Bitte geben Sie einen gültigen Wert ein.");
    expect(errorMessage(new ApiError(400, "invalid", { attendance_deadline_days: ["not_before_request"] }), tDe))
      .not.toContain("not_before_request");
  });

  it("falls back to the general texts", () => {
    expect(fieldError({ event: ["event_locked"] }, "event", tEn)).toBe(errorText("event_locked", tEn));
  });
});

describe("errorMessage", () => {
  it("translates ApiErrors, keeps strings and other errors", () => {
    expect(errorMessage(new ApiError(409, "venue_in_use"), tEn)).toBe(errorText("venue_in_use", tEn));
    expect(errorMessage("Plain text", tEn)).toBe("Plain text");
    expect(errorMessage(new Error("boom"), tEn)).toBe("boom");
  });

  it("adds non-field errors and fields the form does not show", () => {
    const err = new ApiError(400, "invalid", { non_field_errors: ["ends_before_start"], organizer: ["required"], name: ["blank"] });
    expect(errorMessage(err, tEn, ["name"])).toBe(
      "Please check your entries. The end must be after the start. organizer: This field is required.",
    );
  });
});
