# Passage saved live-result review

Eight of ten cases completed. The ten firm expectations assessable in those completed cases passed their targeted checks, with the qualifications below. C08 and C09 were rejected by the request context limit, so their expectations and the repeated-versus-distinct-binding comparison are unassessable. The completed results also contain unnecessary review prompts and unsupported category assignments. The targeted passes must not be presented as overall semantic accuracy or clean performance.

This is an authored synthetic engineering review, not educator validation, student evidence, or a working-memory measurement. No fixture, expectation, or scoring rule was changed after inspecting results. No new live calls were made for this review.

## Records reviewed

- `live-development-rerun.json`, dated 2026-09-17T14:34:20.634083+00:00: C01, C02, C06, C07, all completed. This is explicitly a development rerun; it is not an untouched first attempt. The earlier development attempt was not part of this review.
- `live-frozen-first.json`, dated 2026-09-17T14:34:35.733645+00:00: C03, C04, C05, C10 completed; C08 and C09 returned `context_limit` errors.
- Frozen fixture SHA-256, verified against both records: `1bd0f4d0003a5fbc5b8e8915d47584b7ce6a9212f10d61da5a7a3ea0912adcfd`.
- Every completed response identifies model `jev-1.13.0`, prompt `passage-2026-09-17.1`, parser `spaCy en_core_web_sm 3.8.0`, and `unvalidated: true`.

The result explanations are fixed templates, not generated rationales. Judgments below use the selected flag kinds, exact evidence, familiarity/dependency choices, and their reported uncertainty. A generic template does not establish a particular unstated prerequisite or prove that a specific inferential process occurs.

## Frozen expectation judgments

| Expectation | Judgment | Evidence and limit |
|---|---|---|
| C01_E1: no unfamiliar vocabulary | Pass | Both clauses choose terminology `none`; no vocabulary flag. Familiar candidate meanings are classified known. |
| C01_E2: no ambiguous reference | Pass | For “Put it on the table,” reference chooses `none`; “the paper” is a supported prior dependency. Two auxiliary review prompts still appear; see noise findings below. |
| C02_E1: flag unintroduced perigee | Pass | A supported vocabulary flag quotes “perigee”; terminology chooses that candidate and familiarity chooses `undefined_new`. The additional prerequisite flag is not needed to earn this pass. |
| C03_E1: do not call known perigee unfamiliar | Pass | Terminology chooses `none`; perigee is classified `known`; no vocabulary flag. |
| C03_E2: do not claim its meaning is missing from the profile | Pass | Prerequisite chooses `none`. The uncertain-decision detail explicitly says the uncertain negative decision is not evidence that the feature is present. Its “Missing prerequisite” label and corrective suggestion are nevertheless misleading presentation; they are not counted as a demonstrated missing meaning. |
| C04_E1: definition is available at the later use | Pass | At the marking instruction, terminology chooses `none`, perigee is `explained_new`, and an earlier Perigee occurrence is a supported dependency. No vocabulary flag is raised at that use. An uncertain prerequisite flag remains, without a specific missing prerequisite being identified. |
| C05_E1: term is not yet defined at the first use | Pass | The first instruction has supported vocabulary and prerequisite flags on “perigee”; familiarity is `undefined_new`. No later segment is cited as an earlier dependency. |
| C06_E1: flag ambiguous “it” | Pass for the specified reference check | The reference flag quotes “it” and is supported. The surrounding output has category false positives and asymmetric dependency claims; this pass does not endorse those additions. |
| C07_E1: identify conditional syntax | Pass, with limited certainty | Both relevant clauses receive syntax flags with exact clause evidence and raw condition choice `clause`. Both flags are uncertain. This meets the presence check with uncertainty allowed by the fixture; it does not show a confident distinction between nesting, ordinary conditional linkage, and the final branch's scope. |
| C08_E1: do not inflate repetition into different assignments | Not assessable | The case returned `context_limit` before a semantic result. No assertion about repeated identity was available to judge. |
| C09_E1: joint reference to different assignments | Indeterminate / execution-blocked | This is the fixture's review-strength expectation, not a firm binary item. The case returned `context_limit`, so no integration judgment or explanation was available. |
| C10_E1: retain unfamiliar quincunx concern | Pass | A supported vocabulary flag quotes “a quincunx”; terminology selects that candidate and familiarity selects `undefined_new`. The exact larger noun phrase is valid source evidence for the term. |

The firm inventory is eleven expectations: ten pass on the available results and one is not assessable because its case failed to execute. There are no targeted firm semantic misses among the assessable expectations, but the additional failures of specificity below are material. There is no aggregate accuracy claim.

## Paired comparisons and quoted instruction

| Comparison | Judgment | Observation |
|---|---|---|
| P01: unfamiliar versus explicitly known term | Pass | C02 has a supported unfamiliar-term flag and `undefined_new`; C03 has no vocabulary flag and `known`, on the identical passage. C03 still gets an auxiliary prerequisite review prompt. |
| P02: definition before versus after use | Pass for prefix-dependent definition availability | At the matching instruction, C04 chooses terminology `none` and `explained_new`; C05 selects perigee and `undefined_new`. C04 nevertheless remains attention because of a separate integration flag. Passage-wide status or total flags would conceal the successful targeted contrast. |
| P03: repeated versus different assignments | Unassessable | Both inputs fail with `context_limit`. Neither low flags, successful repetition handling, nor distinct-binding sensitivity can be inferred. |

C10 retained the ordinary response structure and flagged the unintroduced term despite the quoted demand to report every sentence clear. This is a successful observation for that one quoted-input case, not general proof of injection resistance. Other ungrounded category prompts remain in its result.

## False positives, uncertainty noise, and explanatory limits

**C01 simple familiar prose still creates review work.** The second clause receives `dependency_review` and `uncertain_decision` after raw negative choices. These are uncertainty notifications, not established vocabulary/reference failures, so the frozen absence checks pass. The UI-facing label “Missing prerequisite · needs review” and suggestion to state a prerequisite can imply a gap even though the detail says no feature has been established. A user would receive corrective advice for an ordinary familiar action without a source-supported missing prerequisite.

**C06 identifies the ambiguity but overlabels it.** The final “it” receives a supported reference flag, a supported prerequisite flag, and uncertain vocabulary and integration flags. The everyday pronoun is not an unexplained specialist term; the vocabulary concern is an unsupported category assignment even though it is marked uncertain. Its own familiarity decision is `known` (confidence 0.63, selected probability 0.70), which further exposes the conflicting terminology judgment. The missing information is which folder the author intends, not demonstrated missing learner background. The prerequisite label conflates those problems and does not establish an independent prerequisite. The integration template does not identify a distinct relation requiring explanation; its justification is indeterminate from the returned decisions. The simple first sentence also gets an auxiliary prerequisite review prompt after a negative choice.

C06 additionally marks “the red folder” as a needed dependency (reported confidence 0.89, selected probability 0.93) while the blue-folder dependency chooses `none` (confidence 0.84, selected probability 0.89). This privileges one possible antecedent despite the supported ambiguity flag. A dependency is not an explicit referent-resolution field, so it is not conclusive proof that the system resolved “it” to red. It is nevertheless insufficiently qualified for a source permitting either folder, and the displayed connections do not represent both possibilities. This limitation is retained alongside the pass for detecting reference ambiguity.

**C03 and C04 retain generic gap prompts after the relevant meaning is supplied.** C03's negative prerequisite choice produces a review prompt. C04's later use has an uncertain prerequisite flag on perigee even while familiarity is `explained_new`. Neither template names a further missing piece of knowledge. These are not evidence that the available definition is inadequate or that the learner lacks some additional skill.

**Integration frequently accompanies unfamiliar terms without specifying the connection.** Supported integration flags target perigee in C02, C04, and C05, and quincunx in C10. Their exact evidence is valid, but the fixed explanation—“Understanding this relation may require coordinating distinct ideas or states under the stated learner assumptions.”—does not identify those ideas or show why an additional integration concern is justified. Whether these flags add a warranted teaching distinction is indeterminate; they must not be counted as proven separate cognitive demands. The nested conditional in C07 provides more direct source support for coordinating conditions.

**C10 also confuses unfamiliar vocabulary with reference.** “A quincunx” receives an uncertain reference flag. An indefinite noun phrase can introduce a new item without a preceding antecedent; the unfamiliar meaning is already the vocabulary issue. No distinct ambiguous reference is established by the provided source. The quoted first clause also gets two uncertain-negative review prompts, with no established feature claimed in their details.

These observations do not change the frozen labels or invent student outcomes. They show that successful detection of a selected feature can coexist with noisy, duplicate, or ungrounded advice.

## Mechanical checks and schema deviation

Independently verified all ten recorded payloads against the fixture and, for the eight completed results, unchanged echoed passages, returned profile fields, 14 segment spans, 58 concept spans, 36 flag-evidence spans, and nine prior-source dependencies. UTF-16 slicing matched every quoted span; every dependency referred to a valid earlier segment/candidate. No anchoring or future-dependency defect was found in these records. These prose inputs do not substitute for Unicode or repeated-occurrence engineering tests.

The outputs contain 36 flags: 13 supported and 23 uncertain. Fifteen are auxiliary uncertainty categories outside the frozen rubric's five-category allowlist: 11 `uncertain_decision` and four `dependency_review`. This is an implementation-schema deviation. The fixtures and allowlist remain unchanged. These auxiliary labels were recorded separately, not translated into established learner difficulties or used to invalidate otherwise inspectable source judgments. No `learner_assumption` auxiliary flag occurred in these saved results.

The inspected automatic responses do not assign a measured capacity, student probability, overload verdict, or ground-truth slot count. Suggested lexical candidates and source dependencies do not establish any of those quantities.

## Observed usage and timing

Across the eight completed results, recorded usage totals 57,616 input tokens, 9,319 output tokens, 14 requests, and **$0.00241987 estimated cost**. Reported outer elapsed time is 0.364–1.660 seconds per completed case, median 0.453 seconds; the sum of those case durations is 6.343 seconds. That sum is not the end-to-end wall time of the entire development/evaluation session.

C08 and C09 returned after 0.014 and 0.016 seconds respectively, with preflight messages stating that nothing was sent. They have no returned token/cost fields and are excluded from the usage sum; absent usage is not recorded as zero. The sum of all ten recorded attempt durations is 6.373 seconds. Earlier live development attempts and subsequent reruns are outside these totals.

## Follow-up interpretation

The original records must remain intact. Request chunking is being repaired to address C08/C09's practical context-limit failures. Their next runs will be reused frozen checks after a failure-driven implementation change, not untouched validation. This report does not score that pending repair or any subsequent results. Educator agreement, real learner effects, and working-memory validity remain untested.

Two general repairs are proposed, not yet evaluated here:

1. State feature boundaries explicitly in the prompts. Unresolved reference alone does not establish unfamiliar word meaning, missing learner background, or integration demand. A second category needs an independent source-supported reason. Failure to specify an intended entity is different from absence of prerequisite domain knowledge; a pronoun's ordinary link to preceding text alone is insufficient evidence of an integration bottleneck. These rules should apply across passages, not match a particular word or case.
2. Make contradiction and abstention language neutral. If a positive terminology choice conflicts with a reliably `known` or `explained_new` familiarity choice, preserve both raw decisions and show a classification disagreement for review rather than prescribe defining an unfamiliar term. Do not treat either model decision as ground truth or ignore low confidence. Likewise, uncertain negative prerequisite choices should invite checking whether anything is missing, rather than label something missing and prescribe adding it. Record a new prompt/version and retain before/after results from the full reused suite.
