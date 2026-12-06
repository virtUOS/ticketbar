// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it, vi } from "vitest";
import { loadDirectory, showGuestDirectory } from "./guestDirectory";

const body = {
  folders: [{ slug: "uos", name: "Universität", parent: null, count: 5 }],
  organizers: [{ slug: "vhs", name: "VHS", folder: null, count: 2 }],
};
const ok = (data: unknown) => vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(data) });

describe("loadDirectory", () => {
  it("returns top-level entries with hrefs and counts", async () => {
    const f = ok(body);
    const entries = await loadDirectory(f, "http://api.test");
    expect(entries.map((e) => [e.href, e.count])).toEqual([
      ["/f/uos", 5],
      ["/o/vhs", 2],
    ]);
    expect(f).toHaveBeenCalledWith("http://api.test/api/public/directory/", { credentials: "omit" });
  });
  it("returns [] for an empty directory", async () => {
    expect(await loadDirectory(ok({ folders: [], organizers: [] }), "")).toEqual([]);
  });
  it("returns [] on fetch rejection, HTTP error and bad JSON", async () => {
    expect(await loadDirectory(vi.fn().mockRejectedValue(new Error("x")), "")).toEqual([]);
    expect(await loadDirectory(vi.fn().mockResolvedValue({ ok: false, json: () => Promise.resolve(body) }), "")).toEqual([]);
    expect(await loadDirectory(vi.fn().mockResolvedValue({ ok: true, json: () => Promise.reject(new Error("x")) }), "")).toEqual([]);
    expect(await loadDirectory(ok({ nope: 1 }), "")).toEqual([]);
  });
});

describe("showGuestDirectory", () => {
  it("is true only for guests and the error state", () => {
    expect(showGuestDirectory("guest")).toBe(true);
    expect(showGuestDirectory("error")).toBe(true);
    expect(showGuestDirectory("user")).toBe(false);
    expect(showGuestDirectory("loading")).toBe(false);
  });
});
