import { numberFormat } from '@/i18n/uiLocale';

/**
 * Money and fixed-decimal numbers for the interface language.
 *
 * `` `$${n.toFixed(2)}` `` builds a string, not a number format: no digit grouping, a dot for
 * every language, the sign always in front. A Russian reader was shown "$498700.00" on one
 * page and "1 234" on the next (2026-12-07). `Intl.NumberFormat` for the interface language
 * does the grouping, the decimal sign and the sign's position; the currency stays USD.
 *
 * `digits` is both the minimum and the maximum: a sub-cent amount keeps its four decimals
 * instead of collapsing to zero, and a price never grows trailing zeros.
 */

/** A USD amount, currency sign included. `digits: 0` renders a whole-dollar cap ("$500")
 *  where cents would be noise; a sub-cent amount keeps its four decimals instead of
 *  collapsing to zero. */
export function formatUsd(amount: number, digits: 0 | 2 | 3 | 4 = 2): string {
  return numberFormat({
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(amount);
}

/**
 * A fixed number of decimals, no currency — for a value handed to a translated string that
 * carries its own sign (`"Осталось: ${{amount}}"`).
 */
export function formatDecimal(amount: number, digits: number): string {
  return numberFormat({ minimumFractionDigits: digits, maximumFractionDigits: digits }).format(amount);
}

/**
 * The compact magnitude form — 1500 → "1.5K" (en) / "1,5 тыс." (ru). Every screen that
 * hand-rolled `` `${(n / 1000).toFixed(1)}K` `` printed a dot and a Latin K in every language;
 * `Intl` compact notation spells it the way the interface language does.
 *
 * The hand-rolled versions differed in decimals per screen (2.2 for tokens, 0.0 for chart
 * axes, a `Math.round` above 10 000); `maximumFractionDigits: 1` is the one shape every
 * compact magnitude reads well at, and `Intl` drops the trailing zero ("2M", not "2.0M").
 */
export function formatCompact(value: number): string {
  return numberFormat({ notation: 'compact', maximumFractionDigits: 1 }).format(value);
}

/**
 * A file size in the interface language's digits — "2,3 MB" (ru) / "2.3 MB" (en). The unit
 * stays B/KB/MB: every string in the app writes those; only the digits follow the language.
 * Four components carried byte-identical copies of this (one dropped the B branch) — the
 * copies also disagreed below 1024. null/0 → "" (the caller renders nothing).
 */
export function formatFileSize(bytes: number | null | undefined): string {
  if (!bytes) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${formatDecimal(bytes / 1024, 0)} KB`;
  return `${formatDecimal(bytes / 1024 / 1024, 1)} MB`;
}
