// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { CodeInfo, PublicEvent } from "./form";
import {
  POLL_DEADLINE_MS,
  POLL_INTERVAL_MS,
  closedNotice,
  isLoginMessage,
  listStatus,
  newPairingId,
  pollErrorRetries,
  proofAfterError,
  shouldKeepPolling,
  startUrl,
  uniOffer,
  type UniProof,
} from "./uniLogin";

const PROOF: UniProof = {
  proof: "k",
  email: "a@uni.de",
  first_name: "Ada",
  last_name: "Lovelace",
  expires_at: "2027-01-01T00:00:00Z",
  quotas: [],
};

const ev = (over: Partial<PublicEvent>) => ({ state: "open", uni_state: "closed", ...over }) as PublicEvent;

describe("uni login", () => {
  it("pollingStops", () => {
    expect(POLL_INTERVAL_MS).toBe(2000);
    expect(POLL_DEADLINE_MS).toBe(300_000);
    expect(shouldKeepPolling(0, 299_999)).toBe(true);
    expect(shouldKeepPolling(0, 300_000)).toBe(false);
  });

  it("newPairingId is url-safe and long enough", () => {
    const id = newPairingId();
    expect(id).toMatch(/^[A-Za-z0-9_-]{43}$/);
    expect(newPairingId()).not.toBe(id);
  });

  it("startUrl points at the participant start with pairing and language", () => {
    expect(startUrl("abc_-1", "en")).toMatch(/\/oidc\/participant\/start\/\?pairing=abc_-1&lang=en$/);
  });

  it("proofAfterError", () => {
    expect(proofAfterError("proof_expired", PROOF)).toBeNull();
    expect(proofAfterError("closed", PROOF)).toBe(PROOF);
    expect(proofAfterError("closed", null)).toBeNull();
  });

  it("uniOffer", () => {
    expect(uniOffer(ev({ state: "open", uni_state: "open" }), null)).toBe("hint");
    expect(uniOffer(ev({ state: "waitlist", uni_state: "waitlist" }), null)).toBe("hint");
    expect(uniOffer(ev({ state: "full", uni_state: "open" }), null)).toBe("only");
    expect(uniOffer(ev({ state: "closed", uni_state: "waitlist" }), null)).toBe("only");
    expect(uniOffer(ev({ state: "open", uni_state: "closed" }), null)).toBe("none");
    expect(uniOffer(ev({ state: "full", uni_state: "open" }), PROOF)).toBe("none");
  });

  it("uniOffer with an invitation code: only a uni-only code asks for the login", () => {
    const code = (over: Partial<CodeInfo>): CodeInfo => ({
      event_slug: "x", event_title: "T", quota_name: "VIP", registration_open: true, uni_only: false, ...over,
    });
    const open = ev({ state: "open", uni_state: "open" });
    expect(uniOffer(open, null, code({ uni_only: true }))).toBe("code");
    expect(uniOffer(ev({ state: "closed", uni_state: "closed" }), null, code({ uni_only: true }))).toBe("code");
    expect(uniOffer(open, PROOF, code({ uni_only: true }))).toBe("none");
    expect(uniOffer(open, null, code({ uni_only: true, registration_open: false }))).toBe("none");
    expect(uniOffer(open, null, code({ uni_only: false }))).toBe("none");
    expect(uniOffer(open, null, null)).toBe("hint");
  });

  it("isLoginMessage accepts only the agreed type from an allowed origin", () => {
    const allowed = ["https://tickets.example.org"];
    expect(isLoginMessage({ type: "ticketbar-uni-login" }, "https://tickets.example.org", allowed)).toBe(true);
    expect(isLoginMessage({ type: "ticketbar-uni-login" }, "https://evil.example", allowed)).toBe(false);
    expect(isLoginMessage({ type: "other" }, "https://tickets.example.org", allowed)).toBe(false);
    expect(isLoginMessage("ticketbar-uni-login", "https://tickets.example.org", allowed)).toBe(false);
    expect(isLoginMessage(null, "https://tickets.example.org", allowed)).toBe(false);
  });

  it("closedNotice: the uni note replaces the closed/full text when only uni places are on offer", () => {
    expect(closedNotice("closed", "only")).toBe("uni_reserved");
    expect(closedNotice("full", "only")).toBe("uni_guests_full");
    expect(closedNotice("not_yet", "only")).toBe("not_yet");
    expect(closedNotice("closed", "none")).toBe("ended");
    expect(closedNotice("full", "none")).toBe("full");
    expect(closedNotice("not_yet", "none")).toBe("not_yet");
    expect(closedNotice("closed", "code")).toBe("ended");
  });

  it("listStatus: uni places count when the public ones are not open", () => {
    expect(listStatus("open", "open")).toBe("open");
    expect(listStatus("waitlist", "open")).toBe("waitlist");
    expect(listStatus("closed", "open")).toBe("uni_open");
    expect(listStatus("full", "waitlist")).toBe("uni_waitlist");
    expect(listStatus("not_yet", "open")).toBe("uni_open");
    expect(listStatus("closed", "closed")).toBe("closed");
    expect(listStatus("full", "full")).toBe("full");
    expect(listStatus("closed", undefined)).toBe("closed");
  });

  it("pollErrorRetries: network errors and 5xx keep polling, 4xx end the run", () => {
    expect(pollErrorRetries(0)).toBe(true);
    expect(pollErrorRetries(500)).toBe(true);
    expect(pollErrorRetries(502)).toBe(true);
    expect(pollErrorRetries(503)).toBe(true);
    expect(pollErrorRetries(400)).toBe(false);
    expect(pollErrorRetries(404)).toBe(false);
    expect(pollErrorRetries(410)).toBe(false);
    expect(pollErrorRetries(429)).toBe(false);
  });
});
