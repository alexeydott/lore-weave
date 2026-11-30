package chunker

import (
	"testing"

	tiktoken "github.com/pkoukk/tiktoken-go"
)

// TestCountTokens pins the request-side tokenization the embed ledger falls back
// to when a provider reports no usage (DEFERRED 163(4)): the canonical cl100k_base
// encoder, applied to the EXACT request texts, summed across the batch.
func TestCountTokens(t *testing.T) {
	// Known cl100k_base counts ("hello world" = 2; "safe test input" = 3 —
	// probe-verified against the same encoder chunkByTokens uses).
	n, err := CountTokens([]string{"hello world"})
	if err != nil {
		t.Fatalf("CountTokens: %v", err)
	}
	if n != 2 {
		t.Fatalf("CountTokens(\"hello world\") = %d, want 2", n)
	}

	n, err = CountTokens([]string{"safe test input"})
	if err != nil {
		t.Fatalf("CountTokens: %v", err)
	}
	if n != 3 {
		t.Fatalf("CountTokens(\"safe test input\") = %d, want 3", n)
	}

	// Batching sums the per-text counts.
	n, err = CountTokens([]string{"hello world", "safe test input"})
	if err != nil {
		t.Fatalf("CountTokens: %v", err)
	}
	if n != 5 {
		t.Fatalf("batched CountTokens = %d, want 5", n)
	}

	// Empty batch → 0, no error.
	n, err = CountTokens(nil)
	if err != nil || n != 0 {
		t.Fatalf("CountTokens(nil) = (%d, %v), want (0, nil)", n, err)
	}
}

// TestCountTokensCJKMatchesEncoder pins CountTokens to the SAME encoder the
// tokens chunking strategy uses on the script that matters most here (LoreWeave's
// demo corpus is CJK — the char-estimate conventions elsewhere treat CJK as ~1
// token per char). The expected value is computed with the identical cl100k_base
// encoder, so the test fails loudly if CountTokens ever drifts from it.
func TestCountTokensCJKMatchesEncoder(t *testing.T) {
	text := "封神演义 chapter one: the Beginning"

	enc, err := tiktoken.GetEncoding("cl100k_base")
	if err != nil {
		t.Fatalf("GetEncoding: %v", err)
	}
	want := len(enc.Encode(text, nil, nil))
	if want <= 0 {
		t.Fatalf("encoder produced %d tokens for %q — probe broken", want, text)
	}

	n, err := CountTokens([]string{text})
	if err != nil {
		t.Fatalf("CountTokens: %v", err)
	}
	if n != want {
		t.Fatalf("CountTokens = %d, want %d (encoder identity drifted)", n, want)
	}
}
