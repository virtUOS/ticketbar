// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { beforeEach, describe, expect, it, vi } from "vitest";
import source from "../../public/embed-resizer.js?raw";

const ORIGIN = "https://tickets.example.org";

type Listener = (event: unknown) => void;

function makeFrame(src: string) {
  const attrs: Record<string, string> = {};
  const listeners: Record<string, Listener> = {};
  return {
    src,
    style: {} as Record<string, string>,
    contentWindow: { postMessage: vi.fn() },
    getAttribute: (k: string) => attrs[k] ?? null,
    setAttribute: (k: string, v: string) => { attrs[k] = v; },
    addEventListener: (type: string, fn: Listener) => { listeners[type] = fn; },
    getBoundingClientRect: () => ({ top: 100 }),
    listeners,
  };
}

let ours: ReturnType<typeof makeFrame>;
let other: ReturnType<typeof makeFrame>;
let message: Listener;
let win: { pageYOffset: number; innerHeight: number; scrollTo: ReturnType<typeof vi.fn> };

function load(scriptSrc = `${ORIGIN}/embed-resizer.js`) {
  const windowListeners: Record<string, Listener> = {};
  win = {
    pageYOffset: 0,
    innerHeight: 800,
    scrollTo: vi.fn(),
    addEventListener: (type: string, fn: Listener) => { windowListeners[type] = fn; },
  } as typeof win;
  const doc = {
    currentScript: { src: scriptSrc },
    getElementsByTagName: () => [ours, other],
    addEventListener: () => {},
  };
  new Function("window", "document", source)(win, doc);
  message = windowListeners.message;
}

beforeEach(() => {
  ours = makeFrame(`${ORIGIN}/embed?event=abc&lang=de`);
  other = makeFrame("https://elsewhere.example/embed?event=abc");
  load();
});

const fromOurs = (data: unknown, origin = ORIGIN) => message({ origin, source: ours.contentWindow, data });

describe("embed-resizer.js", () => {
  it("sets the height of the matching iframe, rounded up", () => {
    fromOurs({ type: "ticketbar:height", height: 641.2 });
    expect(ours.style.height).toBe("642px");
  });

  it("ignores a message from a foreign origin", () => {
    fromOurs({ type: "ticketbar:height", height: 500 }, "https://evil.example");
    expect(ours.style.height).toBeUndefined();
  });

  it("ignores a message from another iframe or window, even with the right origin", () => {
    message({ origin: ORIGIN, source: other.contentWindow, data: { type: "ticketbar:height", height: 500 } });
    message({ origin: ORIGIN, source: {}, data: { type: "ticketbar:height", height: 500 } });
    message({ origin: ORIGIN, source: null, data: { type: "ticketbar:height", height: 500 } });
    expect(ours.style.height).toBeUndefined();
    expect(other.style.height).toBeUndefined();
  });

  it("ignores invalid heights and other message types", () => {
    for (const height of ["500", -1, NaN, Infinity, undefined]) fromOurs({ type: "ticketbar:height", height });
    fromOurs({ type: "orientierbar:height", height: 500 });
    fromOurs(null);
    expect(ours.style.height).toBeUndefined();
  });

  it("caps absurd heights", () => {
    fromOurs({ type: "ticketbar:height", height: 1e9 });
    expect(ours.style.height).toBe("50000px");
  });

  it("scrolls the page when the requested spot is out of view", () => {
    fromOurs({ type: "ticketbar:scroll", top: 1500 });
    expect(win.scrollTo).toHaveBeenCalledWith(0, 1584);
  });

  it("does not scroll when the spot is already visible", () => {
    fromOurs({ type: "ticketbar:scroll", top: 200 });
    expect(win.scrollTo).not.toHaveBeenCalled();
  });

  it("greets only iframes of its own origin, again after their load", () => {
    expect(ours.contentWindow.postMessage).toHaveBeenCalledWith({ type: "ticketbar:hello" }, ORIGIN);
    expect(other.contentWindow.postMessage).not.toHaveBeenCalled();
    ours.listeners.load({ currentTarget: ours });
    expect(ours.contentWindow.postMessage).toHaveBeenCalledTimes(2);
  });

  it("does nothing when it cannot tell its own origin", () => {
    load("");
    expect(message).toBeUndefined();
  });
});
