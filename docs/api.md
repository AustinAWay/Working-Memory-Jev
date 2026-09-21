# Local API reference

Base URL: `http://127.0.0.1:8765`. The API is intended for the local application, not public hosting. It has no browser credential field and no remote-user authentication system. API documentation routes such as `/docs` and `/openapi.json` are disabled.

The server alone supplies its configured TypeSafe credential when calling Jev. Do not add it to request examples, client JavaScript, query strings, or exports.

## Health

```http
GET /api/health
```

Example successful response:

```json
{
  "app": "passage",
  "status": "ok",
  "key_configured": true,
  "parser_ready": true,
  "model": "jev-1.13.0"
}
```

This endpoint makes no Jev request. `key_configured` means a nonblank credential is present, not that the provider accepted it or billing is enabled. `parser_ready` checks that the English model package is installed; an analysis still has to load it successfully.

## Analyze a passage

```http
POST /api/analyze
Content-Type: application/json
```

```json
{
  "passage": "If the light is green, open the gate.",
  "goal": "Follow the condition before opening the gate.",
  "known_concepts": "lights, colors, gates, opening and closing",
  "presentation": "visible",
  "reading_grade": 6,
  "capacity": 4
}
```

| Field | Type / default | Constraint |
|---|---|---|
| `passage` | Required string | Nonblank; at most 6,000 UTF-16 code units; no control characters except tab/newline/carriage return |
| `goal` | String, `""` | At most 1,000 Python string characters |
| `known_concepts` | String, `""` | At most 1,500 Python string characters |
| `presentation` | String, `"visible"` | Exactly `visible` or `spoken` |
| `reading_grade` | Integer, `6` | 1–12 inclusive |
| `capacity` | Integer, `4` | 1–5 inclusive |

Unknown fields and type coercion are rejected: `"6"`, `true`, and `6.5` are not valid grades. The HTTP model also applies a 6,000-character string limit; extraction enforces the stricter UTF-16 length where supplementary Unicode characters are present. Total request body size is at most 40,000 bytes. Empty learner notes are allowed but produce review/coverage warnings.

The capacity is the educator's comparison budget. It is not a measured property of the learner and is not included in Jev's semantic prompt profile. The browser can change the comparison budget after an analysis without another provider call.

A local command-line request can read an ordinary JSON payload file:

```sh
curl --fail-with-body http://127.0.0.1:8765/api/analyze \
  -H 'Content-Type: application/json' \
  --data-binary @example-request.json
```

Run the server with its key configured first. The payload file contains passage/context only. An analysis causes real upstream requests and may incur provider charges; one click can involve many separately batched decisions.

## Successful response

HTTP 200 contains the full analysis, even when some decisions remain explicitly unavailable. A successful transport status does not mean every semantic judgment is supported or every primary count is available.

Top-level contract:

| Field | Meaning |
|---|---|
| `id` | Generated analysis UUID |
| `passage` | Exact submitted text |
| `profile` | Goal, prior knowledge, presentation, and reading grade; no API key or capacity |
| `sentences` | Exact sentence spans and their ordered reading-step IDs |
| `segments` | Clause-like reading steps, decisions, primary groups, source connections, relationship audit, and trace |
| `concepts` | Parser-proposed source occurrences with IDs, labels, spans, kind, grammar hints, and familiarity |
| `usage` | Actual adapter request count, invalid-response retries, samples per question and their agreement, reported tokens, estimated input cost, and elapsed seconds |
| `warnings` | Human-readable coverage, uncertainty, and reporting limits |
| `meta` | Provider model, prompt revision, parser version, unvalidated flag, and coverage/unavailable-decision metadata |

This example is an **abridged shape illustration**, not a complete response or importable fixture. Sentence, segment, concept, judgment, and usage values are intentionally omitted; do not substitute empty arrays for the actual service data:

```json
{
  "id": "analysis-uuid",
  "passage": "If the light is green, open the gate.",
  "profile": {
    "goal": "Follow the condition before opening the gate.",
    "known_concepts": "lights, colors, gates, opening and closing",
    "presentation": "visible",
    "reading_grade": 6
  },
  "meta": {
    "model": "jev-1.13.0",
    "prompt_version": "passage-2026-09-17.14",
    "parser": "spaCy en_core_web_sm 3.8.0",
    "unvalidated": true
  }
}
```

### Reading steps and source records

Each segment contains `id`, `index`, `sentence_id`, `text`, `start`, `end`, `status`, `concept_ids`, `suggested_unit_ids`, `suggested_units`, `memory`, `flags`, `dependencies`, and `judgments`. Current responses also contain `semantic_connections`, `relational_memory`, and `reading_trace`; corrected steps can include `relational_review_history`.

- `status` is `clear`, `review`, or `attention`, derived from instructional/review evidence. It is not a measured overload verdict.
- `suggested_units` are the primary active groups. Each group carries its source occurrence IDs.
- `memory` uses `active-groups-v1`, with decisions, `assessable`, `uncertain`, and notes.
- `semantic_connections` uses `semantic-connections-v1`, with nominated pairs, decisions, and accepted confirmed edges. An edge has exact source endpoint IDs and independent proof references.
- `relational_memory` uses `relational-memory-v1`, with proposals, role decisions, extra units, `assessable`, `uncertain`, notes, and `confirmation_required: true` in current responses. Each unit carries `accepted`; only accepted units enter the count, and a unit whose `separate` decision failed the support gate has `accepted: false` plus a `reason` string.
- `reading_trace` uses `reading-trace-v1` with `timing: "estimated-step"`. Its groups and transitions are audit evidence, not real-time measurements of word processing.

All public source spans are zero-based, half-open **UTF-16 code-unit** offsets into `passage`. This is the unit used by JavaScript strings, not UTF-8 bytes or Python Unicode-code-point indexes. The original substring must exactly equal the supplied source text or label. Earlier evidence must precede or fall within the current reading point; future source evidence is invalid.

### Decisions and unavailable answers

A validated Jev decision has this shape. The option names below are illustrative; each actual question defines its exact allowed choices:

```json
{
  "type": "choice",
  "choice": "confirmed",
  "confidence": 0.8,
  "probabilities": {
    "confirmed": 0.8,
    "contradicted": 0.1,
    "unknown": 0.1
  }
}
```

The adapter may instead create an explicit local absence record after bounded recovery:

```json
{
  "type": "unavailable",
  "choice": "unknown",
  "confidence": 0,
  "probabilities": {},
  "reason": "answer_keys"
}
```

This second object is not a provider probability estimate. Allowed absence reasons are `answer_keys`, `answer_type`, `choice_invalid`, `probability_keys`, `probability_value`, `probability_sum`, `choice_not_maximal`, and `confidence_invalid`. The count of these records must match `meta.unavailable_decision_count` when that field is present.

### Scores and confidence are derived in the browser

The response does **not** directly contain an average, peak, percentage confidence, or a definitive overload answer. The current scoring method in `web/src/lib/load-estimates.js` is `relational-provisional-counts-v2`: usable primary groups plus accepted extra relationship units, equal reading-step weighting, and explicit provisional/partial status.

An unresolved `relational_memory.assessable` or strict `reading_trace.assessable` must not erase a valid primary estimate. Missing primary `memory.assessable` does prevent an automatic count. Unknown relationships are never inserted as guessed extra units. See [architecture](architecture.md#current-scores-provisional-estimates-survive-an-incomplete-audit).

JSON exports add `overview`, `educator_assumptions`, the score-method version, scenario edits, and selected capacity around the original `analysis`. These exports are produced locally by `web/src/lib/export.js`; they are not another API endpoint.

### Usage

`usage.request_count` counts adapter POST attempts, including retries and every self-consistency sample. `invalid_response_retries` counts retries triggered by invalid or missing decisions. `samples_per_question` is the number of times each batch was sent (`PASSAGE_JEV_SAMPLES`, default 2, range 1 to 5); per-option probabilities are averaged over the valid samples, the choice is the argmax of the mean, and confidence is recomputed from the mean with the provider's formula. `sample_agreement` is the mean over questions of the fraction of valid samples whose own choice matched the aggregated choice; it is `null` when only one sample is taken. Token fields are sums over all samples only when the provider reports trustworthy complete usage; otherwise they are `null`, not zero. The cost field is an estimate from input-token usage and a price constant, not a provider invoice or proof of free access. Its price needs periodic verification against provider documentation. `seconds` measures the local analysis duration.

## Errors

All application errors use a sanitized shape:

```json
{
  "error": {
    "code": "missing_key",
    "message": "The Jev API key is not configured. Add it to the local configuration and restart Passage."
  }
}
```

| HTTP | Representative code(s) | Meaning |
|---|---|---|
| 400 | `invalid_host` | Host is not localhost/loopback |
| 403 | `invalid_origin` | Mutating browser request came from another origin |
| 413 | `too_large` | Request body exceeds 40,000 bytes |
| 415 | `content_type` | JSON content type is missing or wrong |
| 422 | `invalid_input`, `invalid_unicode`, `coverage_limit`, `profile_limit`, `context_limit` | Input or conservative provider-context limit failed |
| 499 | `cancelled` | Client disconnected; normally the disconnected client sees no response |
| 500 | `analysis_failed` | Unexpected local error, with internal details suppressed |
| 502 | `upstream_auth`, `upstream_connection`, `upstream_error`, `upstream_invalid_response` | Provider authentication, connection, response, or contract failure |
| 503 | `missing_key`, `missing_parser`, `busy`, `upstream_busy` | Local readiness/concurrency issue or provider overload/rate limit |
| 504 | `upstream_timeout`, `analysis_timeout`, `timeout` | Per-call, whole-analysis, or HTTP-wrapper deadline |

The initial primary batch plan is preflighted before the Jev client opens. Later semantic phases depend on earlier answers, so a later `context_limit` can occur after earlier provider requests have already happened. Error text does not constitute billing information. There is no automatic fallback to a fake score, another provider, or a parser-only result.

## Cancellation, concurrency, and origin rules

The API is one non-streaming response per analysis. There is no job ID/poll endpoint, websocket, or separate cancel endpoint. The frontend uses `AbortController`; the server watches disconnects, cancels outstanding tasks, closes the provider client, and releases the local analysis slot. Cancellation cannot undo a request the provider has already processed.

Two analyses may run at once, sharing four upstream in-flight calls; the `PASSAGE_JEV_SAMPLES` copies of one batch run concurrently within that limit. A provider call allows 20 seconds. The analysis budget is 300 seconds and the HTTP wrapper is 305 seconds. Invalid-response and selected short rate-limit retries share a two-attempt budget per sample of each batch; a hard error in any sample fails the analysis.

Use the same browser origin as the server, including host and port. A mutating request with an `Origin` header must exactly match the request origin. Command-line requests without `Origin` are accepted on the loopback server. Responses use `Cache-Control: no-store`; the browser policy restricts scripts and connections to the local origin.
