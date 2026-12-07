# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Invitation code mails (in the sender's language, reply goes to the event contact)."""
from django.conf import settings
from django.utils import formats, timezone, translation
from django.utils.translation import gettext as _

from mailing.compose import invite_code_mail
from mailing.invitations import _language
from mailing.notify import mail_days
from mailing.render import render_both
from mailing.send import send_once


def code_url(invite):
    event = invite.quota.event
    return f"{settings.TICKETBAR_PUBLIC_BASE_URL}/e/{event.slug}?code={invite.code}"


def send_invite_code(invite, sender):
    """Mail a personal ``invite``; the first mail has key ``invite-code:<id>``,
    resends ``invite-code:<id>:<sent_count>``."""
    event = invite.quota.event
    key = f"invite-code:{invite.pk}"
    if invite.sent_count:
        key = f"{key}:{invite.sent_count}"
    with translation.override(_language(sender)):
        context = {
            "title": event.title,
            "starts_at": (
                timezone.localtime(event.starts_at) if event.starts_at else None
            ),
            "days": mail_days(event),
            "location": event.location_line(),
            "code": invite.code,
            "url": code_url(invite),
            "expires": (
                formats.date_format(timezone.localtime(invite.expires_at), "DATETIME_FORMAT")
                if invite.expires_at
                else ""
            ),
        }
        body, html = render_both(invite_code_mail(context))
        subject = _("Your invitation: %(title)s") % {"title": event.title}
    return send_once(
        key,
        to=invite.email,
        subject=subject,
        body=body,
        html=html,
        reply_to=event.effective_contact_email(),
    )
