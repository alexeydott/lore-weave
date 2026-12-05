import { describe, it, expect } from 'vitest';
import { embeddedAutoSelectAllowed } from '../lib/embeddedAutoSelect';

// Regression for the 2026-12-05 cross-book session hijack: the embedded
// auto-select ran on a stale `needsNewSession === false` before the book
// binding hook had answered, so a fresh book's studio adopted the user's
// most-recent session from a different book.

describe('embeddedAutoSelectAllowed', () => {
  it('bookless chat: auto-selects the most recent session while none is needed', () => {
    expect(embeddedAutoSelectAllowed(undefined, false)).toBe(true);
  });

  it('bookless chat: never auto-selects once a new session is flagged', () => {
    expect(embeddedAutoSelectAllowed(undefined, true)).toBe(false);
  });

  it('book-scoped panel: NEVER selects from the global list — even on the stale "no new session needed" flag', () => {
    // The stale-flag case is the bug: the binding hook answers asynchronously.
    expect(embeddedAutoSelectAllowed('book-1', false)).toBe(false);
    expect(embeddedAutoSelectAllowed('book-1', true)).toBe(false);
  });
});
