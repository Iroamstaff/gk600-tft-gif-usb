# SPDX-License-Identifier: MIT
"""schema.py - the settings of a feature, as its feature.json describes them.

    {"type": "bool", "default": false}
    {"type": "choice", "values": [0, 1, 2, 3], "default": 2}
    {"type": "number", "min": 5, "max": 3600, "offer": [30, 60, 120], "default": 60}
    {"type": "colour", "offer": ["#ff8547", "#f5f6f8"], "default": "#ff0000"}
    {"type": "table", "of": {"type": "colour", "offer": [...]}, "default": {}}
    {"type": "table", "of": {"type": "action"}, "default": {}}
    {"type": "own", "default": []}

offer: the values a form proposes, when any other one would do. table: one value, described by "of", for each key of the
keyboard that has one: {"39": "#ff8547"}, by the number of the key (hw.keys). A key that is not in it has none. action: what a
key does, {"type": "key", "mods": 8, "code": 7} for instance (hw.actions has them all). own: something only this feature
understands (a list of macros); the check() of its feature.py says whether it is one. One description serves twice: the page
draws the form from it, and clean() checks what comes back."""

import re

from ..hw import actions, keys
from .errors import BadData

COLOUR = re.compile(r"#[0-9a-f]{6}", re.I)
KEY = re.compile(r"[1-9][0-9]{0,2}")                 # the number of a key, as JSON writes it
TYPES = {"bool": (), "choice": ("values",), "number": ("min", "max"), "colour": (), "action": (), "table": ("of",),
         "own": ()}                                  # and what each one needs
DRAWN = {"bool", "choice", "number"}                 # what a form can show by itself: the others need a view


def _known(d, value):
    """The value as the description writes it, or None. JSON has one kind of number, Python takes True for 1."""
    def is_bool(v):
        return isinstance(v, bool)
    if d["type"] == "bool":
        return value if is_bool(value) else None
    if d["type"] == "choice":
        return next((v for v in d["values"] if v == value and is_bool(v) == is_bool(value)), None)
    if d["type"] == "colour":
        return value.lower() if isinstance(value, str) and COLOUR.fullmatch(value) else None
    if d["type"] == "action":
        try:
            return actions.unpack(actions.pack(value))           # the one way of writing it that the keyboard gives back
        except ValueError:
            return None
    if d["type"] == "own":
        return value
    if d["type"] == "table":
        if not isinstance(value, dict) or not all(isinstance(n, str) and KEY.fullmatch(n) and int(n) <= keys.LAST for n in value):
            return None
        out = {n: _known(d["of"], v) for n, v in value.items()}
        return None if None in out.values() else out
    return value if isinstance(value, int) and not is_bool(value) and d["min"] <= value <= d["max"] else None


def _check(name, d, own=True):
    """own: a setting, with its default. Otherwise what each value of a table is."""
    needed = TYPES.get(d.get("type")) if isinstance(d, dict) else None
    if needed is None or any(k not in d for k in needed) or d["type"] in ("table", "own") and not own:
        raise ValueError("setting %s: type bool, choice (values), number (min, max), colour, action, table (of: one of those), or own" % name)
    if d["type"] == "table":
        _check(name, d["of"], own=False)
    for v in [d.get("default")] * own + list(d.get("offer", ())):
        if _known(d, v) is None:
            raise ValueError("setting %s: %r is not one of its values" % (name, v))


def check(schema):
    """Raises ValueError when a description makes no sense."""
    for name, d in schema.items():
        _check(name, d)


def defaults(schema):
    return {name: type(d["default"])(d["default"]) for name, d in schema.items()}         # a table of its own each time


def clean(schema, data):
    """What the page sent, checked: every setting is there (its default when it was not given), nothing else is."""
    if not isinstance(data, dict):
        raise BadData("invalid data")
    out = defaults(schema)
    for name, value in data.items():
        if name not in schema or _known(schema[name], value) is None:
            raise BadData("invalid %s" % str(name)[:40])
        out[name] = _known(schema[name], value)
    return out


def kept(schema, data):
    """What this PC kept of them, written by this panel or by another version of it: what makes sense is taken, the rest is as by
    default. Never an error: nobody is there to read it."""
    out = defaults(schema)
    for name, value in (data if isinstance(data, dict) else {}).items():
        if name in schema and _known(schema[name], value) is not None:
            out[name] = _known(schema[name], value)
    return out


# ---------------------------------------------------------------- the same, out of a profile
# Profiles are files, and the older scripts have their own ways: more patient than what the page has to go through.
def number(value, low, high, what):
    """A number, even written as a text."""
    try:
        n = int(value)
    except (TypeError, ValueError, OverflowError):
        raise BadData("invalid %s" % what)
    if not low <= n <= high:
        raise BadData("invalid %s" % what)
    return n


def rgb(value, what="colour"):
    """(red, green, blue), from "#ff8547", "ff8547" or [255, 133, 71]."""
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return tuple(number(v, 0, 255, what) for v in value)
    text = "#" + str(value).strip().lstrip("#")
    if not COLOUR.fullmatch(text):
        raise BadData("invalid %s" % what)
    return tuple(bytes.fromhex(text[1:]))
