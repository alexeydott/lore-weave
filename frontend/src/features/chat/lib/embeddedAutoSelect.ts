/**
 * May the embedded chat's "auto-select the most recent session" one-shot run?
 *
 * `needsNewSession` is only the book binding hook's FINAL answer and arrives
 * asynchronously (a project lookup, then a book-scoped list fetch); until then
 * it is a stale `false`. A book-scoped panel therefore must never select from
 * the global list on that flag: on 2026-12-05 a fresh book's studio selected
 * `sessions[0]` — the user's most-recent session of ANOTHER book — while the
 * flag was still stale, and the binding hook's project-bind step then
 * re-pointed that foreign session at the new book. Book-scoped selection is
 * wholly owned by useEmbeddedChatBinding (book_id / project_id match → direct
 * book_id fetch → else "needs a new session"), so the global-list auto-select
 * only ever serves a bookless chat.
 */
export function embeddedAutoSelectAllowed(bookId: string | undefined, needsNewSession: boolean): boolean {
  if (bookId) return false;
  return !needsNewSession;
}
