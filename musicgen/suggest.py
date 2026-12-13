# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Wording for "that name doesn't exist" errors: list the real names, and
point at the nearest one when the mistake looks like a typo. A leaf module:
it imports nothing from the package.
"""
from __future__ import annotations

import difflib
from collections.abc import Iterable

__all__ = ["did_you_mean", "not_one_of"]


def did_you_mean(value: object, names: Iterable[str]) -> str:
    """``" Did you mean 'x'?"`` for the nearest name, or ``""``.

    >>> did_you_mean("intrument", ("instrument", "keys"))
    " Did you mean 'instrument'?"
    """
    near = difflib.get_close_matches(str(value).strip().lower(), list(names), n=1)
    return f" Did you mean '{near[0]}'?" if near else ""


def not_one_of(value: object, names: Iterable[str]) -> str:
    """What was written, every name it could have been, and the nearest.

    >>> not_one_of("wlaking", ("root", "walking"))
    "'wlaking' isn't one of root, walking. Did you mean 'walking'?"
    """
    names = list(names)
    return f"{value!r} isn't one of {', '.join(names)}.{did_you_mean(value, names)}"
