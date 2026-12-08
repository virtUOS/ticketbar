// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { makeT } from "../i18n";
import { publicErrorText } from "./errors";

describe("publicErrorText", () => {
  const de = makeT("de");
  const en = makeT("en");

  it("uses the agreed text for already_registered", () => {
    expect(publicErrorText("already_registered", de)).toBe(
      "Sie sind für diese Veranstaltung bereits angemeldet. Den Link zu Ihrer Anmeldung finden Sie in der Bestätigungsmail.",
    );
  });

  it("has a text for preview_expired", () => {
    expect(publicErrorText("preview_expired", en)).toBe(
      "The preview has expired. Please open it again in the management area.",
    );
    expect(publicErrorText("preview_expired", de)).not.toBe(publicErrorText("preview_expired", en));
  });

  it("turns retry_after seconds into whole minutes (at least 1)", () => {
    expect(publicErrorText("throttled", de, 90)).toContain("2 Minuten");
    expect(publicErrorText("throttled", de, 5)).toContain("1 Minute");
    expect(publicErrorText("throttled", en, 600)).toContain("10 minutes");
  });

  it("knows every public code in both languages", () => {
    const codes = [
      "already_registered", "closed", "no_open_quota", "full_closed", "invalid_answers",
      "too_many_companions", "code_unknown", "code_expired", "code_used_up",
      "code_email_mismatch", "expired", "not_verifiable", "not_cancellable", "not_confirmable", "not_answerable", "not_pending",
      "not_found", "preview_expired", "throttled", "invalid_json", "invalid", "network",
      "uni_login_required", "uni_rule_mismatch", "proof_expired", "proof_no_email",
    ];
    for (const code of codes) {
      for (const t of [de, en]) {
        const text = publicErrorText(code, t, 60);
        expect(text, code).not.toBe("");
        expect(text, code).not.toContain(code);
        expect(text, code).not.toContain("{{");
      }
    }
  });

  it("asks to sign in again when the university login has expired", () => {
    expect(publicErrorText("proof_expired", makeT("en"))).toBe(
      "Your university login has expired. Please sign in again.",
    );
  });

  it("falls back to a generic text and never shows the raw code", () => {
    const text = publicErrorText("zzz_unknown_code", de);
    expect(text).not.toContain("zzz_unknown_code");
    expect(text.length).toBeGreaterThan(10);
  });
});
