#!/usr/bin/env python3
"""Gate: a number reads the way the interface language says it must — plural forms, dates, digits.

WHY. Two defects of one kind, both found in the 2026-12-05 Russian visual pass and both invisible
to every existing gate, because tests assert on KEYS and every key was present and non-empty.

  P · PLURAL FORMS. i18next resolves `t('k', { count })` to `<k>_<category>`, where the category
      comes from the TARGET language's CLDR plural rule — and a language with more than
      `one`/`other` never falls back to `_other`. Russian looks for `k_few` at 2, `k_many` at 5,
      and takes the BASE key when the form is missing. `en` has only `one` and `other` to author
      and `scripts/i18n_translate.py` translated exactly the keys `en` holds, so the forms were
      structurally never generated: 279 of 280 count-keys rendered "2 message" / "5 chapter".

      Rule: for every locale in `i18n_plurals.PLURAL_FORMS`, every count-key has a non-empty
      form per category, each keeping the English placeholders and the count itself. The last
      two clauses are what no other gate sees — `en` has no `<k>_few`, so the placeholder-parity
      gate has nothing to compare a form against.

  L · THE WRONG LOCALE. `toLocaleString()` with no argument formats for the locale the BROWSER
      reports, not the one the reader chose: a Russian interface showed "12/5/2026, 5:46:19 PM"
      and "1,234", from 95 calls in 57 files. A locale WRITTEN INTO the source is the same
      defect with the responsibility moved: four calls in the usage charts said `'en-US'`, and
      the Russian interface read "Dec 7, 04:37".

      Rule: runtime code under frontend/src passes the interface locale to every
      `toLocale*String()` and `Intl.*Format` constructor — in practice `uiLocale()` from
      `@/i18n/uiLocale` — and never a literal tag. A format that must NOT follow the interface
      (a machine-readable export) names its locale through a constant: a decision a reader can
      see, where a literal is only a habit. Tests are excluded: a fixture may pin a locale by
      other means.

      Not this rule's, and still open: a number BUILT as a string (`$${n.toFixed(2)}`, the
      compact "1.2K") is locale-blind by construction and no regex can tell a price from a
      duration. `frontend/src/lib/formatMoney.ts` is what stands where a money string was
      built; the rest is listed in DEFERRED.md under 2026-12-07.

SCOPE. Both locale trees (`--locales-dir` for the game client's). The two other halves of
"en copy exists" are other gates': a key MISSING from a locale is `i18n-completeness-gate.py`,
a translated value that dropped a placeholder is `i18n-placeholder-parity-gate.py` — two gates
reporting the same defect teach people to read neither.

    python scripts/i18n-ui-locale-gate.py             # whole tree
    python scripts/i18n-ui-locale-gate.py --self-test
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from i18n_plurals import PLURAL_FORMS, count_bases  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
LOCALES = REPO / "frontend" / "src" / "i18n" / "locales"
SOURCE = "en"
#: What rule L walks. Tests (`*.test.*`, `*.spec.*`, `__tests__/`, `__mocks__/`) are not shipped.
RUNTIME_SRC = REPO / "frontend" / "src"
SKIP_DIRS = {"__tests__", "__mocks__", "node_modules"}
SKIP_SUFFIXES = (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")

#: i18next interpolation: {{name}}, {{name, format}}, {{- name}} (unescaped).
PLACEHOLDER = re.compile(r"\{\{\s*-?\s*([A-Za-z0-9_.]+)")

#: The calls this rule reads: the locale-taking ones.
FORMAT_CALL = (
    r"(?:\.toLocale(?:String|DateString|TimeString)"
    r"|new\s+Intl\.(?:NumberFormat|DateTimeFormat|RelativeTimeFormat|ListFormat|DisplayNames))"
)
#: A call that formats for whatever locale the BROWSER reports. `undefined` as the first argument
#: is the same call — it is what an empty argument list passes — and so is an options object
#: alone (legacy: the engine reads it as the options and takes the default locale).
BROWSER_LOCALE = re.compile(FORMAT_CALL + r"\(\s*(?:undefined\s*)?[,){]")
#: …and one that formats for a locale written into the source as a literal.
FIXED_LOCALE = re.compile(FORMAT_CALL + r"\(\s*(['\"][A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*['\"])\s*[,)]")

RUNTIME_SUFFIXES = (".ts", ".tsx")


def _flat(obj, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(_flat(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(_flat(v, f"{prefix}[{i}]"))
    elif isinstance(obj, str):
        out[prefix] = obj
    return out


def check_plural(bundles: dict[str, dict], ns: str = "<ns>") -> list[str]:
    """Rule P. `bundles` maps locale -> parsed namespace JSON. Pure, so `--self-test` drives it."""
    if SOURCE not in bundles:
        return []
    problems: list[str] = []
    src = _flat(bundles[SOURCE])
    bases = count_bases(src)
    for loc, forms in PLURAL_FORMS.items():
        if loc not in bundles:
            continue  # a locale that does not ship this namespace is the completeness gate's.
        tgt = _flat(bundles[loc])
        for base, en_text in bases.items():
            for cat, numbers in forms.items():
                key = f"{base}_{cat}"
                # Where en itself holds this category form, IT is the authority for the
                # placeholders — en's `cta_zero` deliberately drops the count its base and
                # `_other` carry, and a locale mirroring en's zero must not be flagged for it.
                # Locale-only categories (ru `_few`, ar `_two`) verify against the base
                # template as before.
                src_form = src.get(key)
                want_ph = set(PLACEHOLDER.findall(src_form if isinstance(src_form, str) else en_text))
                val = tgt.get(key)
                if not isinstance(val, str) or not val.strip():
                    problems.append(
                        f"{loc}/{ns}: {key!r} is missing. i18next selects this form for a count "
                        f"of {numbers} and takes the base key without it, so the wrong ending "
                        f"ships. Generate it: python scripts/i18n_translate.py --langs {loc} "
                        f"--ns {ns}"
                    )
                    continue
                # A form that lost the count is caught here too: `en_text` carries it, so a
                # value without it cannot hold the same placeholder set.
                got_ph = set(PLACEHOLDER.findall(val))
                if got_ph != want_ph:
                    lost, extra = sorted(want_ph - got_ph), sorted(got_ph - want_ph)
                    bits = []
                    if lost:
                        bits.append(f"DROPPED {lost}")
                    if extra:
                        bits.append(f"INVENTED {extra}")
                    problems.append(
                        f"{loc}/{ns}: {key!r} {' and '.join(bits)} — en has no such key, so no "
                        f"other gate compares it. en={en_text!r} {loc}={val!r}"
                    )
    return problems


def check_calls(files: dict[str, str]) -> list[str]:
    """Rule L. `files` maps a source path -> text; only files with a finding are named."""
    problems: list[str] = []
    for path in sorted(files):
        for lineno, line in enumerate(files[path].splitlines(), 1):
            fixed = FIXED_LOCALE.search(line)
            if BROWSER_LOCALE.search(line):
                problems.append(
                    f"{path}:{lineno}: formats for the BROWSER's locale — the reader chose "
                    f"another. Pass the interface language: toLocaleString(uiLocale()) from "
                    f"'@/i18n/uiLocale'."
                )
            elif fixed:
                problems.append(
                    f"{path}:{lineno}: formats for a locale written into the source "
                    f"({fixed.group(1)}) — the reader may have chosen another. Pass the "
                    f"interface language (uiLocale()); a format that must not follow it names "
                    f"its locale through a constant, so the decision is visible."
                )
    return problems


def runtime_sources(root: Path):
    """Every shipped TypeScript source under `root`, tests excluded, as (relative path, text)."""
    for p in sorted(root.rglob("*")):
        if p.suffix not in RUNTIME_SUFFIXES or not p.is_file():
            continue
        rel = p.relative_to(root)
        if SKIP_DIRS.intersection(rel.parts) or p.name.endswith(SKIP_SUFFIXES):
            continue
        yield rel.as_posix(), p.read_text(encoding="utf-8", errors="replace")


def _self_test() -> int:
    def forms(en: dict, ru: dict) -> dict:
        return {"en": en, "ru": ru}

    three = {"k_one": "{{count}} элемент", "k_few": "{{count}} элемента", "k_many": "{{count}} элементов"}
    cases: list[tuple[str, object, bool]] = [
        ("a form per category passes",
         forms({"k": "{{count}} item", "k_other": "{{count}} items"}, {"k": "x", **three}), False),
        ("a missing _few FAILS, named",
         forms({"k": "{{count}} item"}, {"k_one": "a", "k_many": "b"}), True),
        ("the base alone FAILS however it reads — a base is not a form",
         forms({"k": "{{count}} шт."}, {"k": "{{count}} шт."}), True),
        ("a base that is right for every count still carries the three forms",
         forms({"k": "{{count}} шт."}, {"k": "{{count}} шт.", **{c: "{{count}} шт." for c in three}}),
         False),
        ("an empty form FAILS", forms({"k": "{{count}} item"}, {"k_few": "  ", "k_one": "a", "k_many": "b"}), True),
        ("a form that DROPPED a placeholder FAILS",
         forms({"k": "{{count}} of {{total}}"}, {c: "{{count}} из" for c in three}), True),
        ("a form with prose where the count was FAILS — it dropped a placeholder",
         forms({"k": "{{count}} item"}, {c: "no number here" for c in three}), True),
        ("{{count, number}} is a count and its format survives",
         forms({"k": "{{count, number}} words"}, {c: "{{count, number}} слов" for c in three}), False),
        ("a key without a count is not this gate's business",
         forms({"k": "{{n}} items"}, {"k": "{{n}}"}), False),
        ("a count carried only by en's _other is still a count-key",
         forms({"k": "Regenerate", "k_other": "Regenerate {{count}}"}, {"k": "x"}), True),
    ]
    cases += [
        ("a locale outside the plural table needs no forms — de ships what en ships",
         {"en": {"k": "{{count}} item"}, "de": {"k": "x", "k_other": "y"}}, False),
        ("a plural locale that does not ship the namespace is the completeness gate's",
         {"en": {"k": "{{count}} item"}, "de": {"k": "x"}}, False),
        ("no en bundle means nothing to compare against", {"ru": three}, False),
    ]

    # en's OWN zero form is the authority for the zero placeholders (cta_zero drops the
    # count the base carries); a locale mirroring it must not be flagged.
    cases.append((
        "a category form mirrors en's own form of that category",
        {
            "en": {"a": {"cta_zero": "Promote to glossary", "cta_one": "Promote {{count}}",
                         "cta_other": "Promote {{count}}"}},
            "ar": {"a": {"cta_zero": "promote", "cta_one": "promote {{count}}",
                         "cta_two": "promote {{count}}", "cta_few": "promote {{count}}",
                         "cta_many": "promote {{count}}", "cta_other": "promote {{count}}"}},
        },
        False,
    ))
    # ...but a category-only form dropping the count its base carries is still caught
    cases.append((
        "a locale-only form that drops the count FAILS",
        {
            "en": {"a": {"cta_one": "Promote {{count}}", "cta_other": "Promote {{count}}"}},
            "ar": {"a": {"cta_zero": "promote", "cta_one": "promote",
                         "cta_two": "promote {{count}}", "cta_few": "promote {{count}}",
                         "cta_many": "promote {{count}}", "cta_other": "promote {{count}}"}},
        },
        True,
    ))
    failures = 0
    for desc, bundles, expect in cases:
        ok = bool(check_plural(bundles)) == expect
        failures += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {desc}")

    def call(code: str) -> dict[str, str]:
        return {"a.ts": code}

    l_cases = [
        ("toLocaleString() FAILS", call("n.toLocaleString()"), True),
        ("toLocaleDateString(undefined, opts) is the same call", call("d.toLocaleDateString(undefined, o)"), True),
        ("an options object alone is the same call too", call("n.toLocaleString({ maximumFractionDigits: 0 })"), True),
        ("toLocaleString(uiLocale()) passes", call("n.toLocaleString(uiLocale())"), False),
        ("toLocaleString(uiLocale(), { maximumFractionDigits: 0 }) passes",
         call("n.toLocaleString(uiLocale(), { maximumFractionDigits: 0 })"), False),
        ("new Intl.NumberFormat() FAILS", call("new Intl.NumberFormat()"), True),
        ("new Intl.DateTimeFormat(uiLocale(), o) passes", call("new Intl.DateTimeFormat(uiLocale(), o)"), False),
        ("toLocaleUpperCase is not a number format", call("s.toLocaleUpperCase()"), False),
        ("a locale written into the source FAILS",
         call("d.toLocaleDateString('en-US', { month: 'short' })"), True),
        ("a literal tag on an Intl constructor FAILS too", call("new Intl.DateTimeFormat(\"en\")"), True),
        ("a locale named through a constant is a visible decision and passes",
         call("d.toLocaleDateString(MACHINE_LOCALE, { month: 'short' })"), False),
        ("the finding names the locale it was told to use",
         call("d.toLocaleDateString('en-US', o)"),
         "'en-US'" in "\n".join(check_calls(call("d.toLocaleDateString('en-US', o)")))),
        ("every call is reported with its line", {"a.ts": "x\nn.toLocaleString()\nn.toLocaleString()\n"}, True),
    ]
    for desc, files, expect in l_cases:
        got = check_calls(files)
        ok = bool(got) == expect
        failures += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {desc}")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "__tests__").mkdir()
        (root / "a.ts").write_text("n.toLocaleString()\n", encoding="utf-8")
        (root / "b.test.ts").write_text("n.toLocaleString()\n", encoding="utf-8")
        (root / "__tests__" / "c.ts").write_text("n.toLocaleString()\n", encoding="utf-8")
        (root / "d.tsx").write_text("n.toLocaleString(uiLocale())\n", encoding="utf-8")
        found = sorted(check_calls(dict(runtime_sources(root))))
    ok = len(found) == 1 and found[0].startswith("a.ts:1")
    failures += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} the walk reads runtime code only — found {len(found)}, "
          f"expected 1 (a.ts)")

    total = len(cases) + len(l_cases) + 1
    print(f"i18n-ui-locale-gate --self-test: {'FAIL' if failures else 'OK'} "
          f"({total - failures}/{total})")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    locales = LOCALES
    if args and args[0] == "--locales-dir":
        if len(args) != 2:
            print("usage: i18n-ui-locale-gate.py [--locales-dir <path>] [--self-test]", file=sys.stderr)
            return 2
        locales = (REPO / args[1]).resolve()
        args = args[2:]
    if args == ["--self-test"]:
        return _self_test()
    if args:
        print(f"i18n-ui-locale-gate: unknown arguments {args}", file=sys.stderr)
        return 2

    problems: list[str] = []
    checked = len(PLURAL_FORMS)

    if locales.is_dir():
        src_dir = locales / SOURCE
        if not src_dir.is_dir():
            print(f"i18n-ui-locale-gate: FAIL — no '{SOURCE}' source bundle at {src_dir}")
            return 1
        count_keys = 0
        for ns_file in sorted(src_dir.glob("*.json")):
            ns = ns_file.stem
            bundles: dict[str, dict] = {}
            for loc in PLURAL_FORMS:
                f = locales / loc / f"{ns}.json"
                if f.is_file():
                    try:
                        bundles[loc] = json.loads(f.read_text(encoding="utf-8"))
                    except json.JSONDecodeError as e:
                        problems.append(f"{loc}/{ns}: invalid JSON — {e}")
            try:
                bundles[SOURCE] = json.loads(ns_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                problems.append(f"{SOURCE}/{ns}: invalid JSON — {e}")
                continue
            count_keys += len(count_bases(_flat(bundles[SOURCE])))
            problems.extend(check_plural(bundles, ns))
        summary = (f"{count_keys} count-key(s) carry a form per category in "
                   f"{', '.join(PLURAL_FORMS)}")
    else:
        summary = f"no {locales}; plural forms not checked"

    files = dict(runtime_sources(RUNTIME_SRC)) if RUNTIME_SRC.is_dir() else {}
    plural_problems = len(problems)
    problems.extend(check_calls(files))
    if problems:
        print("i18n-ui-locale-gate: FAIL")
        for p in problems[:60]:
            print(f"  - {p}")
        if len(problems) > 60:
            print(f"  ... and {len(problems) - 60} more")
        return 1

    print(f"i18n-ui-locale-gate: OK -- {summary}; {len(files)} runtime source file(s) format "
          f"every number and date for the interface locale")
    return 0


if __name__ == "__main__":
    sys.exit(main())
