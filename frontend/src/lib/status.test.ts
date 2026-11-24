// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import { statusLabel, statusTone } from "./status";

const tDe = (key: string) => (de as Record<string, string>)[key] ?? key;
const tEn = (key: string) => key;

describe("statusLabel", () => {
  it.each([
    ["confirmed", "Bestätigt", "Confirmed"],
    ["pending", "Vorläufig", "Provisional"],
    ["waitlisted", "Nachrückerliste", "Waiting list"],
    ["rejected", "Abgelehnt", "Declined"],
    ["cancelled", "Abgesagt", "Cancelled"],
  ] as const)("%s → %s / %s", (status, german, english) => {
    expect(statusLabel(status, false, tDe)).toBe(german);
    expect(statusLabel(status, false, tEn)).toBe(english);
  });

  it.each(["confirmed", "pending", "waitlisted"] as const)(
    "active %s with unconfirmed mail → Mail unbestätigt",
    (status) => {
      expect(statusLabel(status, true, tDe)).toBe("Mail unbestätigt");
      expect(statusLabel(status, true, tEn)).toBe("Email not confirmed");
    },
  );

  it.each([
    ["rejected", "Abgelehnt"],
    ["cancelled", "Abgesagt"],
  ] as const)("inactive %s ignores the unconfirmed mail", (status, german) => {
    expect(statusLabel(status, true, tDe)).toBe(german);
  });
});

describe("statusTone", () => {
  it("maps every status to a tone", () => {
    expect(statusTone("confirmed")).toBe("ok");
    expect(statusTone("pending")).toBe("warn");
    expect(statusTone("waitlisted")).toBe("brand");
    expect(statusTone("rejected")).toBe("danger");
    expect(statusTone("cancelled")).toBe("muted");
  });
});
