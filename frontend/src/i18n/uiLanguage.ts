/**
 * The interface language, as a value — with no i18n bootstrap attached.
 *
 * `@/i18n` initialises i18next, loads every bundle and binds react-i18next. A helper that only
 * needs to know WHICH language is active must not pull all of that in: a component that formats
 * a number would then need the whole i18n runtime to import, and a test that mocks
 * `react-i18next` in part could not render it at all (eight could not, on 2026-12-06).
 *
 * `@/i18n` writes the value here when it starts and on every language change. Everything else
 * only reads it — through `uiLocale()` in `@/i18n/uiLocale`.
 */
let current: string | undefined;

export function setUiLanguage(lng: string | undefined): void {
  current = lng || undefined;
}

export function uiLanguage(): string | undefined {
  return current;
}
