# SPDX-License-Identifier: MIT
"""Demonstration, for the tests only: a small picture in the free part of the screen's memory, written with a theme."""

COLOURS = {"red": b"\x00\xF8", "blue": b"\x1F\x00"}


def layer(data, ctx):
    return b"BADG" + COLOURS[data["colour"]] * 64 if data["on"] else None


def means(data):
    return data if data and data["on"] else {"on": False}
