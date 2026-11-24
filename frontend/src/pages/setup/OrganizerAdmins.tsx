// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Setup → admins of one organizer: add via person search, remove. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router-dom";
import { addOrganizerAdmin, listOrganizerAdmins, removeOrganizerAdmin } from "../../api/manage";
import type { OrganizerAdmin, UserHit } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import { UserPicker } from "../../components/UserPicker";
import { AddLabel, Button, Card, EmptyState, ErrorNote, Table } from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { useApi } from "../../lib/useApi";
import { useSession } from "../../session";
import { SetupShell } from "./SetupShell";

export function OrganizerAdmins() {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const session = useSession();
  const myEmail = session.state === "user" ? session.whoami.email : undefined;
  const org = useParams().org ?? "";
  const { data, error, loading, reload } = useApi(() => listOrganizerAdmins(org), [org]);
  const [adding, setAdding] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);

  async function remove(a: OrganizerAdmin) {
    const self = !!myEmail && a.email === myEmail;
    const ok = await confirm({
      title: t("Remove {{name}} as admin?", { name: a.name }),
      body: self
        ? t("You are removing yourself: you will no longer be able to open this organizer's setup.")
        : t("The person can no longer manage this organizer's venues, groups, admins and events."),
      confirmLabel: t("Remove"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await removeOrganizerAdmin(org, a.user_id);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <SetupShell
      title={t("Admins")}
      intro={t("Admins manage this organizer's venues, groups and admins, and can lock or delete all of its events. People can be added once they have signed in to ticketBAR.")}
      actions={
        <Button variant="primary" onClick={() => { setActionError(null); setAdding(true); }}>
          <AddLabel>{t("Add admin")}</AddLabel>
        </Button>
      }
    >
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && <EmptyState>{t("This organizer has no admins yet.")}</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Name"), t("Email"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {data.map((a) => (
              <tr key={a.user_id}>
                <td className="px-3 py-2 font-medium">{a.name}</td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{a.email}</td>
                <td className="px-3 py-2">
                  <RowActions onDelete={() => void remove(a)} deleteLabel={t("Remove")} />
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {adding && (
        <AddAdminDialog org={org} excludeIds={(data ?? []).map((a) => a.user_id)}
                        onClose={() => setAdding(false)}
                        onSaved={() => { setAdding(false); reload(); }} />
      )}
    </SetupShell>
  );
}

function AddAdminDialog({ org, excludeIds, onClose, onSaved }: {
  org: string; excludeIds: number[]; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [person, setPerson] = useState<UserHit | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const pickError = fieldError(errorFields(error), "user_id", t);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!person) return;
    setSaving(true);
    try {
      await addOrganizerAdmin(org, person.id);
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={t("Add admin")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={["user_id"]} />
        <div>
          <UserPicker label={t("Person")} value={person} excludeIds={excludeIds}
                      onChange={(p) => { setPerson(p); setError(null); }} />
          {pickError && <span role="alert" className="mt-1 block text-xs text-red-700 dark:text-red-400">{pickError}</span>}
          <p className="mt-1 text-xs text-slate-500">
            {t("Search by name or username. To find someone by e-mail, type the address from the beginning, including the \"@\".")}
          </p>
        </div>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={!person || saving}>{t("Add")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
