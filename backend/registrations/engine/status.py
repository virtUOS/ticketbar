# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Registration status constants (pure Python, no Django)."""

PENDING = "pending"
CONFIRMED = "confirmed"
WAITLISTED = "waitlisted"
REJECTED = "rejected"
CANCELLED = "cancelled"

HOLDS_SEAT = {PENDING, CONFIRMED}
ACTIVE = {PENDING, CONFIRMED, WAITLISTED}
