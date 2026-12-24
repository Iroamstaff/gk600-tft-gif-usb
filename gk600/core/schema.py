# SPDX-License-Identifier: MIT
"""schema.py - the settings of a feature, as its feature.json describes them.

    {"type": "bool", "default": false}
    {"type": "choice", "values": [0, 1, 2, 3], "default": 2}
    {"type": "number", "min": 5, "max": 3600, "offer": [30, 60, 120], "default": 60}

offer: the values a form proposes, when any number between min and max would do. One description serves twice: the
page draws the form from it, and clean() checks what comes back."""

from .errors import BadData


def _known(d, value):
    """The value as the description writes it, or None. JSON has one kind of number, Python takes True for 1."""
    def is_bool(v):
        return isinstance(v, bool)
    if d["type"] == "bool":
        return value if is_bool(value) else None
    if d["type"] == "choice":
        return next((v for v in d["values"] if v == value and is_bool(v) == is_bool(value)), None)
    return value if isinstance(value, int) and not is_bool(value) and d["min"] <= value <= d["max"] else None


def check(schema):
    """Raises ValueError when a description makes no sense."""
    for name, d in schema.items():
        needed = {"bool": (), "choice": ("values",), "number": ("min", "max")}.get(d.get("type"))
        if needed is None or any(k not in d for k in needed):
            raise ValueError("setting %s: type bool, choice (values) or number (min, max)" % name)
        for v in [d.get("default")] + list(d.get("offer", ())):
            if _known(d, v) is None:
                raise ValueError("setting %s: %r is not one of its values" % (name, v))


def defaults(schema):
    return {name: d["default"] for name, d in schema.items()}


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
