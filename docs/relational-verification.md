# Relationship accounting: verification and remaining failures

This is the historical evaluation of the strict complete-accounting gate. That gate hid usable Jev estimates and has been corrected: [provisional estimates now remain visible](provisional-estimates.md) when primary analysis is available. The semantic findings below remain relevant; restored score availability is not evidence of improved semantic accuracy.

The selected local release is `passage-2026-09-17.14`. It improves source coverage, checks connection accounting independently, and exposes unresolved estimates. **The evaluation does not establish a significantly more accurate automatic working-memory estimator.** Most complex passages still need review. This is a material limitation of the current product, not just a general research disclaimer.

## Software verification

- 316 backend tests pass, covering exact source spans, request batching, invalid and unavailable decisions, cancellation, relation accounting, rejected proofs, one bounded correction attempt, and retained audit history.
- 211 frontend tests pass; the production build succeeds.
- All 18 final `.14` live responses pass frontend validation and calculation checks. Passage colors, clause counts, equal-clause averages, peaks, edits, and exports use the same accounting.
- Related integration checks exercised 176 original, confirmed, removed, merged, and split scenarios and 812 visible connection edges. Every checked edge retained a separately verified semantic relation and exact source endpoints. These checks establish software consistency, not semantic truth.
- Browser checks confirm the 1–5 slot controls, source highlighting, and actual SVG lines between the selected source spans. The user's osmosis passage and learner settings are preserved.

The [browser check image](relational-connections-final.png) shows a conditional relationship selected as its own third unit, with a line from “on” to “open,” and a three-unit step exceeding a two-slot comparison budget. This checks the visualization and arithmetic, not the correctness of a psychological three-slot claim.

## Live evaluation

Thirteen authored diagnostics were frozen before implementation and reused through development. Five additional transfer cases were frozen before the final guard and first run against `.14`. They cover a new arbitrary rule, a familiar operation, an unrelated completed task, a condition needed during its consequent, and two joint assignments. The tests have structural expectations; they do not supply empirically measured true slot counts.

All 18 `.14` requests returned successfully. Only **12 of 52 reading steps** received a complete automatic count, and only **3 of 18 passages** received a complete average. Forty-one steps entered the bounded correction pass; only one became assessable afterward. Median request latency was 3.920 seconds, with a maximum of 12.088 seconds in this run. The full set used 659 upstream requests and included eight invalid-response retries.

| Diagnostic | Observed outcome in selected release |
|---|---|
| Familiar folding, carrying, and jacket-zipping operations | Complete counts without an extra duplicate relationship unit. This supports non-duplication, not an empirically proven one-slot value. |
| Original osmosis passage | Better source coverage and retention of the equal-pressure condition, but all eight complete step counts remain unresolved. No passage average is available. |
| Condition governing the final action | Primary groups retain the condition's source words; relation accounting can still incorrectly call the condition background. Independent checks reject that claim and withhold the total. |
| Completed stamp/set task followed by wiping a shelf | Earlier completed actions become background, but the current step's coverage check is too weak to accept a complete count. A local release success is not a complete passage success. |
| Two assignments needed for a comparison | The model still loses specific bindings or conflates them with other assignments. Checks catch several errors, but the correction pass does not reliably reconstruct the right representation. |
| Learned versus new relationship | The run does not demonstrate reliable sensitivity to the difference. Both passages remain unresolved. |

The guard is imperfect. In one reused case, the prior Maya/red assignment is incorrectly accepted locally as background despite a goal requiring both assignments; a separate whole-step coverage failure still withholds the total. Therefore even independently checked claims must not be described as validated facts about comprehension or memory demand.

## Rejected iterations

The first implementation, `.11`, double-counted a familiar folding instruction as three representations and reactivated completed conditions. Directer source context and coverage after actual accounting improved those controls in `.12`.

The `.13` independent guard caught false aliases and premature release but left only 4 of 37 development steps assessable. `.14` adds fuller coverage verification, direct readable verification context, and one bounded source-based correction attempt. It modestly improves availability while retaining unresolved cases.

A final `.15` experiment also repeated complete target clauses directly in the initial accounting and repair questions. The 18 reruns produced 13 of 52 assessable steps and the same 3 complete averages. Two joint-assignment steps gained a count while still omitting the required earlier binding, and their coverage checks incorrectly passed. That is a regression, not an accuracy improvement. Those two prompt changes were reverted; `.15` is not the selected local release. The five transfer cases were already seen by this rerun and are not described as fresh `.15` evidence.

## What is needed next

The unresolved problem is semantic: determining the exact propositions, their participants, and which complete bindings the current task requires. Relevance should be decided separately from representation, and a stronger language model may be needed to propose coherent chunks before Jev checks them. That architecture still requires evaluation; adding a stronger model is not itself proof of accuracy.

Student data would be needed to test whether these representations predict comprehension or overload and to calibrate any numerical confidence. Until then, use the app to inspect and explicitly review source-linked assumptions. Gray steps are unresolved, not zero load or evidence of easy comprehension.

See [what changed](relational-accounting.md), [research and practical use](research-and-use.md), and [the research review](relational-memory-research.md).
