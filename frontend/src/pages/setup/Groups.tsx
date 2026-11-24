// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Setup → groups: which identity-provider groups may create events for this organizer. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router-dom";
import { createGroupGrant, deleteGroupGrant, listGroupGrants } from "../../api/manage";
import type { GroupGrant } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, Table, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { useApi } from "../../lib/useApi";
import { SetupShell } from "./SetupShell";

/** Grant that admits every account of the university login. */
export const ALL_ACCOUNTS = "*";

/** Same normalisation as the backend (`normalize_group`): trimmed, without leading/trailing "/". */
const normalize = (group: string) => group.trim().replace(/^\/+|\/+$/g, "");

export function Groups() {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const org = useParams().org ?? "";
  const { data, error, loading, reload } = useApi(() => listGroupGrants(org), [org]);
  const [adding, setAdding] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);

  async function remove(g: GroupGrant) {
    const ok = await confirm({
      title: g.group === ALL_ACCOUNTS
        ? t("Remove the permission for all university accounts?")
        : t("Remove the group \"{{group}}\"?", { group: g.group }),
      body: t("Its members can no longer create new events for this organizer. Existing events and teams stay unchanged."),
      confirmLabel: t("Remove"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteGroupGrant(org, g.id);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <SetupShell
      title={t("Groups")}
      intro={t("Members of these groups of the university login may create events for this organizer. Enter \"*\" to allow all university accounts.")}
      actions={
        <Button variant="primary" onClick={() => { setActionError(null); setAdding(true); }}>
          <AddLabel>{t("Add group")}</AddLabel>
        </Button>
      }
    >
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && (
        <EmptyState>{t("No group may create events yet. Only the organizer's admins can create events.")}</EmptyState>
      )}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Group"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {data.map((g) => (
              <tr key={g.id}>
                <td className="px-3 py-2">
                  {g.group === ALL_ACCOUNTS ? (
                    <span className="inline-flex items-center gap-2">
                      <span className="font-mono">{ALL_ACCOUNTS}</span>
                      <Badge tone="warn">{t("All university accounts")}</Badge>
                    </span>
                  ) : (
                    <span className="font-mono">{g.group}</span>
                  )}
                </td>
                <td className="px-3 py-2">
                  <RowActions onDelete={() => void remove(g)} deleteLabel={t("Remove")} />
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {adding && (
        <GroupDialog org={org} onClose={() => setAdding(false)}
                     onSaved={() => { setAdding(false); reload(); }} />
      )}
    </SetupShell>
  );
}

function GroupDialog({ org, onClose, onSaved }: { org: string; onClose: () => void; onSaved: () => void }) {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const [group, setGroup] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (normalize(group) === ALL_ACCOUNTS) {
      const ok = await confirm({
        title: t("Allow all university accounts?"),
        body: t("\"*\" grants every account of the university login the right to create events for this organizer – not only the members of particular groups."),
        confirmLabel: t("Allow all accounts"),
      });
      if (!ok) return;
    }
    setSaving(true);
    try {
      await createGroupGrant(org, group);
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={t("Add group")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={["group"]} />
        <Field label={t("Group")} error={fieldError(fields, "group", t)}
               hint={t("Name of the group as the university login sends it, e.g. \"zfw-staff\". \"*\" = all university accounts.")}>
          <TextInput required maxLength={255} value={group} className="font-mono" autoFocus
                     onChange={(e) => setGroup(e.target.value)} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Add")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
