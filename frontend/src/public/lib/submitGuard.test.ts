// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it, vi } from "vitest";
import { createSubmitGuard } from "./submitGuard";

describe("createSubmitGuard", () => {
  it("ignores a second call while the first is pending", async () => {
    const guard = createSubmitGuard();
    let release!: () => void;
    const fn = vi.fn(() => new Promise<string>((r) => (release = () => r("done"))));
    const first = guard.run(fn);
    const second = await guard.run(fn);
    expect(second).toEqual({ ran: false });
    expect(fn).toHaveBeenCalledTimes(1);
    release();
    expect(await first).toEqual({ ran: true, value: "done" });
  });

  it("runs again after completion", async () => {
    const guard = createSubmitGuard();
    const fn = vi.fn(async () => 1);
    await guard.run(fn);
    await guard.run(fn);
    expect(fn).toHaveBeenCalledTimes(2);
  });

  it("releases the guard when the run fails", async () => {
    const guard = createSubmitGuard();
    await expect(guard.run(async () => { throw new Error("boom"); })).rejects.toThrow("boom");
    expect(guard.pending).toBe(false);
    const fn = vi.fn(async () => 1);
    expect(await guard.run(fn)).toEqual({ ran: true, value: 1 });
  });
});
