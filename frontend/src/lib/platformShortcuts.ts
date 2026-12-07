import type { PostProcessorModule } from 'i18next';

/**
 * Keyboard-shortcut notation for the reader's platform.
 *
 * The interface writes shortcuts the way VS Code does on macOS — ⌘P, ⌘⇧P, ⌘S — and those
 * glyphs name keys a Windows or Linux keyboard does not have; there the same chords are
 * Ctrl+P, Ctrl+Shift+P, Ctrl+S. Measured 2026-12-05: the Studio showed ⌘P and ⌘⇧P to a
 * Windows reader in the top bar, the status bar and the welcome text, while the key
 * handlers themselves already accepted Ctrl (`usePaletteHotcuts`).
 *
 * `platformShortcut()` rewrites the modifier glyphs for the platform and keeps them on
 * macOS/iOS. It runs as an i18next post-processor, so every translated string goes through
 * it; a shortcut written directly in JSX is passed through it explicitly.
 *
 * The reverse direction is deliberately NOT done: a hint that says `Ctrl+Enter` means it,
 * because the handlers behind those hints (`useKeyboardShortcuts`, `ChatInputBar`) listen
 * for ctrlKey only.
 */
export function isApplePlatform(): boolean {
  if (typeof navigator === 'undefined') return false;
  // `platform` is deprecated but universally present and stable; `userAgentData` is not in
  // Firefox. iPadOS reports "MacIntel", which is the right answer here anyway.
  return /Mac|iPhone|iPad|iPod/.test(navigator.platform || navigator.userAgent);
}

const HAS_GLYPH = /[⌘⌥⇧]/;

/** ⌘ → Ctrl, ⌥ → Alt, ⇧ → Shift off Apple platforms; the string unchanged on them. */
export function platformShortcut(text: string, apple: boolean = isApplePlatform()): string {
  if (!text || apple || !HAS_GLYPH.test(text)) return text;
  return (
    text
      // "⌘S / Ctrl+S" already names both keys — keep the one this platform has
      .replace(/⌘(\S+)\s*\/\s*Ctrl\+\1/g, 'Ctrl+$1')
      .replace(/⌘/g, 'Ctrl+')
      .replace(/⌥/g, 'Alt+')
      .replace(/⇧/g, 'Shift+')
  );
}

/** The same rewrite for every value i18next resolves. */
export const platformShortcutPostProcessor = {
  type: 'postProcessor',
  name: 'platformShortcuts',
  process(value: string): string {
    return platformShortcut(value);
  },
} as PostProcessorModule;
