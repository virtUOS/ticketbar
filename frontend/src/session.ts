// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** The signed-in user as loaded by `App` (whoami), for every route below it. */
import { createContext, useContext } from "react";
import type { Whoami } from "./api/types";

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
export type Role = "login" | "organizer" | "orgAdmin" | "systemAdmin";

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
    case "systemAdmin":
      return whoami.is_system_admin;
  }
}

/** Where "Setup" leads: straight to the only organizer of an organizer admin,
 *  the organizer picker for several organizers and for system admins, or null. */
export function setupHome(whoami: Whoami): string | null {
  if (!whoami.is_system_admin && whoami.admin_organizers.length === 1) {
    return `/einrichtung/${encodeURIComponent(whoami.admin_organizers[0].slug)}/orte`;
  }
  return hasRole(whoami, "orgAdmin") ? "/einrichtung" : null;
}
