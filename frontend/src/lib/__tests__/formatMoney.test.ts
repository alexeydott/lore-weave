import { describe, it, expect, afterAll } from 'vitest';
import i18n from '@/i18n';
import { formatCompact, formatDecimal, formatFileSize, formatUsd } from '../formatMoney';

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

  it('digits: 0 renders a whole-dollar cap', async () => {
    await i18n.changeLanguage('en');
    expect(formatUsd(500, 0)).toBe('$500');
    expect(formatUsd(1234.56, 0)).toBe('$1,235');
  });
});

describe('formatCompact', () => {
  const original = i18n.language;

  afterAll(async () => {
    await i18n.changeLanguage(original);
  });

  it('below one thousand stays verbatim; magnitudes compact with the trailing zero dropped', async () => {
    await i18n.changeLanguage('en');
    expect(formatCompact(742)).toBe('742');
    expect(formatCompact(1500)).toBe('1.5K');
    expect(formatCompact(12000)).toBe('12K');
    expect(formatCompact(2_000_000)).toBe('2M');
  });

  it('spells the magnitude the way the interface language does', async () => {
    await i18n.changeLanguage('ru');
    expect(formatCompact(1500)).toBe('1,5\u00a0тыс.');
    expect(formatCompact(2_000_000)).toBe('2\u00a0млн');
    // CLDR de shortens millions but not thousands ("12.000" stays spelled out) — the
    // locale's own data decides, and every language now gets what its data says.
    await i18n.changeLanguage('de');
    expect(formatCompact(1_000_000)).toBe('1\u00a0Mio.');
  });
});

describe('formatFileSize', () => {
  const original = i18n.language;

  afterAll(async () => {
    await i18n.changeLanguage(original);
  });

  it('null/0 renders nothing', async () => {
    await i18n.changeLanguage('en');
    expect(formatFileSize(null)).toBe('');
    expect(formatFileSize(0)).toBe('');
  });

  it('B below 1024, KB below a megabyte, MB above — digits follow the language', async () => {
    await i18n.changeLanguage('en');
    expect(formatFileSize(512)).toBe('512 B');
    expect(formatFileSize(1536)).toBe('2 KB');
    expect(formatFileSize(2.3 * 1024 * 1024)).toBe('2.3 MB');
    await i18n.changeLanguage('ru');
    expect(formatFileSize(2.3 * 1024 * 1024)).toBe('2,3 MB');
    expect(formatFileSize(500_000)).toBe('488 KB');
  });
});
