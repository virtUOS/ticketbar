// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { MemberRole } from "../api/types";
import { canRemove, effectiveRole, invitationTarget, orgLanding, roleOptions } from "./members";

describe("roleOptions", () => {
  it.each<[MemberRole, "add" | "invite", MemberRole[]]>([
    ["admin", "add", ["member", "editor", "admin"]],
    ["admin", "invite", ["member", "editor"]],
    ["editor", "add", ["member"]],
    ["editor", "invite", ["member"]],
    ["member", "add", ["member"]],
    ["member", "invite", ["member"]],
  ])("%s/%s", (myRole, kind, expected) => {
    expect(roleOptions(myRole, kind)).toEqual(expected);
  });
});

describe("canRemove", () => {
  it("lets admins remove anyone", () => {
    expect(canRemove("admin", { is_self: false })).toBe(true);
    expect(canRemove("admin", { is_self: true })).toBe(true);
  });
  it("lets others only leave themselves", () => {
    for (const role of ["editor", "member"] as const) {
      expect(canRemove(role, { is_self: true })).toBe(true);
      expect(canRemove(role, { is_self: false })).toBe(false);
    }
  });
});

describe("orgLanding", () => {
  it("leads admins to the venues", () => {
    expect(orgLanding("zfw", "admin")).toBe("/einrichtung/zfw/orte");
  });
  it("leads editors, members and others to the members", () => {
    expect(orgLanding("zfw", "editor")).toBe("/einrichtung/zfw/mitglieder");
    expect(orgLanding("zfw", "member")).toBe("/einrichtung/zfw/mitglieder");
    expect(orgLanding("zfw", null)).toBe("/einrichtung/zfw/mitglieder");
  });
  it("encodes the slug", () => {
    expect(orgLanding("a b/c", "admin")).toBe("/einrichtung/a%20b%2Fc/orte");
    expect(orgLanding("a b/c", "member")).toBe("/einrichtung/a%20b%2Fc/mitglieder");
  });
});

describe("effectiveRole", () => {
  it("is the own level for everyone but system admins", () => {
    expect(effectiveRole("member", false)).toBe("member");
    expect(effectiveRole("editor", false)).toBe("editor");
    expect(effectiveRole("admin", false)).toBe("admin");
  });
  it("is admin for system admins, also with a lower membership", () => {
    expect(effectiveRole("member", true)).toBe("admin");
    expect(effectiveRole("editor", true)).toBe("admin");
  });
});

describe("invitationTarget", () => {
  it("leads a team invitation to the event", () => {
    expect(invitationTarget({ kind: "team", event_id: 7 })).toBe("/veranstaltungen/7");
  });
  it("leads an organizer invitation to its members, slug encoded", () => {
    expect(invitationTarget({ kind: "organizer", organizer: "hoi" })).toBe("/einrichtung/hoi/mitglieder");
    expect(invitationTarget({ kind: "organizer", organizer: "a b/c" })).toBe("/einrichtung/a%20b%2Fc/mitglieder");
  });
});
