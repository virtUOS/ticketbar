# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializers for organizers, their admins and group grants."""
from django.contrib.auth import get_user_model
from rest_framework import serializers

from organizers.models import GroupGrant, Organizer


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


def normalize_group(value):
    """Same normalisation as GroupGrant.save and accounts.roles.groups_of."""
    return (value or "").strip().strip("/")


class OrganizerSerializer(serializers.ModelSerializer):
    """``context["admin_ids"]``: pks of the organizers the user administers."""

    is_admin = serializers.SerializerMethodField()

    class Meta:
        model = Organizer
        fields = ["id", "slug", "name", "contact_email", "consent_label", "retention_days", "is_admin"]

    def get_is_admin(self, organizer):
        return organizer.pk in self.context.get("admin_ids", ())


class OrganizerUpdateSerializer(OrganizerSerializer):
    class Meta(OrganizerSerializer.Meta):
        # The slug is part of every management URL; it is fixed after creation.
        read_only_fields = ["slug"]


class AdminAddSerializer(serializers.Serializer):
    """``context["organizer"]``: the organizer to add the admin to."""

    user_id = serializers.PrimaryKeyRelatedField(queryset=oidc_users())

    def validate_user_id(self, user):
        if self.context["organizer"].memberships.filter(user=user, role="admin").exists():
            raise serializers.ValidationError("Already an admin.", code="duplicate")
        return user


class GroupGrantSerializer(serializers.ModelSerializer):
    """``context["organizer"]``: the organizer the grant belongs to."""

    class Meta:
        model = GroupGrant
        fields = ["id", "group"]
        validators = []

    def validate_group(self, value):
        group = normalize_group(value)
        if not group:
            raise serializers.ValidationError("A group is required.", code="blank")
        if self.context["organizer"].group_grants.filter(group=group).exists():
            raise serializers.ValidationError("Group already granted.", code="duplicate")
        return group
