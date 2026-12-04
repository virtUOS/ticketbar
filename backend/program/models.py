# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from basicbar_integrations.html_sanitize import clean_html
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

RESERVED_PAGE_SLUGS = frozenset({"program", "register", "contributions"})


class Page(models.Model):
    """Info page ("Hinweisseite") of an event."""

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        REGISTERED = "registered", "Registered"

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="pages"
    )
    slug = models.SlugField(max_length=60)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    position = models.IntegerField(default=0)
    visibility = models.CharField(
        max_length=20, choices=Visibility.choices, default=Visibility.PUBLIC
    )
    is_published = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "slug"], name="program_page_unique_slug"
            )
        ]

    def __str__(self):
        return f"{self.event_id}/{self.slug}"

    def clean(self):
        if self.slug in RESERVED_PAGE_SLUGS:
            raise ValidationError(
                {
                    "slug": ValidationError(
                        _("This slug is reserved."), code="slug_reserved"
                    )
                }
            )

    def _body_fields(self):
        langs = getattr(settings, "MODELTRANSLATION_LANGUAGES", ())
        names = [f"body_{lang}" for lang in langs]
        return [n for n in names if hasattr(self, n)] or ["body"]

    def save(self, *args, **kwargs):
        for name in self._body_fields():
            setattr(self, name, clean_html(getattr(self, name)))
        super().save(*args, **kwargs)
