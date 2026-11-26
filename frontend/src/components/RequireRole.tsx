// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Route guard: guests go to the sign-in (and come back afterwards), signed-in
 *  users without the role see "No permission". The backend checks again. */
import { useEffect, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";
import { loginUrlFor } from "../api/client";
import { hasRole, useSession, type Role } from "../session";
import { EmptyState, ErrorNote, PageHeader } from "./ui";

export function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const { t } = useTranslation();
  const session = useSession();
  const { org } = useParams();
  const guest = session.state === "guest";
  useEffect(() => {
    if (guest) window.location.assign(loginUrlFor(window.location.href));
  }, [guest]);
  if (session.state === "error") {
    return <ErrorNote error={t("The server could not be reached. Please try again later.")} />;
  }
  if (session.state !== "user") return null;
  if (!hasRole(session.whoami, role, role === "orgAdmin" || role === "orgMember" ? org : undefined)) return <NoPermission />;
  return <>{children}</>;
}

export function NoPermission() {
  const { t } = useTranslation();
  return (
    <>
      <PageHeader
        title={t("No permission")}
        intro={t("You do not have permission to open this page. If you think you should, please contact the organizer's admins.")}
      />
      <EmptyState>
        <Link to="/" className="font-medium text-brand-700 underline dark:text-brand-300">
          {t("Go to the start page")}
        </Link>
      </EmptyState>
    </>
  );
}
