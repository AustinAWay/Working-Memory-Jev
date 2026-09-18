# Passage interface simplification

Implemented September 17, 2026. This supersedes the interface description in the original verification report.

## Flow

1. Paste text and choose exactly 1–5 slots.
2. Check the whole passage. The initial result contains one summary, with details closed.
3. Open the sentence list if needed. Sentences needing review appear first; all sentences remain available.
4. Open a sentence to see why it needs attention.
5. Open words and connections for source evidence, earlier dependencies, familiarity assumptions, and optional grouping edits.

The former two-column workspace, top-level result tabs, slider, and additional slot controls are gone. Learner context and technical analysis details are collapsed. Exports, cancellation, and editable grouping remain available.

## Meaning of the overview

The passage overview compares the largest suggested grouping at any analyzed clause with the selected budget. Each sentence uses the maximum of its clauses. Sequential counts are never summed or averaged. The first crossing follows source order, even when a later grouping is larger.

These are provisional groupings of source candidates, not measured memory occupancy. Review can merge, add, or remove assumed elements. The overview updates immediately; reviewed and draft groupings use different wording. Uncertain semantic judgments, incomplete counts, and limited coverage prevent a reassuring clear result. The previous model and prompt remain unchanged: this revision improves presentation and aggregation, not the validity of the cognitive model.

Sentence membership and UTF-16 source spans come from the same parse used by the existing analysis. This grouping adds no Jev requests. Changing the slot budget or grouping also adds no requests. The backend rejects budgets outside 1–5 before analysis.

## Verification

- **100 backend tests passed**, including slot validation, sentence membership, exact source spans, coverage metadata, provider handling, and existing analysis behavior.
- **30 frontend tests passed**, including maximum-based aggregation, earliest crossing, grouped elements, uncertainty and incomplete coverage, source validation, stale context, and exports.
- The production frontend build passed.
- A live localhost request with a six-slot budget returned HTTP 422.
- In the real browser, “Fold the paper” with the stated familiar context produced “No overload flagged” at four and five slots. One slot produced a provisional crossing from two suggested elements, without rerunning the analysis.
- A live four-sentence passage initially displayed only its whole-passage summary. The sentence list, sentence explanation, words/connections, and grouping editor opened separately.
- Earlier-connection navigation opened the corresponding source sentence and retained the review filter.
- For “Fold the paper. Turn the wheel.” at one slot, grouping the first instruction into one assumed element moved the first crossing to sentence 2. The open first sentence remained visible while it was being edited. Switching the explicit filter then showed only sentence 2.
- Show all → hide → reopen displayed the correct sentence count. Review download was exercised. Editing source text removed the old result while preserving manually entered learner context. Cancellation retained the source and context.
- The interface was checked at 1280-pixel desktop and 390-pixel mobile widths, with no horizontal document overflow. Temporary viewport overrides were reset. The user's existing passage, learner context, presentation mode, and slot choice were preserved in the refreshed visible tab.

These checks establish the interface and aggregation behavior. They do not establish accuracy against real learner overload; the earlier semantic evaluation and its limitations still apply.

## Visual comparison

Reference: `simple-design-concept.png`. Captures: `simple-desktop.png` and `simple-mobile.png`.

- The centered single column and restrained header match the reference.
- The large source field leads directly to five slot choices and one primary action.
- Learner context stays in a compact disclosure beneath the controls.
- The whole-passage summary precedes the sentence list; sentence explanations use nested disclosure.
- Serif headings, white space, green controls, and restrained amber attention styling follow the concept.
- Intentional differences: result wording describes a suggested-budget crossing rather than declaring overload; actual source text and actual results replace the concept's illustrative data. Sentence details begin closed. Mobile stacks the main action beneath the five slot choices.
