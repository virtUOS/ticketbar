// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** University login of the public form: pairing id, popup address, polling
 *  limits and the offer shown on the event page. Pure functions; the proof
 *  itself lives in React state only (never in storage). */
import { API_BASE } from "../api";
import type { Lang } from "../i18n";
import { AVAILABLE, type CodeInfo, type PublicEvent } from "./form";

export type UniProof = {
  /** Sent as `X-Ticketbar-Proof` with the registration. */
  proof: string;
  email: string;
  first_name: string;
  last_name: string;
  expires_at: string;
  /** University quotas whose rule the login meets, with their public state. */
  quotas: { name: string; state: string }[];
};

export const POLL_INTERVAL_MS = 2000;
export const POLL_DEADLINE_MS = 300_000;
/** `type` of the wake-up message the login window posts to its opener. */
export const MESSAGE_TYPE = "ticketbar-uni-login";

/** 32 random bytes, base64url without padding (43 characters). */
export function newPairingId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/** Address of the login window (a GET that only starts the OIDC flow). */
export function startUrl(pairing: string, lang: Lang): string {
  return `${API_BASE}/oidc/participant/start/?pairing=${encodeURIComponent(pairing)}&lang=${lang}`;
}

export function shouldKeepPolling(startedAt: number, now: number): boolean {
  return now - startedAt < POLL_DEADLINE_MS;
}

/** The proof to keep after a failed registration: an expired one is dropped. */
export function proofAfterError(code: string, proof: UniProof | null): UniProof | null {
  return code === "proof_expired" ? null : proof;
}

/** What the event page offers without a proof: a hint next to the public
 *  form, the login as the only way in, the login a uni-only invitation code
 *  needs (`invite`: the valid code of this event), or nothing. Any other
 *  code has its own way in and gets no offer. */
export function uniOffer(
  event: PublicEvent,
  proof: UniProof | null,
  invite: CodeInfo | null = null,
): "none" | "hint" | "only" | "code" {
  if (proof) return "none";
  if (invite) return invite.uni_only && invite.registration_open ? "code" : "none";
  if (!AVAILABLE(event.uni_state)) return "none";
  return AVAILABLE(event.state) ? "hint" : "only";
}

/** Origins the login window may post from: the backend's (API_BASE) and our own. */
export function messageOrigins(): string[] {
  return [...new Set([new URL(API_BASE || "/", location.href).origin, location.origin])];
}

/** Whether a `message` event is the login window's wake-up call. */
export function isLoginMessage(data: unknown, origin: string, allowed: string[]): boolean {
  return (
    allowed.includes(origin) &&
    typeof data === "object" &&
    data !== null &&
    (data as { type?: unknown }).type === MESSAGE_TYPE
  );
}
