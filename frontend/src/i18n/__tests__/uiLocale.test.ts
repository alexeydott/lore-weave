import { describe, it, expect, afterAll } from 'vitest';
import i18n from '@/i18n';
import { dateTimeFormat, numberFormat, uiLocale } from '@/i18n/uiLocale';

// The accessor every date/number formatting site passes to toLocale*String(). It must track
// the UI language at CALL time — a captured value would keep formatting in the previous
// language after a switch.

describe('uiLocale', () => {
  const original = i18n.language;

  afterAll(async () => {
    await i18n.changeLanguage(original);
  });

  it('returns the current UI language tag', () => {
    expect(typeof uiLocale()).toBe('string');
    expect(uiLocale()).toBe(i18n.language);
  });

  it('follows a language switch without re-importing', async () => {
    await i18n.changeLanguage('ru');
    expect(uiLocale()).toBe('ru');
    await i18n.changeLanguage('pt-BR');
    expect(uiLocale()).toBe('pt-BR');
  });

  it('is a valid BCP-47 tag for the Intl API', () => {
    // an invalid tag makes Intl throw a RangeError at the formatting site
    expect(() => new Date(0).toLocaleDateString(uiLocale())).not.toThrow();
    expect(() => (1234.5).toLocaleString(uiLocale())).not.toThrow();
  });

  // What stands where a module-scope `new Intl.NumberFormat(...)` constant used to: the
  // formatter must follow the language at CALL time, and must not be rebuilt per render.
  it('numberFormat formats for the language current at the call', async () => {
    await i18n.changeLanguage('de');
    expect(numberFormat({ minimumFractionDigits: 2 }).format(1234.5)).toBe('1.234,50');
    await i18n.changeLanguage('ru');
    expect(numberFormat({ minimumFractionDigits: 2 }).format(1234.5)).toBe('1\u00a0234,50');
    await i18n.changeLanguage('en');
    expect(numberFormat({ minimumFractionDigits: 2 }).format(1234.5)).toBe('1,234.50');
  });

  it('dateTimeFormat formats for the language current at the call', async () => {
    await i18n.changeLanguage('de');
    expect(dateTimeFormat({ year: 'numeric', month: 'long' }).format(new Date(2026, 11, 6)))
      .toBe('Dezember 2026');
    await i18n.changeLanguage('ru');
    expect(dateTimeFormat({ year: 'numeric', month: 'long' }).format(new Date(2026, 11, 6)))
      .toBe('декабрь 2026 г.');
  });

  it('caches one formatter per language and options', async () => {
    await i18n.changeLanguage('fr');
    const opts = { maximumFractionDigits: 1 };
    const fr = numberFormat(opts);
    expect(numberFormat({ maximumFractionDigits: 1 })).toBe(fr);
    expect(numberFormat({ maximumFractionDigits: 2 })).not.toBe(fr);
    await i18n.changeLanguage('es');
    expect(numberFormat(opts)).not.toBe(fr);
    expect(numberFormat(opts)).toBe(numberFormat(opts));
  });

  it('keeps the currency while the digits follow the language', async () => {
    await i18n.changeLanguage('ru');
    expect(numberFormat({ style: 'currency', currency: 'USD', minimumFractionDigits: 2 }).format(1234.56))
      .toBe('1\u00a0234,56\u00a0$');
  });
});
