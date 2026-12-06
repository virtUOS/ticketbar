// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { Event } from "../api/types";
import { isEmptyRichText, overviewForm, overviewPatch, settingsForm, settingsPatch } from "./eventForms";

const event = {
  title_de: "Tag", title_en: "", summary_de: "", summary_en: "",
  description_de: "<p>Hallo</p>", description_en: "",
  // Seconds and an offset: an untouched form must not send them back.
  starts_at: "2027-02-12T14:00:30+01:00", ends_at: "2027-02-12T16:00:00Z",
  days: [{ date: "2027-02-12", start_time: "14:07", duration_minutes: 100 }],
  venue: 3, location_text: "", online_url: "",
  registration_opens_at: null, registration_closes_at: "2027-02-10T12:00:00Z",
  listed: true, require_email_verification: true, verification_hours: 24, max_companions: 0,
  promote_until_hours_before: null, contact_email: "",
  submissions_enabled: false, submissions_open_at: null, submissions_close_at: null,
  submission_durations: [20, 45], submission_limit: null, submission_hint_de: "", submission_hint_en: "",
  reminder_days: [7, 1], attendance_enabled: false, attendance_request_days: 5, attendance_deadline_days: 2,
} as unknown as Event;

describe("overviewPatch", () => {
  it("is empty for an untouched form", () => {
    const f = overviewForm(event);
    expect(overviewPatch(f, { ...f })).toEqual({});
  });
  it("sends days only when they changed (legacy off-grid days stay untouched)", () => {
    const f = overviewForm(event);
    expect(overviewPatch(f, { ...f, days: f.days.map((d) => ({ ...d })) })).toEqual({});
    const days = [...f.days, { date: "2027-02-13", start_time: "10:00", duration_minutes: 120 }];
    expect(overviewPatch(f, { ...f, days })).toEqual({ days });
  });
  it("treats an emptied rich text as unchanged when it was empty", () => {
    const f = overviewForm(event);
    expect(overviewPatch(f, { ...f, description_en: "<p></p>" })).toEqual({});
    expect(overviewPatch(f, { ...f, description_de: "<p></p>" })).toEqual({ description_de: "<p></p>" });
  });
  it("sends other changed fields as they are", () => {
    const f = overviewForm(event);
    expect(overviewPatch(f, { ...f, venue: null, location_text: "Aula" })).toEqual({ venue: null, location_text: "Aula" });
  });
});

describe("settingsPatch", () => {
  it("is empty for an untouched form", () => {
    const f = settingsForm(event);
    expect(settingsPatch(f, { ...f })).toEqual({});
  });
  it("converts numbers, empty promotion limit and dates", () => {
    const f = settingsForm(event);
    expect(settingsPatch(f, {
      ...f, max_companions: "2", promote_until_hours_before: "", registration_closes_at: "", registration_opens_at: "2027-01-01T09:00",
    })).toEqual({ max_companions: 2, registration_closes_at: null, registration_opens_at: "2027-01-01T08:00:00.000Z" });
    expect(settingsPatch(f, { ...f, promote_until_hours_before: "6", contact_email: " a@b.de " }))
      .toEqual({ promote_until_hours_before: 6, contact_email: "a@b.de" });
  });
  it("sends the submission settings", () => {
    const f = settingsForm(event);
    expect(f.submission_durations).toBe("20, 45");
    expect(settingsPatch(f, {
      ...f, submissions_enabled: true, submission_durations: "90,20", submission_limit: "30",
      submissions_close_at: "2027-03-01T12:00", submission_hint_de: "Hinweis",
    })).toEqual({
      submissions_enabled: true, submission_durations: [20, 90], submission_limit: 30,
      submissions_close_at: "2027-03-01T11:00:00.000Z", submission_hint_de: "Hinweis",
    });
    expect(settingsPatch({ ...f, submission_limit: "30" }, { ...f, submission_limit: "" })).toEqual({ submission_limit: null });
    expect(settingsPatch(f, { ...f, submission_durations: "abc" })).toEqual({});
  });
  it("never turns an invalid submission limit into unlimited", () => {
    const f = { ...settingsForm(event), submission_limit: "3" };
    for (const text of ["abc", "1.5", "e"]) {
      const patch = settingsPatch(f, { ...f, submission_limit: text });
      expect(patch).toEqual({ submission_limit: text });
      expect(JSON.parse(JSON.stringify(patch)).submission_limit).not.toBeNull();
    }
    expect(settingsPatch(f, { ...f, submission_limit: " 4 " })).toEqual({ submission_limit: 4 });
  });
  it("sends reminders and attendance settings as numbers and a list", () => {
    const f = settingsForm(event);
    expect(f.reminder_days).toBe("7, 1");
    expect(settingsPatch(f, { ...f, reminder_days: "14,7, 1", attendance_enabled: true, attendance_request_days: "6", attendance_deadline_days: "3" }))
      .toEqual({ reminder_days: [14, 7, 1], attendance_enabled: true, attendance_request_days: 6, attendance_deadline_days: 3 });
    expect(settingsPatch(f, { ...f, reminder_days: "" })).toEqual({ reminder_days: [] });
    expect(settingsPatch(f, { ...f, reminder_days: "x" })).toEqual({});
  });
});

describe("isEmptyRichText", () => {
  it.each([
    ["", true], ["<p></p>", true], ["<p> &nbsp; </p><p><br></p>", true],
    ["<p>x</p>", false], ['<p><img src="/media/a.png"></p>', false],
  ])("%s → %s", (html, empty) => {
    expect(isEmptyRichText(html)).toBe(empty);
  });
});

describe("listed switch", () => {
  it("is part of the settings form and patch", () => {
    const f = settingsForm(event);
    expect(f.listed).toBe(true);
    expect(settingsPatch(f, { ...f })).toEqual({});
    expect(settingsPatch(f, { ...f, listed: false })).toEqual({ listed: false });
  });
});
