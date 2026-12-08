# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Background run for the host cron (every five minutes).

Steps run in a fixed order, each isolated: a failing step is logged and the
others still run; the exit code is 1 if any step failed.
"""
import logging

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from events.models import Event
from mailing import notify, send
from organizers import invitations as organizer_invitations
from participants import proofs
from registrations import reminders, retention, services
from registrations.models import Registration

logger = logging.getLogger(__name__)


def _promote_all():
    event_ids = (
        Registration.objects.filter(
            status=Registration.Status.WAITLISTED,
            event__status__in=[Event.Status.PUBLISHED, Event.Status.PAUSED],
        )
        .values_list("event_id", flat=True)
        .distinct()
    )
    moved = 0
    for event in Event.objects.filter(pk__in=list(event_ids)):
        moved += len(services.promote(event))
    return moved


class Command(BaseCommand):
    help = (
        "Release quotas, expire unverified registrations, release overdue "
        "attendance confirmations, promote waiters, request and nudge attendance "
        "confirmations, send reminders, send missed mails, delete personal data past its "
        "retention period, delete expired university-login proofs, retry mails."
    )

    def handle(self, *args, **options):
        steps = (
            ("release_quotas", lambda: services.release_quotas()),
            ("expire_unverified", lambda: services.expire_unverified()),
            ("release_attendance", lambda: services.release_overdue_attendance()),
            ("promote", _promote_all),
            ("request_attendance", lambda: services.request_attendance()),
            ("nudge_attendance", lambda: services.nudge_attendance()),
            ("reminders", lambda: reminders.send_reminders()),
            ("messages", lambda: notify.send_messages()),
            ("catch_up", lambda: notify.catch_up()),
            ("retention", lambda: retention.run()),
            ("organizer_invitations", lambda: organizer_invitations.purge_old()),
            ("uni_proofs", lambda: proofs.purge_expired(timezone.now())),
            ("retry_pending", lambda: send.retry_pending()),
        )
        failed = []
        for name, step in steps:
            try:
                self.stdout.write(f"{name}: {step()}")
            except Exception:
                logger.exception("tick step %s failed", name)
                failed.append(name)
        if failed:
            raise CommandError(f"tick steps failed: {', '.join(failed)}")
