// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { Folder } from "../api/types";
import { folderOptions } from "./folders";

const f = (id: number, name: string, parent: number | null = null): Folder => ({
  id, name, slug: name.toLowerCase(), parent, children_count: 0, organizers_count: 0,
});
// a ⊃ b ⊃ c, x; listed out of order on purpose.
const folders = [f(4, "X"), f(3, "C", 2), f(2, "B", 1), f(1, "A")];

describe("folderOptions", () => {
  it("orders parents before children and labels with the path", () => {
    const opts = folderOptions(folders);
    expect(opts.map((o) => o.label)).toEqual(["A", "A › B", "A › B › C", "X"]);
    expect(opts.map((o) => o.depth)).toEqual([0, 1, 2, 0]);
    expect(opts.map((o) => o.id)).toEqual([1, 2, 3, 4]);
  });
  it("sorts siblings by name", () => {
    const opts = folderOptions([f(1, "A"), f(3, "Z", 1), f(2, "M", 1)]);
    expect(opts.map((o) => o.label)).toEqual(["A", "A › M", "A › Z"]);
  });
  it("leaves out the excluded folder and its subtree", () => {
    expect(folderOptions(folders, { exclude: 2 }).map((o) => o.label)).toEqual(["A", "X"]);
  });
  it("leaves out folders deeper than maxDepth", () => {
    expect(folderOptions(folders, { maxDepth: 2 }).map((o) => o.label)).toEqual(["A", "A › B", "A › B › C", "X"]);
    expect(folderOptions(folders, { maxDepth: 1 }).map((o) => o.label)).toEqual(["A", "A › B", "X"]);
  });
});
