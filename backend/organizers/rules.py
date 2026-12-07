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
