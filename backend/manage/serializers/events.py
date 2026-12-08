# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializers for events, their quotas and registration questions.

Translated fields are exposed as their per-language columns (``title_de``,
``title_en`` ...); the German title/label is mandatory. The serializers only
validate input: writes go through ``registrations.services``.
"""
from django.conf import settings
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from events.models import Event, Question, Quota
from organizers.rules import clean_rule_input
from program.planning import placed_by_date
from registrations.queries import usage_of
from venues.models import Venue

LANGS = settings.MODELTRANSLATION_LANGUAGES
REQUIRED_TRANSLATIONS = {"title_de", "label_de", "subject_de", "body_de"}


def _columns(translated):
    return [f"{field}_{lang}" for field in translated for lang in LANGS]


class TranslatedColumnsMixin:
    """Per-language CharFields for ``TRANSLATED = {field: max_length}``."""

    TRANSLATED = {}
    REQUIRED = REQUIRED_TRANSLATIONS

    def get_fields(self):
        fields = super().get_fields()
        for field, max_length in self.TRANSLATED.items():
            for lang in LANGS:
                column = f"{field}_{lang}"
                required = column in self.REQUIRED
                kwargs = {"required": required, "allow_blank": not required}
                if max_length:
                    kwargs["max_length"] = max_length
                fields[column] = serializers.CharField(**kwargs)
        return fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for column in _columns(self.TRANSLATED):
            if data.get(column) is None:
                data[column] = ""
        return data


class VenueField(serializers.PrimaryKeyRelatedField):
    """An active venue of the event's organizer (``context["organizer"]``).

    Missing, foreign and inactive venues all fail with the code ``invalid``.
    """

    default_error_messages = {"invalid": "Invalid venue."}

    def get_queryset(self):
        organizer = self.context.get("organizer")
        if organizer is None:
            return Venue.objects.none()
        return Venue.objects.filter(organizer=organizer, is_active=True)

    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, int | str):
            self.fail("invalid")
        try:
            return self.get_queryset().get(pk=data)
        except (Venue.DoesNotExist, ValueError, TypeError):
            self.fail("invalid")


def _usage(serializer, quota):
    return usage_of(serializer.context.get("usage") or {}, quota.pk)


class QuotaUsageSerializer(serializers.Serializer):
    """``{id, name, seats, held, confirmed, pending, waitlisted}`` for lists."""

    def to_representation(self, quota):
        return {"id": quota.pk, "name": quota.name, "seats": quota.seats, **_usage(self, quota)}


class EventDaySerializer(serializers.Serializer):
    """One day: ``{"date": "YYYY-MM-DD", "start_time": "HH:MM", "duration_minutes": n}``.

    Grid and range rules are checked in ``events.schedule`` (stable codes)."""

    date = serializers.DateField()
    start_time = serializers.TimeField(format="%H:%M", input_formats=["%H:%M"])
    duration_minutes = serializers.IntegerField()

    def validate(self, attrs):
        # A PATCH makes DRF treat nested children as partial: a day is always whole.
        if any(key not in attrs for key in self.fields):
            raise serializers.ValidationError(
                [ErrorDetail("A day needs date, start_time and duration_minutes.", code="required")]
            )
        return attrs


class ReminderDaysField(serializers.Field):
    """0-3 distinct whole numbers 1-60 (days before the start); anything else is ``invalid``."""

    default_error_messages = {"invalid": "Invalid reminder days."}

    def to_representation(self, value):
        return list(value)

    def to_internal_value(self, data):
        if not isinstance(data, list) or len(data) > 3:
            self.fail("invalid")
        for n in data:
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 60:
                self.fail("invalid")
        if len(set(data)) != len(data):
            self.fail("invalid")
        return data


class SubmissionDurationsField(serializers.Field):
    """1-10 distinct whole minutes (5-480), stored sorted; ``[]`` only while submissions are off."""

    default_error_messages = {"invalid": "Invalid durations."}

    def to_representation(self, value):
        return list(value)

    def to_internal_value(self, data):
        if not isinstance(data, list) or len(data) > 10:
            self.fail("invalid")
        for n in data:
            if isinstance(n, bool) or not isinstance(n, int) or not 5 <= n <= 480:
                self.fail("invalid")
        if len(set(data)) != len(data):
            self.fail("invalid")
        return sorted(data)


class EventSerializer(TranslatedColumnsMixin, serializers.ModelSerializer):
    TRANSLATED = {"title": 200, "summary": None, "description": None, "submission_hint": None}

    organizer = serializers.SerializerMethodField()
    venue = VenueField(allow_null=True, required=False)
    verification_hours = serializers.IntegerField(min_value=1, max_value=168, required=False)
    max_companions = serializers.IntegerField(min_value=0, max_value=20, required=False)
    promote_until_hours_before = serializers.IntegerField(
        min_value=0, max_value=720, allow_null=True, required=False
    )
    reminder_days = ReminderDaysField(required=False)
    attendance_request_days = serializers.IntegerField(min_value=1, max_value=60, required=False)
    attendance_deadline_days = serializers.IntegerField(min_value=1, max_value=59, required=False)
    submission_durations = SubmissionDurationsField(required=False)
    submission_limit = serializers.IntegerField(min_value=1, allow_null=True, required=False)
    quotas = serializers.SerializerMethodField()
    days = EventDaySerializer(many=True, required=False)
    placed_by_date = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "uuid",
            "slug",
            "organizer",
            "status",
            "locked_by_admin",
            "listed",
            "ics_sequence",
            *_columns(("title", "summary", "description")),
            "venue",
            "location_text",
            "online_url",
            "starts_at",
            "ends_at",
            "days",
            "registration_opens_at",
            "registration_closes_at",
            "require_email_verification",
            "verification_hours",
            "max_companions",
            "promote_until_hours_before",
            "reminder_days",
            "attendance_enabled",
            "attendance_request_days",
            "attendance_deadline_days",
            "contact_email",
            "personal_data_deleted_at",
            "submissions_enabled",
            "submissions_open_at",
            "submissions_close_at",
            "submission_durations",
            "submission_limit",
            *_columns(("submission_hint",)),
            "quotas",
            "placed_by_date",
        ]
        read_only_fields = [
            "id",
            "uuid",
            "slug",
            "status",
            "locked_by_admin",
            "ics_sequence",
            "starts_at",
            "ends_at",
            "personal_data_deleted_at",
        ]

    def validate(self, attrs):
        # A PATCH may carry only one of the two: compare against the stored value.
        current = self.instance
        request = attrs.get(
            "attendance_request_days", getattr(current, "attendance_request_days", 5)
        )
        deadline = attrs.get(
            "attendance_deadline_days", getattr(current, "attendance_deadline_days", 2)
        )
        if request <= deadline and (
            "attendance_request_days" in attrs or "attendance_deadline_days" in attrs
        ):
            raise serializers.ValidationError(
                {"attendance_deadline_days": [ErrorDetail("", code="not_before_request")]}
            )
        self._validate_submissions(attrs)
        return attrs

    def _validate_submissions(self, attrs):
        """Enabled submissions need a duration; the window must not end before it opens."""
        current = self.instance

        def effective(name, default):
            return attrs[name] if name in attrs else getattr(current, name, default)

        if effective("submissions_enabled", False) and not effective("submission_durations", []):
            raise serializers.ValidationError(
                {"submission_durations": [ErrorDetail("", code="required")]}
            )
        opens, closes = effective("submissions_open_at", None), effective("submissions_close_at", None)
        if opens and closes and closes < opens:
            raise serializers.ValidationError(
                {"submissions_close_at": [ErrorDetail("", code="invalid")]}
            )

    def get_organizer(self, event):
        return {"slug": event.organizer.slug, "name": event.organizer.name}

    def get_quotas(self, event):
        quotas = event.quotas.all()  # prefetched by the list view
        return QuotaUsageSerializer(quotas, many=True, context=self.context).data

    def get_placed_by_date(self, event):
        """``{"YYYY-MM-DD": placed items}``; the views pass it as ``placed``."""
        placed = self.context.get("placed")
        if placed is None:
            placed = placed_by_date([event.pk])
        return placed.get(event.pk, {})


class EventCreateSerializer(serializers.Serializer):
    """The ``organizer`` slug of a create request."""

    organizer = serializers.SlugField()


class QuotaSerializer(serializers.ModelSerializer):
    release_to = serializers.PrimaryKeyRelatedField(
        queryset=Quota.objects.none(), allow_null=True, required=False
    )
    held = serializers.SerializerMethodField()
    confirmed = serializers.SerializerMethodField()
    pending = serializers.SerializerMethodField()
    waitlisted = serializers.SerializerMethodField()

    class Meta:
        model = Quota
        fields = [
            "id",
            "name",
            "position",
            "seats",
            "access",
            "opens_at",
            "closes_at",
            "acceptance",
            "auto_limit",
            "when_full",
            "release_to",
            "release_at",
            "released_at",
            "uni_only",
            "uni_all_accounts",
            "uni_claim_key",
            "uni_claim_values",
            "held",
            "confirmed",
            "pending",
            "waitlisted",
        ]
        read_only_fields = ["id", "released_at"]

    def get_fields(self):
        fields = super().get_fields()
        event = self.context.get("event")
        if event is not None:
            fields["release_to"].queryset = Quota.objects.filter(event=event)
        return fields

    def validate(self, attrs):
        def current(name):
            if name in attrs:
                return attrs[name]
            if self.instance is not None:
                return getattr(self.instance, name)
            return Quota._meta.get_field(name).get_default()

        if not current("uni_only") or current("uni_all_accounts"):
            # No claim rule applies: store it empty.
            attrs.update(uni_claim_key="", uni_claim_values=[])
            return attrs
        key, values, errors = clean_rule_input(
            current("uni_claim_key"), current("uni_claim_values")
        )
        if errors:
            raise serializers.ValidationError(
                {
                    f"uni_claim_{field}": [ErrorDetail(code, code=code)]
                    for field, code in errors.items()
                }
            )
        attrs.update(uni_claim_key=key, uni_claim_values=values)
        return attrs

    def get_held(self, quota):
        return _usage(self, quota)["held"]

    def get_confirmed(self, quota):
        return _usage(self, quota)["confirmed"]

    def get_pending(self, quota):
        return _usage(self, quota)["pending"]

    def get_waitlisted(self, quota):
        return _usage(self, quota)["waitlisted"]


QUESTION_FIELDS = [
    "position",
    *_columns(("label", "hint")),
    "kind",
    "options",
    "options_en",
    "required",
    "in_form",
    "allow_other",
]


class QuestionFieldsSerializer(TranslatedColumnsMixin, serializers.ModelSerializer):
    """Fields shared by event questions and question templates."""

    TRANSLATED = {"label": 300, "hint": 500}

    options_en = serializers.ListField(
        child=serializers.CharField(allow_blank=True), required=False
    )


class QuestionSerializer(QuestionFieldsSerializer):
    class Meta:
        model = Question
        fields = ["id", *QUESTION_FIELDS]
        read_only_fields = ["id"]
