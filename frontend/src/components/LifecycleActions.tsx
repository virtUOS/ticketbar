// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Status actions in the event header: only the changes the current status
 *  allows, copy, and — for admins of the organizer — lock/unlock and delete
 *  in the ⋮ menu. Irreversible steps ask first (useConfirm); delete asks to
 *  type the German title (else the English title, else the slug). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { Copy, Lock, LockOpen, Trash2 } from "lucide-react";
import {
  cancelEvent, copyEvent, deleteEvent, lockEvent, transitionEvent, unlockEvent,
} from "../api/manage";
import type { Event, Whoami } from "../api/types";
import { activeTotal } from "../lib/usage";
import { deleteConfirmation, eventTitle, lifecycleActions, mayCopyEvent, type EventAction } from "../lib/events";
import { useConfirm } from "./ConfirmProvider";
import { Dialog } from "./Dialog";
import { KebabMenu, type KebabItem } from "./KebabMenu";
import { Button, ErrorNote, Field, TextInput } from "./ui";

export function LifecycleActions({ event, whoami, isAdmin, readOnly, onChanged, onError }: {
  event: Event;
  whoami: Whoami;
  isAdmin: boolean;
  /** Locked for this user: no status changes (copying is gated in `mayCopyEvent`). */
  readOnly: boolean;
  onChanged: (event: Event) => void;
  onError: (error: unknown) => void;
}) {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const title = eventTitle(event, i18n.language);
  const affected = activeTotal(event.quotas);

  async function run(work: () => Promise<Event | void>) {
    setBusy(true);
    try {
      const result = await work();
      onError(null);
      if (result) onChanged(result);
    } catch (err) {
      onError(err);
    } finally {
      setBusy(false);
    }
  }

  async function act(action: EventAction) {
    if (action === "publish") {
      const ok = await confirm({
        title: t("Publish \"{{title}}\"?", { title }),
        body: t("The event becomes visible and registration opens according to its quotas. It cannot return to draft."),
        confirmLabel: t("Publish"),
      });
      if (ok) await run(() => transitionEvent(event.id, "publish"));
    } else if (action === "pause" || action === "resume") {
      // The emergency stop must be one click; pausing is reversible.
      await run(() => transitionEvent(event.id, action));
    } else if (action === "end") {
      const ok = await confirm({
        title: t("End \"{{title}}\"?", { title }),
        body: t("Registration closes for good. Participants keep their registrations. This cannot be undone."),
        confirmLabel: t("End event"),
        destructive: true,
      });
      if (ok) await run(() => transitionEvent(event.id, "end"));
    } else {
      const ok = await confirm({
        title: t("Cancel \"{{title}}\"?", { title }),
        body: affected
          ? t("All registrations ({{n}} seats, companions included) are cancelled; the people who registered are notified by e-mail. This cannot be undone.", { n: affected })
          : t("Nobody is registered yet. This cannot be undone."),
        confirmLabel: t("Cancel event"),
        cancelLabel: t("Keep event"),
        destructive: true,
      });
      if (ok) await run(() => cancelEvent(event.id));
    }
  }

  async function copy() {
    await run(async () => {
      const created = await copyEvent(event.id);
      navigate(`/veranstaltungen/${created.id}`);
    });
  }

  const labels: Record<EventAction, string> = {
    publish: t("Publish"),
    pause: t("Stop registration (emergency stop)"),
    resume: t("Resume registration"),
    end: t("End event"),
    cancel: t("Cancel event"),
  };
  // Copying creates an event of the same organizer (backend: check_may_create_for),
  // also from a cancelled event; a lock blocks it for non-admins.
  const mayCopy = mayCopyEvent(event, isAdmin, whoami.creatable_organizers.map((o) => o.slug));
  const actions = readOnly ? [] : lifecycleActions(event.status);

  const menu: KebabItem[] = [];
  if (isAdmin) {
    menu.push(event.locked_by_admin
      ? { label: t("Unlock"), icon: LockOpen, disabled: busy, onClick: () => void run(() => unlockEvent(event.id)) }
      : { label: t("Lock"), icon: Lock, disabled: busy, onClick: () => void lockConfirmed() });
    menu.push({ label: t("Delete"), icon: Trash2, danger: true, disabled: busy, onClick: () => setDeleting(true) });
  }

  async function lockConfirmed() {
    const ok = await confirm({
      title: t("Lock \"{{title}}\"?", { title }),
      body: t("The team can no longer change the event and registration stops until an admin unlocks it."),
      confirmLabel: t("Lock"),
    });
    if (ok) await run(() => lockEvent(event.id));
  }

  return (
    <>
      {actions.map((a) => (
        <Button key={a} disabled={busy} onClick={() => void act(a)}
                variant={a === "publish" ? "primary" : a === "pause" ? "destructive" : a === "cancel" ? "danger" : "secondary"}>
          {labels[a]}
        </Button>
      ))}
      {mayCopy && (
        <Button disabled={busy} onClick={() => void copy()}>
          <span className="inline-flex items-center gap-1"><Copy aria-hidden className="h-4 w-4" />{t("Copy")}</span>
        </Button>
      )}
      {menu.length > 0 && <KebabMenu items={menu} label={t("More actions")} />}
      {deleting && (
        <DeleteEventDialog event={event} affected={affected} onClose={() => setDeleting(false)}
                           onDeleted={() => navigate("/veranstaltungen")} />
      )}
    </>
  );
}

function DeleteEventDialog({ event, affected, onClose, onDeleted }: {
  event: Event; affected: number; onClose: () => void; onDeleted: () => void;
}) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const expected = deleteConfirmation(event);
  const matches = typed === expected;

  async function remove(e: React.FormEvent) {
    e.preventDefault();
    if (!matches) return;
    setBusy(true);
    try {
      await deleteEvent(event.id, typed);
      onDeleted();
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return (
    <Dialog title={t("Delete event")} onClose={onClose}>
      <form className="space-y-4" onSubmit={remove}>
        <p className="text-sm">
          {affected
            ? t("The event is deleted with all its registrations: {{n}} registered people (companions included) lose their registration without notice. This cannot be undone.", { n: affected })
            : t("The event is deleted with its quotas, questions and codes. This cannot be undone.")}
        </p>
        <Field label={t("To confirm, type: {{title}}", { title: expected })}>
          <TextInput value={typed} autoComplete="off" onChange={(e) => setTyped(e.target.value)} />
        </Field>
        <ErrorNote error={error} />
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="destructive" disabled={!matches || busy}>{t("Delete permanently")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
