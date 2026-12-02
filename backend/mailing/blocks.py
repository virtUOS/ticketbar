# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Building blocks of a mail; rendered to text and HTML by ``render.py``.

Pure data, no Django import. All strings are plain (unescaped) text.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Button:
    label: str
    url: str
    primary: bool = False
    icon: str = ""


@dataclass(frozen=True)
class Greeting:
    text: str


@dataclass(frozen=True)
class Paragraph:
    text: str


@dataclass(frozen=True)
class TeamText:
    """Free text written by the event team (line breaks and http(s) links)."""

    text: str


@dataclass(frozen=True)
class Ticket:
    status: str
    #: "ok" | "wait" | "info" | "muted"
    tone: str
    title: str
    #: Ready-formatted time spans, one per day.
    dates: list[str]
    location: str = ""
    code: str = ""


@dataclass(frozen=True)
class Section:
    heading: str
    text: str = ""
    buttons: list[Button] | tuple[Button, ...] = ()
    icon: str = ""
    #: Treat ``text`` like ``TeamText`` (line breaks, http(s) links).
    team_text: bool = False


@dataclass(frozen=True)
class Footer:
    lines: list[str]


@dataclass(frozen=True)
class Mail:
    blocks: list
    preheader: str = ""
