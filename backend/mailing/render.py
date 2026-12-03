# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Render ``Mail`` blocks to a plain-text and an email-safe HTML body."""

import logging
import re
from pathlib import Path

from django.template.loader import render_to_string
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.translation import get_language, gettext

from .blocks import Footer, Greeting, Mail, Paragraph, Section, TeamText, Ticket

logger = logging.getLogger(__name__)

LOGO_CID = "ticketbar-logo"
LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.png"

_URL = re.compile(r'https?://[^\s<>"\u201c\u201d\u201e]+')
_TRAILING = ".,;:!?\"'\u201c\u201d\u2018\u2019\u00bb)]}"
_CLOSERS = {")": "(", "]": "[", "}": "{"}
_TONE_COLORS = {
    "ok": "#1e6b34",
    "wait": "#8a5a00",
    "info": "#2f5d8a",
    "muted": "#5f6770",
}


def _tidy(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip("\n") + "\n"


def _button_text(button) -> str:
    label = f"{button.icon} {button.label}" if button.icon else button.label
    return f"{label}: {button.url}"


def _block_text(block) -> str:
    if isinstance(block, (Greeting, Paragraph, TeamText)):
        return block.text
    if isinstance(block, Ticket):
        lines = [gettext("Status: %(status_line)s") % {"status_line": block.status}]
        lines.append(block.title)
        if len(block.dates) == 1:
            lines.append(gettext("When: %(when)s") % {"when": block.dates[0]})
        elif block.dates:
            lines.append(gettext("Dates:"))
            lines.extend(block.dates)
        if block.location:
            lines.append(gettext("Where: %(location)s") % {"location": block.location})
        if block.code:
            lines.append(gettext("Your invitation code: %(code)s") % {"code": block.code})
        return "\n".join(lines)
    if isinstance(block, Section):
        lines = [f"{block.icon} {block.heading}" if block.icon else block.heading]
        if block.text:
            lines.append(block.text)
        lines.extend(_button_text(b) for b in block.buttons)
        return "\n".join(lines)
    if isinstance(block, Footer):
        return "\n".join(block.lines)
    raise TypeError(f"Unknown mail block: {block!r}")


def render_text(mail: Mail) -> str:
    parts = [_block_text(b) for b in mail.blocks]
    return _tidy("\n\n".join(p for p in parts if p))


def _split_url(raw: str) -> tuple[str, str]:
    """Split a URL match into the URL and the trailing punctuation to leave out."""
    url = raw
    while url and url[-1] in _TRAILING:
        closer = _CLOSERS.get(url[-1])
        if closer and url.count(url[-1]) <= url.count(closer):
            break  # balanced, e.g. a Wikipedia-style ".../Foo_(bar)"
        url = url[:-1]
    return url, raw[len(url) :]


def _linkify(text: str):
    """Match URLs on the raw text, escape every piece separately, newlines to <br>."""
    out = []
    pos = 0
    for match in _URL.finditer(text):
        url, tail = _split_url(match.group(0))
        out.append(escape(text[pos : match.start()]))
        if url:
            safe = escape(url)
            out.append(f'<a href="{safe}" style="color:#ad1034">{safe}</a>')
        out.append(escape(tail))
        pos = match.end()
    out.append(escape(text[pos:]))
    linked = "".join(out)
    return mark_safe(linked.replace("\r\n", "\n").replace("\n", "<br>"))


def _block_context(block) -> dict:
    if isinstance(block, (Greeting, Paragraph)):
        return {"kind": "paragraph", "text": block.text}
    if isinstance(block, TeamText):
        return {"kind": "paragraph", "text": _linkify(block.text)}
    if isinstance(block, Ticket):
        return {
            "kind": "ticket",
            "ticket": block,
            "color": _TONE_COLORS.get(block.tone, _TONE_COLORS["muted"]),
            "ok": block.tone == "ok",
            "code_line": gettext("Your invitation code: %(code)s")
            % {"code": block.code}
            if block.code
            else "",
        }
    if isinstance(block, Section):
        return {
            "kind": "section",
            "section": block,
            "text": _linkify(block.text) if block.team_text else block.text,
        }
    if isinstance(block, Footer):
        return {"kind": "footer", "lines": list(block.lines)}
    raise TypeError(f"Unknown mail block: {block!r}")


def render_html(mail: Mail) -> str:
    return render_to_string(
        "mailing/layout.html",
        {
            "lang": get_language() or "en",
            "preheader": mail.preheader,
            "preheader_pad": mark_safe("&zwnj;&nbsp;" * 40),
            "logo_cid": LOGO_CID,
            "items": [_block_context(b) for b in mail.blocks if not isinstance(b, Footer)],
            "footers": [_block_context(b) for b in mail.blocks if isinstance(b, Footer)],
        },
    )


def render_both(mail: Mail) -> tuple[str, str]:
    """Text always; HTML is ``""`` if rendering fails (mail then goes as text)."""
    text = render_text(mail)
    try:
        html = render_html(mail)
    except Exception:
        logger.exception("HTML mail rendering failed; sending text only")
        html = ""
    return text, html
