// K19b.6 — USD formatter shared between CostSummary and any other
// surface that renders a Decimal-shaped USD amount (e.g. BuildGraphDialog's
// monthly-remaining hint). BE ships Decimal fields as JSON strings like
// "1234.56" / "0.0001"; `Intl.NumberFormat` adds grouping and the currency
// symbol, the digits following the interface language. Falls back to a
// plain `$X` if the value isn't a finite number.

import { numberFormat } from '@/i18n/uiLocale';

const USD_OPTIONS: Intl.NumberFormatOptions = {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
};

export function formatUSD(raw: string | null): string {
  if (raw == null) return '—';
  const n = Number(raw);
  return Number.isFinite(n) ? numberFormat(USD_OPTIONS).format(n) : `$${raw}`;
}
