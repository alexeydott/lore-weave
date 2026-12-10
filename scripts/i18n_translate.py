#!/usr/bin/env python3
"""i18n_translate.py — generate locale JSON from the `en` source via a LOCAL
model (LM Studio / OpenAI-compatible), with a verify + self-heal loop.

Dev-time tool. Its output is committed static content, so it does NOT go
through provider-registry (that invariant governs *service runtime* LLM calls,
not a local authoring script). Default backend: LM Studio on :1234 with
google/gemma-4-26b-a4b-qat.

Design (matches the repo's verify-by-effect / no-silent-drop culture):
  1. Flatten each en namespace to dotted-key string leaves (nested JSON +
     lists supported; non-string leaves pass through untouched).
  2. Chunk by character budget — NOT for capacity (model is at ~224K ctx) but
     for attention quality: long inputs degrade ("lost in the middle") and
     over-stuffed batches make the model drop/merge keys. Tunable --chunk-chars.
  3. Translate each chunk → the target endonym.
  4. VERIFY: valid JSON · key-set identical · every {{placeholder}}/$t()/<tag>
     preserved · non-empty · (soft) target-script present (catches "answered
     in English").
  5. SELF-HEAL: on a HARD failure, re-prompt with the *specific* defects, up
     to --max-heal rounds.
  6. NO SILENT DROP: keys still failing after heal are recorded in a
     `<lang>/_FAILED.json` report and left as the English source, never blank.
  7. RESUMABLE: a namespace whose output already exists and re-verifies is
     skipped unless --force.
  8. PLURAL FORMS: a language with more plural categories than `en` authors
     (`i18n_plurals.PLURAL_FORMS` — Russian: one / few / many) gets one form per
     category for every count-key: `<key>_few`, `<key>_many`, … No `en` key
     corresponds to those, so steps 1-7 alone never produced them and 279 of 280
     count-keys rendered "2 message" (2026-12-05). Same gap-fill discipline as
     the base keys: a valid form is kept, `--force` regenerates it, a FAILED one
     is retried. Each form sits right after its base key.

Usage:
  python scripts/i18n_translate.py --langs ru,ar --ns common,notifications   # proof run
  python scripts/i18n_translate.py                                           # all langs × all ns
  python scripts/i18n_translate.py --check ru/common.json                    # verify only
  python scripts/i18n_translate.py --langs ru --plural-import batch.json     # reviewed forms
  python scripts/i18n_translate.py --self-test                               # plural pass, fake model
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import io
import json
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from i18n_plurals import CATEGORIES, PLURAL_FORMS, count_bases, split_plural_suffix

# ── config ────────────────────────────────────────────────────────────────
REPO = Path(__file__).resolve().parents[1]
# Default tree = the novel app. `--locales-dir` points the SAME tool at another
# one (the game client's `packages/i18n/locales`, added 2026-07-30) — ML-7 says
# this script is the ONLY sanctioned path for non-`en` locales, so a second tree
# must be reachable by it or the rule quietly stops applying there.
LOCALES_DIR = REPO / "frontend" / "src" / "i18n" / "locales"
SRC_LANG = "en"
ENDPOINT = "http://localhost:1234/v1/chat/completions"
MODEL = "google/gemma-4-26b-a4b-qat"
# Chunk limits — NOT a context-capacity cap (model is at ~224K ctx) but a
# RELIABILITY cap: given too many keys in one call the model truncates / drops
# the tail (an 80-key chunk lost most; a 10-key chunk is flawless). We cap BY
# KEY COUNT (the real failure driver) and by chars, whichever hits first.
CHUNK_CHARS = 2500
MAX_KEYS_PER_CHUNK = 12
REQUEST_TIMEOUT = 420       # the 26B at high ctx is slow; be patient

# code → (endonym, expected-script regex | None for Latin-script languages).
# MUST stay in parity with frontend/src/lib/languages.ts LANGUAGE_REGISTRY.
TARGETS: dict[str, tuple[str, str | None]] = {
    "vi":    ("Tiếng Việt",         None),
    "ja":    ("日本語",              r"[぀-ヿ一-鿿]"),
    "ko":    ("한국어",              r"[가-힯]"),
    "zh-CN": ("简体中文",            r"[一-鿿]"),
    "zh-TW": ("繁體中文",            r"[一-鿿]"),
    "es":    ("Español",            None),
    "pt-BR": ("Português (Brasil)", None),
    "fr":    ("Français",           None),
    "de":    ("Deutsch",            None),
    "ru":    ("Русский",            r"[Ѐ-ӿ]"),
    "id":    ("Bahasa Indonesia",   None),
    "ms":    ("Bahasa Melayu",      None),
    "tr":    ("Türkçe",             None),
    "ar":    ("العربية",            r"[؀-ۿ]"),
    "hi":    ("हिन्दी",              r"[ऀ-ॿ]"),
    "bn":    ("বাংলা",              r"[ঀ-৿]"),
    "th":    ("ภาษาไทย",            r"[฀-๿]"),
}

PLACEHOLDER_RE = re.compile(r"\{\{.*?\}\}|\$t\([^)]*\)|<[^>]+>")
URL_RE = re.compile(r"https?://\S+|\w+://\S+")

# ── the ECHO check: a value handed back in English, verbatim ────────────────
# The soft check below keys off the target SCRIPT, so for every Latin-script target
# (de/es/fr/id/ms/pt-BR/tr — half the supported set) an untranslated string had NO
# signal at all and shipped looking exactly like a translation. Worse, the
# completeness gate only asserts a key is PRESENT and NON-EMPTY, which English
# satisfies forever: `chat.toolApproval.never_allowed` was English in all 17 locales,
# including the script-bearing ones, and nothing anywhere said so.
#
# Byte-equality alone is the wrong detector for a UI corpus — most UI strings are one
# short word (`Status`, `Editor`, `Pause` are all genuinely German) or pure
# placeholders/URLs (`{{op}} {{status}}`, `https://api.example.com`), and those
# legitimately match. Measured on the real locales, a raw equality check flagged 339
# German strings of which ONE was a defect. Counting only translatable PROSE words —
# placeholders, tags and URLs removed — and requiring a phrase rather than a label
# brings that to the genuine hits. Calibrated against all 17 locales: >=2 words is
# still mostly noise, >=3 lands on the real ones.
#
# ...for a LATIN-script target. That whole cognate argument — `Status` is a German word,
# `Pause` is a French one — cannot hold for a target that does not use the Latin
# alphabet: a Japanese string is not incidentally spelled "Confirm cost". Applying the
# >=3 bar uniformly hid ~200 short English labels per script-bearing locale (`motif.cost.*`
# was verbatim English in ja/ko/ru/ar/zh and nothing reported it), which is the SAME
# mistake the >=3 bar was introduced to fix, one level down: a threshold justified by one
# class of input, silently applied to a class it does not describe. So the bar is the
# target's, not the corpus's.
ECHO_MIN_WORDS = 3
ECHO_MIN_WORDS_NON_LATIN = 1

#: Targets that do NOT write in the Latin alphabet — a verbatim English value in one of
#: these is a defect at any length. Derived from TARGETS' script regexes, which is the
#: same fact stated once already; kept as an explicit set so the rule reads out loud.
NON_LATIN_TARGETS = frozenset({
    "ja", "ko", "zh-CN", "zh-TW", "ru", "ar", "hi", "bn", "th",
})


def prose_words(value: str) -> list[str]:
    """The words a translator could actually have translated."""
    return re.findall(r"[A-Za-z]{2,}", URL_RE.sub("", PLACEHOLDER_RE.sub("", value)))


def has_lowercase_prose(value: str) -> bool:
    """True when the value contains an ordinary lowercase word — i.e. real prose.

# ...and the same trap on the OTHER side. A bar of one word for a non-Latin target
# flagged `AI`, `JSON`, `Ollama`, `LM Studio`, `OAuth 2.1`, `200 OK`, `USD` — 309 of
# them — as untranslated. They are not: an acronym, a brand, or a protocol name is
# CORRECTLY left verbatim in every language, and "translating" them would be the
# defect. Twice now a threshold justified by one class of input has been applied to a
# class it does not describe, so state the discriminator instead of tuning a number:
#
#   a verbatim value is a defect only if it contains ORDINARY PROSE —
#   at least one all-lowercase word.
#
# English prose always carries one (`Confirm cost` → "cost"; `Never allow this tool to
# run` → four). A pure Title-Case / ALL-CAPS token string is a NAME — `LM Studio`,
# `API Key`, `Top-K`, `Beat Sheet` — and a name kept as-is is a translator doing their
# job. Conservative in the right direction: it under-reports a Title-Case label that
# genuinely should have been localized, rather than crying wolf on every acronym in
# the product.
    """
    return any(w.islower() for w in prose_words(value))


def echo_min_words(lang: str | None) -> int:
    """How much prose a verbatim value needs before it counts as a defect."""
    return ECHO_MIN_WORDS_NON_LATIN if lang in NON_LATIN_TARGETS else ECHO_MIN_WORDS


def is_untranslated_echo(src_val: str, out_val: str, lang: str | None = None) -> bool:
    """`out_val` is the English `src_val`, verbatim, and long enough that that is a
    defect rather than a cognate, a proper noun, or a label with nothing to translate.

    Pass `lang` whenever it is known: for a non-Latin-script target there is no cognate
    defence and the bar drops to a single translatable word. Omitting it keeps the
    conservative Latin bar, so an un-updated caller under-reports rather than crying wolf.
    """
    if not isinstance(out_val, str) or out_val != src_val:
        return False
    if not has_lowercase_prose(src_val):
        return False          # a name/acronym kept verbatim is correct in every language
    return len(prose_words(src_val)) >= echo_min_words(lang)
_ASCII_LETTER_RE = re.compile(r"[A-Za-z]")


# ── flatten / unflatten (string leaves only; structure preserved) ──────────
def flatten(obj, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def unflatten(flat: dict[str, object]) -> object:
    root: dict = {}
    for key, val in flat.items():
        parts = re.findall(r"[^.\[\]]+|\[\d+\]", key)
        cur = root
        for i, p in enumerate(parts):
            last = i == len(parts) - 1
            idx = p[1:-1] if p.startswith("[") else None
            token = int(idx) if idx is not None else p
            if last:
                _assign(cur, token, val)
            else:
                nxt = parts[i + 1]
                want_list = nxt.startswith("[")
                cur = _descend(cur, token, want_list)
    return root


def _assign(cur, token, val):
    if isinstance(token, int):
        while len(cur) <= token:
            cur.append(None)
        cur[token] = val
    else:
        cur[token] = val


def _descend(cur, token, want_list):
    child_default = [] if want_list else {}
    if isinstance(token, int):
        while len(cur) <= token:
            cur.append(None)
        if cur[token] is None:
            cur[token] = child_default
        return cur[token]
    if token not in cur or cur[token] is None:
        cur[token] = child_default
    return cur[token]


def placeholders(s: str) -> set[str]:
    return set(PLACEHOLDER_RE.findall(s)) if isinstance(s, str) else set()


# ── plural forms ────────────────────────────────────────────────────────────
# A form is a key `en` does not have — `<key>_few` exists in Russian only — so nothing that
# compares a locale to `en` can say whether one is right. The verifier below is the whole
# check, and it is the same one the model pass and `--import` go through:
# a form is KEPT when it is a non-empty string with the English key's placeholders.
def valid_form(val, en_text: str) -> bool:
    return (isinstance(val, str) and bool(val.strip())
            and placeholders(val) == placeholders(en_text))


def kept_forms(code: str, str_leaves: dict[str, str], existing: dict, force: bool,
               retry_keys: frozenset = frozenset()) -> dict[str, str]:
    """The plural forms already in the file that re-verify.

    They are LOCALE-ONLY keys, so the loop that carries translated base keys — it walks
    `en` — never reaches them, and a namespace rewritten for one missing form would lose
    every valid one beside it.
    """
    kept: dict[str, str] = {}
    if force:
        return kept
    for base, en_text in count_bases(str_leaves).items():
        for cat in PLURAL_FORMS.get(code, ()):
            key = f"{base}_{cat}"
            val = existing.get(key)
            if key not in retry_keys and key not in str_leaves and valid_form(val, en_text):
                kept[key] = val
    return kept


def plan_plural(code: str, str_leaves: dict[str, str], existing: dict, force: bool,
                retry_keys: frozenset = frozenset()) -> dict[str, dict[str, str]]:
    """`{base key: {category: English text}}` for every form `<code>` needs and does not hold.

    Gap-fill, like the base keys: a valid form already in the file is kept — a reviewed
    batch (`--import`) is never clobbered by a later run — and `--force` regenerates
    all of them. A key named in `_FAILED.json` is planned again even if it now holds a value,
    because that value is the English source the last run fell back to.
    """
    forms = PLURAL_FORMS.get(code)
    if not forms:
        return {}
    todo: dict[str, dict[str, str]] = {}
    for base, en_text in count_bases(str_leaves).items():
        missing = {cat: en_text for cat in forms
                   if force or f"{base}_{cat}" in retry_keys
                   or not valid_form(existing.get(f"{base}_{cat}"), en_text)}
        if missing:
            todo[base] = missing
    return todo


def plural_chunks(todo: dict[str, dict[str, str]]) -> list[tuple[str, dict[str, str]]]:
    """`(category, source)` chunks. Every key of a chunk shares one category, so the prompt
    names one number range and the model has nothing to tell apart."""
    by_cat: dict[str, dict[str, str]] = {}
    for base, cats in todo.items():
        for cat, en_text in cats.items():
            by_cat.setdefault(cat, {})[f"{base}_{cat}"] = en_text
    return [(cat, chunk) for cat, src in by_cat.items() for chunk in chunk_items(src)]


def plural_system(code: str, cat: str) -> str:
    """The domain prompt plus the plural task for one category."""
    return SYSTEM + (
        f"\n\nPLURAL FORMS. Every key ends in `_{cat}`, a plural category of the target "
        f"language, and the numbers it covers are: {PLURAL_FORMS[code][cat]}. Translate each "
        f"value as the sentence reads when {{{{count}}}} is one of THOSE numbers — noun, "
        f"adjective and verb must agree with it. The English value is the generic template: "
        f"do not copy its number. Where the target wording does not change with the number, "
        f"return it as it is.")


def order_plural_forms(flat: dict[str, object]) -> dict[str, object]:
    """Each `<base>_<category>` right after its base, categories in table order, so the forms
    of one key read as one entry. Every other key keeps its place; a form whose base is
    absent keeps the place of its first form.

    Grouped by base in a first pass rather than patched in one: the forms of a key arrive
    from three places — carried from the file, written by this run's chunks, both after
    keys that follow the base — so a single pass that waits for the base would emit the
    base first and strand every later form at the end.
    """
    rank = {cat: i for i, cat in enumerate(CATEGORIES)}
    order: list[str] = []
    forms: dict[str, list[tuple[int, str]]] = {}
    for key in flat:
        base, cat = split_plural_suffix(key)
        if base not in forms:
            forms[base] = []
            order.append(base)
        if cat is not None:
            forms[base].append((rank[cat], key))
    out: dict[str, object] = {}
    for base in order:
        if base in flat:
            out[base] = flat[base]
        for _, key in sorted(forms[base]):
            out[key] = flat[key]
    return out


def write_namespace(out_path: Path, flat: dict[str, object]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(unflatten(order_plural_forms(flat)), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")


def import_batch(batch_file: Path, langs: list[str], by_lang: bool) -> int:
    """Write a reviewed batch for one or more languages and exit.

    The first Russian batch (2026-12-06, 840 forms) was authored by review, not by the local
    model — there was none on the machine that found the defect. A reviewer's strings still
    enter the file the way generated ones do: through this verifier, in this layout. So a
    hand edit in an editor stays the one thing ML-7 forbids, and what it forbids it forbids
    for a reason the file format cannot see.

    FILE is `{"<lang>": {"<namespace>": {<key>: <value>}}}`; under `--plural-import` the
    `<lang>` level is absent and `--langs` names the one language. A `<key>` is either

      * a string key `en` holds — a translation of an existing key (a `_one` form among them:
        `en` holds those keys like any other). `<value>` is the text.
      * the base of an `en` count-key — `<value>` is then `{"<category>": "<text>"}`, and the
        category must be in the language's row of `i18n_plurals.PLURAL_FORMS`, because such a
        form is a key `en` does not have.

    Every string is checked against its `en` key first; ONE bad one refuses the whole batch and
    writes nothing — in any language.
    """
    batch = json.loads(batch_file.read_text(encoding="utf-8"))
    if not isinstance(batch, dict):
        print("i18n_translate: --import FILE must be a JSON object", file=sys.stderr)
        return 2
    if not by_lang:
        if len(langs) != 1:
            print("i18n_translate: --plural-import takes exactly one --langs value", file=sys.stderr)
            return 2
        batch = {langs[0]: batch}
    named = langs if by_lang and langs else list(batch)
    missing = [code for code in named if code not in batch or not isinstance(batch[code], dict)]
    if missing or (by_lang and langs and set(langs) != set(batch)):
        print(f"i18n_translate: --import REFUSED, nothing written — the batch does not hold exactly "
              f"the languages asked for ({', '.join(named)}); it holds {', '.join(batch)}", file=sys.stderr)
        return 2
    bad: list[str] = []
    writes: dict[Path, list[tuple[str, str]]] = collections.OrderedDict()
    for code in named:
        if not (LOCALES_DIR / code).is_dir():
            bad.append(f"{code}: no such locale under {LOCALES_DIR}")
            continue
        forms = PLURAL_FORMS.get(code, ())
        for ns, entries in batch[code].items():
            src_path, out_path = LOCALES_DIR / SRC_LANG / f"{ns}.json", LOCALES_DIR / code / f"{ns}.json"
            if not (src_path.is_file() and out_path.is_file()):
                bad.append(f"{code}/{ns}: no en/{ns}.json or no {code}/{ns}.json under {LOCALES_DIR}")
                continue
            en_flat = flatten(json.loads(src_path.read_text(encoding="utf-8")))
            en_strs = {k: v for k, v in en_flat.items() if isinstance(v, str)}
            en_bases = count_bases(en_strs)
            if not isinstance(entries, dict):
                bad.append(f"{code}/{ns}: the namespace must be an object of key -> value")
                continue
            pairs = writes.setdefault(out_path, [])
            for key, val in entries.items():
                where = f"{code}/{ns}.{key}"
                base, cat = split_plural_suffix(key)
                en_text = en_strs.get(key)
                if isinstance(val, dict):
                    # the compact style: "<base>": {"<category>": "<text>"}
                    if cat is not None or base not in en_bases:
                        bad.append(f"{where}: a form object is written under the base of a count-key")
                        continue
                    wanted = {f"{key}_{c}": text for c, text in val.items()}
                elif en_text is not None:
                    if not valid_form(val, en_text):
                        bad.append(f"{where}: empty, or placeholders other than "
                                   f"{sorted(placeholders(en_text))} — {val!r}")
                        continue
                    pairs.append((key, val))
                    continue
                elif base in en_bases:
                    wanted = {key: val}
                else:
                    bad.append(f"{where}: not a key in en, and not a form of a count-key")
                    continue
                for form_key, text in wanted.items():
                    _, form_cat = split_plural_suffix(form_key)
                    if code not in PLURAL_FORMS or form_cat not in forms:
                        bad.append(f"{code}/{ns}.{form_key}: {code} has no category {form_cat!r} — a form "
                                   f"beyond `en`'s own keys exists only for a language in the table")
                    elif not valid_form(text, en_bases[base]):
                        bad.append(f"{code}/{ns}.{form_key}: empty, or placeholders other than "
                                   f"{sorted(placeholders(en_bases[base]))} — {text!r}")
                    else:
                        pairs.append((form_key, text))
    if bad:
        print(f"i18n_translate: --import REFUSED, nothing written — {len(bad)} bad string(s)")
        for b in bad[:80]:
            print(f"  - {b}")
        if len(bad) > 80:
            print(f"  ... and {len(bad) - 80} more")
        return 2
    written = 0
    for out_path, pairs in writes.items():
        flat = flatten(json.loads(out_path.read_text(encoding="utf-8")))
        for key, val in pairs:
            flat[key] = val
        write_namespace(out_path, flat)
        written += len(pairs)
    print(f"i18n_translate: --import wrote {written} string(s) for {len(named)} language(s) "
          f"across {len(writes)} namespace file(s)")
    return 0


# ── model call ─────────────────────────────────────────────────────────────
def call_model(system: str, user: str, *, temperature: float = 0.2) -> str:
    # Suppress thinking-mode on the local model — otherwise reasoning_tokens make
    # every call slow (and can swallow the JSON). Mirrors how the platform disables
    # it for local OpenAI-compatible servers (provider-registry adapters.go: local
    # base_url keeps chat_template_kwargs + reasoning_effort). llama.cpp/LM Studio
    # ignore whichever key the model's template doesn't use.
    body = json.dumps({
        "model": MODEL, "temperature": temperature,
        "reasoning_effort": "none",
        "chat_template_kwargs": {"enable_thinking": False, "thinking": False},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }).encode("utf-8")
    last_err = None
    # Only 2 attempts: hammering a wedged LM Studio queue with retries makes it
    # worse (see the lm-studio-queue-wedge lesson). One retry covers a transient blip.
    for attempt in range(2):
        try:
            req = urllib.request.Request(ENDPOINT, data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                data = json.loads(resp.read())
            return data["choices"][0]["message"]["content"]
        except (urllib.error.URLError, TimeoutError, KeyError) as e:
            last_err = e
            time.sleep(3)
    raise RuntimeError(f"model call failed after retries: {last_err}")


def extract_json(text: str) -> dict:
    """Strip ```json fences / prose and parse the first {...} object.

    Tolerates the single most common LLM-JSON slip: an UNESCAPED double-quote
    inside a value (e.g. translating «the "bible"» to a value containing a raw
    `"`). Our keys are quote-free dotted identifiers, so a flat regex extraction
    (value = everything up to a `"` that is followed by `,` or `}`) recovers the
    pairs when strict json.loads chokes.
    """
    t = text.strip()
    if "```" in t:
        t = re.sub(r"^```[a-zA-Z]*\n?|```$", "", t.strip("`\n ")).strip()
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model output")
    blob = t[start:end + 1]
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        pairs = re.findall(r'"([^"\n]+)"\s*:\s*"(.*?)"(?=\s*[,}])', blob, re.DOTALL)
        if pairs:
            return {k: v for k, v in pairs}
        raise


# ── verify ──────────────────────────────────────────────────────────────────
def verify_chunk(src: dict[str, str], out: dict, script_re: str | None,
                 lang: str | None = None):
    """Return (hard_failures, soft_failures) as {key: reason}.

    `lang` sets the echo bar: a non-Latin-script target has no cognate defence, so a
    single verbatim English word is already a defect there. Optional so an un-updated
    caller keeps the conservative Latin bar rather than crying wolf.
    """
    hard: dict[str, str] = {}
    soft: dict[str, str] = {}
    for key, src_val in src.items():
        if key not in out:
            hard[key] = "missing key"
            continue
        val = out[key]
        if not isinstance(val, str) or val == "":
            hard[key] = "empty/non-string"
            continue
        if placeholders(src_val) != placeholders(val):
            hard[key] = (f"placeholder drift: src={sorted(placeholders(src_val))} "
                         f"out={sorted(placeholders(val))}")
            continue
        # soft: the value came back as the English source, verbatim. Works for EVERY
        # language, unlike the script heuristic below — which is the whole point.
        if is_untranslated_echo(src_val, val, lang):
            soft[key] = "possibly untranslated (identical to English)"
            continue
        # soft: value looks untranslated (has ASCII words but no target-script char)
        if script_re and _ASCII_LETTER_RE.search(val) and not re.search(script_re, val):
            stripped = PLACEHOLDER_RE.sub("", val)
            if len(_ASCII_LETTER_RE.findall(stripped)) > 3:
                soft[key] = "possibly untranslated (no target script)"
    for key in out:
        if key not in src:
            hard[key] = "extra key not in source"
    return hard, soft


# ── translate one chunk with self-heal ─────────────────────────────────────
SYSTEM = (
    "You are a professional UI localization engine for a novel-writing/translation app. "
    "Translate ONLY the JSON string values from English into the target language. "
    # DOMAIN GLOSSARY (this app's book-structure terms — translate the CONCEPT, never a near-synonym).
    # Without this, machine translation renders a manuscript 'Part' as 'chapter'/'act' in CJK (章节 / 幕),
    # breaking the Part-vs-Arc-vs-Chapter distinction the whole rail depends on.
    "DOMAIN TERMS — use the target language's word for these EXACT book-structure concepts: a 'Part' / "
    "'Parts' is a top-level book DIVISION that groups chapters (zh 部 / ja パート / ko 부) — NEVER render it "
    "as a chapter (章 / 章节 / チャプター) or a dramatic 'act' (幕); an 'Arc' is a narrative planning unit "
    "distinct from a Part; a 'Chapter' is 章 / 章 / 장; a 'Scene' is 场景 / シーン / 장면. "
    # A 'Campaign' is the SAME defect shape as 'Part', measured 2026-09-13: zh-CN rendered it
    # three different ways across 16 strings -- 任务 x11 (task), 战役 x3 (a MILITARY battle) and
    # 活动 x2 (activity) -- with the military word on the three most visible surfaces (the
    # sidebar, the page heading, the wizard heading) while the body text underneath said
    # "task". zh-TW was internally consistent on 活動 but disagreed with all of them.
    "A 'Campaign' here is a BATCH JOB that runs a pipeline (knowledge extraction, "
    "translation, evaluation) across a book's chapters under a budget ceiling -- use the "
    "target language's word for a scheduled batch job or task run, NEVER a military "
    "campaign/battle (战役 / 戰役 / 戦役) and never a marketing or social 'activity/event' "
    "(活动 / 活動). Use ONE word for it consistently across every string. "
    # 🔴 THIS ENTRY IS NOT FINISHED, and the missing half is measured rather than guessed.
    # Run 2026-09-13: with the concept description above, `--ns campaigns --force` made zh-CN
    # internally CONSISTENT (任务 x13, the military word gone) and made zh-TW agree with it
    # (任務 x13) -- within a namespace it works. But `campaigns.list.title` and
    # `common.nav.campaigns` live in DIFFERENT namespaces, so they are separate model calls
    # with no shared memory, and the two came back as 任务列表 vs 任务批处理. `campaign-naming
    # -gate.py` went RED on TWELVE locales for exactly that -- heading disagreeing with the
    # nav item that opened it. The run was reverted byte-exact.
    #
    # "Use ONE word" cannot be obeyed across calls. The fix is the one the 'Part' entry above
    # already uses: PIN THE ACTUAL TARGET WORD per language (zh 部 / ja パート / ko 부). That is
    # a native-language judgement per locale, it is tracked as T9 on the ship plan, and until
    # those words are chosen a regeneration of `campaigns` or `common` will fail the naming
    # gate. The gate catching it is the system working; do not silence it.
    "Rules: keep every JSON key byte-identical; preserve every {{placeholder}}, $t(...) "
    "reference, and <html/tag> EXACTLY as-is; keep brand/proper names and short technical "
    "tokens (API, URL, ID, PDF) untranslated; produce idiomatic, natural phrasing. "
    # A line with several numbers inflects each of them through a nested lookup
    # (`$t(common:plural.n_chapters, {'count': {{total}}})`, 2026-12-07). The reference is
    # machinery, not prose: the words around it are what a reader sees.
    "A $t(...) reference that carries {'count': {{variable}} is a nested lookup for the "
    "plural of another number: copy it character for character, translate only the words "
    "around it, and keep it even when your language moves it elsewhere in the sentence. "
    "NEVER put a raw double-quote (\") inside a value — if the text needs quotation marks, "
    "use the target language's native marks (« », „ “, 「 」, ‘ ’); the output MUST be "
    "strictly valid JSON. Output ONLY a single JSON object, no commentary, no code fences."
)


def translate_chunk(src: dict[str, str], endonym: str, code: str,
                    script_re: str | None, max_heal: int,
                    system: str = SYSTEM) -> tuple[dict, dict]:
    """`system` is a parameter so a SECOND corpus can reuse this whole loop — the
    chunking, the verify, the self-heal, the no-silent-drop fallback — with its own
    domain prompt. scripts/motif_translate.py does that for the motif seed packs; the
    machinery here is the part worth having exactly one copy of."""
    user = (f"Target language: {endonym} ({code})\n\n"
            f"{json.dumps(src, ensure_ascii=False, indent=0)}")
    out: dict = {}
    for attempt in range(max_heal + 1):
        try:
            # Flatten the model's output: gemma sometimes RE-NESTS a flat dotted key
            # ({"graph.counts": x} → {"graph": {"counts": x}}); flattening normalizes
            # both shapes back to dotted-flat so verify compares like-for-like.
            out = flatten(extract_json(call_model(system, user)))
        except (ValueError, json.JSONDecodeError) as e:
            user = (f"Your previous output was not valid JSON ({e}) — most likely an "
                    f"unescaped double-quote inside a value. Do NOT use \" inside values "
                    f"(use « » or „ “ or ‘ ’). Re-emit ONLY a strictly-valid JSON object "
                    f"translating these into {endonym}:\n\n{json.dumps(src, ensure_ascii=False)}")
            continue
        hard, soft = verify_chunk(src, out, script_re, code)
        if not hard:
            return out, soft
        # self-heal: name the exact defects
        defects = "\n".join(f"- {k}: {r}" for k, r in list(hard.items())[:40])
        need = {k: src[k] for k in hard if k in src}
        user = (f"Your translation to {endonym} had these problems:\n{defects}\n\n"
                f"Fix them. Return the COMPLETE corrected JSON object (all keys). "
                f"Preserve placeholders/$t()/tags verbatim. Source for the affected keys:\n"
                f"{json.dumps(need, ensure_ascii=False)}\n\nFull source:\n"
                f"{json.dumps(src, ensure_ascii=False)}")
    # exhausted heal rounds — keep good keys, mark the rest FAILED (source fallback)
    hard, soft = verify_chunk(src, out, script_re, code)
    for k in hard:
        out[k] = src.get(k, out.get(k, ""))
    return out, {**soft, **{k: f"FAILED:{r}" for k, r in hard.items()}}


def isolate_retry_soft(p: dict, endonym: str, code: str, script_re: str | None,
                       system: str = SYSTEM) -> None:
    """Self-heal only fires on HARD failures (translate_chunk returns early once
    `hard` is empty) — a key the model silently echoed back in English inside a
    12-key batch surfaces merely as a SOFT "possibly untranslated" flag and is
    never retried, so it ships as an English fallback with no report entry
    forcing a future re-run to fix it. Isolating that ONE key into its own
    single-key call reliably fixes it (proven live 2026-07-06: zh-TW's
    `configure.pagesPerChunkHint` failed 3x batched, succeeded instantly alone).
    Cheap: this soft signal is rare (a handful of keys per run, not per chunk).
    Also gives a HARD-exhausted ("FAILED:...") key one more isolated shot —
    heal-exhaustion inside a crowded batch doesn't mean the model can't do it
    alone, only that it couldn't while also juggling 11 sibling keys.
    """
    # NOTE: this used to `return` for a Latin-script target, on the reasoning that
    # there was no signal to act on. The identical-to-English check above IS that
    # signal, and it exists for every language — so the isolated retry now runs for
    # all of them.
    src_by_key: dict[str, str] = {}
    system_by_key: dict[str, str] = {}
    for i, chunk in enumerate(p["chunks"]):
        src_by_key.update(chunk)
        # a plural chunk is retried with ITS prompt — the category it was asked for
        system_by_key.update({k: p.get("systems", {}).get(i, system) for k in chunk})
    candidates = [k for k, v in p["soft"].items()
                  if k in src_by_key and (v.startswith("possibly untranslated")
                                          or str(v).startswith("FAILED:"))]
    for key in candidates:
        try:
            out, soft = translate_chunk({key: src_by_key[key]}, endonym, code, script_re,
                                          max_heal=1, system=system_by_key[key])
        except Exception:
            continue
        fixed = out.get(key)
        if not fixed or soft.get(key, "").startswith("FAILED"):
            continue
        if is_untranslated_echo(src_by_key[key], fixed, code):
            continue  # came back as English again — leave the soft flag for review
        if script_re and _ASCII_LETTER_RE.search(fixed) and not re.search(script_re, fixed):
            continue  # still untranslated even isolated — leave the soft flag as-is
        for i, chunk in enumerate(p["chunks"]):
            if key in chunk:
                p["results"].setdefault(i, {})[key] = fixed
                break
        del p["soft"][key]


def chunk_items(src_flat: dict[str, str], chunk_chars: int = CHUNK_CHARS,
                max_keys: int = MAX_KEYS_PER_CHUNK) -> list[dict[str, str]]:
    chunks, cur, size = [], {}, 0
    for k, v in src_flat.items():
        vlen = len(k) + len(str(v)) + 8
        if cur and (size + vlen > chunk_chars or len(cur) >= max_keys):
            chunks.append(cur)
            cur, size = {}, 0
        cur[k] = v
        size += vlen
    if cur:
        chunks.append(cur)
    return chunks


# ── namespace planning / assembly (chunk-level parallelism) ────────────────
# The unit of parallel work is a CHUNK, not a namespace — so a single big
# namespace still saturates all workers (the "4 workers but 1 call" fix). A
# plan is built per namespace (with resume-skip), all its chunks are submitted
# to a shared pool, and the namespace file is written the moment its chunks
# finish (incremental → resumable against a mid-run process death).
def plan_namespace(code: str, ns_path: Path, script_re: str | None, force: bool,
                   chunk_chars: int, max_keys: int, retry_keys: frozenset = frozenset()) -> dict:
    out_path = LOCALES_DIR / code / ns_path.name
    src_flat = flatten(json.loads(ns_path.read_text(encoding="utf-8")))
    str_leaves = {k: v for k, v in src_flat.items() if isinstance(v, str)}
    passthrough = {k: v for k, v in src_flat.items() if not isinstance(v, str)}

    # GAP-FILL + KEY-LEVEL RETRY: on a plain resume, KEEP every existing key that is
    # already a valid translation (present, non-empty, placeholder-faithful, and NOT
    # flagged in _FAILED) and (re)translate ONLY the keys that are missing, broken, or
    # listed in _FAILED.json. This makes the tool safe to run anytime — it fills new
    # `en` keys + retries prior failures WITHOUT clobbering existing (incl.
    # hand-authored) translations. `--force` re-translates everything.
    existing: dict = {}
    if out_path.exists():
        try:
            existing = flatten(json.loads(out_path.read_text(encoding="utf-8")))
        except Exception:
            existing = {}
    carry: dict[str, str] = {}
    to_translate = str_leaves
    if out_path.exists() and not force:
        for k, srcv in str_leaves.items():
            ev = existing.get(k)
            if (k not in retry_keys and isinstance(ev, str) and ev
                    and placeholders(ev) == placeholders(srcv)):
                carry[k] = ev
        to_translate = {k: v for k, v in str_leaves.items() if k not in carry}

    # PLURAL FORMS are the keys `en` does not have (step 8): planned on their own, with
    # the same gap-fill rule, and chunked per category. A namespace is up to date only
    # when neither half has work.
    carry.update(kept_forms(code, str_leaves, existing, force, retry_keys))
    plural = plural_chunks(plan_plural(code, str_leaves, existing, force, retry_keys))
    if not to_translate and not plural:
        return {"status": "skip", "code": code, "ns": ns_path.name, "keys": len(str_leaves)}

    chunks = chunk_items(to_translate, chunk_chars, max_keys) + [src for _, src in plural]
    systems = {len(chunks) - len(plural) + i: plural_system(code, cat)
               for i, (cat, _) in enumerate(plural)}
    return {"status": "work", "code": code, "ns": ns_path.name, "out_path": out_path,
            "chunks": chunks, "systems": systems,
            "passthrough": passthrough, "carry": carry, "keys": len(str_leaves),
            "n_new": len(to_translate), "results": {}, "soft": {}}


def assemble_and_write(plan: dict) -> dict:
    # Start from non-string passthrough + the CARRIED existing translations
    # (gap-fill preserves them), then overlay the freshly-translated chunks.
    translated: dict[str, object] = dict(plan["passthrough"])
    translated.update(plan.get("carry", {}))
    for i, chunk in enumerate(plan["chunks"]):
        out = plan["results"].get(i, {})
        translated.update({k: out.get(k, chunk[k]) for k in chunk})
    write_namespace(plan["out_path"], translated)
    failed = {k: v for k, v in plan["soft"].items() if str(v).startswith("FAILED")}
    return {"ns": plan["ns"], "keys": plan["keys"], "failed": len(failed),
            "soft": len(plan["soft"]) - len(failed), "failed_keys": list(failed)}


def echoed_keys(code: str, ns_path: Path) -> set[str]:
    """Flat keys in `<code>/<ns>` that came back as the English source verbatim.

    This is the gap a completeness check structurally cannot see: it asserts a key is
    PRESENT and NON-EMPTY, and English satisfies both forever. Measured live,
    `chat.toolApproval.never_allowed` was English in ALL 17 locales — script-bearing
    ones included, because the soft check only fires DURING a translation call and
    nothing ever re-examined a committed file.
    """
    out_path = LOCALES_DIR / code / ns_path.name
    if not out_path.exists():
        return set()
    try:
        src = flatten(json.loads(ns_path.read_text(encoding="utf-8")))
        got = flatten(json.loads(out_path.read_text(encoding="utf-8")))
    except (ValueError, OSError):
        return set()
    return {k for k, v in src.items()
            if isinstance(v, str) and is_untranslated_echo(v, got.get(k), code)}


def audit(langs: list[str], ns_files: list[Path]) -> list[dict]:
    rows = []
    for code in langs:
        missing = echoed = total = 0
        detail: list[str] = []
        for ns in ns_files:
            src = {k: v for k, v in flatten(json.loads(ns.read_text(encoding="utf-8"))).items()
                   if isinstance(v, str)}
            total += len(src)
            out_path = LOCALES_DIR / code / ns.name
            got = (flatten(json.loads(out_path.read_text(encoding="utf-8")))
                   if out_path.exists() else {})
            miss = [k for k in src if not (isinstance(got.get(k), str) and got[k])]
            ech = sorted(echoed_keys(code, ns))
            missing += len(miss)
            echoed += len(ech)
            detail += [f"  - `ECHOED` {ns.stem}.{k}" for k in ech[:4]]
            if miss:
                detail.append(f"  - `MISSING` {ns.stem}: {len(miss)} (e.g. {sorted(miss)[:3]})")
        rows.append({"lang": code, "total": total, "missing": missing,
                     "echoed": echoed, "detail": detail})
    return rows


def _fmt_audit(rows: list[dict]) -> str:
    lines = ["# Frontend i18n audit", "",
             "`MISSING` = absent or empty. `ECHOED` = present, non-empty, and still the",
             "English source — which a completeness check cannot see, because English is",
             "both present and non-empty.", "",
             "| locale | keys | missing | echoed |", "|---|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['lang']} | {r['total']} | {r['missing']} | {r['echoed']} |")
    clean = [r for r in rows if not r["missing"] and not r["echoed"]]
    lines += ["", f"**{len(clean)}/{len(rows)} locales clean.**", ""]
    for r in rows:
        if r["detail"]:
            lines += [f"### {r['lang']}"] + r["detail"] + [""]
    return "\n".join(lines) + "\n"


def self_test() -> int:
    """The plural pass end to end against a FAKE model, on a scratch locale tree.

    No model can be assumed on the machine that runs this, and none is needed to prove the
    plumbing: plan → chunk per category → verify → heal → assemble → order — `main()` itself
    is driven, through `sys.argv`, so the cases run the code a user runs. Then the properties
    a one-shot run cannot show: a second run keeps valid forms, a FAILED form is retried, a
    bad batch is refused whole, a language outside the table gets no forms.
    """
    global LOCALES_DIR, call_model
    real_model, real_dir, real_argv = call_model, LOCALES_DIR, sys.argv
    cases: list[tuple[str, bool]] = []

    def case(desc: str, cond) -> None:
        cases.append((desc, bool(cond)))
        print(f"  {'ok  ' if cond else 'FAIL'} {desc}")

    en = {
        "items": "{{count}} item", "items_other": "{{count}} items",
        "plain": "Plain text", "neutral": "{{count}} шт.",
        "share": "{{count}} of {{total}}", "share_other": "{{count}} of {{total}}",
    }
    ru = {
        "plain": "Простой текст", "neutral": "{{count}} шт.",
        "items": "{{count}} элемент", "items_other": "{{count}} элементов",
        "share": "{{count}} из {{total}}", "share_other": "{{count}} из {{total}}",
        "share_one": "сломанная форма",        # present, the count dropped
        "items_few": "{{count}} элемента",     # a valid form the run must keep
    }
    prompts: list[str] = []

    def make_model(broken: frozenset[str]):
        def model(system: str, user: str, *, temperature: float = 0.2) -> str:
            prompts.append(system)
            if "Full source:\n" in user:                      # a self-heal round
                body = user.rsplit("Full source:\n", 1)[1]
            else:
                body = user[user.rfind("\n\n") + 2:]
            src = json.loads(body)
            asked = re.search(r"`_(\w+)`, a plural category", system)
            out = {}
            for key, text in src.items():
                out[key] = f"форма-{asked.group(1)} {text}" if asked else f"перевод {text}"
                if key in broken:
                    out[key] = out[key].replace(" {{total}}", "")   # drops a placeholder
            return json.dumps(out, ensure_ascii=False)
        return model

    def run(*argv: str) -> int:
        prompts.clear()
        sys.argv = ["i18n_translate.py", "--locales-dir", str(root), "--workers", "1", *argv]
        with contextlib.redirect_stdout(io.StringIO()):
            return main()

    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "en").mkdir()
            (root / "ru").mkdir()
            (root / "en" / "x.json").write_text(json.dumps(en, ensure_ascii=False), encoding="utf-8")
            out_path = root / "ru" / "x.json"
            out_path.write_text(json.dumps(ru, ensure_ascii=False), encoding="utf-8")
            failed_path = root / "ru" / "_FAILED.json"

            def flat() -> dict:
                return flatten(json.loads(out_path.read_text(encoding="utf-8")))

            call_model = make_model(frozenset())
            rc = run("--langs", "ru", "--ns", "x")
            got = flat()
            case("the run succeeds", rc == 0)
            case("a form per category is written for every count-key",
                 all(f"{b}_{c}" in got for b in ("items", "neutral", "share") for c in PLURAL_FORMS["ru"]))
            case("a valid form already in the file is kept, not regenerated",
                 got.get("items_few") == ru["items_few"])
            case("an invalid form (count dropped) is replaced",
                 got.get("share_one") == "форма-one {{count}} of {{total}}")
            case("base keys the run did not touch are byte-identical",
                 got.get("items") == ru["items"] and got.get("plain") == ru["plain"]
                 and got.get("items_other") == ru["items_other"])
            case("one model call per category, each prompt naming ONE number range",
                 len(prompts) == 3 and sorted(re.search(r"`_(\w+)`, a plural category", p).group(1)
                                              for p in prompts) == ["few", "many", "one"]
                 and all(p.count("numbers it covers are") == 1 for p in prompts))
            order = list(got)
            case("each form sits right after its base, categories in table order",
                 order[order.index("neutral"):order.index("neutral") + 4:]
                 == ["neutral", "neutral_one", "neutral_few", "neutral_many"]
                 and order[order.index("items"):order.index("items") + 5:]
                 == ["items", "items_one", "items_few", "items_many", "items_other"])
            case("nothing is reported FAILED", not failed_path.exists())

            rc = run("--langs", "ru", "--ns", "x")
            case("a second run finds nothing to do and calls no model", rc == 0 and not prompts)

            # A FAILED form is left as the English source — which has valid placeholders, so
            # without the report it would read as done forever.
            got["items_few"] = en["items"]
            write_namespace(out_path, got)
            failed_path.write_text(json.dumps({"x.json": ["items_few"]}), encoding="utf-8")
            rc = run("--langs", "ru", "--ns", "x")
            case("a form named in _FAILED.json is planned again and fixed",
                 rc == 0 and len(prompts) == 1 and flat().get("items_few") == "форма-few {{count}} items")
            case("a resolved report is removed", not failed_path.exists())

            # A model that cannot keep a placeholder: heal exhausts, the form is reported.
            call_model = make_model(frozenset({"share_one", "share_few", "share_many"}))
            rc = run("--langs", "ru", "--ns", "x", "--force", "--max-heal", "1")
            got = flat()
            report = json.loads(failed_path.read_text(encoding="utf-8")) if failed_path.exists() else {}
            case("a form the model keeps breaking falls to the English source and is reported",
                 rc == 0 and all(got.get(k) == en["share"] for k in ("share_one", "share_few", "share_many"))
                 and sorted(report.get("x.json", [])) == ["share_few", "share_many", "share_one"])
            call_model = make_model(frozenset())
            run("--langs", "ru", "--ns", "x")
            case("the next run retries exactly the reported forms",
                 len(prompts) == 3 and flat().get("share_few") == "форма-few {{count}} of {{total}}"
                 and not failed_path.exists())

            # --plural-import: a reviewed batch goes through the same verifier and layout.
            batch = root / "batch.json"
            batch.write_text(json.dumps({"x": {
                "items": {"one": "{{count}} элемент", "few": "{{count}} элемента",
                          "many": "{{count}} элементов"}}}, ensure_ascii=False), encoding="utf-8")
            sys.argv = ["i18n_translate.py", "--locales-dir", str(root), "--langs", "ru",
                        "--plural-import", str(batch)]
            with contextlib.redirect_stdout(io.StringIO()):
                rc = main()
            got = flat()
            case("--plural-import writes a valid batch",
                 rc == 0 and [got.get(f"items_{c}") for c in PLURAL_FORMS["ru"]]
                 == ["{{count}} элемент", "{{count}} элемента", "{{count}} элементов"])
            case("an imported form keeps its place after the base",
                 list(got)[list(got).index("items") + 1: list(got).index("items") + 4]
                 == ["items_one", "items_few", "items_many"])
            before = out_path.read_text(encoding="utf-8")
            batch.write_text(json.dumps({"x": {
                "share": {"few": "{{count}} из"},          # a dropped placeholder
                "plain": {"one": "текст"},                 # not a count-key
            }}, ensure_ascii=False), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                rc = main()
            case("one bad form refuses the whole batch and writes nothing",
                 rc == 2 and out_path.read_text(encoding="utf-8") == before)

            # --import: reviewed strings for keys `en` holds, in any language; forms for the
            # languages of the table. Several languages travel in one batch.
            (root / "de").mkdir()
            (root / "de" / "x.json").write_text(
                json.dumps({"plain": "Text", "items": "{{count}} Element"}, ensure_ascii=False),
                encoding="utf-8")
            de_path = root / "de" / "x.json"
            batch.write_text(json.dumps({
                "de": {"x": {"items_other": "{{count}} Elemente", "share": "{{count}} von {{total}}"}},
                "ru": {"x": {"items_many": "{{count}} элементов", "plain": "Простой текст"}},
            }, ensure_ascii=False), encoding="utf-8")
            rc = run("--import", str(batch))
            de = flatten(json.loads(de_path.read_text(encoding="utf-8")))
            case("--import writes en-held keys and locale-only forms, several languages at once",
                 rc == 0 and de.get("items_other") == "{{count}} Elemente"
                 and de.get("share") == "{{count}} von {{total}}"
                 and flat().get("items_many") == "{{count}} элементов"
                 and flat().get("plain") == "Простой текст")
            before_de = de_path.read_text(encoding="utf-8")
            before_ru = out_path.read_text(encoding="utf-8")
            batch.write_text(json.dumps({"de": {"x": {"plain": "Text"}},
                                         "ru": {"x": {"nope": "нет"}}}, ensure_ascii=False),
                             encoding="utf-8")
            rc = run("--import", str(batch))
            case("one bad key in one language refuses every language in the batch",
                 rc == 2 and de_path.read_text(encoding="utf-8") == before_de
                 and out_path.read_text(encoding="utf-8") == before_ru)
            batch.write_text(json.dumps({"de": {"x": {"items_few": "{{count}} Elemente"}}},
                                        ensure_ascii=False), encoding="utf-8")
            rc = run("--import", str(batch))
            case("a form of a category the language does not have is refused", rc == 2)
            batch.write_text(json.dumps({"ru": {"x": {"plain": "Уже есть"}}}, ensure_ascii=False),
                             encoding="utf-8")
            rc = run("--import", str(batch), "--langs", "ru,de")
            case("a language asked for and absent from the batch is refused", rc == 2)

            # A language outside the table is planned exactly as before.
            rc = run("--langs", "de", "--ns", "x")
            de = flatten(json.loads((root / "de" / "x.json").read_text(encoding="utf-8")))
            case("a language outside the plural table gets its keys and no forms",
                 rc == 0 and set(de) == set(en))
    finally:
        call_model, LOCALES_DIR, sys.argv = real_model, real_dir, real_argv

    failed = [desc for desc, ok in cases if not ok]
    print(f"i18n_translate --self-test: {'FAIL' if failed else 'OK'} "
          f"({len(cases) - len(failed)}/{len(cases)})")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", help="comma list of target codes (default: all)")
    ap.add_argument("--ns", help="comma list of namespace stems (default: all)")
    ap.add_argument("--max-heal", type=int, default=3)
    ap.add_argument("--chunk-chars", type=int, default=CHUNK_CHARS,
                    help=f"max source chars per model call (default {CHUNK_CHARS})")
    ap.add_argument("--max-keys", type=int, default=MAX_KEYS_PER_CHUNK,
                    help=f"max keys per model call (default {MAX_KEYS_PER_CHUNK}; the real "
                         "drop-avoidance knob — the model truncates big key-sets)")
    ap.add_argument("--workers", type=int, default=4,
                    help="concurrent chunk translations across ALL namespaces (default 4; "
                         "blocking urllib releases the GIL + LM Studio continuous-batches)")
    ap.add_argument("--force", action="store_true", help="re-translate even if valid output exists")
    ap.add_argument("--check", help="verify one <lang>/<ns>.json against en and exit")
    ap.add_argument("--audit", action="store_true",
                    help="report missing + still-English keys per locale and exit. No model calls.")
    ap.add_argument("--retry-echoed", action="store_true",
                    help="also re-translate keys that came back as the English source. "
                         "One pass — a genuine loan word returns unchanged and stays.")
    ap.add_argument("--locales-dir",
                    help="locale tree to operate on (default: frontend/src/i18n/locales; "
                         "use packages/i18n/locales for the game client)")
    ap.add_argument("--import", dest="import_file", metavar="FILE",
                    help="write a reviewed batch for the languages it names and exit. No model "
                         "calls. See import_batch for FILE.")
    ap.add_argument("--plural-import", dest="plural_import", metavar="FILE",
                    help="the same batch without the <lang> level, for the one language named "
                         "by --langs. Kept for the 2026-12-06 command line; prefer --import.")
    ap.add_argument("--self-test", action="store_true",
                    help="exercise the plural pass and --import against a fake model on a "
                         "scratch locale tree and exit. No model, no network.")
    args = ap.parse_args()
    if args.self_test:
        return self_test()

    global LOCALES_DIR
    if args.locales_dir:
        LOCALES_DIR = (REPO / args.locales_dir).resolve()
        if not (LOCALES_DIR / SRC_LANG).is_dir():
            print(f"i18n_translate: no {SRC_LANG}/ under {LOCALES_DIR}", file=sys.stderr)
            return 2
    asked = args.langs.split(",") if args.langs else []

    src_dir = LOCALES_DIR / SRC_LANG
    if args.check:
        code, name = args.check.split("/")
        src = flatten(json.loads((src_dir / name).read_text(encoding="utf-8")))
        out = flatten(json.loads((LOCALES_DIR / code / name).read_text(encoding="utf-8")))
        strs = {k: v for k, v in src.items() if isinstance(v, str)}
        hard, soft = verify_chunk(strs, {k: out.get(k) for k in strs}, TARGETS[code][1], code)
        print(f"{args.check}: {len(hard)} hard, {len(soft)} soft")
        for k, r in {**hard, **soft}.items():
            print(f"  {k}: {r}")
        return 1 if hard else 0

    langs = asked or list(TARGETS)
    if args.import_file or args.plural_import:
        return import_batch(Path(args.import_file or args.plural_import), asked,
                            by_lang=bool(args.import_file))
    ns_files = sorted(src_dir.glob("*.json"))
    if args.ns:
        wanted = set(args.ns.split(","))
        ns_files = [f for f in ns_files if f.stem in wanted]

    if args.audit:
        rows = audit(langs, ns_files)
        text = _fmt_audit(rows)
        (LOCALES_DIR / "AUDIT.md").write_text(text, encoding="utf-8")
        print(text)
        print(f"written: {LOCALES_DIR / 'AUDIT.md'}")
        return 0

    # PLAN every (lang, namespace): resume-skip up-to-date ones, chunk the rest.
    # A namespace listed in the language's _FAILED.json is force-retried even on
    # a plain resume (its keys currently sit as en fallback, which passes the
    # structural skip-check — so without this a re-run would never fix them).
    plans: list[dict] = []
    for code in langs:
        if code not in TARGETS:
            print(f"!! unknown lang {code}, skipping")
            continue
        _, script_re = TARGETS[code]
        failed_map: dict[str, list] = {}
        fpath = LOCALES_DIR / code / "_FAILED.json"
        if fpath.exists():
            try:
                failed_map = json.loads(fpath.read_text(encoding="utf-8"))
            except Exception:
                pass
        for ns in ns_files:
            try:
                retry = set(failed_map.get(ns.name, []))
                if args.retry_echoed:
                    # `retry_keys` already forces a present key to be re-translated, so
                    # an echo needs no file surgery — it just joins the failed list.
                    retry |= echoed_keys(code, ns)
                plans.append(plan_namespace(code, ns, script_re, args.force, args.chunk_chars,
                                            args.max_keys, frozenset(retry)))
            except Exception as e:  # noqa: BLE001
                print(f"  ✗ {code}/{ns.name} PLAN ERROR: {type(e).__name__}: {e}")
    work = [p for p in plans if p["status"] == "work"]
    skips = [p for p in plans if p["status"] == "skip"]
    tasks = [(p, i, chunk) for p in work for i, chunk in enumerate(p["chunks"])]
    print(f"planned: {len(work)} namespaces / {len(tasks)} chunks to translate; "
          f"{len(skips)} already up-to-date; {args.workers} workers")

    # Drive EVERY chunk (across all langs+namespaces) through ONE pool so the
    # model stays saturated. Write each namespace the instant its chunks finish.
    remaining = {id(p): len(p["chunks"]) for p in work}
    grand_failed = done = 0
    by_lang: dict[str, list[dict]] = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        futs = {ex.submit(translate_chunk, chunk, TARGETS[p["code"]][0], p["code"],
                          TARGETS[p["code"]][1], args.max_heal,
                          p.get("systems", {}).get(i, SYSTEM)): (p, i)
                for (p, i, chunk) in tasks}
        for fut in as_completed(futs):
            p, i = futs[fut]
            try:
                out, soft = fut.result()
            except Exception as e:  # noqa: BLE001 — a dead chunk falls back to en, never aborts
                out, soft = {}, {k: f"FAILED:call {type(e).__name__}" for k in p["chunks"][i]}
            p["results"][i] = out
            p["soft"].update(soft)
            done += 1
            remaining[id(p)] -= 1
            if remaining[id(p)] == 0:  # namespace complete → write it now (resumable)
                isolate_retry_soft(p, TARGETS[p["code"]][0], p["code"], TARGETS[p["code"]][1])
                r = assemble_and_write(p)
                by_lang.setdefault(p["code"], []).append(r)
                grand_failed += r["failed"]
                flag = f" ⚠{r['soft']}" if r["soft"] else ""
                fail = f" ✗{r['failed']}" if r["failed"] else ""
                gap = f" +{p['n_new']} new" if p.get("n_new", 0) < p["keys"] else ""
                print(f"  ✓ {p['code']:<6} {r['ns']:<22} {r['keys']} keys{gap}{flag}{fail}  "
                      f"[{done}/{len(tasks)} chunks, {time.time()-t0:.0f}s]")

    # Per-language _FAILED.json report (keys left as en after heal exhausted).
    # Clear a stale report when a re-run resolves everything.
    for code, results in by_lang.items():
        report = {r["ns"]: r["failed_keys"] for r in results if r["failed"]}
        fpath = LOCALES_DIR / code / "_FAILED.json"
        if report:
            fpath.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        elif fpath.exists():
            fpath.unlink()
    print(f"\nDONE. {len(work)} namespaces written, {len(skips)} skipped. "
          f"total FAILED keys needing review: {grand_failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
