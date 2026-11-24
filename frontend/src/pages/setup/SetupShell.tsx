// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Frame of the setup pages of one organizer (`/einrichtung/:org/…`): sub-navigation
 *  (venues, groups, admins), page header and — for people who administer several
 *  organizers, and for system admins — an organizer picker that keeps the sub-page. */
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, useLocation, useNavigate, useParams } from "react-router-dom";
import { listOrganizers } from "../../api/manage";
import type { Organizer } from "../../api/types";
import { PageHeader, Select } from "../../components/ui";
import { useApi } from "../../lib/useApi";

/** Organizers the signed-in user may set up (system admins: all), fresh from the API. */
export function useSetupOrganizers() {
  const { data, error, loading } = useApi(listOrganizers, []);
  const organizers: Organizer[] | null = data ? data.filter((o) => o.is_admin) : null;
  return { organizers, error, loading };
}

// t("Venues") t("Groups") t("Admins")
const TABS = [
  { path: "orte", label: "Venues" },
  { path: "gruppen", label: "Groups" },
  { path: "admins", label: "Admins" },
] as const;

const tab = ({ isActive }: { isActive: boolean }) =>
  `-mb-px border-b-2 px-3 py-2 text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 ${
    isActive
      ? "border-brand-500 text-slate-900 dark:text-slate-100"
      : "border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
  }`;

export function SetupShell({ title, intro, actions, children }: {
  title: string; intro: ReactNode; actions?: ReactNode; children: ReactNode;
}) {
  const { t } = useTranslation();
  const org = useParams().org ?? "";
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { organizers } = useSetupOrganizers();
  const sub = pathname.split("/").filter(Boolean).pop() ?? "orte";
  const current = organizers?.find((o) => o.slug === org);
  const base = `/einrichtung/${encodeURIComponent(org)}`;

  const picker = organizers && organizers.length > 1 ? (
    <Select aria-label={t("Organizer")} value={org} className="w-auto min-w-48"
            onChange={(e) => navigate(`/einrichtung/${encodeURIComponent(e.target.value)}/${sub}`)}>
      {!current && <option value={org}>{org}</option>}
      {organizers.map((o) => <option key={o.slug} value={o.slug}>{o.name}</option>)}
    </Select>
  ) : current ? (
    <span className="text-sm font-medium text-slate-600 dark:text-slate-300">{current.name}</span>
  ) : null;

  return (
    <>
      <nav aria-label={t("Setup")} className="mb-6 flex flex-wrap gap-1 border-b border-slate-200 dark:border-slate-800">
        {TABS.map((x) => (
          <NavLink key={x.path} to={`${base}/${x.path}`} className={tab}>{t(x.label)}</NavLink>
        ))}
      </nav>
      <PageHeader title={title} intro={intro} actions={<>{picker}{actions}</>} />
      {children}
    </>
  );
}
