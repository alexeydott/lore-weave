import { describe, it, expect, afterAll } from 'vitest';
import i18n from '@/i18n';
import { formatDecimal, formatUsd } from '../formatMoney';

// What stands where `` `$${n.toFixed(2)}` `` used to. The old string was the same in every
// language; this one follows the interface language and keeps the old output in English.
describe('formatMoney', () => {
  const original = i18n.language;

  afterAll(async () => {
    await i18n.changeLanguage(original);
  });

  it('reads exactly as the old hand-built string in English, below one thousand', async () => {
    await i18n.changeLanguage('en');
    expect(formatUsd(0)).toBe('$0.00');
    expect(formatUsd(12.5)).toBe('$12.50');
    expect(formatUsd(1.66)).toBe('$1.66');
    expect(formatUsd(0.0005, 4)).toBe('$0.0005');
    expect(formatUsd(0.05, 4)).toBe('$0.0500');
    expect(formatDecimal(0.0005, 4)).toBe('0.0005');
    expect(formatDecimal(12.5, 3)).toBe('12.500');
  });

  it('groups the digits of a large amount, which the old string never did', async () => {
    await i18n.changeLanguage('en');
    expect(formatUsd(498700)).toBe('$498,700.00');
  });

  it('follows the language: comma, grouping and the position of the sign', async () => {
    await i18n.changeLanguage('ru');
    expect(formatUsd(498700)).toBe('498\u00a0700,00\u00a0$');
    expect(formatUsd(0.05, 4)).toBe('0,0500\u00a0$');
    expect(formatDecimal(0.0005, 4)).toBe('0,0005');
    await i18n.changeLanguage('de');
    expect(formatUsd(1234.56)).toBe('1.234,56\u00a0$');
  });
});
