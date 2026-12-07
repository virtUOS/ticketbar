# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializers for organizers and their login rules; helpers for user entries."""
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from organizers.models import LoginRule, Organizer
from organizers.rules import normalize_value


def display_name(user):
    """ "First Last", or the username when no name is known."""
    return user.get_full_name().strip() or user.get_username()


def user_entry(user):
    return {"id": user.pk, "name": display_name(user), "email": user.email}


def mask_email(email):
    """``anna@uos.de`` -> ``a***@uos.de``; no "@" -> ""."""
    local, at, domain = (email or "").partition("@")
    if not at:
        return ""
    return f"{local[:1]}***@{domain}"


def masked_user_entry(user, *, key="id"):
    """``user_entry`` with the e-mail masked, and the name too if it is an address."""
    name = display_name(user)
    return {
        key: user.pk,
        "name": mask_email(name) if "@" in name else name,
        "email": mask_email(user.email),
    }


def oidc_users():
    """Active accounts from the identity provider (``subject`` set)."""
    return (
        get_user_model()
        .objects.filter(is_active=True, subject__isnull=False)
        .exclude(subject="")
    )


class OrganizerSerializer(serializers.ModelSerializer):
    """``context["admin_ids"]``: pks of the organizers the user administers;
    ``context["roles"]``: ``{pk: role}`` of the user's level in each organizer."""

    is_admin = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()

    class Meta:
        model = Organizer
        fields = ["id", "slug", "name", "contact_email", "consent_label", "retention_days", "folder", "is_admin", "role"]

    def get_is_admin(self, organizer):
        return organizer.pk in self.context.get("admin_ids", ())

    def get_role(self, organizer):
        return self.context.get("roles", {}).get(organizer.pk)


class OrganizerUpdateSerializer(OrganizerSerializer):
    class Meta(OrganizerSerializer.Meta):
        # The slug is part of every management URL; it is fixed after creation.
        read_only_fields = ["slug"]


MAX_CLAIM_VALUES = 50
MAX_LENGTH = 255


def _err(code):
    return [ErrorDetail(code, code=code)]


class LoginRuleSerializer(serializers.Serializer):
    """``context["organizer"]``: the organizer the rule belongs to (for writes).

    Either ``all_accounts`` or ``claim_key`` plus ``claim_values``; with
    ``all_accounts`` the claim fields are ignored and stored empty."""

    id = serializers.IntegerField(read_only=True)
    all_accounts = serializers.BooleanField(required=False, default=False)
    claim_key = serializers.CharField(
        required=False, allow_blank=True, trim_whitespace=False, max_length=MAX_LENGTH
    )
    claim_values = serializers.JSONField(required=False)

    def validate(self, attrs):
        rules = self.context["organizer"].login_rules
        if attrs.get("all_accounts"):
            if rules.filter(all_accounts=True).exists():
                raise serializers.ValidationError({"all_accounts": _err("duplicate")})
            return {"all_accounts": True, "claim_key": "", "claim_values": []}

        errors = {}
        key = (attrs.get("claim_key") or "").strip()
        if not key:
            errors["claim_key"] = _err("required")

        raw = attrs.get("claim_values")
        values = []
        if raw is None:
            errors["claim_values"] = _err("required")
        elif not isinstance(raw, list) or not all(isinstance(v, str) for v in raw):
            errors["claim_values"] = _err("invalid")
        elif len(raw) > MAX_CLAIM_VALUES or any(len(v.strip()) > MAX_LENGTH for v in raw):
            errors["claim_values"] = _err("max_length")
        else:
            for value in raw:
                value = normalize_value(key, value)
                if value and value not in values:
                    values.append(value)
            if not values:
                errors["claim_values"] = _err("required")
        if errors:
            raise serializers.ValidationError(errors)

        wanted = frozenset(values)
        for existing_key, existing in rules.filter(all_accounts=False).values_list(
            "claim_key", "claim_values"
        ):
            if existing_key == key and frozenset(existing) == wanted:
                raise serializers.ValidationError({"claim_values": _err("duplicate")})
        return {"all_accounts": False, "claim_key": key, "claim_values": values}

    def create(self, validated_data):
        return LoginRule.objects.create(
            organizer=self.context["organizer"], **validated_data
        )
