import { uiLanguage } from '@/i18n/uiLanguage';

/**
 * The BCP-47 tag of the UI language — "ru", "pt-BR", "en" — for every date, time and
 * number a reader sees.
 *
 * `toLocaleString()` with no argument formats for the BROWSER's locale, which is the
 * operating system's, not the language the reader picked for this interface. Measured
 * 2026-12-05: 109 call sites under `frontend/src` did that, so a Russian reader was shown
 * "12/5/2026" and "5:46:19 PM". Four more named 'en-US' in the source, which is the same
 * thing with the responsibility moved. Money does not go through here at all:
 * `lib/formatMoney.ts`, because `` `$${n.toFixed(2)}` `` was never a number format. The rule, enforced by `scripts/i18n-ui-locale-gate.py`:
 *
 *   value.toLocaleString(uiLocale())       // number
 *   date.toLocaleDateString(uiLocale())    // date
 *   date.toLocaleTimeString(uiLocale())    // time
 *
 * Read at call time, so a value is never stale. `undefined` before i18n is initialised
 * keeps the browser default. A component that must re-render on a language switch
 * subscribes through `useTranslation()` like any other text.
 *
 * A formatter built ONCE at module scope cannot read it at call time — `const F = new Intl.
 * NumberFormat(uiLocale(), …)` freezes the language at import. `numberFormat()` and
 * `dateTimeFormat()` below are what stands there instead: cached per (language, options),
 * so a render loop can call them where a constant used to.
 *
 * This module reads the language from `./uiLanguage` and imports nothing else of i18n: see
 * that file for why a formatting helper must not bootstrap the i18n runtime.
 */
export function uiLocale(): string | undefined {
  return uiLanguage();
}

const formatters = new Map<string, Intl.DateTimeFormat | Intl.NumberFormat>();

function cached(kind: string, options: object | undefined,
                build: (locale: string | undefined) => Intl.DateTimeFormat | Intl.NumberFormat) {
  const key = `${kind}|${uiLanguage() ?? ''}|${JSON.stringify(options ?? null)}`;
  let f = formatters.get(key);
  if (!f) {
    f = build(uiLanguage());
    formatters.set(key, f);
  }
  return f;
}

/** `Intl.NumberFormat` for the interface language. */
export function numberFormat(options?: Intl.NumberFormatOptions): Intl.NumberFormat {
  return cached('n', options, (locale) => new Intl.NumberFormat(locale, options)) as Intl.NumberFormat;
}

/** `Intl.DateTimeFormat` for the interface language. */
export function dateTimeFormat(options?: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  return cached('d', options, (locale) => new Intl.DateTimeFormat(locale, options)) as Intl.DateTimeFormat;
}
