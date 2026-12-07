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
returns over 0..30, and the text is the numbers each covers, for the translation prompt.
`ar` (zero / one / two / few / many / other) is the next language the corpus needs; it has no
row because no pass has generated its forms yet — a row here turns the gate red until the
translator has run for that language.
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
