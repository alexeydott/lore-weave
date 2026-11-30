package api

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/google/uuid"

	"github.com/loreweave/provider-registry-service/internal/billing"
)

func postEmbedForTest(t *testing.T, srv *Server, userID, modelID uuid.UUID) *httptest.ResponseRecorder {
	t.Helper()
	body, err := json.Marshal(map[string]any{
		"model_source": "user_model",
		"model_ref":    modelID.String(),
		"texts":        []string{"safe test input"},
	})
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}
	req := httptest.NewRequest(
		http.MethodPost,
		"/internal/embed?user_id="+userID.String(),
		bytes.NewReader(body),
	)
	req.Header.Set("Content-Type", "application/json")
	rr := httptest.NewRecorder()
	srv.internalEmbed(rr, req)
	return rr
}

func TestInternalEmbedPreservesProvider429(t *testing.T) {
	srv, pool := integrationServer(t)
	srv.guardrail = nil // avoid recording usage to a live service in this test
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Retry-After", "4")
		w.WriteHeader(http.StatusTooManyRequests)
		_, _ = w.Write([]byte(`{"error":{"message":"provider concurrency limit"}}`))
	}))
	defer upstream.Close()

	userID, modelID := seedUserModel(t, srv, pool, upstream.URL, "embed-test-model", "test-key")
	rr := postEmbedForTest(t, srv, userID, modelID)
	if rr.Code != http.StatusTooManyRequests {
		t.Fatalf("status = %d, want 429; body=%s", rr.Code, rr.Body.String())
	}
	if got := rr.Header().Get("Retry-After"); got != "4" {
		t.Fatalf("Retry-After = %q, want 4", got)
	}
	var body errorBody
	if err := json.Unmarshal(rr.Body.Bytes(), &body); err != nil {
		t.Fatalf("decode error response: %v", err)
	}
	if body.Code != "EMBED_PROVIDER_RATE_LIMITED" {
		t.Fatalf("code = %q, want EMBED_PROVIDER_RATE_LIMITED", body.Code)
	}
	if body.Message == "" {
		t.Fatal("rate-limit response must keep the provider message")
	}
}

func TestInternalEmbedAppliesDefaultConcurrencyLimit(t *testing.T) {
	srv, pool := integrationServer(t)
	srv.guardrail = nil // avoid recording usage to a live service in this test
	srv.providerDefaultMax = 1
	srv.providerAcquireTimeout = 50 * time.Millisecond
	started := make(chan struct{}, 2)
	release := make(chan struct{})
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		started <- struct{}{}
		<-release
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"data":[{"embedding":[0.1,0.2]}],"model":"embed-test-model"}`))
	}))
	defer upstream.Close()

	userID, modelID := seedUserModel(t, srv, pool, upstream.URL, "embed-test-model", "test-key")
	firstDone := make(chan *httptest.ResponseRecorder, 1)
	go func() { firstDone <- postEmbedForTest(t, srv, userID, modelID) }()
	select {
	case <-started:
	case <-time.After(time.Second):
		t.Fatal("first provider request did not start")
	}

	secondDone := make(chan *httptest.ResponseRecorder, 1)
	go func() { secondDone <- postEmbedForTest(t, srv, userID, modelID) }()
	var second *httptest.ResponseRecorder
	select {
	case second = <-secondDone:
	case <-time.After(time.Second):
		close(release)
		t.Fatal("second request did not respect the bounded acquire timeout")
	}
	if second.Code != http.StatusServiceUnavailable {
		t.Fatalf("second status = %d, want 503; body=%s", second.Code, second.Body.String())
	}
	if got := second.Header().Get("Retry-After"); got == "" {
		t.Fatal("busy response must include Retry-After")
	}
	var busy errorBody
	if err := json.Unmarshal(second.Body.Bytes(), &busy); err != nil {
		t.Fatalf("decode busy response: %v", err)
	}
	if busy.Code != "EMBED_PROVIDER_BUSY" {
		t.Fatalf("busy code = %q, want EMBED_PROVIDER_BUSY", busy.Code)
	}

	close(release)
	select {
	case first := <-firstDone:
		if first.Code != http.StatusOK {
			t.Fatalf("first status = %d, want 200; body=%s", first.Code, first.Body.String())
		}
	case <-time.After(time.Second):
		t.Fatal("first request did not complete after provider was released")
	}

	// The acquired slot is released on completion, so a later request can run.
	// release is already closed at this point, so the third request's upstream
	// handler passes through it without another close.
	thirdDone := make(chan *httptest.ResponseRecorder, 1)
	go func() { thirdDone <- postEmbedForTest(t, srv, userID, modelID) }()
	select {
	case <-started:
	case <-time.After(time.Second):
		t.Fatal("third provider request did not start after slot release")
	}
	select {
	case third := <-thirdDone:
		if third.Code != http.StatusOK {
			t.Fatalf("third status = %d, want 200; body=%s", third.Code, third.Body.String())
		}
	case <-time.After(time.Second):
		t.Fatal("third request did not finish")
	}
}

// captureUsageBilling stands in for usage-billing's /record endpoint and captures
// every posted payload so a test can assert what the LEDGER was told (not just
// what the handler returned).
func captureUsageBilling(t *testing.T) (*httptest.Server, chan map[string]any) {
	t.Helper()
	captured := make(chan map[string]any, 8)
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/internal/model-billing/record" {
			http.Error(w, "not found", http.StatusNotFound)
			return
		}
		body, err := io.ReadAll(io.LimitReader(r.Body, 1<<20))
		if err != nil {
			http.Error(w, "read", http.StatusInternalServerError)
			return
		}
		var payload map[string]any
		if err := json.Unmarshal(body, &payload); err != nil {
			http.Error(w, "decode", http.StatusBadRequest)
			return
		}
		captured <- payload
		w.WriteHeader(http.StatusCreated)
	}))
	t.Cleanup(srv.Close)
	return srv, captured
}

// awaitUsageRecord polls the capture channel — recordSyncUsage records
// fire-and-forget on a detached goroutine, so the assertion must wait.
func awaitUsageRecord(t *testing.T, captured chan map[string]any) map[string]any {
	t.Helper()
	select {
	case p := <-captured:
		return p
	case <-time.After(3 * time.Second):
		t.Fatal("no usage record arrived at the fake usage-billing within 3s")
		return nil
	}
}

// TestInternalEmbedRecordsRequestSideTokens (DEFERRED 163(4)) locks the ledger
// contract of the /internal/embed success path: a provider that reports no
// embeddings usage must NOT leave a 0-token success row — the ledger records the
// request-side cl100k count of the exact texts, labelled request_cl100k in the
// traced output payload — while a provider-reported count stays authoritative and
// labelled provider_reported.
func TestInternalEmbedRecordsRequestSideTokens(t *testing.T) {
	srv, pool := integrationServer(t)
	billingSrv, captured := captureUsageBilling(t)
	srv.guardrail = billing.NewGuardrailClient(billingSrv.URL, "integration-internal-token", nil)

	t.Run("provider reports no usage — request-side count recorded", func(t *testing.T) {
		upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			_, _ = w.Write([]byte(`{"data":[{"embedding":[0.1,0.2,0.3],"index":0}],"model":"embed-test-model"}`))
		}))
		defer upstream.Close()
		userID, modelID := seedUserModel(t, srv, pool, upstream.URL, "embed-test-model", "test-key")

		rr := postEmbedForTest(t, srv, userID, modelID)
		if rr.Code != http.StatusOK {
			t.Fatalf("status = %d, want 200; body=%s", rr.Code, rr.Body.String())
		}

		p := awaitUsageRecord(t, captured)
		if got := p["purpose"]; got != "embed" {
			t.Fatalf("purpose = %v, want embed", got)
		}
		if got := p["request_status"]; got != "success" {
			t.Fatalf("request_status = %v, want success", got)
		}
		// "safe test input" = 3 cl100k_base tokens (pinned in chunker tests).
		inTok, ok := p["input_tokens"].(float64)
		if !ok || int(inTok) != 3 {
			t.Fatalf("input_tokens = %v (%T), want 3", p["input_tokens"], p["input_tokens"])
		}
		outPayload, ok := p["output_payload"].(map[string]any)
		if !ok {
			t.Fatalf("output_payload = %v (%T), want a map", p["output_payload"], p["output_payload"])
		}
		if got := outPayload["input_tokens_source"]; got != "request_cl100k" {
			t.Fatalf("input_tokens_source = %v, want request_cl100k", got)
		}
	})

	t.Run("provider-reported usage stays authoritative", func(t *testing.T) {
		upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			_, _ = w.Write([]byte(`{"data":[{"embedding":[0.1,0.2,0.3],"index":0}],"model":"embed-test-model","usage":{"prompt_tokens":42,"total_tokens":42}}`))
		}))
		defer upstream.Close()
		userID, modelID := seedUserModel(t, srv, pool, upstream.URL, "embed-test-model", "test-key")

		rr := postEmbedForTest(t, srv, userID, modelID)
		if rr.Code != http.StatusOK {
			t.Fatalf("status = %d, want 200; body=%s", rr.Code, rr.Body.String())
		}

		p := awaitUsageRecord(t, captured)
		inTok, ok := p["input_tokens"].(float64)
		if !ok || int(inTok) != 42 {
			t.Fatalf("input_tokens = %v (%T), want 42", p["input_tokens"], p["input_tokens"])
		}
		outPayload := p["output_payload"].(map[string]any)
		if got := outPayload["input_tokens_source"]; got != "provider_reported" {
			t.Fatalf("input_tokens_source = %v, want provider_reported", got)
		}
	})
}
