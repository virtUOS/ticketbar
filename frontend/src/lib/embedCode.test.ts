// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { escapeHtml, eventSnippet, organizerSnippet, pageSnippet, programSnippet } from "./embedCode";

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

describe("pageSnippet", () => {
  it("embeds one page with its own title", () => {
    const html = pageSnippet("https://t.example/", "tag", "anreise", "Anreise", "de");
    expect(html).toContain('src="https://t.example/embed?event=tag&page=anreise&lang=de"');
    expect(html).toContain('title="Anreise"');
    expect(html).toContain('<script src="https://t.example/embed-resizer.js" async></script>');
  });

  it("escapes the title and encodes both slugs", () => {
    const html = pageSnippet("https://t.example", 'a b', 'c"&d', `<b>"`, "en");
    expect(html).toContain("event=a%20b&page=c%22%26d&lang=en");
    expect(html).toContain('title="&lt;b&gt;&quot;"');
  });
});

describe("programSnippet", () => {
  it("embeds the program view with an escaped title", () => {
    const html = programSnippet("https://t.example/", "conf-27", "Konferenz <27>", "de");
    expect(html).toContain('src="https://t.example/embed?event=conf-27&view=program&lang=de"');
    expect(html).toContain('title="Programm: Konferenz &lt;27&gt;"');
    expect(html).toContain('<script src="https://t.example/embed-resizer.js" async></script>');
  });

  it("uses an English title", () => {
    expect(programSnippet("https://t.example", "x", "Conf", "en")).toContain('title="Program: Conf"');
  });
});

describe("escapeHtml", () => {
  it("escapes the five special characters", () => {
    expect(escapeHtml(`<a href="x">&'`)).toBe("&lt;a href=&quot;x&quot;&gt;&amp;&#39;");
  });
});
