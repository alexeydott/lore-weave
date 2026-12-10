# docs/plans — how to read this folder

> 584 planning artifacts, 2026-05 → 2026-09. This index is the map; the plans themselves are
> historical evidence and are NOT kept status-accurate line-by-line (529 of them carry no
> checkbox markup at all). When a plan contradicts the code, **the code wins**; where a
> decision record contradicts a plan, the record wins (see §3).

## 1 · What is ALIVE (read these first)

| Artifact | What it is | Status |
|---|---|---|
| [`2026-07-13-studio-tool-gui-MASTER-IMPL.md`](2026-07-13-studio-tool-gui-MASTER-IMPL.md) | The studio tool↔GUI umbrella: sealed decisions, wave sequence, panel ledger, defer register | Build ran; ledger reconciled 2026-11-24 |
| [`2026-07-13-studio-tool-gui-RUN-STATE.md`](2026-07-13-studio-tool-gui-RUN-STATE.md) | The 192-slice board. **The `TODO` cells are a 2026-07-13 snapshot** — read the per-wave `RECONCILED 2026-11-24` blocks inserted before each wave section | Reconciled 2026-11-24 |
| [`studio-adjudication/README.md`](studio-adjudication/README.md) + `wave-*-decisions.md` | 586 adjudicated questions over specs 29–38. **Decision records — never rewrite their paths or lines**; where they contradict a wave plan, they win | Frozen evidence |
| [`2026-07-16-studio-completeness-8-session-orchestration.md`](2026-07-16-studio-completeness-8-session-orchestration.md) | How the build was actually executed: 8 functional sessions, not 10 waves | Framework; sessions closed |
| `2026-07-16-studio-session-S1..S8-RUN-STATE.md` | The session boards — 97 `DONE` rows. These, not the wave board, recorded execution | S2/S4/S8 carry open leftovers (see §4) |
| [`2026-09-18-close-v010-leftovers.md`](2026-09-18-close-v010-leftovers.md) · [`2026-09-19-evidence-runner-and-model-lease.md`](2026-09-19-evidence-runner-and-model-lease.md) | The September release-gaps plans | **Read §3: their ✅/❌ statuses describe `upstream/fix/v0.1.0-release-gaps`, not this fork** |

## 2 · Studio tool↔GUI build — what shipped, what remains

Promised: +20 panels over the 57 baseline (ledger in MASTER-IMPL §5). Shipped: **all 20
capabilities**, 18 under the promised ids and 2 under other homes — `canon-growth` → panel
`flywheel`, `world` → `world-setup` + the `/worlds` page. `catalog.ts` holds **97 panel ids**
today (the rest came from later plans). Spot checks with evidence paths are in the per-wave
`RECONCILED 2026-11-24` blocks of the RUN-STATE file.

Still open from that program:

1. **Spec-16 retirement (finish-line node ②)** — `frontend/src/pages/ChapterEditorPage.tsx`
   is still on the tree, blocked on `D-STUDIO-MOBILE-SHELL` (no mobile editing surface in the
   Studio; a PO decision).
2. **Session leftovers** — `S2-B2e` (arc-templates live-browser smoke + `/review-impl`),
   `S4` rows `3b`/`3c` (motif binding-lens smoke + conformance panel smoke — the panels and
   code exist; the *live-browser smoke evidence* does not), `S8 §2` (translation
   agent-parity/responsive/scale/User-Guide bar, marked `PARTIAL`).
3. The defer register (MASTER-IMPL §7.2, 67 rows) — decisions with triggers, not work items.

## 3 · September release-gaps — merged 2026-11-24; what remains open

`2026-09-18-close-v010-leftovers.md` and `2026-09-19-evidence-runner-and-model-lease.md`
were written on `upstream/fix/v0.1.0-release-gaps` — a branch **148 commits ahead of
`upstream/main`** (2026-09-13 → 2026-09-19).

> **✅ MERGED onto fork main on 2026-11-24** (`a9026c82d` + repairs `50abf0ce9`, `4636e70f3`,
> `bdf05e62f`, `23e80cc5d`, `177c2434b`). The plan files in THIS folder are now the branch's
> full versions — their `[x]` rows and AC statuses are true of THIS tree. What remains genuinely
> open from the two plans:
>
> - **runner plan `T8` / AC-6** — `#288` (DEFERRED `#165`) is decided only by 5 consecutive
>   clean full runs in `frontend/tests/e2e/runs/LEDGER.jsonl`; the merged ledger carries the
>   branch's runs, and the count continues on THIS fork's stack from here.
> - **runner plan `T17` / AC-12** — the full suite through `scripts/e2e/run-evidence-suite.py`
>   on rebuilt images has not been run on the fork stack yet.
> - ~~leftovers plan `T11`~~ — **DONE post-merge**: the branch `auth.tsx` auto-merged, so
>   `provisionOnSignIn` is wired at sign-in (`auth.tsx:90`, once per sign-in, never per
>   refresh); its unit test is green on this tree. The 298-half-provisioned-books backfill
>   this was built for now runs on this deployment at every sign-in.
> - The leftovers plan's AC-11 (ship GO/NO-GO) stays the PO's, as the plan itself states.

Everything else the branch delivered — provision-at-creation + provision-missing endpoints
(`composition_provision.go`, `provision_missing.go`), `why-red.py`,
`evidence-capture-gate.py`, the e2e `tsconfig.json` / `typecheck:e2e` gate,
`RetiredChapterEditorRedirect.tsx`, and the full September plan versions — is on this tree
and covered by the gates. Game-track code branches (`mmo-rpg/*` code, `on-prem` runtime)
remain deliberately unmerged — see §5.

## 4 · The eras (for archaeology)

| Era | Plans | What they were |
|---|---|---|
| 2026-05 | 87 | geo/tilemap/world-gen simulation, flatworld, first MVP plans (much of the geo/tilemap code later moved to the game track) |
| 2026-06 | 241 | knowledge-service hierarchical extraction, lore-enrichment, eval framework |
| 2026-07 | 125 | the Writing Studio program (specs 29–38, waves, sessions, track C) |
| 2026-08 | 42 | game-tier substrate, data plane, reality layer, gate-teeth |
| 2026-09 | 22 | v0.1.0 release: go-live, ship acceptance, release gaps, human-sim, branch merges |
| undated | `assets/` + `studio-adjudication/` | images + the adjudication register |

Sub-foldered programs: `2026-05-29-foundation-mega-task/` (26 docs, the L1–L7 foundation
cycles), `2026-05-30-lore-enrichment/`, `2026-06-03-enrichment-closure/`,
`2026-06-13-creation-unblock/`, `2026-06-26-motif-library-ws/`,
`2026-07-02-agent-extensibility-registry/`, `studio-adjudication/`.

## 5 · Upstream branch accumulation (2026-11-24)

The fork's main accumulated every upstream branch carrying unmerged work:

| Upstream branch | Outcome |
|---|---|
| `fix/v0.1.0-release-gaps` (148 commits — the September release-gaps program, §3 above) | **MERGED** (`a9026c82d` + repairs `50abf0ce9`, `4636e70f3`) |
| `dependabot/github_actions/actions-all` · `go_modules/piikms go-minor-patch` · `npm_and_yarn/npm-minor-patch` | **MERGED** (`4b09f241e`, `ff057d392`, `85768db37`; frontend kept its own vite-8 package.json) |
| `civ-layer-amaw` (world-gen civilization layer, TextProvider + civ_adapter split) | **MERGED** (`ebe13b9a9`; `cargo check -p world-gen` green) |
| dependabot waves 2026-11-27: 5× `python-json-logger` (2.0→4.1/4.2), `json-repair` (→0.63.4), 3× `jsdom` (29→30.1.3), 10× cargo majors (tonic/tonic-build 0.14.9, redis 1.8.3, sha2 0.11, hmac 0.13, jsonwebtoken 11+aws_lc_rs, rand/rand_chacha/rand_core 0.10) | **MERGED** (rounds 1–3, 2026-11-27; workspace port: RngExt/Rng trait moves, tonic-prost-build+tonic-prost split, single prost 0.14.6 node, hmac KeyInit; suites green — world-gen 452, tilemap 333, dp-kernel 469, chat repair 120) |
| dependabot `mcp 2.0.0` ×4 (infra/chat/knowledge/sdks-python) | **SUPERSEDED — migrated to 2.x properly** (`ed004ccd4`): 2.x renames fastmcp→`mcp.server.mcpserver` (MCPServer); pins `>=2.2,<3` (floor closes CVE-2026-59951 — the dependabot `==2.0.0` bumps would have REINTRODUCED it); kit/services/tests migrated; kit 1043 + chat 3985 tests green. |

| dependabot `typescript 7.0.2` ×6 (frontend + 5 gateways) | **NOT MERGED — deliberate.** ts-jest 29 and @nestjs/cli 12 do not support the TS 7 (Go-native) line; cms-frontend and poc/tilemap_world_view already run ^7.0.2 as the pilot. |
| dependabot `datasets 5.0.1` (knowledge) | **Already applied** (fork raised knowledge to `datasets==5.0.1` in the 2026-10-24 wave) |

| `mmo-rpg/zone-map-quality-spec` · `zone-map-v3-spec` (ADRs + plans) | **MERGED** (docs) |
| `feat/glossary-extracting-assistant` (specs; fork copies were newer and kept) | **MERGED** (`2b2c2a4f8`) |
| `mmo-rpg/zone-role-viz` (zone-role overlay: viewer-store + canvas overlay + panels + registry validation) | **MERGED** — docs `d57485f16`, CODE re-integrated per-file (`15d65554f`, true 3-way from the branch's fork point; the docs-only merge `d57485f16` had silently dropped every code hunk because the upstream branch is an ancestor of fork main). Coordinator-verified: tilemap 487+13, FE-game 243; both Polish families coexist (three viewer toggles, Treasure+Role breakdowns, roles RT 53 under bands RT 55). |

| `mmo-rpg/decoration-family-splits` (game CODE, 58-file delta / TMP-Q6 chunks A–C + CI visual-goldens + L4 smoke) | **MERGED** (`afff2da5a` true-merge, coordinator-verified: tilemap 522+13, FE-game 27 files/261, `-D warnings` clean; zone-role from P1a coexists — three breakdown panels render together; AC-DECO-7's vacuous empty-list pin re-seeded to seed 7 / 17 decorations with the 11-seed sweep as evidence). |

| `feat/on-prem-single-port` (runtime code) | **NOT MERGED — deliberate** (the single-port overlay architecture was rejected), **but its shared-code SECURITY half was extracted and merged** (2026-11-28, `2f744c253` + `21fc92a1c`: internal-endpoint auth gates, stream tickets, private-media mode, per-IP limiter, CORS allowlist, WS/SSE token hygiene — 48 files, skipped: overlay runtime, S11 mTLS machinery, the duplicate BFF limiter). The remaining unmerged delta is overlay-only by classification. |
| everything else (`release/v0.1.0`, `feat/frontend-tools-mcp-migration`, `feat/game-logic`, `refactor/*`, `feature/human-sim-remediation`, stale dependabot) | ahead=0 of upstream/main — already on the fork via upstream syncs; the stale dependabot bases are superseded by the fork's own dep management. |

**Re-audit 2026-12-01 (fork main 543 ahead / 0 behind upstream/main) — every branch re-verified:**

- Regenerated dependabot groups with EMPTY deltas vs fork main (branch tree ==
  its merge-base tree → ancestors, nothing of their own): `piikms/go-minor-patch-bbe24380a8`,
  `lore-enrichment-service/python-json-logger`, `chat-service/json-repair-gte-0.63.2`,
  `cms-frontend/jsdom-30.0.1`, `jsdom-30.0.1`.
- `dependabot/github_actions/actions-all-c30a0576e3` — **SUPERSEDED**: all seven
  target workflows on the fork already carry majors ≥ the branch's (checkout v7,
  setup-python v7, setup-go v7 — several as the fork's deliberate full-SHA pins);
  the only unmatched delta is `setup-rust-toolchain` v1→v2, held at the v1 SHA by
  fork stability policy.
- `dependabot/pip/services/knowledge-service/datasets-5.0.1` — fork already pins
  exactly `datasets==5.0.1`. SUPERSEDED.
- `dependabot/pip/infra/mcp-2.0.0` — fork already had `mcp==2.0.0` in
  `infra/python-constraints.txt`; branch adds nothing. BUT the re-audit exposed a
  real fork-side gap: that constraints file (COPY'd into SIX service images) still
  pinned `mcp==2.0.0` — below the `>=2.2` CVE-2026-59951 floor the migration
  established. RAISED to `mcp>=2.2,<3`; pip dry-run: 2.2+ resolves, `mcp==1.30.0`
  under the constraints is ResolutionImpossible.
- `dependabot/npm_and_yarn/frontend/vite-plugin-static-copy-4.1.1` — **MERGED**
  2026-12-01: fork's frontend was on ^3.4.0; now ^4.1.1, `vite build` green +
  772 FE tests green. (5.1.2 exists; the branch's ^4.1.1 taken as the faithful
  integration target.)

## 6a · Session close 2026-11-28 — what landed, what remains

Everything above is per-topic; this is the session-level balance.

**Landed (all pushed, CI green — 0 blocking failures on `e5864311b` across 72 check runs):**

- **Upstream accumulation is COMPLETE.** Every upstream branch is merged, superseded, or a
  documented deliberate skip (§5): the September release-gaps program, civ-layer, zone-role-viz
  CODE (per-file 3-way — the earlier docs-only merge had silently dropped every code hunk),
  decoration-family-splits, the dependabot waves (pip + cargo majors + jsdom), the on-prem
  security half, and the Nest-12 state restoration after the Nov-24 merges silently reverted it.
- **mcp 1.x → 2.x migration** (`ed004ccd4`): fastmcp → `mcp.server.mcpserver`, all six Python
  surfaces + the scripts layer; pins `>=2.2,<3` (floor closes CVE-2026-59951 — the dependabot
  `==2.0.0` bumps would have reintroduced it).
- **dep-vuln fully green at job level, all four legs**: otel 1.47.0 ×13 Go modules, url 2.5.9 +
  quinn-udp 0.5.16, gateway overrides (multer/body-parser/ws/gaxios), the prod-only npm audit
  policy, and — after jsonwebtoken 11 + aws_lc_rs — two of the three cargo-audit ignores lifted
  as vacuous (rsa/crypto-bigint left the graph; 0459/sqlx-cap remains).
- **i18n sweep + the studio bottom panel rework** (three rounds: real feeds instead of stubs, a
  resizable sash, and the "+" picker that pins ANY catalog panel as a bottom tab).

**What remains open — the debt QUEUE (bugs and real tech debt first; test/evidence work is
parked in its own tier and is deliberately NOT in this ranking):**

**Tier 1 — bugs, in fix order (all three re-verified live on 2026-11-28):**

1. ~~DEFERRED 043 — manual entity edits never reach Neo4j~~ — **ADDRESSED, not a bug.**
   The 2026-11-28 "re-verification" was wrong: it checked an emit call without checking
   FUNCTION SPANS — `emitEntityUpdatedTx` at attribute_handler.go:285 sits INSIDE
   `patchAttributeValue` (:85-302), landed 2026-06-12 (`22c4eaf50`) the better transactional-
   outbox way, with emit-assertion tests (`TestPatchAttributeValue_EmitsUserEntityUpdated`).
   DEFERRED row 043 discharged as ADDRESSED (`f8f7a2385`). LESSON recorded: a grep hit's
   enclosing function must be verified before declaring a site broken.
2. ~~DEFERRED 163 (3) — the spend guardrail is disarmed.~~ **ARMED 2026-12-01.** The owner
   chose **$50/month**; the daily window mirrors it (a day cannot outspend the month;
   tighter-window-wins is test-covered). Live-verified on the recreated container: reserve
   $51 → **HTTP 402 INSUFFICIENT_BUDGET**, reserve $0.01 → 200. Shipped in `infra/.env`
   (untracked) + `infra/.env.example` with the dated rationale. NUANCE recorded in DEFERRED:
   per-user `spend_guardrails` rows are seeded from the env default at first reserve — an env
   change alone does not re-arm existing users; the two stale $99M rows got a one-shot UPDATE.
   With this, **Tier 1 is EMPTY** — every bug from the 2026-11-28 ranking is fixed or
   discharged.
3. ~~DEFERRED 163 (4) — token capture missing for `text-embedding-bge-m3`.~~ **FIXED
   2026-11-30** (`767efc80a`): root cause = LM Studio answers `usage.prompt_tokens: 0` for
   `/v1/embeddings` (live-verified LE-059b) — the capture chain was already faithful (8262/8262
   embed rows carry nonzero tokens for providers that report). FIX: request-side cl100k count
   (`chunker.CountTokens`, the same encoder the chunking strategy uses) recorded with a
   `input_tokens_source` provenance label (`provider_reported` | `request_cl100k` |
   `unavailable`) — a request-side measurement is never mistaken for a provider fact; bonus:
   Ollama's real `prompt_eval_count` surfaced (the parser dropped it). Provider build/vet/test
   green (7 packages); image rebuilt and healthy.
4. ~~Nightly G2 latency finding~~ — **VERDICT: infrastructure, FIXED 2026-11-30** (`45a2b40f6`).
   The diagnosis (wave-1 agent, quantitative): the gate bypasses the app entirely — pgbench
   drives the PG directly — so no code can be in the measured path; the 0.50 ceiling was
   calibrated on this rig's slow-VHDX fsync floor (flattens the curve to ~0.13) while fast-NVMe
   runners measure the natural contention-dominated curve at ~0.77 (tmpfs sim reproduced the
   nightly failure exactly; server exec flat 0.018-0.033 ms across c=1..32 while client latency
   grew 13x). FIX: synchronous_commit=off in the benchmark sessions (storage-regime
   independence), ceiling 0.50 → 0.90 from the recalibrated dev baseline (0.7588 ± 0.0057).
   --live green on the dev rig; bite 1.5 still exits (non-vacuous); the conformance-ci dispatch
   run captures the CI-side baseline.

**Tier 2 — real tech debt with user-visible impact:**

5. ~~Neo4j L2 bridge timeout degrades grounding~~ — **FIXED 2026-11-30** (`f939b17ee`,
   conformance `6e13b586a`). Root cause: the passage→graph bridge looped ~46 singular reads
   (2 per candidate) inside the 0.3s L2 budget — the budget was never the problem, the query
   COUNT was. FIX: two batch operations — `resolve_entities_by_names` (one query for the whole
   name pool, archive/foreign-project exclusions preserved) and `find_relations_for_entities`
   (one UNWIND, per-anchor top-N) — cold bridge 18.7s → 55-64ms; canon grounding now completes
   INSIDE the budget. The batch reads are proven set-equal to the singular reads they replace
   by two new conformance rules on every adapter (the port-adoption gate derives its covered
   set from `store.<method>(` in that suite, so unproven batch methods were failing gates until
   the rules landed).
6. **mcp 2.x Phase-T1c** — modern-protocol `enable_task_results` setup was deliberately
   deferred in the migration; legacy clients keep the handle-in-content contract. Slices when
   task-based tooling is wanted.
7. ~~useJobsStream 401 terminal-idle~~ — **FIXED 2026-11-30** (`d4b810623`). A single 401 at
   mount (stale first token race) put the jobs SSE into terminal `idle` until remount and the
   feed read "не в сети" forever. FIX: a 401 earns exactly ONE retry (the flag resets on a
   successful open, so a later mid-session expiry earns its own); a second consecutive 401 is
   still terminal, keeping the logged-out hammering bounded at one extra request.

**Tier 3 — chores and blocked items (order matters less here):**

8. **x/net + advisory treadmill** — recurring Go sweep (three waves in two weeks is the
   measured cadence); the otel/url playbook applies each time.
9. **TS 7 ×6** (§5) — blocked on ts-jest/@nestjs/cli support; cms-frontend and poc pilot it.
10. **spec-16 editor retirement** (§2) — blocked on `D-STUDIO-MOBILE-SHELL`, a PO decision.
11. **Studio session smokes** (§2) + **T8/T17 e2e evidence** (§3) — all TEST/EVIDENCE work: parked by request, taken when the
    PO wants acceptance evidence. ~~CI-visual-goldens rebake~~ — **DONE 2026-12-01**: the
    backend-smoke job's real gates were found (CORS 5174/5176, RequireAuth, fail-closed session
    wipe, the screenshot's own 30s timeout) and fixed; goldens rebaked on the runner; the job is
    BLOCKING and green (46556361102). NEW PARKED (2026-11-30, found during the 043 discharge):
    glossary-service `TestSystemAttrDescriptions_SeedsDescriptionsAndRefreshesHash` is RED AT
    BASE — the Seed now ships 103 system_attributes with 100 descriptions pre-filled, so the
    test's "93 empty pre-migration" premise can never hold; what the test should pin now is a
    semantic decision.
12. **Upstream PRs** (#334 consolidated, #331, #332, #315, #318–#327) — not our debt to move;
    rebase waves on owner movement (upstream `main` frozen at 2026-09-13).

---

## 6b · Session close 2026-12-05 — visual pass, nightly S12, an embedded-chat bug

Scope: a browser pass through the author's main path (create book, import chapters,
glossary extraction, co-author chat) in the Russian UI, the nightly S12 NOTRUN, and
CI green on `03359a949` as the base. The findings and the deferred tail are recorded
under the same date in `docs/deferred/DEFERRED.md`.

**Landed:**

- **A data-corruption bug in the embedded co-author chat — found by the pass itself
  and fixed the same session.** Opening the panel inside a book selected the
  account's most recent session even when it belonged to another book, and the
  binding effect then re-tagged it. Auto-select is now refused inside a book and
  the binding skips sessions tagged with a different `book_id`; both are pinned by
  tests and were re-verified live on the rebuilt bundle.
- **The frontend image is buildable again, and CI now notices when it would not
  be.** A package.json bump on 2026-12-01 (`38fcc4c55`) left the lockfile behind,
  so the Dockerfile's `npm ci` refused every build for four days while all
  workflows stayed green. The lockfile is regenerated and a new blocking workflow,
  `lockfile-sync`, validates every standalone lockfile on each push.
- **Nightly S12 NOTRUN (2026-12-03): two root causes fixed.** The scale rig
  trusted the postgres image's transient init server; it now waits for a stable
  TCP-ready signal or declares NOTRUN with a reason. The W2 disk-read probe read
  the page cache's contrast as its verdict; it now measures its own memory cap,
  reports NOTRUN when the environment cannot show the contrast, and judges only the
  big-set-versus-small-set ratio.
- **Localization sweep on the tested path** — the import dialog, chapter titles
  from prose-first files, the glossary and entity-editor display layer, extraction
  and campaign strings, and the co-author chat (English leaks, three-form Russian
  plurals, UI-language timestamps) across 18 locales. All four i18n gates green.
- **Small fix:** chapter changes now invalidate the book query too, so a card's
  chapter count is current without a reload.

**Queue delta, against the tiers in §6a:**

- Tier 1 gained one bug and lost it the same day (the embedded-chat re-binding);
  it is EMPTY again.
- New open items are listed in DEFERRED under 2026-12-05: the Russian plural tail
  (246 of 278 count-keys), browser-locale formatting of dates and numbers (91
  call sites), the native file input in the New book dialog, Mac shortcut glyphs on
  every platform, and the "Tasks" naming collision in the sidebar.
- One more workflow to read in a red CI round: `lockfile-sync` is blocking.

**Lessons worth keeping — each cost time this session:**

- `npm ci --dry-run` is not dry under npm 9.2.0: it removes an existing
  node_modules before validating the lockfile. Nine directories were emptied on the
  dev machine and restored with `npm ci`; the CI guard therefore runs on a copy.
- The served bundle was a week old while every workflow was green. "CI is green"
  says nothing about an artifact no workflow builds — verify a shipped frontend
  change by a new literal in the served bundle, never by a build's exit code alone.
- The first locale batch of this session would have been a red push: 41 plural keys
  existed in `en` and nowhere else, which `scripts/i18n-completeness-gate.py`
  refuses. Run the four i18n gates after every locale batch, not only vitest.
- A local `tsc` that reports "two instances of @types/react" in untouched files is
  a stale workspace, not a code error — the Docker build's `tsc --noEmit` passed
  with 0 errors on the same tree.

---

## 6c · Session close 2026-12-08 — every language, every number

Scope: the four items the 2026-12-07 pass measured and left open — Arabic's six
plural categories, English's "1 chapters" on ~93 keys, numbers assembled as
strings (compact counts, bare decimals), and the strings that show several numbers
and inflect none of them. Findings and the deferred tail are recorded under the
same date in `docs/deferred/DEFERRED.md`.

**Landed:**

- **One line of English now inflects every number in it.** i18next nesting
  (`$t(common:plural.of_chapters, {'count': {{total}}})`) resolves a counted
  phrase from a shared key with the count passed through, and i18next picks the
  form by the target language's own CLDR rule. `en/common.json` gained a
  `plural` section — 49 shared counted noun phrases with a base, a `_one`, and a
  written role naming the sentence slot each serves — and 65 strings across 24
  namespaces became templates over them; 142 count-keys gained an `en` `_one`.
- **All 17 other locales authored and imported.** 21 authoring tasks (Arabic split
  five ways), each with the exact header list, English sources, the locale's own
  strings as terminology references, and per-language rules (the real
  `Intl.PluralRules` output, case choice for Russian's preposition-governed
  phrases, the Arabic dual/tanween bands). Everything entered through the new
  `scripts/i18n_translate.py --import` — the translator's verifier and layout,
  extended to several languages per batch and to plain `en` keys beside plural
  forms; one bad string refuses the whole batch. The collector verifies
  placeholders, nested-reference identity and target-script presence first.
- **The gate reads references.** `i18n-key-resolution-gate.py` now walks every
  `$t(...)` inside every en string: the key must resolve, and a `count` passed to
  a key without `{{count}}` is a finding. `i18n-ui-locale-gate.py` verifies a
  category form against en's own form of that category when en has one.
- **Compact numbers and file sizes follow the language.** `formatCompact`
  (`Intl` compact: "2,7 млн" where "2.7M" stood), `formatFileSize` (four copied
  byte formatters collapsed), and 33 display `toFixed` sites moved to
  `formatDecimal`. CSV export stays machine-formatted by rule.
- Verification: all five i18n gates green (placeholder parity over 162,231
  strings; 329 count-keys carrying forms per category in `ru` and `ar`; 87 nested
  references resolving); the frontend suite 6850 green; `tsc --noEmit` 0 errors;
  the live Russian interface renders the knowledge project card as
  "2484 сущности · 208 фактов · 111 событий · 681 фрагмент" and "871 сущность ·
  8564 факта · 1628 событий · 6800 фрагментов", usage as "2,7 млн / 698,2 тыс. /
  163 вызова".

**Queue delta:**

- The four 2026-12-07 deferred items above are empty.
- New open items in DEFERRED under 2026-12-08: the authoring pass's terminology
  decisions (~30 concepts per locale, forced where a locale was inconsistent)
  want a native read; the unchanged tail (model-backed pass never run on a model,
  en source oddities, non-re-rendering formatters, `Ctrl+` on Mac,
  English-built labels) plus one new en wart — a few templates show a number
  twice where the ratio and the phrase share it.

**Lessons worth keeping — each cost time this session:**

- Generate a syntax shape once, then READ it rendered before mass-producing it.
  The spec generator emitted `$t(key, {'count': {{var}})` — one `}` short of the
  closing brace of the options object — and 66 en templates plus 17 locales'
  copies inherited it; i18next silently degraded to the plural phrase with an
  unresolved `{{count}}`, five gates green over it. The proof that caught it was
  a page, not a probe: the same string rendered correctly whenever it was typed
  by hand (with the brace) and wrongly whenever it came from the spec.
- `/tmp` on tmpfs is RAM: a runaway log (a `tail -n file >> file` self-appender
  grew to 33 GB) filled it to 100%, and every concurrent writer — the locale
  authoring agents — stalled mid-write with empty files. Long job scripts must
  never append a file to itself, and a wall of agent stalls means "check the
  disk", not "the agents are slow".
- Batch-name globs must come from the batch writer, not be guessed: two import
  waves raced each other because a retry was launched while the first still ran,
  and one glob pattern (`batch-*-tr.json`) missed the file the collector wrote
  (`batch-tr-all.json`). One sequential loop with the path parsed from the
  writer's own output replaced both.

---

## 6c · Session close 2026-12-07 — numbers in the interface language

Scope: the two items the 2026-12-05 pass left open about numbers — 246 Russian
count-keys without their plural forms and 91 formatting calls bound to the browser's
locale — plus the three small debts beside them. The findings and the deferred tail
are recorded under the same date in `docs/deferred/DEFERRED.md`.

**Landed:**

- **Russian plural forms: all 280 count-keys, 840 forms.** 771 were missing; before,
  one key of 280 was complete. The forms were authored by review and imported through
  `scripts/i18n_translate.py --plural-import`, the translator's own verifier and
  layout.
- **A plural-aware translator and a gate.** One table (`scripts/i18n_plurals.py`)
  says which categories a language has; the translator plans, prompts, verifies and
  places a form per category; `scripts/i18n-ui-locale-gate.py` refuses a count-key
  without its forms and a formatting call with no locale. The gate found the 14
  calls a codemod for the other 95 had missed, then four more that named a locale in
  the source. The rule is ML-8 in the multilingual
  standard, wired in CI, in the pre-commit hook and in the mutation harness.
- **Every date, time and number follows the interface language** — 113 call sites
  through `frontend/src/i18n/uiLocale.ts`, with cached per-language formatters
  replacing five module-scope constants, and eighteen money strings through
  `frontend/src/lib/formatMoney.ts` instead of `` `$${n.toFixed(2)}` ``.
- **Three small debts:** the New book dialog's file field is a styled button; the
  Mac shortcut glyphs resolve to `Ctrl+` / `Alt+` / `Shift+` off Apple platforms;
  RU campaigns are named "campaigns" again, so the sidebar has one "Tasks".
- Frontend: the whole suite green, the Docker build's `tsc --noEmit` at 0 errors,
  all four i18n gates green.

**Queue delta, against the tiers in §6a:**

- The 2026-12-05 tail about numbers is empty.
- New open items are in DEFERRED under 2026-12-07: Arabic plural forms (six
  categories, none present), English singular-blind on about 93 count-keys ("1
  chapters") and the other 16 locales with it, the model-backed plural pass not yet
  run on a real model, English labels built inside the trash query cache, numbers
  built as strings (compact counts, bare decimals), and eighty strings that show
  several numbers and inflect none.

**Lessons worth keeping — each cost time this session:**

- A key that is present and non-empty in every locale can still be wrong for most of
  the counts it is shown with. Presence gates cannot see grammar; the only check
  that bites compares a locale to its own plural rule.
- A codemod finds the pattern it was shown. The first sweep replaced 95 empty-argument
  calls and left 14 that passed `undefined` or built a formatter at module scope. The
  gate — written before the second sweep, not after — is what found them.
- Registering an i18next post-processor is not running it: `.use()` alone left every
  `⌘` in place. The test that proves the rewrite failed on its first run, which is
  that test doing its job.
- A formatting helper must not import the i18n bootstrap. The first `uiLocale()` did,
  and eight suites that mock `react-i18next` in part could not import any component
  that formats a number.
- The live page shows what no static rule can. One look at the Russian interface found
  English month names in a chart, an ungrouped dollar amount beside a grouped token
  count, and a counts line that reads "1 entities" — three classes the gates had just
  certified as clean, in shapes no rule over `toLocale` can reach.

---

## 6 · House rules

- New dated plans in this folder need a `Reconciles:` line (enforced by
  `scripts/phase0-reconcile-gate.py` for files dated ≥ 2026-08-06).
- Added lines must be ENGLISH (`scripts/doc-language-gate.py`, added-lines-only).
- `stale-deferral-gate` / `discharged-deferral-gate` parse `docs/plans/*.md` for deferral
  registries — do not edit registered blocks without running them.
- Decision records (adjudication, FINAL-REPORTs) are evidence: append a dated note, never
  rewrite their lines.
