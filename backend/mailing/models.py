# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Outgoing mails, stored once per idempotency key."""
from django.db import models
from django.utils import timezone


class SentMail(models.Model):
    # Idempotency key, e.g. "tl:<timeline entry id>".
    key = models.CharField(max_length=200, unique=True)
    # Deleting a registration (retention, spec §6.8) deletes its mails, which
    # carry personal data in recipient and body.
    registration = models.ForeignKey(
        "registrations.Registration",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="sent_mails",
    )
    recipient = models.EmailField()
    subject = models.CharField(max_length=300)
    body_text = models.TextField()
    # Optional HTML alternative; empty for text-only (and pre-HTML) mails.
    body_html = models.TextField(blank=True, default="")
    reply_to = models.EmailField(blank=True)
    # [{"filename", "content", "mimetype"}]
    attachments = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.key} -> {self.recipient}"
