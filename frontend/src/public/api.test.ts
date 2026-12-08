// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { afterEach, describe, expect, it, vi } from "vitest";
import {
  PublicError, calendarUrl, cancel, checkCode, claimUniLogin, getEvent, getPreview, getRegistration,
  listOrganizerEvents, register, verify,
} from "./api";

function mockFetch(status: number, body: unknown, raw = false) {
  const fn = vi.fn(async () => ({
    ok: status >= 200 && status < 300,
    status,
    json: async () => {
      if (raw) throw new Error("not json");
      return body;
    },
  }));
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

const failure = (promise: Promise<unknown>) =>
  promise.then(
    () => { throw new Error("expected a rejection"); },
    (e: unknown) => e as PublicError,
  );

describe("public api", () => {
  it("always sends credentials: omit", async () => {
    const fn = mockFetch(200, { slug: "x" });
    await getEvent("x", "de");
    await register("x", { name: "A" });
    expect(fn).toHaveBeenCalledTimes(2);
    for (const call of fn.mock.calls as unknown as [string, RequestInit][]) {
      expect(call[1].credentials).toBe("omit");
    }
  });

  it("builds the endpoint paths", async () => {
    const fn = mockFetch(200, {});
    await getEvent("a b", "en");
    await listOrganizerEvents("org", "de");
    await checkCode("C0DE");
    await getRegistration("tok", "de");
    await verify("tok", "en");
    await cancel("tok", "de");
    const calls = fn.mock.calls as unknown as [string, RequestInit][];
    const urls = calls.map((c) => c[0].replace(/^https?:\/\/[^/]+/, ""));
    expect(urls).toEqual([
      "/api/public/events/a%20b/?lang=en",
      "/api/public/organizers/org/events/?lang=de",
      "/api/public/codes/C0DE/",
      "/api/public/registrations/tok/?lang=de",
      "/api/public/registrations/tok/verify/?lang=en",
      "/api/public/registrations/tok/cancel/?lang=de",
    ]);
    expect(calls.map((c) => c[1].method ?? "GET")).toEqual(["GET", "GET", "GET", "GET", "POST", "POST"]);
  });

  it("posts the registration body as JSON", async () => {
    const fn = mockFetch(201, { status: "pending" });
    await register("x", { name: "A", email: "a@b.de" });
    const call = (fn.mock.calls as unknown as [string, RequestInit][])[0];
    expect(call[1].method).toBe("POST");
    expect(JSON.parse(call[1].body as string)).toEqual({ name: "A", email: "a@b.de" });
  });

  it("throws PublicError with status and code", async () => {
    mockFetch(409, { code: "already_registered" });
    const err = await failure(register("x", {}));
    expect(err).toBeInstanceOf(PublicError);
    expect(err.status).toBe(409);
    expect(err.code).toBe("already_registered");
  });

  it("carries retryAfter for throttled and fields for invalid", async () => {
    mockFetch(429, { code: "throttled", retry_after: 42 });
    const t = await failure(getEvent("x", "de"));
    expect(t.retryAfter).toBe(42);
    mockFetch(400, { code: "invalid", fields: { email: ["bad"] } });
    const i = await failure(register("x", {}));
    expect(i.fields).toEqual({ email: ["bad"] });
  });

  it("maps network failures and non-JSON bodies", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("offline"); }));
    expect(await failure(getEvent("x", "de"))).toMatchObject({ status: 0, code: "network" });
    mockFetch(502, null, true);
    expect(await failure(getEvent("x", "de"))).toMatchObject({ status: 502, code: "http_502" });
  });

  it("register sends the proof header and still omits credentials", async () => {
    const fn = mockFetch(201, { status: "confirmed" });
    await register("x", { name: "A" }, "k");
    const call = (fn.mock.calls as unknown as [string, RequestInit][])[0];
    const headers = call[1].headers as Record<string, string>;
    expect(headers["X-Ticketbar-Proof"]).toBe("k");
    expect(headers["Content-Type"]).toBe("application/json");
    expect(call[1].credentials).toBe("omit");
  });

  it("register without proof sends no proof header", async () => {
    const fn = mockFetch(201, { status: "confirmed" });
    await register("x", { name: "A" });
    const call = (fn.mock.calls as unknown as [string, RequestInit][])[0];
    expect(call[1].headers as Record<string, string>).not.toHaveProperty("X-Ticketbar-Proof");
  });

  it("claimUniLogin posts the pairing and returns the proof or pending", async () => {
    const proof = { proof: "k", email: "a@uni.de", first_name: "A", last_name: "B", expires_at: "x", quotas: [] };
    const fn = mockFetch(200, proof);
    expect(await claimUniLogin("a b", "p".repeat(43))).toEqual(proof);
    const call = (fn.mock.calls as unknown as [string, RequestInit][])[0];
    expect(call[0]).toMatch(/\/api\/public\/events\/a%20b\/uni-login\/$/);
    expect(call[1].method).toBe("POST");
    expect(call[1].credentials).toBe("omit");
    expect(JSON.parse(call[1].body as string)).toEqual({ pairing: "p".repeat(43) });
    mockFetch(202, { code: "proof_pending" });
    expect(await claimUniLogin("x", "p".repeat(43))).toBe("pending");
    mockFetch(400, { code: "proof_no_email" });
    expect(await failure(claimUniLogin("x", "p".repeat(43)))).toMatchObject({ status: 400, code: "proof_no_email" });
  });

  it("getPreview requests the preview endpoint without credentials", async () => {
    const fn = mockFetch(200, { preview: true });
    await getPreview("tok/1", "de");
    const [url, init] = fn.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toMatch(/\/api\/public\/preview\/tok%2F1\/\?lang=de$/);
    expect(init.credentials).toBe("omit");
    mockFetch(404, { code: "preview_expired" });
    expect(await failure(getPreview("tok", "de"))).toMatchObject({ status: 404, code: "preview_expired" });
  });

  it("calendarUrl points at the ics endpoint", () => {
    expect(calendarUrl("tok")).toMatch(/\/api\/public\/registrations\/tok\/calendar\.ics$/);
  });
});
