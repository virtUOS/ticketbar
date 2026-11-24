// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Team": members (remove), add someone from the university login or invite by
 *  e-mail, open invitations (withdraw). E-mail addresses arrive masked where the API masks them. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { ApiError } from "../../api/client";
import {
  addTeamMember, deleteTeamInvitation, getTeam, inviteTeamMember, removeTeamMember,
} from "../../api/manage";
import type { TeamInvitation, TeamMember, UserHit } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { RowActions } from "../../components/RowActions";
import { UserPicker } from "../../components/UserPicker";
import { Button, Card, EmptyState, ErrorNote, Field, PageIntro, Table, TextInput } from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { useApi } from "../../lib/useApi";
import { useEventContext } from "./EventEditor";

export function EventTeam() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const navigate = useNavigate();
  const { event, readOnly } = useEventContext();
  const { data, error, loading, reload } = useApi(() => getTeam(event.id), [event.id]);
  const [actionError, setActionError] = useState<unknown>(null);

  async function remove(m: TeamMember) {
    const ok = await confirm({
      title: t("Remove {{name}} from the team?", { name: m.name }),
      body: t("The person can no longer manage this event. Invitations they sent and that are still open are withdrawn."),
      confirmLabel: t("Remove"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await removeTeamMember(event.id, m.user_id);
      setActionError(null);
    } catch (err) {
      setActionError(err);
      return;
    }
    try {
      await getTeam(event.id);
      reload();
    } catch (err) {
      // You removed yourself and can no longer see the event.
      if (err instanceof ApiError && err.status === 404) navigate("/veranstaltungen");
      else setActionError(err);
    }
  }

  async function withdraw(inv: TeamInvitation) {
    const ok = await confirm({
      title: t("Withdraw the invitation to {{email}}?", { email: inv.email }),
      body: t("The link in the invitation e-mail stops working."),
      confirmLabel: t("Withdraw"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteTeamInvitation(event.id, inv.id);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <div className="max-w-4xl space-y-6">
      <PageIntro>
        {t("The team manages this event: content, quotas, participants. Add people who have signed in with their university account before, or invite anyone by e-mail.")}
      </PageIntro>
      <ErrorNote error={error ?? actionError} />
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {data && (
        <>
          <section className="space-y-2">
            <h2 className="text-base font-semibold">{t("Members")}</h2>
            {data.members.length === 0
              ? <EmptyState>{t("The team has no members yet. The organizer's admins can always manage the event.")}</EmptyState>
              : (
                <Card>
                  <Table head={[t("Name"), t("E-mail"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
                    {data.members.map((m) => (
                      <tr key={m.user_id}>
                        <td className="px-3 py-2 font-medium">{m.name}</td>
                        <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{m.email}</td>
                        <td className="px-3 py-2">
                          {!readOnly && (
                            <RowActions onDelete={() => void remove(m)} deleteLabel={t("Remove from the team")} />
                          )}
                        </td>
                      </tr>
                    ))}
                  </Table>
                </Card>
              )}
          </section>
          {!readOnly && <AddMember eventId={event.id} members={data.members} onAdded={reload} />}
          <section className="space-y-2">
            <h2 className="text-base font-semibold">{t("Open invitations")}</h2>
            {data.invitations.length === 0
              ? <EmptyState>{t("There are no open invitations.")}</EmptyState>
              : (
                <Card>
                  <Table head={[t("E-mail"), t("Valid until"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
                    {data.invitations.map((inv) => (
                      <tr key={inv.id}>
                        <td className="px-3 py-2">{inv.email}</td>
                        <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{formatDateTime(inv.expires_at, i18n.language)}</td>
                        <td className="px-3 py-2">
                          {!readOnly && (
                            <RowActions onDelete={() => void withdraw(inv)} deleteLabel={t("Withdraw invitation")} />
                          )}
                        </td>
                      </tr>
                    ))}
                  </Table>
                </Card>
              )}
          </section>
        </>
      )}
    </div>
  );
}

function AddMember({ eventId, members, onAdded }: { eventId: number; members: TeamMember[]; onAdded: () => void }) {
  const { t } = useTranslation();
  const [user, setUser] = useState<UserHit | null>(null);
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [userError, setUserError] = useState<unknown>(null);
  const [emailError, setEmailError] = useState<unknown>(null);
  const [notice, setNotice] = useState("");

  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (!user) return;
    setBusy(true);
    setNotice("");
    try {
      await addTeamMember(eventId, user.id);
      setNotice(t("{{name}} has been added to the team.", { name: user.name }));
      setUser(null);
      setUserError(null);
      onAdded();
    } catch (err) {
      setUserError(err);
    } finally {
      setBusy(false);
    }
  }

  async function invite(e: React.FormEvent) {
    e.preventDefault();
    const address = email.trim();
    if (!address) return;
    setBusy(true);
    setNotice("");
    try {
      await inviteTeamMember(eventId, address);
      setNotice(t("An invitation has been sent to {{email}}. It is valid for a limited time.", { email: address }));
      setEmail("");
      setEmailError(null);
      onAdded();
    } catch (err) {
      setEmailError(err);
    } finally {
      setBusy(false);
    }
  }

  const duplicate = errorFields(userError)?.user_id?.includes("duplicate");
  const emailFieldError = fieldError(errorFields(emailError), "email", t);

  return (
    <section className="space-y-3">
      <h2 className="text-base font-semibold">{t("Add to the team")}</h2>
      {notice && <p role="status" className="text-sm text-emerald-700 dark:text-emerald-400">{notice}</p>}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <form className="space-y-3" onSubmit={add}>
            <UserPicker label={t("Person with a university account")} value={user}
                        onChange={(u) => { setUser(u); setUserError(null); }}
                        excludeIds={members.map((m) => m.user_id)}
                        placeholder={t("Search by name or e-mail")} />
            {duplicate
              ? <p role="alert" className="text-sm text-red-700 dark:text-red-400">{t("This person is already in the team.")}</p>
              : <ErrorNote error={userError} shownFields={["user_id"]} />}
            <div className="flex justify-end">
              <Button type="submit" variant="primary" disabled={!user || busy}>{t("Add")}</Button>
            </div>
          </form>
        </Card>
        <Card>
          <form className="space-y-3" onSubmit={invite} noValidate>
            <Field label={t("Invite by e-mail")} error={emailFieldError}
                   hint={t("For people who have not signed in yet. They receive a link and join the team after signing in.")}>
              <TextInput type="email" value={email} onChange={(e) => { setEmail(e.target.value); setEmailError(null); }} />
            </Field>
            <ErrorNote error={emailError} shownFields={["email"]} />
            <div className="flex justify-end">
              <Button type="submit" variant="primary" disabled={!email.trim() || busy}>{t("Send invitation")}</Button>
            </div>
          </form>
        </Card>
      </div>
    </section>
  );
}
