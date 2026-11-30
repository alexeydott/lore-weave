import { describe, it, expect } from 'vitest';
import en from '../locales/en/roleplay.json';
import ru from '../locales/ru/roleplay.json';
import vi from '../locales/vi/roleplay.json';
import ja from '../locales/ja/roleplay.json';
import zhTW from '../locales/zh-TW/roleplay.json';

// Guard the roleplay namespace (2026-11-30 — the feature shipped hardcoded
// English): every locale carries exactly the English key set (no silent
// English fallback on a missing label) and no empties.

type Json = Record<string, unknown>;

function flatten(obj: Json, prefix = ''): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(obj)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object') Object.assign(out, flatten(v as Json, key));
    else out[key] = String(v);
  }
  return out;
}

const enFlat = flatten(en as Json);
const locales: Record<string, Record<string, string>> = {
  ru: flatten(ru as Json),
  vi: flatten(vi as Json),
  ja: flatten(ja as Json),
  'zh-TW': flatten(zhTW as Json),
};

describe('roleplay i18n parity', () => {
  const enKeys = Object.keys(enFlat).sort();

  it('English carries the picker + session + scorecard chrome', () => {
    for (const key of [
      'roleplay.title',
      'roleplay.personaLabel',
      'roleplay.modelLabel',
      'roleplay.start',
      'roleplay.questionOf',
      'roleplay.endEvaluate',
      'roleplay.scorecardTitle',
      'roleplay.checklist',
    ]) {
      expect(enKeys).toContain(key);
    }
  });

  for (const [lng, flat] of Object.entries(locales)) {
    it(`${lng} has exactly the English key set`, () => {
      expect(Object.keys(flat).sort()).toEqual(enKeys);
    });

    it(`${lng} has no empty translations`, () => {
      for (const key of enKeys) expect(flat[key].trim(), `${lng}:${key}`).not.toBe('');
    });
  }
});
