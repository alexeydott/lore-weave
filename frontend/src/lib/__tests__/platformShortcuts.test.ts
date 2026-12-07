import { describe, it, expect } from 'vitest';
import i18next from 'i18next';
import { platformShortcut, platformShortcutPostProcessor } from '../platformShortcuts';

// Shortcut notation must follow the reader's keyboard. The platform flag is injectable so
// both branches are testable on any CI runner.

describe('platformShortcut', () => {
  it('keeps the glyphs on Apple platforms', () => {
    expect(platformShortcut('⌘P', true)).toBe('⌘P');
    expect(platformShortcut('⌘⇧P opens any tool', true)).toBe('⌘⇧P opens any tool');
    expect(platformShortcut('⌘S / Ctrl+S works', true)).toBe('⌘S / Ctrl+S works');
  });

  it('names the keys a Windows/Linux keyboard has', () => {
    expect(platformShortcut('⌘P', false)).toBe('Ctrl+P');
    expect(platformShortcut('⌘⇧P', false)).toBe('Ctrl+Shift+P');
    expect(platformShortcut('⌘S to save.', false)).toBe('Ctrl+S to save.');
    expect(platformShortcut('⌥⌘K', false)).toBe('Alt+Ctrl+K');
  });

  it('collapses a hint that already names both keys', () => {
    expect(platformShortcut('Saves your changes. ⌘S / Ctrl+S works.', false))
      .toBe('Saves your changes. Ctrl+S works.');
  });

  it('leaves every string without a glyph untouched, including an empty one', () => {
    for (const s of ['', 'Ctrl+Enter forces a quick reply', 'Все панели', 'a / b / c']) {
      expect(platformShortcut(s, false)).toBe(s);
    }
  });

  it('runs as an i18next post-processor on every resolved value', async () => {
    const resources = { en: { studio: { top: '⌘P', welcome: '⌘⇧P anytime', plain: 'No shortcut' } } };
    // Registering the processor is not running it: `postProcess` names the ones to run, the
    // same way `i18n/index.ts` switches it on.
    const windows = i18next.createInstance();
    await windows.use({ ...platformShortcutPostProcessor, process: (v: string) => platformShortcut(v, false) }).init({
      lng: 'en', resources, fallbackLng: false, postProcess: ['platformShortcuts'],
    });
    expect(windows.t('top', { ns: 'studio' })).toBe('Ctrl+P');
    expect(windows.t('welcome', { ns: 'studio' })).toBe('Ctrl+Shift+P anytime');
    expect(windows.t('plain', { ns: 'studio' })).toBe('No shortcut');

    const mac = i18next.createInstance();
    await mac.use({ ...platformShortcutPostProcessor, process: (v: string) => platformShortcut(v, true) }).init({
      lng: 'en', resources, fallbackLng: false, postProcess: ['platformShortcuts'],
    });
    expect(mac.t('top', { ns: 'studio' })).toBe('⌘P');

    // ...and without the switch a registered processor is never consulted — the defect this
    // case exists for: `index.ts` had `.use()` alone and every string kept its glyphs.
    const unswitched = i18next.createInstance();
    await unswitched.use({ ...platformShortcutPostProcessor, process: (v: string) => platformShortcut(v, false) }).init({
      lng: 'en', resources, fallbackLng: false,
    });
    expect(unswitched.t('top', { ns: 'studio' })).toBe('⌘P');
  });

  it('is switched on under the name index.ts enables', () => {
    expect(platformShortcutPostProcessor.name).toBe('platformShortcuts');
  });
});
