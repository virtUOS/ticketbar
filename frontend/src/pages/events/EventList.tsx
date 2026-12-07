// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Meine Veranstaltungen": the events the user manages with date, status and
 *  usage per quota; filter by status; "New event" for users who may create. */
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";
import { listEvents } from "../../api/manage";
import type { EventStatus } from "../../api/types";
import { QuickCreateEvent } from "../../components/QuickCreateEvent";
import { QuotaUsageBar } from "../../components/QuotaUsageBar";
import { AddLabel, Badge, Button, Card, EmptyState, ErrorNote, PageHeader, Select, Table } from "../../components/ui";
import { EVENT_STATUSES, eventDateLabel, eventStatusLabel, eventStatusTone, eventTitle } from "../../lib/events";
import { eventHref } from "../../lib/eventNav";
import { useApi } from "../../lib/useApi";
import { useSession } from "../../session";

export function EventList() {
  const { t, i18n } = useTranslation();
  const session = useSession();
  const navigate = useNavigate();
  const [status, setStatus] = useState<EventStatus | "">("");
  const { data, error, loading } = useApi(() => listEvents(status ? { status } : {}), [status]);
  const mayCreate = session.state === "user" && session.whoami.can_create_events;
  const creatable = session.state === "user" ? session.whoami.creatable_organizers : [];
  const [creating, setCreating] = useState(false);
  const newButton = useRef<HTMLButtonElement>(null);
  const closeCreate = () => { setCreating(false); newButton.current?.focus(); };

  return (
    <>
      <PageHeader
        title={t("My events")}
        intro={t("All events you organize or help with as a team member. Open an event to edit it and to see its registrations.")}
        actions={
          <>
            <Select aria-label={t("Status")} className="w-auto min-w-40" value={status}
                    onChange={(e) => setStatus(e.target.value as EventStatus | "")}>
              <option value="">{t("All statuses")}</option>
              {EVENT_STATUSES.map((s) => <option key={s} value={s}>{eventStatusLabel(s, t)}</option>)}
            </Select>
            {mayCreate && (
              <Button ref={newButton} variant="primary" aria-expanded={creating}
                      onClick={() => (creating ? closeCreate() : setCreating(true))}>
                <AddLabel>{t("New event")}</AddLabel>
              </Button>
            )}
          </>
        }
      />
      {mayCreate && creating && creatable.length > 0 && (
        <QuickCreateEvent organizers={creatable} onCancel={closeCreate} />
      )}
      <ErrorNote error={error} />
      {data && data.length === 0 && (
        <EmptyState>{status ? t("No events with this status.") : t("You do not manage any events yet.")}</EmptyState>
      )}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Event"), t("Date"), t("Status"), t("Usage")]}>
            {data.map((e) => (
              <tr key={e.id} className="cursor-pointer align-top hover:bg-slate-50 dark:hover:bg-slate-900/50"
                  onClick={() => navigate(eventHref(e.id))}>
                <td className="px-3 py-2">
                  <Link to={eventHref(e.id)} onClick={(ev) => ev.stopPropagation()}
                        className="font-medium text-slate-900 hover:underline dark:text-slate-100">
                    {eventTitle(e, i18n.language)}
                  </Link>
                  <div className="text-xs text-slate-500">{e.organizer.name}</div>
                </td>
                <td className="whitespace-nowrap px-3 py-2">{eventDateLabel(e, i18n.language, t)}</td>
                <td className="px-3 py-2">
                  <span className="inline-flex flex-wrap gap-1">
                    <Badge tone={eventStatusTone(e.status)}>{eventStatusLabel(e.status, t)}</Badge>
                    {e.locked_by_admin && <Badge tone="danger">{t("Locked")}</Badge>}
                  </span>
                </td>
                <td className="px-3 py-2">
                  {e.quotas.length === 0
                    ? <span className="text-xs text-slate-500">{t("No quotas yet")}</span>
                    : (
                      <div className="space-y-2">
                        {e.quotas.map((q) => <QuotaUsageBar key={q.id} quota={q} name={q.name} />)}
                      </div>
                    )}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
    </>
  );
}
