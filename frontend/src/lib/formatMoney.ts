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

/** A USD amount, currency sign included. */
export function formatUsd(amount: number, digits: 2 | 3 | 4 = 2): string {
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
