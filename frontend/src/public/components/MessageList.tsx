// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import type { TFn } from "../i18n";
import { formatDateTime } from "../lib/format";
import type { RegistrationMessage } from "../lib/registration";

/** Notices from the organisers. Plain text only (line breaks kept, no HTML). */
export function MessageList({ messages, t, lang }: { messages: RegistrationMessage[]; t: TFn; lang: string }) {
  if (messages.length === 0) return null;
  return (
    <section aria-labelledby="messages-h" className="mt-6">
      <h2 id="messages-h" className="text-xl font-semibold">{t("Messages")}</h2>
      <ul className="mt-3 space-y-4">
        {messages.map((m) => (
          <li key={m.id}>
            <time dateTime={m.created_at} className="block text-sm text-slate-600 dark:text-slate-300">
              {formatDateTime(m.created_at, lang)}
            </time>
            <p className="font-semibold">{m.subject}</p>
            <p className="whitespace-pre-wrap break-words">{m.body}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
