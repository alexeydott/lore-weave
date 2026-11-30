package api

// DEFERRED 163(4) — the embed usage ledger's input-token resolution.
//
// Root cause of the 0-token embed rows: the whole capture chain is faithful —
// parseOpenAIEmbeddingResponse reads the upstream `usage.prompt_tokens`
// (LE-059b), internalEmbed records it via recordSyncUsage, usage-billing's
// writeUsageLog stores it verbatim — but LM Studio, the canonical bge-m3 host,
// ANSWERS `usage.prompt_tokens: 0` for embeddings (live-verified 2026-06-04
// against :1234/v1/embeddings, LE-059b entry in docs/deferred/DEFERRED.md).
// A provider that omits the block parses to 0 too. So every faithful hop still
// ended in a `success` row with 0 tokens and the embed leg was invisible to
// token accounting (~660 calls/day on the dev stack).
//
// The fix records what the caller GENUINELY knows instead of the provider's
// zero: when no provider-reported count exists, count the EXACT request texts
// with the platform's canonical tokenizer (chunker.CountTokens — cl100k_base,
// the same encoder the tokens chunking strategy uses). That is a deterministic
// measurement of the request, NOT an invented estimate and NOT provider-reported
// usage — so the ledger row carries its provenance in the traced output payload
// (`input_tokens_source`) and consumers can tell the three cases apart:
//
//	provider_reported — the upstream's own usage count (authoritative)
//	request_cl100k    — provider reported nothing usable; request-side count
//	unavailable       — nothing could be resolved; the row records 0 (as before)

// Provenance labels stamped into the sync-usage output payload.
const (
	embedTokensSourceProvider = "provider_reported"
	embedTokensSourceRequest  = "request_cl100k"
	embedTokensSourceNone     = "unavailable"
)

// resolveEmbedInputTokens picks the input-token count the embed ledger records
// and the provenance label describing where it came from. count is injected so
// the decision stays pure (tests pass fakes; the handler passes
// chunker.CountTokens).
func resolveEmbedInputTokens(reported int, texts []string, count func([]string) (int, error)) (int, string) {
	if reported > 0 {
		return reported, embedTokensSourceProvider
	}
	if len(texts) == 0 {
		return 0, embedTokensSourceNone
	}
	if n, err := count(texts); err == nil && n > 0 {
		return n, embedTokensSourceRequest
	}
	return 0, embedTokensSourceNone
}
