// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Main navigation: Events for every signed-in user (team members included),
 *  Setup for organizer admins ("My organizers" for other members), Admin for system admins. */
import { useTranslation } from "react-i18next";
import { NavLink, useLocation } from "react-router-dom";
import type { Whoami } from "../api/types";
import { hasRole, setupHome } from "../session";

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-lg px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 ${
    isActive
      ? "bg-brand-100 text-brand-900 dark:bg-brand-900 dark:text-brand-100"
      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
  }`;

export function Nav({ whoami }: { whoami: Whoami }) {
  const { t } = useTranslation();
  const isSetup = useLocation().pathname.startsWith("/einrichtung");
  const setup = setupHome(whoami);
  return (
    <nav aria-label={t("Main navigation")} className="flex flex-wrap items-center gap-1">
      <NavLink to="/veranstaltungen" className={link}>
        {t("Events")}
      </NavLink>
      {setup && (
        // Active on every setup page, also when it links straight to one organizer.
        <NavLink to={setup} className={(s) => link({ isActive: s.isActive || isSetup })}>
          {hasRole(whoami, "orgAdmin") ? t("Setup") : t("My organizers")}
        </NavLink>
      )}
      {whoami.is_system_admin && (
        <NavLink to="/admin/veranstalter" className={link}>
          {t("Admin")}
        </NavLink>
      )}
      {whoami.is_system_admin && (
        <NavLink to="/admin/ordner" className={link}>
          {t("Folders")}
        </NavLink>
      )}
      {whoami.is_system_admin && (
        <NavLink to="/admin/fragenvorlagen" className={link}>
          {t("Question templates")}
        </NavLink>
      )}
    </nav>
  );
}
