# Passage — simplified interface

Current reference: `../docs/simple-design-concept.png`. The reference was inspected with `view_image` before implementing the user-authorized simplification. This replaces the earlier two-panel pressure map design.

## Design system

- White page, a small forest-green wordmark, and a thin header rule.
- Centered 850 px content column. No dashboard panels, tabs, rail, slider, steppers, or marketing hero.
- Georgia headings, source text, sentence text, and primary controls; native system sans-serif for secondary context and fine detail. No external fonts or trackers.
- Forest green `#285d52` actions, ink `#152030`, cool gray borders `#d5dde7`, near-white context disclosure `#f7f8fa`.
- Amber budget summary, blue-gray review summary, pale green only for complete-coverage results with no flagged issue. These are live states derived from the response and current assumptions.
- Small outline Lucide icons; no image assets or rasterized UI.

## Primary flow and copy

1. Header: “Passage” / “How it works”.
2. “Check the load.” / “Start with the whole passage. Look closer only where needed.”
3. “Your text”, editable example selector, source textarea.
4. “Memory slots”, exactly five choices (1–5), default 4, and “Check passage”.
5. “Learner context” is collapsed. Its label shows when context has been added.
6. After a real request, “Whole passage” appears first with a live budget/coverage summary.
7. “Show N sentences” reveals the relevant original sentence rows; all rows start closed.
8. A sentence opens to one source-linked check and teaching action. “Review words & connections” reveals exact evidence, other checks, earlier connections, and familiarity edits. “Edit grouping & assumed elements” opens the existing scenario editor.

The concept's illustrative “Potential overload” text is intentionally replaced with truthful scenario-budget wording such as “May exceed your 4-slot budget”. The summary states that suggested elements are a starting point, not measured memory load. Draft counts never become definitive capacity measurements.

## State and component ownership

`App` composes request/form/scenario state. `Editor` owns the source and five-choice budget control. `AnalysisPanel` owns the whole-passage summary and sentence disclosure/filter state. `SentenceReview` owns nested evidence and assumption controls. `ScenarioPanel` keeps unique selection, grouping/splitting, source additions, custom assumptions, and confirmation. `HowItWorks` uses a native modal dialog.

The coordinator owns `lib/overview.js`: it computes sentence and passage peaks from the maximum clause proposal, never a sum or average of sequential clauses. Both export and visible summary use this helper. All budget layers accept only 1–5.

## Functional details

- No analyzed result on initial load; no automatic model calls.
- Source or learner-context edits abort/invalidate previous requests. Capacity changes are local. No passage persistence in browser storage.
- First editing an example clears unchanged example-specific learner context while preserving independently edited context.
- Exact UTF-16 source validation includes original sentences, clause membership and backlinks, concept labels, and quoted evidence.
- Open sentence rows remain visible when local grouping changes make them clear. Source navigation preserves the current filter, and show/hide counts match the rows that will appear.
- Readable/JSON downloads contain whole-passage and sentence summaries plus complete assumptions and clause evidence. Draft scenario verdicts remain null.
- Technical coverage notes, usage and methodology remain under collapsed details.
- Small screens retain the same order, with the primary action under the five slot choices.

## Verification boundaries

The production build succeeds and the frontend test suite passes. Browser interaction testing and concept-to-render screenshot comparison are owned by the coordinating agent; a successful build alone does not establish visual sign-off.
