# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Participant lists as CSV and XLSX.

Every cell (headers included, question labels are user-authored) passes
``safe_cell`` so spreadsheet programs never evaluate a value as a formula.
"""
import csv
import io

from django.utils import timezone, translation
from django.utils.translation import pgettext
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from events.models import Question
from mailing.notify import status_label
from manage.serializers.registrations import email_unverified
from registrations.engine.status import CONFIRMED, PENDING, WAITLISTED
from registrations.queries import waitlist_positions

# Leading tab/CR also count: some programs strip them and evaluate the rest.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "|")
STATUS_ORDER = {CONFIRMED: 0, PENDING: 1, WAITLISTED: 2}
DATETIME_FORMAT = "%Y-%m-%d %H:%M"
MAX_COLUMN_WIDTH = 60


def safe_cell(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def _yes_no(flag):
    return pgettext("export value", "Yes") if flag else pgettext("export value", "No")


def _answer(question, value):
    if value is None:
        return ""
    if question.kind == Question.Kind.MULTI and isinstance(value, list):
        return ", ".join(str(v) for v in value)
    if question.kind == Question.Kind.BOOL:
        return _yes_no(value)
    return str(value)


def _attendance(registration):
    if registration.status != CONFIRMED:
        return ""
    if registration.attendance_confirmed_at is not None:
        template, moment = (
            pgettext("export value", "confirmed %(date)s"),
            registration.attendance_confirmed_at,
        )
    elif registration.attendance_due_at is not None:
        template, moment = (
            pgettext("export value", "open until %(date)s"),
            registration.attendance_due_at,
        )
    else:
        return ""
    return template % {"date": timezone.localtime(moment).strftime(DATETIME_FORMAT)}


def _sort_key(registration):
    return (
        STATUS_ORDER.get(registration.status, len(STATUS_ORDER)),
        registration.created_at,
        registration.pk,
    )


def rows(event, language) -> tuple[list[str], list[list[str]]]:
    """Header and rows of the participant list in ``language``."""
    registrations = sorted(
        event.registrations.select_related("quota", "event"), key=_sort_key
    )
    positions = waitlist_positions(registrations)
    with translation.override(language):
        questions = list(event.questions.order_by("position", "id"))
        header = [
            pgettext("export column", "Title"),
            pgettext("export column", "First name"),
            pgettext("export column", "Last name"),
            pgettext("export column", "Email"),
            pgettext("export column", "Status"),
            pgettext("export column", "Attendance"),
            pgettext("export column", "Quota"),
            pgettext("export column", "Companions"),
            pgettext("export column", "Companion names"),
            *(q.label for q in questions),
            pgettext("export column", "Registered at"),
            pgettext("export column", "Email confirmed"),
        ]
        body = []
        for r in registrations:
            answers = r.answers or {}
            body.append(
                [
                    r.title,
                    r.first_name,
                    r.last_name,
                    r.email,
                    status_label(
                        r.status,
                        unverified=email_unverified(r),
                        position=positions.get(r.pk),
                    ),
                    _attendance(r),
                    r.quota.name,
                    r.companions,
                    r.companion_names,
                    *(_answer(q, answers.get(str(q.pk))) for q in questions),
                    timezone.localtime(r.created_at).strftime(DATETIME_FORMAT),
                    _yes_no(r.email_verified_at is not None),
                ]
            )
    return (
        [safe_cell(v) for v in header],
        [[safe_cell(v) for v in row] for row in body],
    )


def to_csv(header, rows) -> bytes:
    """UTF-8 with BOM (Excel), ``;`` as delimiter, CRLF line ends."""
    out = io.StringIO(newline="")
    writer = csv.writer(
        out, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n"
    )
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def _clean(value):
    # openpyxl refuses control characters (IllegalCharacterError); removing
    # them may uncover a formula prefix, so neutralize again.
    return safe_cell(ILLEGAL_CHARACTERS_RE.sub("", value))


def to_xlsx(header, rows) -> bytes:
    """One sheet, bold header, columns roughly as wide as their content."""
    workbook = Workbook()
    sheet = workbook.active
    bold = Font(bold=True)
    sheet.append([_clean(v) for v in header])
    for cell in sheet[1]:
        cell.font = bold
    widths = [len(v) for v in header]
    for row in rows:
        row = [_clean(v) for v in row]
        sheet.append(row)
        widths = [max(w, len(v)) for w, v in zip(widths, row, strict=False)]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = min(
            width + 2, MAX_COLUMN_WIDTH
        )
    out = io.BytesIO()
    workbook.save(out)
    return out.getvalue()
