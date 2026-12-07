// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure rules of the members page of an organizer (the backend checks again). */
import type { AcceptResult, MemberRole, OrganizerMember } from "../api/types";

// t("Admin") t("Editor") t("Member")
/** English i18n keys of the levels (German: Admin, Redaktion, Mitglied). "editor" is only
 *  kept to display legacy data; it is no longer offered. */
export const ROLE_LABELS: Readonly<Record<MemberRole, string>> = {
  admin: "Admin",
  editor: "Editor",
  member: "Member",
};

/** Levels the viewer may give: admins "member" or "admin" when adding someone (only
 *  "member" by invitation), everyone else only "member". */
export function roleOptions(myRole: MemberRole, kind: "add" | "invite"): MemberRole[] {
  if (myRole !== "admin") return ["member"];
  return kind === "add" ? ["member", "admin"] : ["member"];
}

/** Admins remove anyone; everyone may leave. */
export function canRemove(myRole: MemberRole, member: Pick<OrganizerMember, "is_self">): boolean {
  return myRole === "admin" || member.is_self;
}

/** First page of an organizer's setup: venues for admins (pass "admin" for
 *  system admins), the members for everyone else. */
export function orgLanding(slug: string, role: MemberRole | null | undefined): string {
  const base = `/einrichtung/${encodeURIComponent(slug)}`;
  return role === "admin" ? `${base}/orte` : `${base}/mitglieder`;
}

/** Level the page acts on: system admins may do everything an admin may,
 *  also where their own membership is lower (the API reports that one). */
export function effectiveRole(myRole: MemberRole, isSystemAdmin: boolean): MemberRole {
  return isSystemAdmin ? "admin" : myRole;
}

/** Where to go after accepting an invitation. */
export function invitationTarget(result: AcceptResult): string {
  return result.kind === "team"
    ? `/veranstaltungen/${result.event_id}`
    : `/einrichtung/${encodeURIComponent(result.organizer)}/mitglieder`;
}
