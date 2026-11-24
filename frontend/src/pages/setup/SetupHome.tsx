// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** `/einrichtung`: choose the organizer to set up. With exactly one organizer
 *  (and no system admin rights) it goes straight to that organizer's venues. */
import { useTranslation } from "react-i18next";
import { Link, Navigate } from "react-router-dom";
import { Card, EmptyState, ErrorNote, PageHeader, Table } from "../../components/ui";
import { useSession } from "../../session";
import { useSetupOrganizers } from "./SetupShell";

const linkClass = "font-medium text-brand-700 underline-offset-2 hover:underline dark:text-brand-300";

export function SetupHome() {
  const { t } = useTranslation();
  const session = useSession();
  const { organizers, error } = useSetupOrganizers();
  const sysadmin = session.state === "user" && session.whoami.is_system_admin;

  if (organizers && organizers.length === 1 && !sysadmin) {
    return <Navigate to={`/einrichtung/${encodeURIComponent(organizers[0].slug)}/orte`} replace />;
  }
  return (
    <>
      <PageHeader title={t("Setup")}
                  intro={t("Choose the organizer whose venues, groups and admins you want to manage.")} />
      <ErrorNote error={error} />
      {organizers && organizers.length === 0 && (
        <EmptyState>
          {sysadmin ? (
            <>
              {t("There are no organizers yet.")}{" "}
              <Link to="/admin/veranstalter" className={linkClass}>{t("Create an organizer")}</Link>
            </>
          ) : t("You do not administer any organizer.")}
        </EmptyState>
      )}
      {organizers && organizers.length > 0 && (
        <Card>
          <Table head={[t("Organizer"), <span key="links" className="sr-only">{t("Pages")}</span>]}>
            {organizers.map((o) => {
              const base = `/einrichtung/${encodeURIComponent(o.slug)}`;
              return (
                <tr key={o.slug}>
                  <td className="px-3 py-2">
                    <Link to={`${base}/orte`} className={linkClass}>{o.name}</Link>
                  </td>
                  <td className="px-3 py-2 text-right text-sm">
                    <span className="inline-flex flex-wrap justify-end gap-3">
                      <Link to={`${base}/orte`} className={linkClass}>{t("Venues")}</Link>
                      <Link to={`${base}/gruppen`} className={linkClass}>{t("Groups")}</Link>
                      <Link to={`${base}/admins`} className={linkClass}>{t("Admins")}</Link>
                    </span>
                  </td>
                </tr>
              );
            })}
          </Table>
        </Card>
      )}
    </>
  );
}
