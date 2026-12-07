// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Whether a request URL belongs to the public bundle (`public.html`). Used by
 *  the dev/preview rewrite in vite.config.ts; keep in step with the Caddyfile
 *  `@public` matcher. No imports: it is loaded by the Vite config. */
export function isPublicPath(url: string): boolean {
  return /^\/(e\/[^?]+|r\/[^?]+|f\/[^?]+|o\/[^?]+|vorschau\/[^?]+|embed|datenschutz|barrierefreiheit)\/?(\?|$)/i.test(url);
}
