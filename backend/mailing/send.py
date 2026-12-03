# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Idempotent mail delivery.

Each mail is stored once per key (``SentMail``) and delivered at most once:
delivery claims the row with ``select_for_update(skip_locked=True)`` and
re-checks ``sent_at`` under the lock, so concurrent callers (two tick runs,
a tick racing ``send_once``) cannot send the same mail twice. Failures never
propagate; they are recorded on the row for ``retry_pending``.
"""
import logging
from email import encoders
from email.message import Message
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.mail.message import SafeMIMEText
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from mailing.models import SentMail
from mailing.render import LOGO_CID, LOGO_PATH

logger = logging.getLogger(__name__)

ERROR_MAX_LENGTH = 1000


def _attach(message, attachment):
    """Attach ``{"filename", "content", "mimetype"}`` to ``message``.

    Django's ``attach()`` keeps parameters of a text mimetype in the subtype
    and adds its own charset, yielding ``charset`` twice; so a parameterised
    text mimetype (``text/calendar; method=PUBLISH; charset=UTF-8``) is built
    as a MIME part here, keeping each parameter exactly once.
    """
    filename = attachment["filename"]
    content = attachment["content"]
    header = Message()
    header["Content-Type"] = attachment["mimetype"]
    params = header.get_params()[1:]
    if header.get_content_maintype() != "text" or not params:
        message.attach(filename, content, header.get_content_type())
        return
    charset = header.get_param("charset") or "utf-8"
    part = SafeMIMEText(content, header.get_content_subtype(), charset)
    for key, value in params:
        if key.lower() != "charset":
            part.set_param(key, value)
    part.add_header("Content-Disposition", "attachment", filename=filename)
    message.attach(part)


class _MailMessage(EmailMultiAlternatives):
    """Lets a ready-made MIME part (the multipart/related) act as alternative."""

    def _create_mime_attachment(self, content, mimetype):
        if isinstance(content, MIMEBase):
            return content
        return super()._create_mime_attachment(content, mimetype)


def _html_part(html):
    """multipart/related with the HTML and the inline logo, or None on any failure."""
    try:
        with open(LOGO_PATH, "rb") as fh:
            logo = fh.read()
        related = MIMEMultipart("related", type="text/html")
        related.attach(SafeMIMEText(html, "html", "utf-8"))
        image = MIMEBase("image", "png")
        image.set_payload(logo)
        encoders.encode_base64(image)
        image.add_header("Content-ID", f"<{LOGO_CID}>")
        image.add_header("Content-Disposition", "inline", filename="ticketbar.png")
        related.attach(image)
    except Exception:  # the mail must still go out as text
        logger.warning("HTML mail part not buildable, sending text only", exc_info=True)
        return None
    return related


def build_message(*, to, subject, text, html, reply_to, attachments):
    """Build the outgoing message: text, plus HTML with logo if ``html`` is given."""
    message = _MailMessage(
        subject=subject,
        body=text,
        from_email=settings.TICKETBAR_MAIL_FROM,
        to=[to],
        reply_to=[reply_to] if reply_to else None,
    )
    related = _html_part(html) if html else None
    if related is not None:
        message.attach_alternative(related, "multipart/related")
    for attachment in attachments:
        _attach(message, attachment)
    return message


def _deliver(pk, max_attempts=None):
    """Send the mail ``pk`` if still unsent; return True if it was sent now."""
    with transaction.atomic():
        qs = SentMail.objects.select_for_update(skip_locked=True).filter(
            pk=pk, sent_at__isnull=True
        )
        if max_attempts is not None:
            qs = qs.filter(attempts__lt=max_attempts)
        row = qs.first()
        if row is None:  # already sent, given up, or being sent elsewhere
            return False
        row.attempts += 1
        try:
            message = build_message(
                to=row.recipient,
                subject=row.subject,
                text=row.body_text,
                html=row.body_html,
                reply_to=row.reply_to,
                attachments=row.attachments,
            )
            message.send()
        except Exception as exc:  # noqa: BLE001 - never raise to the caller
            logger.warning("sending mail %s failed: %r", row.key, exc)
            row.last_error = f"{type(exc).__name__}: {exc}"[:ERROR_MAX_LENGTH]
            row.save(update_fields=["attempts", "last_error"])
            return False
        row.sent_at = timezone.now()
        row.last_error = ""
        row.save(update_fields=["attempts", "last_error", "sent_at"])
        return True


def send_once(
    key, *, to, subject, body, reply_to, attachments=(), registration=None, html=""
):
    """Store the mail under ``key`` and send it unless it was sent before."""
    row, _ = SentMail.objects.get_or_create(
        key=key,
        defaults={
            "registration": registration,
            "recipient": to,
            "subject": subject,
            "body_text": body,
            "body_html": html,
            "reply_to": reply_to or "",
            "attachments": [dict(a) for a in attachments],
        },
    )
    if row.sent_at is None:
        _deliver(row.pk)
        row.refresh_from_db()
    return row


def retry_pending(max_attempts=5):
    """Resend unsent mails with fewer than ``max_attempts``; return how many went out."""
    pks = list(
        SentMail.objects.filter(
            sent_at__isnull=True, attempts__lt=max_attempts
        ).values_list("pk", flat=True)
    )
    return sum(_deliver(pk, max_attempts) for pk in pks)


def delete_mails(prefix, pks):
    """Delete ``<prefix>:<pk>`` and ``<prefix>:<pk>:<n>`` mails (exact pk match)."""
    for pk in pks:
        SentMail.objects.filter(
            Q(key=f"{prefix}:{pk}") | Q(key__startswith=f"{prefix}:{pk}:")
        ).delete()
