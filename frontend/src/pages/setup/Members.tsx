// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Setup → members of one organizer: levels (admins change them in the row), remove or
 *  leave, add someone from the university login or invite by e-mail, open invitations.
 *  Every member may add or invite further members; only admins choose higher levels. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router-dom";
import {
  addMember, changeMemberRole, getMembers, inviteMember, removeMember, resendOrganizerInvitation,
  withdrawOrganizerInvitation,
} from "../../api/manage";
import type { MemberRole, OrganizerInvitation, OrganizerMember, UserHit } from "../../api/types";
import { useConfirm, type ConfirmOptions } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import { UserPicker } from "../../components/UserPicker";
import {
  AddLabel, Button, Card, EmptyState, ErrorNote, Field, Select, Table, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { ROLE_LABELS, canRemove, effectiveRole, roleOptions } from "../../lib/members";
import { useApi } from "../../lib/useApi";
import { useSession } from "../../session";
import { LoginRules } from "./LoginRules";
import { SetupShell } from "./SetupShell";

// t("Admins manage venues, members and rules and see all events of the organizer.")
// t("Members create events and can add further people.")
// "editor" only for displaying legacy data; it is never offered.
const ROLE_HINTS: Readonly<Record<MemberRole, string>> = {
  admin: "Admins manage venues, members and rules and see all events of the organizer.",
  editor: "Members create events and can add further people.",
  member: "Members create events and can add further people.",
};

export function Members() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const org = useParams().org ?? "";
  const { data, error, loading, reload } = useApi(() => getMembers(org), [org]);
  const [dialog, setDialog] = useState<"add" | "invite" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const [notice, setNotice] = useState("");
  const session = useSession();
  const sysadmin = session.state === "user" && session.whoami.is_system_admin;
  const myRole = data ? effectiveRole(data.my_role, sysadmin) : undefined;
  const isAdmin = myRole === "admin";
  const roleLabel = (role: MemberRole) => t(ROLE_LABELS[role]);

  function start() {
    setActionError(null);
    setNotice("");
  }

  async function changeRole(m: OrganizerMember, role: MemberRole) {
    if (role === m.role) return;
    start();
    const losingAdmin = m.is_self && m.role === "admin";
    const ok = await confirm({
      title: t("Change the level of {{name}} to “{{role}}”?", { name: m.name, role: roleLabel(role) }),
      body: losingAdmin
        ? `${t("You will no longer be an admin of this organizer.")} ${t(ROLE_HINTS[role])}`
        : t(ROLE_HINTS[role]),
      confirmLabel: t("Change level"),
      destructive: losingAdmin,
    });
    if (!ok) return;
    try {
      await changeMemberRole(org, m.user_id, role);
    } catch (err) {
      setActionError(err);
      return;
    }
    // Your own level changed: reload the page so navigation and rights follow.
    if (m.is_self) window.location.assign(window.location.pathname);
    else reload();
  }

  async function remove(m: OrganizerMember) {
    start();
    const options: ConfirmOptions = m.is_self ? {
      title: t("Leave this organizer?"),
      body: t("You will no longer be a member of this organizer. Open invitations you sent are withdrawn; your event teams stay unchanged."),
      confirmLabel: t("Leave"),
      destructive: true,
    } : {
      title: t("Remove {{name}} from the organizer?", { name: m.name }),
      body: t("The person is no longer a member of this organizer. Open invitations they sent are withdrawn; their event teams stay unchanged."),
      confirmLabel: t("Remove"),
      destructive: true,
    };
    if (!(await confirm({ ...options }))) return;
    try {
      await removeMember(org, m.user_id);
    } catch (err) {
      setActionError(err);
      return;
    }
    // After leaving, load whoami afresh: the setup pages may no longer be yours.
    if (m.is_self) window.location.assign("/");
    else reload();
  }

  async function withdraw(inv: OrganizerInvitation) {
    start();
    const ok = await confirm({
      title: t("Withdraw the invitation to {{email}}?", { email: inv.email }),
      body: t("The link in the invitation e-mail stops working."),
      confirmLabel: t("Withdraw"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await withdrawOrganizerInvitation(org, inv.id);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  async function resend(inv: OrganizerInvitation) {
    start();
    try {
      await resendOrganizerInvitation(org, inv.id);
      setNotice(t("The invitation to {{email}} has been sent again. The link is valid for 14 days.", { email: inv.email }));
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <SetupShell
      title={t("Members")}
      intro={t("Who may create events here: individual people, and everyone a login rule applies to. Members can add further people. Admins manage venues, members and rules and see all events.")}
      actions={data && (
        <>
          <Button onClick={() => { start(); setDialog("invite"); }}>{t("Invite by e-mail")}</Button>
          <Button variant="primary" onClick={() => { start(); setDialog("add"); }}>
            <AddLabel>{t("Add person")}</AddLabel>
          </Button>
        </>
      )}
    >
      <div className="space-y-6">
        <ErrorNote error={error ?? actionError} />
        {notice && <p role="status" className="text-sm text-emerald-700 dark:text-emerald-400">{notice}</p>}
        {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
        {data && (
          <>
            <section className="space-y-2">
              <h2 className="text-base font-semibold">{t("People")}</h2>
            {data.members.length === 0 ? <EmptyState>{t("This organizer has no members yet.")}</EmptyState> : (
            <Card>
              <Table head={[t("Name"), t("E-mail"), t("Level"), t("Added"),
                            <span key="a" className="sr-only">{t("Actions")}</span>]}>
                {data.members.map((m) => (
                  <tr key={m.user_id}>
                    <td className="px-3 py-2 font-medium">
                      {m.name}
                      {m.is_self && <span className="ml-1 font-normal text-slate-500">{t("(you)")}</span>}
                    </td>
                    <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{m.email}</td>
                    <td className="px-3 py-2">
                      {isAdmin ? (
                        <Select aria-label={t("Level of {{name}}", { name: m.name })} value={m.role}
                                className="w-auto" onChange={(e) => void changeRole(m, e.target.value as MemberRole)}>
                          {roleOptions("admin", "add").map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}
                        </Select>
                      ) : roleLabel(m.role)}
                    </td>
                    <td className="px-3 py-2 text-sm text-slate-600 dark:text-slate-300">
                      {m.added_by
                        ? t("by {{name}} on {{date}}", { name: m.added_by, date: formatDateTime(m.added_at, i18n.language) })
                        : t("on {{date}}", { date: formatDateTime(m.added_at, i18n.language) })}
                    </td>
                    <td className="px-3 py-2">
                      {myRole && canRemove(myRole, m) && (
                        <RowActions onDelete={() => void remove(m)}
                                    deleteLabel={m.is_self ? t("Leave") : t("Remove")} />
                      )}
                    </td>
                  </tr>
                ))}
              </Table>
            </Card>
            )}
            </section>
            <section className="space-y-2">
              <h2 className="text-base font-semibold">{t("Open invitations")}</h2>
              {data.invitations.length === 0
                ? <EmptyState>{t("There are no open invitations.")}</EmptyState>
                : (
                  <Card>
                    <Table head={[t("E-mail"), t("Level"), t("Invited by"), t("Valid until"),
                                  <span key="a" className="sr-only">{t("Actions")}</span>]}>
                      {data.invitations.map((inv) => (
                        <tr key={inv.id}>
                          <td className="px-3 py-2">{inv.email}</td>
                          <td className="px-3 py-2">{roleLabel(inv.role)}</td>
                          <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{inv.invited_by ?? "–"}</td>
                          <td className="px-3 py-2 text-slate-600 dark:text-slate-300">
                            {formatDateTime(inv.expires_at, i18n.language)}
                          </td>
                          <td className="px-3 py-2">
                            {inv.can_manage && (
                              <RowActions onDelete={() => void withdraw(inv)} deleteLabel={t("Withdraw invitation")}>
                                {(isAdmin || inv.role === "member") && (
                                  <Button variant="ghost" onClick={() => void resend(inv)}>{t("Resend")}</Button>
                                )}
                              </RowActions>
                            )}
                          </td>
                        </tr>
                      ))}
                    </Table>
                  </Card>
                )}
            </section>
            <LoginRules org={org} isAdmin={isAdmin} />
          </>
        )}
      </div>
      {data && dialog === "add" && (
        <AddMemberDialog org={org} myRole={myRole ?? data.my_role} excludeIds={data.members.map((m) => m.user_id)}
                         onClose={() => setDialog(null)}
                         onSaved={(name) => {
                           setDialog(null);
                           setNotice(t("{{name}} has been added.", { name }));
                           reload();
                         }} />
      )}
      {data && dialog === "invite" && (
        <InviteDialog org={org} myRole={myRole ?? data.my_role}
                      onClose={() => setDialog(null)}
                      onSaved={(email) => {
                        setDialog(null);
                        setNotice(t("An invitation has been sent to {{email}}. The link is valid for 14 days.", { email }));
                        reload();
                      }} />
      )}
    </SetupShell>
  );
}

function RoleField({ options, value, onChange, error }: {
  options: MemberRole[]; value: MemberRole; onChange: (role: MemberRole) => void; error?: string;
}) {
  const { t } = useTranslation();
  return (
    <Field label={t("Level")} error={error} hint={t(ROLE_HINTS[value])}>
      <Select value={value} onChange={(e) => onChange(e.target.value as MemberRole)}>
        {options.map((r) => <option key={r} value={r}>{t(ROLE_LABELS[r])}</option>)}
      </Select>
    </Field>
  );
}

function AddMemberDialog({ org, myRole, excludeIds, onClose, onSaved }: {
  org: string; myRole: MemberRole; excludeIds: number[]; onClose: () => void; onSaved: (name: string) => void;
}) {
  const { t } = useTranslation();
  const options = roleOptions(myRole, "add");
  const [person, setPerson] = useState<UserHit | null>(null);
  const [role, setRole] = useState<MemberRole>("member");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);
  const pickError = fields?.user_id?.includes("duplicate")
    ? t("This person is already a member.")
    : fieldError(fields, "user_id", t);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!person) return;
    setSaving(true);
    try {
      await addMember(org, person.id, options.length > 1 ? role : undefined);
      onSaved(person.name);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={t("Add person")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={["user_id", "role"]} />
        <div>
          <UserPicker label={t("Person with a university account")} value={person} excludeIds={excludeIds}
                      onChange={(p) => { setPerson(p); setError(null); }} />
          {pickError && <span role="alert" className="mt-1 block text-xs text-red-700 dark:text-red-400">{pickError}</span>}
          <p className="mt-1 text-xs text-slate-500">
            {t("Search by name or username. To find someone by e-mail, type the address from the beginning, including the \"@\".")}
          </p>
        </div>
        {options.length > 1 && (
          <RoleField options={options} value={role} onChange={setRole} error={fieldError(fields, "role", t)} />
        )}
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={!person || saving}>{t("Add")}</Button>
        </div>
      </form>
    </Dialog>
  );
}

function InviteDialog({ org, myRole, onClose, onSaved }: {
  org: string; myRole: MemberRole; onClose: () => void; onSaved: (email: string) => void;
}) {
  const { t } = useTranslation();
  const options = roleOptions(myRole, "invite");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<MemberRole>("member");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    const address = email.trim();
    if (!address) return;
    setSaving(true);
    try {
      await inviteMember(org, address, options.length > 1 && role !== "admin" ? role : undefined);
      onSaved(address);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={t("Invite by e-mail")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={["email", "role"]} />
        <Field label={t("E-mail address")} error={fieldError(fields, "email", t)}
               hint={t("The link is valid for 14 days.")}>
          <TextInput type="email" value={email} autoComplete="off"
                     onChange={(e) => { setEmail(e.target.value); setError(null); }} />
        </Field>
        {options.length > 1 && (
          <RoleField options={options} value={role} onChange={setRole} error={fieldError(fields, "role", t)} />
        )}
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={!email.trim() || saving}>{t("Send invitation")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
