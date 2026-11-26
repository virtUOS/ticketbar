// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** `/einrichtung/:org`: on to the organizer's first setup page for the
 *  user's level (venues for admins, members otherwise). */
import { Navigate, useParams } from "react-router-dom";
import { orgLanding } from "../../lib/members";
import { hasRole, useSession } from "../../session";

export function OrgLanding() {
  const session = useSession();
  const org = useParams().org ?? "";
  if (session.state !== "user") return null;
  const { whoami } = session;
  const role = hasRole(whoami, "orgAdmin", org)
    ? "admin"
    : whoami.member_organizers.find((o) => o.slug === org)?.role;
  return <Navigate to={orgLanding(org, role)} replace />;
}
