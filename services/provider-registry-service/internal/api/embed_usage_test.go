package api

import (
	"errors"
	"testing"
)

func TestResolveEmbedInputTokens_ProviderReported(t *testing.T) {
	// A provider-reported count is authoritative and always wins — the request-side
	// count is never even computed (count must NOT be called: a nil func would panic
	// if it were).
	in, source := resolveEmbedInputTokens(42, []string{"safe test input"}, nil)
	if in != 42 {
		t.Fatalf("input tokens = %d, want 42", in)
	}
	if source != embedTokensSourceProvider {
		t.Fatalf("source = %q, want %q", source, embedTokensSourceProvider)
	}
}

func TestResolveEmbedInputTokens_RequestSideCount(t *testing.T) {
	// LM Studio reports prompt_tokens: 0 for embeddings (LE-059b) — the ledger must
	// fall back to the tokenization the caller already has: the cl100k count of the
	// EXACT request texts. Not provider-reported usage, and labelled as such.
	calls := 0
	counter := func(texts []string) (int, error) {
		calls++
		if len(texts) != 2 || texts[0] != "a" || texts[1] != "b" {
			t.Fatalf("counter received unexpected texts: %v", texts)
		}
		return 17, nil
	}
	in, source := resolveEmbedInputTokens(0, []string{"a", "b"}, counter)
	if in != 17 {
		t.Fatalf("input tokens = %d, want 17", in)
	}
	if source != embedTokensSourceRequest {
		t.Fatalf("source = %q, want %q", source, embedTokensSourceRequest)
	}
	if calls != 1 {
		t.Fatalf("counter calls = %d, want 1", calls)
	}
}

func TestResolveEmbedInputTokens_UnavailableWhenCounterFails(t *testing.T) {
	// tiktoken cannot load (offline cache, etc.) → the row records 0 tokens exactly
	// as before the fix — the fallback must degrade, never fail the embed, and the
	// provenance label must say so rather than claim a provider fact.
	in, source := resolveEmbedInputTokens(0, []string{"text"}, func([]string) (int, error) {
		return 0, errors.New("tiktoken encoding: offline")
	})
	if in != 0 {
		t.Fatalf("input tokens = %d, want 0", in)
	}
	if source != embedTokensSourceNone {
		t.Fatalf("source = %q, want %q", source, embedTokensSourceNone)
	}
}

func TestResolveEmbedInputTokens_UnavailableWhenCountZero(t *testing.T) {
	// A counter that resolves to 0 (e.g. all-empty texts) is not a usable count —
	// recording 0 must stay labelled unavailable, not request_cl100k.
	in, source := resolveEmbedInputTokens(0, []string{"", ""}, func([]string) (int, error) {
		return 0, nil
	})
	if in != 0 {
		t.Fatalf("input tokens = %d, want 0", in)
	}
	if source != embedTokensSourceNone {
		t.Fatalf("source = %q, want %q", source, embedTokensSourceNone)
	}
}

func TestResolveEmbedInputTokens_UnavailableWhenNoTexts(t *testing.T) {
	// Defensive: an empty texts slice has nothing to tokenize (the handler rejects
	// it upstream anyway).
	in, source := resolveEmbedInputTokens(0, nil, func([]string) (int, error) {
		t.Fatal("counter must not be called for empty texts")
		return 5, nil
	})
	if in != 0 || source != embedTokensSourceNone {
		t.Fatalf("got (%d, %q), want (0, %q)", in, source, embedTokensSourceNone)
	}
}

func TestResolveEmbedInputTokens_NegativeReportedIsNotProviderFact(t *testing.T) {
	// A negative reported count is a malformed provider fact (mirrors the LE-059b
	// >0 guard in the Python seam) — it must fall through to the request side.
	in, source := resolveEmbedInputTokens(-3, []string{"text"}, func([]string) (int, error) {
		return 9, nil
	})
	if in != 9 {
		t.Fatalf("input tokens = %d, want 9", in)
	}
	if source != embedTokensSourceRequest {
		t.Fatalf("source = %q, want %q", source, embedTokensSourceRequest)
	}
}
