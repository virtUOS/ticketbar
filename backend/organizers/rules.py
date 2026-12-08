# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Login rules: which OIDC accounts may create events for an organizer.

Pure functions, no database access. A rule either matches every account
(``all_accounts``) or accounts whose claim ``key`` contains one of ``values``
(exact, case-sensitive match).
"""
from basicbar_auth import conf as auth_conf


def normalize_value(key: str, value: str) -> str:
    """Trimmed value; for the groups claim also without surrounding slashes."""
    value = (value or "").strip()
    if key == auth_conf.get("OIDC_GROUPS_CLAIM"):
        value = value.strip("/").strip()
    return value


def claim_values_of(claims: dict | None, key: str) -> frozenset[str]:
    """Normalised values of claim ``key``: text, or a list of texts/integers.
    Everything else (objects, booleans, nulls) is ignored."""
    raw = (claims if isinstance(claims, dict) else {}).get(key)
    if isinstance(raw, str):
        raw = [raw]
    elif not isinstance(raw, list | tuple):
        return frozenset()
    values = set()
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, str | int):
            continue
        value = normalize_value(key, str(item))
        if value:
            values.add(value)
    return frozenset(values)


def rule_matches(
    rule_all: bool, key: str, values: list[str], claims: dict | None
) -> bool:
    if rule_all:
        return True
    if not key or not values:
        return False
    wanted = {normalize_value(key, v) for v in values}
    wanted.discard("")
    return bool(wanted & claim_values_of(claims, key))


MAX_CLAIM_VALUES = 50
MAX_LENGTH = 255


def clean_rule_input(
    key: str | None, raw_values: object
) -> tuple[str, list[str], dict[str, str]]:
    """Validate and normalise a claim rule: trimmed key, normalised de-duplicated
    values and one error code per faulty field (``key``/``values``)."""
    errors: dict[str, str] = {}
    key = (key or "").strip()
    if not key:
        errors["key"] = "required"

    values: list[str] = []
    if raw_values is None:
        errors["values"] = "required"
    elif not isinstance(raw_values, list) or not all(
        isinstance(v, str) for v in raw_values
    ):
        errors["values"] = "invalid"
    elif len(raw_values) > MAX_CLAIM_VALUES or any(
        len(v.strip()) > MAX_LENGTH for v in raw_values
    ):
        errors["values"] = "max_length"
    else:
        for value in raw_values:
            value = normalize_value(key, value)
            if value and value not in values:
                values.append(value)
        if not values:
            errors["values"] = "required"
    return key, values, errors
