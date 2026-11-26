// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** The signed-in user as loaded by `App` (whoami), for every route below it. */
import { createContext, useContext } from "react";
import type { Whoami } from "./api/types";
import { orgLanding } from "./lib/members";

export type Session =
  | { state: "loading" }
  /** whoami failed (network, server error): never treated as signed out. */
  | { state: "error" }
  | { state: "guest"; whoami: Whoami }
  | { state: "user"; whoami: Whoami };

export const SessionContext = createContext<Session>({ state: "loading" });

export function useSession(): Session {
  return useContext(SessionContext);
}

/** Management roles derived from whoami. "organizer" cannot know about team
 *  memberships cheaply; those users still reach the events list via "login". */
export type Role = "login" | "organizer" | "orgAdmin" | "orgMember" | "systemAdmin";

export function hasRole(whoami: Whoami, role: Role, org?: string): boolean {
  switch (role) {
    case "login":
      return true;
    case "organizer":
      return whoami.can_create_events || whoami.admin_organizers.length > 0 || whoami.is_system_admin;
    case "orgAdmin":
      // System admins administer every organizer, also one created after whoami was loaded.
      if (whoami.is_system_admin) return true;
      return org === undefined
        ? whoami.admin_organizers.length > 0
        : whoami.admin_organizers.some((o) => o.slug === org);
    case "orgMember":
      // Any level (admin, editor, member); without `org`: any membership.
      if (whoami.is_system_admin) return true;
      return org === undefined
        ? whoami.member_organizers.length > 0
        : whoami.member_organizers.some((o) => o.slug === org);
    case "systemAdmin":
      return whoami.is_system_admin;
  }
}

/** Where "Setup" leads: straight to the only organizer (venues for its admin,
 *  members otherwise), the organizer picker for several organizers and for
 *  system admins, or null without any membership. */
export function setupHome(whoami: Whoami): string | null {
  const members = whoami.member_organizers;
  if (!whoami.is_system_admin && whoami.admin_organizers.length === 1 && members.length <= 1) {
    return orgLanding(whoami.admin_organizers[0].slug, "admin");
  }
  if (hasRole(whoami, "orgAdmin")) return "/einrichtung";
  if (members.length === 1) return orgLanding(members[0].slug, members[0].role);
  return members.length > 1 ? "/einrichtung" : null;
}
