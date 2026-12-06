# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Depth rules for organizer folders (at most MAX_DEPTH levels)."""

MAX_DEPTH = 3


def depth(folder):
    """0 for None, 1 for a top-level folder."""
    n = 0
    while folder is not None:
        n += 1
        folder = folder.parent
    return n


def height(folder):
    """1 for a folder without subfolders, else 1 + the tallest child subtree."""
    children = list(folder.children.all())
    return 1 + max((height(c) for c in children), default=0)


def check_parent(folder, parent):
    """Error code if `folder` (None = a new folder) may not sit under `parent`."""
    if parent is None:
        return None
    if folder is not None and folder.pk is not None:
        node = parent
        while node is not None:
            if node.pk == folder.pk:
                return "folder_cycle"
            node = node.parent
    if depth(parent) + (height(folder) if folder is not None else 1) > MAX_DEPTH:
        return "folder_too_deep"
    return None
