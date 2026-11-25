// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { scrollParentTo, startHeightReporting } from "./embed";

let roCallback: () => void = () => {};
const disconnect = vi.fn();

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(cb: () => void) { roCallback = cb; }
      observe() {}
      disconnect = disconnect;
    },
  );
  vi.stubGlobal("requestAnimationFrame", (cb: () => void) => { cb(); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => {});
  vi.stubGlobal("window", { addEventListener() {}, removeEventListener() {} });
});
afterEach(() => vi.unstubAllGlobals());

describe("startHeightReporting", () => {
  it("posts only type and height, rounded up, to any origin", () => {
    const target = { postMessage: vi.fn() };
    const root = { getBoundingClientRect: () => ({ height: 120.2 }) } as unknown as Element;
    startHeightReporting(target, root);
    roCallback();
    expect(target.postMessage).toHaveBeenCalledWith({ type: "ticketbar:height", height: 121 }, "*");
    expect(Object.keys(target.postMessage.mock.calls[0][0]).sort()).toEqual(["height", "type"]);
  });

  it("does not repeat an unchanged height", () => {
    const target = { postMessage: vi.fn() };
    const root = { getBoundingClientRect: () => ({ height: 50 }) } as unknown as Element;
    startHeightReporting(target, root);
    roCallback();
    roCallback();
    expect(target.postMessage).toHaveBeenCalledTimes(1);
  });

  it("does nothing without a parent window and stops on cleanup", () => {
    const stop = startHeightReporting(null, {} as Element);
    stop();
    expect(disconnect).not.toHaveBeenCalled();
    const target = { postMessage: vi.fn() };
    startHeightReporting(target, { getBoundingClientRect: () => ({ height: 1 }) } as unknown as Element)();
    expect(disconnect).toHaveBeenCalled();
  });
});

describe("hello handshake", () => {
  it("reports again when the parent says hello, and ignores others", () => {
    let handler: (e: unknown) => void = () => {};
    vi.stubGlobal("window", {
      addEventListener: (_: string, fn: (e: unknown) => void) => { handler = fn; },
      removeEventListener() {},
    });
    const target = { postMessage: vi.fn() };
    const root = { getBoundingClientRect: () => ({ height: 70 }) } as unknown as Element;
    startHeightReporting(target, root);
    roCallback();
    expect(target.postMessage).toHaveBeenCalledTimes(1);
    handler({ source: target, data: { type: "ticketbar:hello" } });
    expect(target.postMessage).toHaveBeenCalledTimes(2);
    handler({ source: {}, data: { type: "ticketbar:hello" } });
    handler({ source: target, data: { type: "other" } });
    handler({ source: target, data: null });
    expect(target.postMessage).toHaveBeenCalledTimes(2);
  });
});

describe("scrollParentTo", () => {
  it("asks the parent to scroll", () => {
    const target = { postMessage: vi.fn() };
    scrollParentTo(240, target);
    expect(target.postMessage).toHaveBeenCalledWith({ type: "ticketbar:scroll", top: 240 }, "*");
  });
  it("ignores non-finite offsets", () => {
    const target = { postMessage: vi.fn() };
    scrollParentTo(NaN, target);
    expect(target.postMessage).not.toHaveBeenCalled();
  });
});
