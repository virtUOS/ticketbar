// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { escapeHtml, eventSnippet, organizerSnippet } from "./embedCode";

describe("eventSnippet", () => {
  it("builds the iframe and the resizer script for an event", () => {
    expect(eventSnippet("https://tickets.example.org", "tag-der-offenen-tuer", "Tag der offenen Tür", "de")).toBe(
      '<iframe src="https://tickets.example.org/embed?event=tag-der-offenen-tuer&lang=de" ' +
        'title="Anmeldung: Tag der offenen Tür" style="width:100%;border:0;min-height:640px" loading="lazy"></iframe>' +
        '<script src="https://tickets.example.org/embed-resizer.js" async></script>',
    );
  });

  it("uses English labels for lang=en and tolerates a trailing slash on the origin", () => {
    const html = eventSnippet("https://t.example/", "x", "Open day", "en");
    expect(html).toContain('src="https://t.example/embed?event=x&lang=en"');
    expect(html).toContain('title="Registration: Open day"');
  });

  it("escapes the title for the attribute", () => {
    const html = eventSnippet("https://t.example", "x", `"><script>alert(1)</script> & 'q'`, "de");
    expect(html).toContain('title="Anmeldung: &quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt; &amp; &#39;q&#39;"');
    expect(html.match(/<script/g)).toHaveLength(1);
  });

  it("encodes the slug in the URL", () => {
    expect(eventSnippet("https://t.example", 'a b"&c', "T", "de")).toContain("event=a%20b%22%26c&lang=de");
  });
});

describe("organizerSnippet", () => {
  it("lists the events of an organizer", () => {
    const html = organizerSnippet("https://t.example", "hoi", "House of Innovation", "de");
    expect(html).toContain('src="https://t.example/embed?organizer=hoi&lang=de"');
    expect(html).toContain('title="Veranstaltungen: House of Innovation"');
    expect(html).toContain('<script src="https://t.example/embed-resizer.js" async></script>');
  });
});

describe("escapeHtml", () => {
  it("escapes the five special characters", () => {
    expect(escapeHtml(`<a href="x">&'`)).toBe("&lt;a href=&quot;x&quot;&gt;&amp;&#39;");
  });
});
