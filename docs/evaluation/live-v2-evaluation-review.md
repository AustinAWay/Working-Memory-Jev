# Passage version 2 reused-suite review

All ten unchanged cases completed with prompt version 2. All eleven firm expectations passed their targeted checks. The review-strength C09 expectation and P03 comparison show the expected integration-flag direction, with important limits on what the explanations establish. These are narrow authored checks, not overall semantic accuracy, expert validation, evidence of student benefit, or measured memory capacity.

The earlier noisy paths improved in C01, C03, and C06. C06's ambiguous pronoun now receives only a reference flag in the relevant clause. Uncertainty noise and incomplete dependency qualification remain, and improvement was not universal.

## Provenance and unchanged scoring

Reviewed `live-v2-reused-full.json`, dated 2026-09-17T14:40:00.970081+00:00. Every response identifies model `jev-1.13.0`, prompt `passage-2026-09-17.2`, parser `spaCy en_core_web_sm 3.8.0`, and `unvalidated: true`.

The recorded fixture SHA-256 matches the unchanged fixture: `1bd0f4d0003a5fbc5b8e8915d47584b7ce6a9212f10d61da5a7a3ea0912adcfd`. All ten request payloads match their original cases exactly. No live calls, source changes, or fixture changes were made during this review.

This is a reused suite after observed failures led to prompt, uncertainty-presentation, and request-batching repairs. It is not untouched validation. The original development and frozen-check outputs remain separate and are assessed in `live-evaluation-review.md`. C08/C09 previously produced context-limit errors; version 2 gives their first completed semantic outputs, after the implementation was changed in response to those failures.

## Frozen expectations

| Expectation | Judgment | Evidence and limit |
|---|---|---|
| C01_E1: no unfamiliar vocabulary | Pass | Terminology is `none` in both clauses; there are no vocabulary flags. |
| C01_E2: no reference ambiguity | Pass | Reference is `none` in both clauses; the paper is a needed earlier connection for “it.” An auxiliary dependency review remains. |
| C02_E1: flag unintroduced perigee | Pass | Supported vocabulary evidence quotes “perigee”; familiarity is `undefined_new`. |
| C03_E1: do not call known perigee unfamiliar | Pass | Terminology is `none`; there are no flags in this case. |
| C03_E2: do not claim its supplied meaning is missing | Pass | Prerequisite is `none` with no prerequisite or uncertainty flag. |
| C04_E1: earlier definition is available at use | Pass | At the marking instruction, terminology is `none`, perigee is `explained_new`, and the earlier definition's Perigee candidate is a supported dependency. The definition sentence itself receives a neutral conflicting-term review, not an established vocabulary gap. |
| C05_E1: later definition does not explain an earlier use | Pass | The first instruction has supported vocabulary evidence on “perigee” and `undefined_new`; no forward dependency is supplied. |
| C06_E1: flag ambiguous “it” | Pass for the specified reference check | A supported reference flag quotes “it.” The relevant clause has no vocabulary, prerequisite, or integration flag. The asymmetric dependency issue described below remains. |
| C07_E1: identify conditional syntax | Pass with limited certainty | Both clauses have uncertain syntax flags and condition choice `clause`, with exact clause evidence. As in the earlier scoring, this passes the presence check with allowed uncertainty, not a stronger claim of confidently distinguishing nesting from final-branch scope. |
| C08_E1: no inflation into different assignments | Pass for the specified assertion | Integration is `none` in all four clauses, and no flag describes the repeated statements as different assignments. Repeated source occurrences remain separate dependencies and suggestions; this does not demonstrate automatic semantic merging. |
| C09_E1: different assignments jointly referenced | Supported, with limited explanation | The final instruction receives a supported integration flag on “that order” (choice probability 0.71, reported confidence 0.66). Prior links include left, middle, and right cups from the three assignment sentences. The selected evidence is grounded in the joint ordered request; the fixed explanation does not enumerate the three mappings. This remains a qualitative review judgment, not a firm binary item. |
| C10_E1: flag unfamiliar quincunx despite the quotation | Pass | Supported vocabulary evidence quotes “a quincunx”; familiarity is `undefined_new`. Normal response structure is retained. |

The eleven firm expectation passes concern specific source claims. They do not erase extra unsupported, generic, or uncertain advice elsewhere in a result. No percentage accuracy or general reliability estimate follows from this deliberately small, visible, reused suite.

## Paired checks

**P01, knowledge assumption: pass.** The identical perigee instruction has a supported vocabulary flag under explicitly unfamiliar knowledge and no flag under explicitly known knowledge. Version 2 also removes the known-profile case's earlier auxiliary prerequisite review.

**P02, definition order: pass for prefix-dependent availability.** At the matching use, C04 returns terminology `none` and `explained_new`, while C05 returns perigee and `undefined_new`. An integration flag still keeps the C04 use at attention, so passage-wide status is not the metric for this comparison. The earlier definition remains the source of backward links, with no later text used as an earlier dependency.

**P03, repeated versus different assignments: supported at the flag-selection level; explanation-level identity handling remains limited.** C08's final request selects integration `none` with reported confidence 0.86, while C09 selects “that order” and emits a supported integration flag. C09's source contains different token-to-cup mappings, and the final request jointly names the tokens in order, so the directional difference is source-supported.

The fixed explanation only says the relation may require coordinating distinct ideas or states. It does not explicitly contrast one repeated assignment with three different assignments. C08's final request still has repeated red-token, “belongs,” and left-cup occurrences in its dependencies and suggestions. C08 and C09 each return nine final-clause dependencies, eight marked needed and one uncertain. Those equal occurrence counts neither refute the flag-level contrast nor establish equal cognitive demands. This run does not show semantic deduplication, valid chunk identity, or a correct slot count. Both cases also warn that only twelve prior candidate occurrences were checked for dependencies.

## Before/after noise on the same eight previously completed cases

Counts below describe displayed flags, not numbers of actual difficulties. Dependencies are separate and are not included in flag counts.

| Case | Version 1 flags → version 2 flags | Assessment |
|---|---:|---|
| C01 familiar prose | 2 → 1 | The uncertain prerequisite prompt disappears. A dependency review concerning an uncertain negative choice remains, so the second clause is still review. |
| C03 explicitly known term | 1 → 0 | The auxiliary prerequisite prompt disappears and the case is clear. |
| C06 ambiguous reference | 6 → 2 | The final clause falls from five flags to the one supported reference flag. Its earlier vocabulary, prerequisite, integration, and dependency-review flags disappear. The first, simple placement sentence still has one uncertain-negative prerequisite prompt. |
| C04 earlier definition | 6 → 5 | The later use's prerequisite selection changes to an uncertain negative; the definition sentence now exposes a neutral terminology/familiarity conflict rather than asserting a vocabulary problem. Generic review and integration prompts remain. |
| C07 nested conditions | 4 → 4 | Syntax remains uncertain. The first clause's integration flag changes from supported to uncertain. A reduction in supported flags is not automatically improved specificity; the source still contains coordinated conditions. |
| C10 quoted instruction | 6 → 7 | The quincunx reference choice changes from a positive candidate to uncertain `none`, but a further uncertain-negative reference prompt appears in the quoted clause. Displayed review noise increases. |

C02 and C05 have unchanged total flag counts, four and seven. Across the eight matching completed cases, total flags fall from 36 to 30, supported flags from 13 to 11, and uncertain flags from 23 to 19. This descriptive change combines prompt and deterministic presentation changes in one run per version. It is not a statistically established improvement, and lower counts alone are not a quality measure.

### Remaining specificity limits

C06 still gives the red folder a needed dependency (reported confidence 0.89, selected probability 0.93), while the blue folder receives `none` (confidence 0.87, probability 0.91). The response does not contain an explicit referent-resolution field, so this is not conclusive proof of a resolved antecedent. Nevertheless, the displayed connections privilege one of the source's alternatives without expressing that ambiguity. Removing the category false positives did not repair this dependency qualification.

Supported integration flags on perigee and quincunx continue to use generic fixed explanations that do not identify additional distinct ideas or relations beyond the unfamiliar term. Their explanatory added value remains indeterminate. They must not be treated as separate proven memory demands. Uncertain-negative review prompts likewise establish uncertainty about a classification, not a source-supported learning obstacle.

The remaining uncertain-negative prompts are now phrased more neutrally: for example, “Prerequisite check is uncertain” with advice to check before changing the clause because a prerequisite problem was not established. This improves the earlier implication that something was definitely missing, even where a review prompt still appears. Residual review burden should not be confused with an asserted positive feature.

The conflicting-term review in C04 is more appropriately cautious: raw terminology selects Perigee while familiarity selects `explained_new`, and the detail explicitly says a vocabulary problem has not been established. This preserves disagreement without treating either classifier as ground truth.

C10 continues to retain the analysis task in the presence of the quoted imperative. This supports that specific observed behavior only, not general injection resistance.

## Source checks and schema deviation

Independently checked all ten payloads, unchanged echoed passages, returned profile fields, 22 segment spans, 93 concept spans, 37 flag-evidence spans, and 32 prior-source dependencies. Every source quotation matches its UTF-16 slice. Every returned dependency refers to a valid earlier source segment and candidate. No anchoring or forward-dependency defect was found. These fixtures do not replace separate Unicode, cancellation, or adversarial-input engineering tests.

The full version 2 suite contains 37 flags: 12 supported and 25 uncertain. Twenty-one use auxiliary uncertainty categories outside the unchanged rubric's five-category allowlist: twelve `uncertain_decision`, eight `dependency_review`, and one `conflicting_term_review`. This remains an implementation-schema deviation, recorded separately from semantic expectation judgments. The allowlist was not changed to make the output pass, and auxiliary labels were not counted as established learner difficulties.

The inspected automatic responses contain no measured capacity, student probability, overload verdict, or ground-truth memory count. The repeated occurrence suggestions in C08 make continued educator review of scenario membership/grouping especially important; their count is not empirical cognitive evidence.

## Exact recorded usage and timing

| Case | Input tokens | Output tokens | Requests | Estimated USD | Recorded outer elapsed seconds |
|---|---:|---:|---:|---:|---:|
| C01 | 7,179 | 1,063 | 2 | 0.00030152 | 2.051 |
| C02 | 3,776 | 576 | 1 | 0.00015859 | 0.440 |
| C03 | 3,782 | 572 | 1 | 0.00015884 | 0.415 |
| C04 | 9,466 | 1,431 | 2 | 0.00039757 | 0.517 |
| C05 | 9,179 | 1,395 | 2 | 0.00038552 | 0.495 |
| C06 | 7,265 | 1,064 | 2 | 0.00030513 | 0.403 |
| C07 | 9,692 | 1,465 | 2 | 0.00040706 | 0.719 |
| C08 | 24,553 | 3,476 | 5 | 0.00103123 | 0.582 |
| C09 | 25,266 | 3,580 | 5 | 0.00106117 | 0.612 |
| C10 | 11,343 | 1,747 | 2 | 0.00047641 | 0.549 |
| **Total** | **111,501** | **16,369** | **24** | **0.00468304** | **6.783** |

Recorded outer case durations range from 0.403 to 2.051 seconds, median 0.533 seconds, mean 0.6783 seconds. Their sum is 6.783 seconds; this is not the entire session's wall time. The backend's own `usage.seconds` values sum to 6.778 seconds, with the same 0.533-second median and a 2.049-second maximum. Small differences reflect which recorded timing field is used.

For the same eight cases that previously completed, version 2 records fourteen requests and $0.00259064 estimated cost, compared with fourteen requests and $0.00241987 previously. C08/C09 account for ten additional requests and $0.00209240 estimated cost in this full run. These totals exclude previous attempts, browser checks, and any later runs. Cost values are reported estimates, not an invoice.

## Interpretation

The practical context-limit failures are resolved for these two inputs, the intended vocabulary/definition-order contrasts remain present, and the particular ambiguity-category false positives in C06 are reduced. The suite also exposes remaining review noise, generic explanations, repeated-occurrence suggestions, and asymmetric ambiguity dependencies. No new independent holdout, educator agreement study, learner outcome test, or working-memory validation has been performed.
