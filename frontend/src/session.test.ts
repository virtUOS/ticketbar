// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { MemberRole, Whoami } from "./api/types";
import { hasRole, setupHome, type Role } from "./session";

const base: Whoami = {
  authenticated: true,
  csrf_token: "x",
  ai_enabled: false,
  groups_claim: "groups",
  content_default_language: "de",
  content_translation_enabled: false,
  can_create_events: false,
  is_system_admin: false,
  admin_organizers: [],
  creatable_organizers: [],
  member_organizers: [],
  schedule: { start_hour_min: 6, start_hour_max: 22, step_minutes: 15, max_duration_minutes: 720, max_days: 14 },
};
const org = (slug: string) => ({ slug, name: slug.toUpperCase() });
const membership = (slug: string, role: MemberRole) => ({ ...org(slug), role });

const plain = base;
const creator: Whoami = { ...base, can_create_events: true, creatable_organizers: [org("zfw")] };
const orgAdmin: Whoami = { ...base, admin_organizers: [org("zfw")], member_organizers: [membership("zfw", "admin")] };
const multiAdmin: Whoami = {
  ...base,
  admin_organizers: [org("zfw"), org("vwl")],
  member_organizers: [membership("vwl", "admin"), membership("zfw", "admin")],
};
const member: Whoami = { ...base, can_create_events: true, member_organizers: [membership("zfw", "member")] };
const multiMember: Whoami = {
  ...base,
  can_create_events: true,
  member_organizers: [membership("vwl", "editor"), membership("zfw", "member")],
};
// Admin of one organizer, plain member of another.
const mixed: Whoami = {
  ...base,
  admin_organizers: [org("zfw")],
  member_organizers: [membership("vwl", "member"), membership("zfw", "admin")],
};
// A system admin's whoami may be stale (organizer created after it was loaded) or empty.
const sysadmin: Whoami = { ...base, is_system_admin: true };

describe("hasRole", () => {
  it.each<[string, Whoami, Role, string | undefined, boolean]>([
    ["plain/login", plain, "login", undefined, true],
    ["plain/organizer", plain, "organizer", undefined, false],
    ["plain/orgAdmin", plain, "orgAdmin", undefined, false],
    ["plain/orgAdmin zfw", plain, "orgAdmin", "zfw", false],
    ["plain/systemAdmin", plain, "systemAdmin", undefined, false],
    ["creator/organizer", creator, "organizer", undefined, true],
    ["creator/orgAdmin", creator, "orgAdmin", undefined, false],
    ["creator/orgAdmin zfw", creator, "orgAdmin", "zfw", false],
    ["orgAdmin/organizer", orgAdmin, "organizer", undefined, true],
    ["orgAdmin/orgAdmin", orgAdmin, "orgAdmin", undefined, true],
    ["orgAdmin/orgAdmin zfw", orgAdmin, "orgAdmin", "zfw", true],
    ["orgAdmin/orgAdmin other", orgAdmin, "orgAdmin", "vwl", false],
    ["orgAdmin/systemAdmin", orgAdmin, "systemAdmin", undefined, false],
    ["multiAdmin/orgAdmin vwl", multiAdmin, "orgAdmin", "vwl", true],
    ["sysadmin/organizer", sysadmin, "organizer", undefined, true],
    ["sysadmin/orgAdmin", sysadmin, "orgAdmin", undefined, true],
    ["sysadmin/orgAdmin new", sysadmin, "orgAdmin", "new-org", true],
    ["sysadmin/systemAdmin", sysadmin, "systemAdmin", undefined, true],
    ["plain/orgMember", plain, "orgMember", undefined, false],
    ["plain/orgMember zfw", plain, "orgMember", "zfw", false],
    ["creator/orgMember", creator, "orgMember", undefined, false],
    ["member/orgMember", member, "orgMember", undefined, true],
    ["member/orgMember zfw", member, "orgMember", "zfw", true],
    ["member/orgMember other", member, "orgMember", "vwl", false],
    ["member/orgAdmin zfw", member, "orgAdmin", "zfw", false],
    ["multiMember/orgMember vwl", multiMember, "orgMember", "vwl", true],
    ["orgAdmin/orgMember zfw", orgAdmin, "orgMember", "zfw", true],
    ["sysadmin/orgMember", sysadmin, "orgMember", undefined, true],
    ["sysadmin/orgMember new", sysadmin, "orgMember", "new-org", true],
  ])("%s", (_, whoami, role, slug, expected) => {
    expect(hasRole(whoami, role, slug)).toBe(expected);
  });
});

describe("setupHome", () => {
  it("goes straight to the only organizer of an organizer admin", () => {
    expect(setupHome(orgAdmin)).toBe("/einrichtung/zfw/orte");
  });
  it("uses the picker page for several organizers and for system admins", () => {
    expect(setupHome(multiAdmin)).toBe("/einrichtung");
    expect(setupHome({ ...sysadmin, admin_organizers: [org("zfw")] })).toBe("/einrichtung");
    expect(setupHome(sysadmin)).toBe("/einrichtung");
  });
  it("goes straight to the members of a non-admin's only organizer", () => {
    expect(setupHome(member)).toBe("/einrichtung/zfw/mitglieder");
    expect(setupHome({ ...member, member_organizers: [membership("a b", "editor")] }))
      .toBe("/einrichtung/a%20b/mitglieder");
  });
  it("uses the picker page for a non-admin with several organizers", () => {
    expect(setupHome(multiMember)).toBe("/einrichtung");
  });
  it("uses the picker page for an admin who is also a member elsewhere", () => {
    expect(setupHome(mixed)).toBe("/einrichtung");
  });
  it("is null without setup rights", () => {
    expect(setupHome(plain)).toBeNull();
    expect(setupHome(creator)).toBeNull();
  });
});
