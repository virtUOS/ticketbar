// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { entriesIn, folderView, organizerNotice, pathTo, type Directory } from "./directory";

const dir: Directory = {
  folders: [
    { slug: "wiwi", name: "Wirtschaft", parent: "uos", count: 2 },
    { slug: "uos", name: "Universität", parent: null, count: 5 },
    { slug: "wi", name: "Wirtschaftsinformatik", parent: "wiwi", count: 1 },
    { slug: "aok", name: "Akademie", parent: null, count: 1 },
  ],
  organizers: [
    { slug: "vhs", name: "VHS", folder: null, count: 3 },
    { slug: "asta", name: "AStA", folder: null, count: 1 },
    { slug: "kolleg", name: "Kolleg", folder: "uos", count: 2 },
  ],
};

describe("entriesIn", () => {
  it("lists top-level folders before organizers without folder, sorted, with hrefs", () => {
    const entries = entriesIn(dir, null);
    expect(entries.map((e) => `${e.kind}:${e.slug}`)).toEqual([
      "folder:aok",
      "folder:uos",
      "organizer:asta",
      "organizer:vhs",
    ]);
    expect(entries.map((e) => e.href)).toEqual(["/f/aok", "/f/uos", "/o/asta", "/o/vhs"]);
    expect(entries[1]).toMatchObject({ name: "Universität", count: 5 });
  });

  it("lists only direct children of a folder", () => {
    expect(entriesIn(dir, "uos").map((e) => e.slug)).toEqual(["wiwi", "kolleg"]);
  });

  it("encodes slugs in hrefs", () => {
    const odd: Directory = { folders: [], organizers: [{ slug: "a b", name: "X", folder: null, count: 1 }] };
    expect(entriesIn(odd, null)[0].href).toBe("/o/a%20b");
  });
});

describe("pathTo", () => {
  it("runs from the top down to the folder", () => {
    expect(pathTo(dir, "wi")).toEqual([
      { slug: "uos", name: "Universität" },
      { slug: "wiwi", name: "Wirtschaft" },
      { slug: "wi", name: "Wirtschaftsinformatik" },
    ]);
  });

  it("is empty for an unknown folder", () => {
    expect(pathTo(dir, "nope")).toEqual([]);
  });
});

describe("folderView", () => {
  it("is missing for an unknown slug", () => {
    expect(folderView(dir, "nope")).toEqual({ kind: "missing" });
  });

  it("gives name, path and entries for a folder", () => {
    const view = folderView(dir, "wiwi");
    expect(view.kind).toBe("folder");
    if (view.kind !== "folder") return;
    expect(view.name).toBe("Wirtschaft");
    expect(view.path.map((p) => p.slug)).toEqual(["uos", "wiwi"]);
    expect(view.entries.map((e) => e.slug)).toEqual(["wi"]);
  });
});

describe("organizerNotice", () => {
  it("flags an empty list", () => {
    expect(organizerNotice([])).toBe("empty");
    expect(organizerNotice([1])).toBeNull();
  });
});
