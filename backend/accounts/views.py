# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Session/identity endpoints for the SPA.

``logout_view`` and ``set_language`` come from basicbar-auth (wired by
``basicbar_auth.urls``); only ``whoami`` is the tool's own, because it adds
the tool's feature flags to the shared payload.
"""
from basicbar_auth import conf as auth_conf
from basicbar_auth.views import whoami_payload
from basicbar_integrations import ai, translation_service
from django.conf import settings
from django.http import JsonResponse

from accounts.roles import admin_organizers, creatable_organizers, is_system_admin
from events import schedule
from organizers.models import Membership


def _organizer_list(qs):
    return [{"slug": o.slug, "name": o.name} for o in qs.order_by("name", "pk")]


def role_payload(user):
    """Management flags for the SPA; anonymous users get all-false/empty."""
    if not getattr(user, "is_authenticated", False):
        return {
            "can_create_events": False,
            "is_system_admin": False,
            "admin_organizers": [],
            "creatable_organizers": [],
            "member_organizers": [],
        }
    creatable = _organizer_list(creatable_organizers(user))
    return {
        "can_create_events": bool(creatable),
        "is_system_admin": is_system_admin(user),
        "admin_organizers": _organizer_list(admin_organizers(user)),
        "creatable_organizers": creatable,
        "member_organizers": [
            {"slug": m.organizer.slug, "name": m.organizer.name, "role": m.role}
            for m in Membership.objects.filter(user=user)
            .select_related("organizer")
            .order_by("organizer__name", "organizer_id")
        ],
    }


def whoami(request):
    """Return the current session user (for the SPA to check login state),
    plus the feature flags the SPA needs before its first real request."""
    return JsonResponse(
        {
            **whoami_payload(request),
            **role_payload(request.user),
            "schedule": schedule.limits(),
            "ai_enabled": ai.is_enabled(),
            # Default attribute of the university login rules (preset in the quota editor).
            "groups_claim": auth_conf.get("OIDC_GROUPS_CLAIM"),
            # Content-i18n config: the default/canonical authoring language and
            # whether machine-translation drafts are available, so the SPA can
            # decide which language to show/edit without a second round-trip.
            "content_default_language": settings.MODELTRANSLATION_DEFAULT_LANGUAGE,
            "content_translation_enabled": translation_service.is_enabled(),
        }
    )
