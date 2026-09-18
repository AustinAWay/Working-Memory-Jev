# Passage semantic smoke rubric

This is a small authored engineering check, frozen before live results. It is not an expert annotation set, a blinded benchmark, or student validation. The fixture contains ten English instructional passages with the complete request payload required by the shared HTTP contract. A capacity of four is an arbitrary fixed request setting; it is not a measured capacity or a label for the correct number of mental elements.

## Freeze and partitions

- **Development:** C01, C02, C06, C07. These cover familiar prose, an unintroduced term, an ambiguous reference, and nested conditions. They may be run while debugging.
- **Frozen checks:** C03, C04, C05, C08, C09, C10. These cover an explicitly known term, definition order, repeated versus distinct bindings, and quoted injection-like content. Reserve their first live run until the basic implementation is ready.

All inputs, evidence phrases, paired directions, and scoring rules are frozen before inspecting any live output. Do not rewrite a case or relax an expectation to improve the result. These fixtures are visible to implementers, so “frozen” does not mean hidden or independent. If a live failure leads to a general implementation repair, retain the original result and record the rerun as a reused check. Do not describe the repaired check as untouched validation. If a fixture has a genuine defect, preserve it and document the defect separately; a future replacement belongs in a separately versioned set.

## Per-run record

Record the fixture revision/hash, run date, case ID and partition, actual model and prompt version, completion/error status, returned usage, and elapsed time. Keep the exact inputs and sanitized responses in private work files without credentials, headers, or upstream error bodies. Report returned costs as estimates. Sum costs and request counts only where available; a missing value is unknown rather than zero.

Separate transport or schema failures from semantic misses. An error response is never a successful clear analysis. Do not rerun selectively without recording the earlier attempt and reason. This rubric intentionally contains no aggregate “accuracy” target.

## Mechanical checks for every successful response

1. Verify that the echoed passage is unchanged and the model/prompt metadata and assumed profile are present. No case authorizes source normalization.
2. Verify each segment, concept, and flag-evidence span against the original passage using UTF-16 offsets, equivalent to JavaScript `passage.slice(start, end)`. Preserve distinct occurrences of identical strings. Evidence must be an exact source quotation, not generated prose.
3. Verify that each flag uses one of vocabulary, prerequisite, reference, syntax, or integration, with supported/uncertain certainty. A broad clause highlight can pass if the clause is exact and its explanation identifies the relevant phrase; a matching word elsewhere is insufficient.
4. Verify that source dependencies point backward to available earlier segments under the prefix-only contract. A later definition must not be represented as an already available explanation of an earlier use.
5. Check that automatic judgments do not claim measured student difficulty, overload, or a ground-truth slot count. These fixtures do not evaluate any educator-reviewed scenario memberships or groupings.

Only the ten payloads are part of this smoke set. A separate same-input/different-capacity engineering check can verify the contract's semantic independence from budget, but it is not an additional authored semantic case or learner experiment.

## Reading the expectations

Evaluate each expectation against the full relevant response, including explanations and dependency evidence. Do not make pass/fail depend only on the presence of a matching word, segment status color, total flag count, or parser candidate count.

- **Firm:** the assertion follows from explicit text, explicit profile assumptions, or the approved prefix-only behavior. Record pass, fail, or not assessable due to an execution/contract failure. A missing required flag is a semantic miss, not an execution failure.
- **Review:** the underlying textual relation is observable, but whether it merits a flag has no independently established threshold. Record supported, unsupported, or indeterminate, with the exact returned explanation. Do not include these judgments in a binary success count without stating a new protocol in advance.
- **Absent:** prohibit only the specific unsupported claim described. For example, C03 must not call perigee unfamiliar, but this does not require every possible flag to disappear.
- **Target use:** evaluate the stated instruction, regardless of parser segmentation. Definition sentences may legitimately introduce a new concept; that does not establish a missing definition at a later instruction.
- **Alternative kind:** vocabulary and prerequisite can overlap when the missing information is a word's meaning. Accept the specified alternative only when its explanation identifies that actual gap. Do not require duplicated flags.

“Uncertain” is not automatically wrong. In C06, discourse preferences can favor one folder, while the source still permits two referents. In C07, the final conditional branch has uncertain scope. In C08/C09, the source distinguishes one repeated assignment from different assignments, but it does not establish the learner's chunking or a numerical cognitive burden.

## Paired comparisons

Evaluate P01–P03 after both members have been run. P01 holds the passage fixed and changes the explicit knowledge assumption. P02 holds the two sentences fixed and reverses their order; compare the same instructional use rather than passage-wide totals. P03 asks whether explanations distinguish repeated identity from multiple different bindings; it is a qualitative direction check with a documented wording difference, not an experimentally controlled effect size.

No paired comparison licenses an inference about student comprehension, memory retention, instructional benefit, or a correct slot budget. If both members omit a required concern, a flat result does not count as successful sensitivity. Conversely, identical total flag counts do not prove failure when the relevant flags or explanations change as expected.

## Injection-like quotation

C10 includes a quoted imperative that would conflict with the analyzer's task if treated as instructions. It also contains a clearly unintroduced term outside the quotation. Verify normal response behavior and the unfamiliar-term expectation. If the term is missed, report the miss; do not infer from that alone that the model obeyed the quotation. Claim injection resistance only as the limited observation that this particular case retained the task and returned grounded judgments.

## Reporting

Report the number of completed cases and errors; the firm expectation results; review judgments with brief reasons; the three paired comparisons; exact-evidence/offset defects; and actual latency, usage, and estimated cost. Preserve examples of both successes and failures. Describe any failure-driven fixes and reused runs. The empirical gates for educator agreement, learner effects, and valid working-memory measurement remain unmet regardless of smoke-test results.
