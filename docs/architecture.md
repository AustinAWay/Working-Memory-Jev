# Architecture and analysis semantics

Passage is a local React application backed by FastAPI, spaCy, and the real Jev choice API. It proposes source-linked representations of instructional text. It does not measure a student's working-memory capacity or predict a calibrated probability of overload.

For installation, see the [README](../README.md). For request fields, limits, and failure behavior, see the [local API reference](api.md).

## Data flow

```mermaid
flowchart TD
    A[Passage and learner context] --> B[Local FastAPI input validation]
    B --> C[spaCy sentences, clauses, and exact source occurrences]
    C --> D[Jev familiarity, instructional features, active grouping, coordination]
    D --> E[Primary active groups]
    D --> F[Candidate semantic pairs]
    F --> G[Jev relationship classification]
    G --> H[Separate Jev source confirmation]
    E --> I[Jev relationship accounting]
    H --> I
    I --> J[Coverage after initial accounting]
    J --> K[Independent accounting checks]
    K --> L{Unresolved accounting?}
    L -->|Yes| M[One correction pass, coverage, and renewed checks]
    L -->|No| N[Validated local response]
    M --> N
    N --> O[Browser source and contract validation]
    O --> P[Primary groups plus accepted extra relationship units]
    P --> Q[Average, peak, sentence map, editable scenarios, export]
```

The browser calls only the local `/api` routes. `backend/jev.py` sends server-side requests to `https://api.typesafe.ai/v1/systemone` using model `jev-1.13.0`. The credential is read by the server and is never a browser field or response field. Redirects and environment-proxy inheritance are disabled in the Jev adapter.

## Source extraction is a proposal, not a count

`backend/extraction.py` uses `en_core_web_sm` to find English sentences, clause-like reading steps, noun phrases, predicates, and standalone values or attributes. Measurements and identifiers are kept with their associated source phrases where the parser supports this. Parser grammar hints can nominate a relationship; they cannot establish one.

Each candidate is an **occurrence**, with its own ID and original-text span. Two occurrences of “dissolved particles” need not name the same set. Repeated `is` or `has` tokens need not name the same event. All public offsets are half-open UTF-16 code-unit ranges, matching JavaScript `passage.slice(start, end)`; private extraction offsets use Python string indexes.

A reading step describes the information needed **during** interpretation or execution of that clause, before its inputs can be released. It is not a measured word-by-word occupancy trace. Candidate extraction and clause boundaries can be wrong, especially for ambiguous English, mathematics, code, and unsupported languages. Coverage warnings preserve these limits.

## Jev makes bounded choices

`backend/prompts.py` supplies the intact passage prefix available at the current step, the exact clause, selected earlier source occurrences, and the learner's reading grade, learning goal, prior knowledge, and presentation mode. Future clauses do not supply evidence for an earlier decision. The selected 1–5 slot budget is a comparison setting, not an instruction to make the model's output fit that budget.

The first phase asks about familiarity, vocabulary, prerequisites, references, conditions, integration, prior dependencies, active/background status, grouping, and distinct entity/value coordination. The prerequisite question treats learner notes as examples of established knowledge, not its boundary: ordinary vocabulary at or below the reading grade is never a missing prerequisite. The condition check is two decisions: a binary question asks whether the clause states or depends on a condition, and a separate localization question selects the candidate central to it; an unsupported localization keeps whole-clause evidence. A familiar word does not imply a learned relationship. A learned operation can combine several source phrases into a single proposed active group.

Every current candidate receives the applicable source decisions. Earlier candidate selection is bounded: at most 12 earlier occurrences, prioritizing same-sentence conditional context, phrase overlap, and recency. Grouping keeps current occurrences first, but the current clause's subject is also offered its most recent earlier occurrence (same lemma, or the most recent earlier subject for a pronoun) as an anchor, so a continuing subject can join its earlier mention instead of being judged background; the current mention then heads that representation and the earlier occurrence is expected to join it in turn. Grouping offers at most 24 earlier anchors; relationship accounting offers at most 32 groups and 24 earlier relationship proposals. Size fitting can reduce offered aliases or localization precision, with coverage notes. The full available prefix still informs the judgments. These bounds can miss a valid long-distance dependency or representation.

Question batches share their complete state and are split to fit the 96,000-byte request cap (live-verified on 2026-09-21: 96,470-byte and 247,008-byte batches answered identically to small batches). More than 100 candidates no longer causes an arbitrary occurrence-limit failure. A single question whose full required context does not fit is rejected rather than silently truncating the passage.

## Three different kinds of structure

| Structure | Purpose | What it does not establish |
|---|---|---|
| Primary active group | A proposed representation containing one or more lexical occurrences | That the group is one empirically measured cognitive chunk |
| Semantic connection | A direct, source-supported relation between two particular occurrences | That every line adds one slot |
| Extra relationship unit | A needed relationship judged not already represented by a primary group or earlier relationship unit | A universal psychological cost for relations |

Candidate pairs come from grouping choices, dependency neighbours (an occurrence with its parser head or grandparent), and prior-mention references. Arguments that share one head are also paired directly when that head is a bare copula ("the ball is round", "movement is toward the side"), is not itself a candidate, or is the clause a subordinate clause conditions or causes ("If pressure is equal, movement is ...", "As water enters, the pressure can increase"); a subordinate copula clause is represented by its complement. Without this, the copula becomes an endpoint and the real head-to-argument pair is never asked. At most five arguments per head are paired.

Semantic classification distinguishes same referent, predicate/participant, property, condition, comparison, and cause, plus `none` and `unknown`. A separate confirmation question checks a proposed positive relation against the source. Only supported, confirmed relations become visible edges. Group membership, shared wording, and parser syntax alone draw no line.

Relationship accounting then classifies each proposed binding as separate, represented by a named existing representation, background, or unknown. Whole-clause coverage is asked after the actual initial accounting, reducing the risk of adding the same relationship twice. Source evidence can support more than one relationship without assigning the same lexical occurrence to multiple primary groups.

Independent checks evaluate whether a proposed representation has the same complete binding, whether a background relationship is actually unnecessary during the current step, and whether an extra relationship duplicates something already counted. Unresolved accounting triggers at most one correction pass. Original decisions remain in `relational_review_history`; corrected claims must pass renewed checks. These checks use Jev again and are not an independent model or human validation.

## Current scores: provisional estimates survive an incomplete audit

The current frontend method is **`relational-provisional-counts-v2`**:

1. Count usable primary Jev groups plus accepted extra relationship units at each reading step. An extra unit is accepted only when the `separate` decision that proposed it passes the support gate (confidence at least 0.55, top probability at least 0.60, margin at least 0.15) and, where confirmation is required, its source check also passes. A weaker separate claim stays in `relational_memory.units` with `accepted: false` and a `reason` so it can be reviewed, and it is excluded from the count.
2. Keep this proposed count when supplementary relationship accounting is unresolved, label it provisional, and lower confidence. Unknown, rejected, or unaccepted relationships do not create counted units.
3. Keep the automatic count unavailable if primary grouping is missing, invalid, or unassessable. An unknown empty grouping is not zero.
4. Compute the whole-passage average with equal weight per reading step. If a primary step count is unavailable, the complete average is unavailable.
5. Compute the peak from available step counts. When some are missing, label it “Highest assessed,” not a complete passage peak.

An unresolved audit can change a count in either direction; a provisional count is not a proven lower bound. Sentence colors, counts, the reading map, current grouping edits, and exports share the same calculation. Grouping several units replaces their members in the top-level count. Educator confirmation records an assumption; it does not make it a measured fact.

**API integration detail:** `reading_trace.assessable` describes the backend's strict complete accounting. It can be `false` while `memory.assessable` is `true` and a usable provisional estimate exists. Do not use the trace flag as the sole score-availability gate. The current scoring implementation is `web/src/lib/scenarios.js` and `web/src/lib/load-estimates.js`; the backend response intentionally contains no final average or peak. See the [blank-score regression record](provisional-estimates.md).

## Confidence and visualization

Supported source choices currently require reported confidence ≥0.55, winning choice probability ≥0.60, and a lead over the runner-up ≥0.15. These are conservative engineering thresholds, not calibrated correctness probabilities.

Score confidence is categorical: Low, Moderate, or Unavailable. Missing context, uncertain judgments, limited coverage, unresolved accounting, and unreviewed groups lower it. There is no validated “85% chance this child needs three slots” output.

The frontend validates the original text, unique IDs, source spans, sentence membership, group membership, relation evidence, and confirmation requirements before rendering. SVG connection paths link verified source endpoints. Line count and slot count remain separate. Carry/release displays compare source identities and explicit reassessments; absence from a bounded prior pool is not proof of release. The frontend rebuilds the trace from the current scenario so educator edits affect the visualization and totals together.

## Reliability and trust boundaries

- A Jev answer must have the requested model, exact choice type and option keys, finite probabilities, a valid probability sum, a maximal selected choice, and valid confidence and usage fields.
- Probability sums tolerate the provider's two-decimal rounding envelope, capped at 0.03; raw values are retained. The adapter does not normalize malformed distributions into valid answers.
- Invalid answer siblings are isolated only inside a trustworthy response envelope. Valid siblings survive; unresolved answers are retried once with unchanged context, then explicitly marked unavailable. Invalid envelopes cannot supply trusted usage.
- Jev answers vary between identical requests, so each batch is sent `PASSAGE_JEV_SAMPLES` times (default 2, range 1 to 5) concurrently. Per-option probabilities are averaged over the valid samples, the choice is the argmax of the mean, and confidence is recomputed from the mean with the provider's `(n*max-1)/(n-1)` formula. A question is unavailable only when every sample left it unavailable. The reported `sample_agreement` is the mean fraction of samples that agreed with the aggregated choice.
- Each sample of a Jev call has a 20-second deadline and at most two transport/invalid-response attempts in total. A supported short rate-limit delay may consume the retry; arbitrary failures are not retried indefinitely. A hard error (auth, timeout, connection, busy after retry) in any sample fails the analysis.
- At most two analyses run locally, sharing at most four concurrent upstream calls. The analysis deadline is 300 seconds; the HTTP wrapper allows 305 seconds for cleanup. Client disconnects cancel outstanding work.
- Only the built index and `/assets` are served. Private configuration, source, and documentation are not static routes. Host and origin checks restrict browser access to the local application.

## What tests establish

Automated tests establish source fidelity, explicit missing-data behavior, valid contracts, bounded work, arithmetic consistency, cancellation, and regression protection. Live diagnostics reveal semantic mistakes and compare behavior across revisions. Neither supplies measured true memory demand for a student.

Known failures include conflating entity/value assignments, releasing a condition too early, missing relationships, and treating an existing relationship as extra. The [research review](relational-memory-research.md) explains why binding, chunking, prior knowledge, and active dependencies matter. The [evaluation history](relational-verification.md) records failures rather than erasing them. Restoring score availability did not establish psychological accuracy.
