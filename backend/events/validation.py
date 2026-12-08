# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Cross-field validation for quotas."""
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


def _auto_limit_in_range(limit, seats):
    # 0 < limit <= seats; a released quota may sit at seats=0 with limit=0.
    if seats == 0:
        return limit == 0
    return 0 < limit <= seats


def validate_quota(quota):
    """Raise ValidationError (with per-field error codes) for an invalid quota."""
    errors = {}

    if quota.acceptance == "auto_until":
        if quota.auto_limit is None:
            errors["auto_limit"] = ValidationError(
                _("A limit is required for automatic acceptance up to a limit."),
                code="auto_limit_required",
            )
        elif not _auto_limit_in_range(quota.auto_limit, quota.seats or 0):
            errors["auto_limit"] = ValidationError(
                _("The limit must be greater than 0 and at most the number of seats."),
                code="auto_limit_range",
            )

    if quota.release_to_id is not None:
        target = quota.release_to
        if target.pk == quota.pk and quota.pk is not None:
            invalid = True
        else:
            invalid = target.event_id != quota.event_id
        if invalid:
            errors["release_to"] = ValidationError(
                _("The target quota must belong to the same event and differ from this one."),
                code="release_target_invalid",
            )
        if quota.release_at is None:
            errors["release_at"] = ValidationError(
                _("A release time is required when a target quota is set."),
                code="release_at_required",
            )

    if quota.uni_only and not quota.uni_all_accounts:
        if not (quota.uni_claim_key or "").strip():
            errors["uni_claim_key"] = ValidationError(
                _("A claim name is required for this rule."), code="required"
            )
        if not quota.uni_claim_values:
            errors["uni_claim_values"] = ValidationError(
                _("At least one value is required for this rule."), code="required"
            )

    if errors:
        raise ValidationError(errors)
