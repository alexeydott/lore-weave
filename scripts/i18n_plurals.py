#!/usr/bin/env python3
"""Which plural forms a UI locale needs beyond the ones `en` authors — stated once.

WHY. i18next picks `<key>_<category>` by the TARGET language's CLDR plural categories, and a
language with more than `one`/`other` never falls back to `_other`: for Russian a count of 2
looks for `<key>_few`, a count of 5 for `<key>_many`, and each falls to the BASE key when the
form is missing. `en` has only `one` and `other` to author, and `scripts/i18n_translate.py`
translated exactly the keys `en` holds — so the forms no `en` key corresponds to were
structurally never generated. Measured 2026-12-05: 279 of 280 count-keys read
"2 message" / "5 chapter" in Russian, and every one of them passed the completeness gate.

This module is the single table both ends read:

  * `scripts/i18n_translate.py` GENERATES one form per category listed here;
  * `scripts/i18n-ui-locale-gate.py` REQUIRES one, at rest, with the English placeholders.

To add a language, add a row: its categories are what `Intl.PluralRules(<code>).select(n)`
returns over 0..30 and beyond, and the text is the numbers each covers, for the translation
prompt.

WHICH LANGUAGES BELONG HERE. The ones whose whole numbers fall into more categories than `en`
authors forms for. A `one`/`other` language (de, fr, es, pt-BR, tr, hi, bn) needs no row:
wherever `en` holds a `_one`, `i18n-completeness-gate.py` already demands it from every
locale, and the regular key translation produces it. Arabic selects `zero`, `two`, `few` and
`many` as well, and its `other` is a whole-number form (100, 101, 102, 1000 …), so `en` cannot
stand in for any of them: measured 2026-12-07, all six were missing on 280 count-keys and a
count of 2 read the plural, 11–99 the plural, 100 the plural.

A row is a promise made together with its forms. The gate requires a form per category for
EVERY count-key the day the row lands, so a row is added in the same change as its forms
(`scripts/i18n_translate.py --import`), never before them.
"""
from __future__ import annotations

import re

#: locale -> (category -> the numbers it covers), in generation order.
PLURAL_FORMS: dict[str, dict[str, str]] = {
    "ru": {
        "one": "1, 21, 31, 41 … (ending in 1, except 11)",
        "few": "2, 3, 4, 22, 23, 24 … (ending in 2–4, except 12–14)",
        "many": "0, 5–20, 25–30, 100 … (everything else)",
    },
    "ar": {
        "zero": "0",
        "one": "1",
        "two": "2",
        "few": "3–10, 103–110, 203–210 … (last two digits 03–10)",
        "many": "11–99, 111–199, 211–299 … (last two digits 11–99)",
        "other": "100–102, 200–202, 1000–1002, 1000000 … (everything else)",
    },
}

#: Every suffix i18next may look for, longest first so `_other` is not read as a prefix of a
#: longer key.
CATEGORIES = ("zero", "one", "two", "few", "many", "other")

#: i18next interpolation of the count: `{{count}}`, `{{count, number}}`, `{{- count}}`.
COUNT = re.compile(r"\{\{\s*-?\s*count\b")


def split_plural_suffix(key: str) -> tuple[str, str | None]:
    """`("a.b_few", "few")` for a form, `("a.b", None)` for a base or an ordinary key."""
    for cat in CATEGORIES:
        if key.endswith("_" + cat):
            return key[: -(len(cat) + 1)], cat
    return key, None


def count_bases(en_flat: dict) -> dict[str, str]:
    """`{base key: English text}` for every key i18next resolves with a count.

    The text is the `_other` form when `en` has one (the plural-shaped template a translator
    inflects from), else whichever key carries the count.
    """
    out: dict[str, str] = {}
    for key, val in en_flat.items():
        if not (isinstance(val, str) and COUNT.search(val)):
            continue
        base, cat = split_plural_suffix(key)
        if base not in out or cat == "other":
            out[base] = val
    return out
