# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Invitation mails for event teams and organizers (in the inviter's
language, reply goes to the inviter)."""
from django.conf import settings
from django.utils import formats, timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import pgettext

from mailing.compose import organizer_invitation_mail, team_invitation_mail
from mailing.render import render_both
from mailing.send import send_once

DEFAULT_LANGUAGE = "de"


def invitation_url(invitation):
    return f"{settings.TICKETBAR_PUBLIC_BASE_URL}/einladung/{invitation.token}"


def _language(user):
    code = ((getattr(user, "language", "") or "").split("-")[0]).lower()
    return code if code in dict(settings.LANGUAGES) else DEFAULT_LANGUAGE


def _display_name(user):
    return user.get_full_name().strip() or user.get_username()


def send_invitation(invitation, inviter):
    """Mail ``invitation``; the first mail has key ``team-invite:<id>``,
    resends ``team-invite:<id>:<resent_count>``."""
    event = invitation.event
    key = f"team-invite:{invitation.pk}"
    if invitation.resent_count:
        key = f"{key}:{invitation.resent_count}"
    with translation.override(_language(inviter)):
        context = {
            "title": event.title,
            "organizer": event.organizer.name,
            "inviter": _display_name(inviter),
            "url": invitation_url(invitation),
            "expires": formats.date_format(
                timezone.localtime(invitation.expires_at), "DATE_FORMAT"
            ),
        }
        body, html = render_both(team_invitation_mail(context))
        subject = _("Team invitation: %(title)s") % {"title": event.title}
    return send_once(
        key,
        to=invitation.email,
        subject=subject,
        body=body,
        html=html,
        reply_to=inviter.email or event.effective_contact_email(),
    )


def _organizer_role_label(role):
    labels = {
        "editor": pgettext("organizer role", "Editor"),
        "member": pgettext("organizer role", "Member"),
    }
    return labels.get(role, role)


def send_organizer_invitation(invitation, inviter):
    """Mail an organizer ``invitation``; the first mail has key
    ``org-invite:<id>``, resends ``org-invite:<id>:<resent_count>``."""
    organizer = invitation.organizer
    key = f"org-invite:{invitation.pk}"
    if invitation.resent_count:
        key = f"{key}:{invitation.resent_count}"
    with translation.override(_language(inviter)):
        context = {
            "organizer": organizer.name,
            "inviter": _display_name(inviter),
            "role": _organizer_role_label(invitation.role),
            "url": invitation_url(invitation),
            "expires": formats.date_format(
                timezone.localtime(invitation.expires_at), "DATE_FORMAT"
            ),
        }
        body, html = render_both(organizer_invitation_mail(context))
        subject = _("Invitation: %(organizer)s in ticketBAR") % {"organizer": organizer.name}
    return send_once(
        key,
        to=invitation.email,
        subject=subject,
        body=body,
        html=html,
        reply_to=inviter.email or organizer.contact_email,
    )
