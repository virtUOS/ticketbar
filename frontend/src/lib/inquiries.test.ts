// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import { ApiError } from "../api/client";
import { answeredText, canSendInquiry, defaultInquiryStatuses, inquiryErrorMessage } from "./inquiries";

type Opts = Record<string, unknown> | undefined;
const interpolate = (text: string, opts: Opts) =>
  text.replace(/\{\{(\w+)\}\}/g, (_, k: string) => String(opts?.[k] ?? ""));
const tDe = (key: string, opts?: Opts) => interpolate((de as Record<string, string>)[key] ?? key, opts);
const tEn = (key: string, opts?: Opts) => interpolate(key, opts);

describe("answeredText", () => {
  it("says how many of the base answered", () => {
    expect(answeredText(34, 50, tDe)).toBe("34 von 50 haben geantwortet");
    expect(answeredText(34, 50, tEn)).toBe("34 of 50 answered");
  });
});

describe("defaultInquiryStatuses", () => {
  it("is confirmed and waitlisted", () => {
    expect(defaultInquiryStatuses()).toEqual(["confirmed", "waitlisted"]);
  });
  it("returns a fresh list each time", () => {
    expect(defaultInquiryStatuses()).not.toBe(defaultInquiryStatuses());
  });
});

describe("canSendInquiry", () => {
  const event = { starts_at: "2027-03-01T10:00:00Z" };
  const before = new Date("2027-02-28T10:00:00Z");
  const after = new Date("2027-03-01T10:00:01Z");
  it("is possible before the start", () => {
    expect(canSendInquiry(event, false, before)).toBe(true);
  });
  it("is not possible from the start on", () => {
    expect(canSendInquiry(event, false, after)).toBe(false);
    expect(canSendInquiry(event, false, new Date(event.starts_at))).toBe(false);
  });
  it("is not possible when the event is read-only", () => {
    expect(canSendInquiry(event, true, before)).toBe(false);
  });
});

describe("inquiryErrorMessage", () => {
  it("uses a follow-up specific text for no_recipients", () => {
    const err = new ApiError(409, "no_recipients");
    expect(inquiryErrorMessage(err, tEn)).toBe("Nobody to ask: everyone has already answered or cannot receive mail.");
    expect(inquiryErrorMessage(err, tDe)).toBe("Niemand zu fragen: Alle haben bereits geantwortet oder können keine Mail erhalten.");
  });
  it("leaves other errors to errorMessage", () => {
    expect(inquiryErrorMessage(new ApiError(409, "event_started"), tEn)).toBe("The event has already started.");
  });
  it("has a German text for the skipped note", () => {
    expect((de as Record<string, string>)["{{count}} people were skipped (already answered, cancelled or e-mail not confirmed)."]).toContain("bereits beantwortet");
  });
});
