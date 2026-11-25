// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Messages to the embedding page; read by public/embed-resizer.js. */
type Target = Pick<Window, "postMessage">;

/** The parent window when framed, otherwise null (nothing is sent). */
export function parentTarget(): Target | null {
  return window.parent !== window ? window.parent : null;
}

/**
 * Report the height of the document body to the parent, debounced to one
 * message per frame and only when it changed. Target origin "*" is fine: the
 * height is not confidential and the parent origin is not reliably known in
 * here. Only `type` and `height` are sent.
 */
export function startHeightReporting(
  target: Target | null = parentTarget(),
  root: Element = document.body,
): () => void {
  if (!target) return () => {};
  let last = -1;
  let frame: number | null = null;
  const report = () => {
    frame = null;
    const height = Math.ceil(root.getBoundingClientRect().height);
    if (height === last) return;
    last = height;
    target.postMessage({ type: "ticketbar:height", height }, "*");
  };
  const observer = new ResizeObserver(() => {
    if (frame === null) frame = requestAnimationFrame(report);
  });
  observer.observe(root);
  // Handshake: the parent script may start after our first report (or the
  // iframe reloads), so it says hello and we report again.
  const onMessage = (event: MessageEvent) => {
    const data = event.data as { type?: unknown } | null;
    if (event.source !== target || !data || data.type !== "ticketbar:hello") return;
    last = -1;
    report();
  };
  window.addEventListener("message", onMessage);
  return () => {
    window.removeEventListener("message", onMessage);
    observer.disconnect();
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
  };
}

/** Ask the parent page to bring `elementTop` (offset inside the embed) into view. */
export function scrollParentTo(elementTop: number, target: Target | null = parentTarget()): void {
  if (!target || !Number.isFinite(elementTop)) return;
  target.postMessage({ type: "ticketbar:scroll", top: elementTop }, "*");
}
