// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { makeT } from "../i18n";
import type { RegistrationMessage } from "../lib/registration";
import { MessageList } from "./MessageList";

const messages: RegistrationMessage[] = [
  { id: 2, subject: "Room <b>changed</b>", body: "Line 1\nLine 2", created_at: "2027-02-10T10:30:00Z" },
];

const render = (list: RegistrationMessage[], lang: "de" | "en") =>
  renderToStaticMarkup(createElement(MessageList, { messages: list, t: makeT(lang), lang }));

describe("MessageList", () => {
  it("shows the German heading, date, subject and the text as plain text", () => {
    const html = render(messages, "de");
    expect(html).toContain(">Mitteilungen<");
    expect(html).toContain("10.02.2027, 11:30");
    expect(html).toContain("whitespace-pre-wrap");
    expect(html).toContain("Line 1\nLine 2");
    // No HTML rendering: markup in the text is escaped.
    expect(html).toContain("Room &lt;b&gt;changed&lt;/b&gt;");
    expect(html).not.toContain("<b>");
  });

  it("uses the English heading", () => {
    const html = render(messages, "en");
    expect(html).toContain(">Messages<");
    expect(html).toContain("10/02/2027, 11:30");
  });

  it("renders no section for an empty list", () => {
    expect(render([], "de")).toBe("");
  });
});
