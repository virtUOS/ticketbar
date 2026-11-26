// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** `/einladung/:token`: what the invitation is about (no login needed), then sign-in or an
 *  explicit "Accept" click. Accepting never happens on load (state change, so POST with CSRF). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, loginUrlFor } from "../api/client";
import { acceptInvitation, getInvitation } from "../api/manage";
import { Button, Card, ErrorNote, Narrow, PageHeader } from "../components/ui";
import { ROLE_LABELS, invitationTarget } from "../lib/members";
import { useApi } from "../lib/useApi";
import { useSession } from "../session";

export function AcceptInvitation() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { token = "" } = useParams();
  const session = useSession();
  const { data, error, loading } = useApi(() => getInvitation(token), [token]);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);

  async function accept() {
    setBusy(true);
    try {
      const result = await acceptInvitation(token);
      // An organizer membership changes the session's roles: reload so whoami is fresh.
      if (result.kind === "organizer") window.location.assign(invitationTarget(result));
      else navigate(invitationTarget(result));
    } catch (err) {
      setActionError(err);
      setBusy(false);
    }
  }

  // The unknown/failed case does not know the kind yet: use the generic wording.
  const intro = data?.kind === "organizer"
    ? t("You have been invited to become a member of an organizer in ticketBAR.")
    : t("You have been invited to help manage an event.");
  if (loading || session.state === "loading") return null;
  if (error) {
    const unknown = error instanceof ApiError && error.status === 404;
    return (
      <Narrow>
        <PageHeader title={t("Invitation")} intro={intro} />
        {unknown ? (
          <Card><p>{t("This invitation does not exist.")}</p></Card>
        ) : (
          <ErrorNote error={error} />
        )}
      </Narrow>
    );
  }
  if (!data) return null;

  const signedIn = session.state === "user";
  let body;
  if (data.expired && !data.accepted) {
    body = <p>{t("This invitation has expired. Please ask for a new one.")}</p>;
  } else if (data.accepted) {
    body = (
      <>
        <p>{t("This invitation has already been accepted.")}</p>
        {signedIn && (
          <Button variant="primary" className="mt-3" disabled={busy} onClick={accept}>
            {data.kind === "organizer" ? t("Go to the organizer") : t("Go to the event")}
          </Button>
        )}
      </>
    );
  } else if (!signedIn) {
    body = (
      <>
        <p>{t("To accept the invitation, please sign in with your university account first.")}</p>
        <a
          href={loginUrlFor(window.location.href)}
          className="mt-3 inline-block rounded-lg bg-brand-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-brand-700"
        >
          {t("Sign in with university account")}
        </a>
      </>
    );
  } else {
    body = (
      <Button variant="primary" disabled={busy} onClick={accept}>
        {t("Accept invitation")}
      </Button>
    );
  }

  return (
    <Narrow>
      <PageHeader title={t("Invitation")} intro={intro} />
      <Card>
        <p className="mb-3 text-sm text-slate-600 dark:text-slate-400">
          {data.kind === "team" ? (
            <>
              {t("Event: {{title}}", { title: data.event_title })}
              <br />
              {t("Organizer: {{name}}", { name: data.organizer })}
            </>
          ) : (
            <>
              {t("Organization: {{name}}", { name: data.organizer })}
              <br />
              {t("Level: {{role}}", { role: t(ROLE_LABELS[data.role]) })}
            </>
          )}
        </p>
        {body}
        {actionError ? (
          <div className="mt-3">
            <ErrorNote error={actionError} />
          </div>
        ) : null}
      </Card>
    </Narrow>
  );
}
