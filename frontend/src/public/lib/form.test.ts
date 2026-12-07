// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { buildBody, emptyValues, fieldErrorsFromServer, formVisibility, optionLabel, resultMessage, validate, type PublicEvent } from "./form";

const event: PublicEvent = {
  slug: "x",
  organizer: { slug: "o", name: "O" },
  title: "T",
  summary: "",
  description: "",
  starts_at: "2027-02-12T13:00:00Z",
  ends_at: "2027-02-12T16:00:00Z",
  location_line: "",
  directions: "",
  accessibility: "",
  map_url: "",
  contact_email: "",
  max_companions: 2,
  require_email_verification: true,
  registration_open: true,
  state: "open",
  opens_at: null,
  questions: [
    { id: 1, label: "Diet", kind: "choice", options: ["a", "b"], option_labels: ["a", "b"], hint: "", required: true },
    { id: 2, label: "Days", kind: "multi", options: ["mo", "tu"], option_labels: ["mo", "tu"], hint: "", required: true },
    { id: 3, label: "Bike", kind: "bool", options: [], option_labels: [], hint: "", required: true },
    { id: 4, label: "Note", kind: "text", options: [], option_labels: [], hint: "", required: false },
  ],
  quotas: [],
};

function valid() {
  const v = emptyValues(event, "");
  v.firstName = "Ada";
  v.lastName = "Lovelace";
  v.email = "ada@example.org";
  v.answers = { "1": "a", "2": ["mo"], "3": false, "4": "" };
  return v;
}

describe("validate", () => {
  it("accepts complete input", () => {
    expect(validate(valid(), event)).toEqual({});
  });

  it("requires name and e-mail, rejects a malformed e-mail", () => {
    const v = valid();
    v.firstName = "  ";
    v.lastName = "";
    v.email = "";
    expect(Object.keys(validate(v, event)).sort()).toEqual(["email", "firstName", "lastName"]);
    v.email = "nope@";
    expect(validate(v, event).email).toBeDefined();
  });

  it("requires answers to required questions (multi needs one selection, bool needs a choice)", () => {
    const v = valid();
    v.answers = { "1": "", "2": [], "3": null, "4": "" };
    expect(Object.keys(validate(v, event)).sort()).toEqual(["q1", "q2", "q3"]);
  });

  it("optional text may stay empty; too long text fails", () => {
    const v = valid();
    v.answers["4"] = "x".repeat(2001);
    expect(validate(v, event).q4).toBeDefined();
  });

  it("companions: whole number, at most max_companions", () => {
    const v = valid();
    v.companions = "3";
    expect(validate(v, event).companions).toBeDefined();
    v.companions = "-1";
    expect(validate(v, event).companions).toBeDefined();
    v.companions = "1.5";
    expect(validate(v, event).companions).toBeDefined();
    v.companions = "2";
    expect(validate(v, event).companions).toBeUndefined();
  });

  it("ignores companions when the event allows none", () => {
    const v = valid();
    v.companions = "9";
    expect(validate(v, { ...event, max_companions: 0 }).companions).toBeUndefined();
  });
});

describe("title", () => {
  it("is optional", () => {
    const v = valid();
    v.title = "";
    expect(validate(v, event)).toEqual({});
  });
  it("is sent as three name fields and no name", () => {
    const v = valid();
    v.title = "Dr.";
    v.firstName = "Kim";
    v.lastName = "Muster";
    const body = buildBody(v, event, "de");
    expect(body).toMatchObject({ title: "Dr.", first_name: "Kim", last_name: "Muster" });
    expect(body).not.toHaveProperty("name");
  });
});

describe("buildBody", () => {
  it("trims, keys answers by question id, drops empty optional answers, sends language, code and honeypot", () => {
    const v = valid();
    v.title = " Dr. ";
    v.firstName = " Ada ";
    v.lastName = " Lovelace ";
    v.companions = "1";
    v.companionNames = "Bob";
    v.code = "ABC";
    expect(buildBody(v, event, "en")).toEqual({
      title: "Dr.",
      first_name: "Ada",
      last_name: "Lovelace",
      email: "ada@example.org",
      companions: 1,
      companion_names: "Bob",
      answers: { "1": "a", "2": ["mo"], "3": false },
      language: "en",
      code: "ABC",
      website: "",
    });
  });

  it("sends no companions without companion support", () => {
    const body = buildBody({ ...valid(), companions: "2" }, { ...event, max_companions: 0 }, "de");
    expect(body.companions).toBe(0);
    expect(body.companion_names).toBe("");
  });
});

describe("fieldErrorsFromServer", () => {
  it("maps known fields onto inputs, collects unknown ones", () => {
    const r = fieldErrorsFromServer({ email: ["invalid"], companion_names: ["x"], weird: ["y"] });
    expect(r.fields.email).toBeDefined();
    expect(r.fields.companions).toBeDefined();
    expect(r.fields.weird).toBeUndefined();
    expect(r.general).toBe(true);
  });
  it("no general flag when all fields are known", () => {
    expect(fieldErrorsFromServer({ first_name: ["required"] }).general).toBe(false);
  });
  it("turns error codes into field messages", () => {
    expect(fieldErrorsFromServer({ first_name: ["required"] })).toEqual({
      fields: { firstName: "Please enter your first name." },
      general: false,
    });
    const r = fieldErrorsFromServer({ last_name: ["required"], title: ["max_length"], email: ["invalid"], companions: ["x"] });
    expect(r.fields).toEqual({
      lastName: "Please enter your last name.",
      title: "This entry is too long.",
      email: "Please enter a valid e-mail address.",
      companions: "Please check this entry.",
    });
  });
});

describe("resultMessage", () => {
  it("pending with verification asks to confirm the address", () => {
    expect(resultMessage("pending", true).body).toBe(
      "Please confirm your e-mail address – we have sent you an e-mail.",
    );
  });
  it("confirmed, waitlisted and pending without verification", () => {
    expect(resultMessage("confirmed", false).title).toBe("You are registered");
    expect(resultMessage("waitlisted", false).title).toBe("You are on the waiting list");
    expect(resultMessage("pending", false).title).toBe("Your registration has been received");
  });
  it("verification-required note is appended for waitlisted/confirmed", () => {
    expect(resultMessage("waitlisted", true).body).toContain("confirm your e-mail address");
    expect(resultMessage("confirmed", true).body).toContain("confirm your e-mail address");
  });
  it("unknown status falls back to received", () => {
    expect(resultMessage("whatever", false).title).toBe("Your registration has been received");
  });
});

describe("formVisibility", () => {
  it("invite-only event (public state closed) + valid code: form", () => {
    expect(formVisibility("closed", true, true)).toBe(true);
  });
  it("public not_yet + valid code with open event: form", () => {
    expect(formVisibility("not_yet", true, true)).toBe(true);
  });
  it("public full + valid code: form", () => {
    expect(formVisibility("full", true, true)).toBe(true);
  });
  it("event-level closed + valid code: no form", () => {
    expect(formVisibility("open", true, false)).toBe(false);
  });
  it("preview: always shows the form, whatever the state", () => {
    for (const s of ["full", "closed", "not_yet", "open", "waitlist"] as const) {
      expect(formVisibility(s, false, false, true)).toBe(true);
    }
  });
  it("no code: only open and waitlist show the form", () => {
    expect(formVisibility("open", false, true)).toBe(true);
    expect(formVisibility("waitlist", false, true)).toBe(true);
    for (const s of ["full", "closed", "not_yet"] as const) expect(formVisibility(s, false, true)).toBe(false);
  });
});

describe("optionLabel", () => {
  const q = { ...event.questions[0], options: ["vegetarisch", "vegan"], option_labels: ["vegetarian", "vegan"] };
  it("returns the label at the same position, else the value", () => {
    expect(optionLabel(q, "vegetarisch")).toBe("vegetarian");
    expect(optionLabel(q, "unbekannt")).toBe("unbekannt");
    expect(optionLabel({ ...q, option_labels: [] }, "vegan")).toBe("vegan");
  });
});
