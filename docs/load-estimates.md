# Average and peak estimates

The results now begin with two numbers and a confidence label for each. The rest of the interface stays collapsed. Slot budgets remain integers from 1 through 5; estimated requirements can exceed five.

## What is counted

Each clause has an editable grouping of assumed elements. A top-level element counts once; a group replaces its children. Known elements still count once when active. The starting groupings now come from separate judgments about what must be represented together at that point. Earlier references can join a current idea, and completed information can become background. A semantic connection alone no longer creates an extra element. The groups are source-linked suggestions and can still need correction.

**Average** is the arithmetic mean of those clause counts, displayed to one decimal place. Each unique clause has equal weight. This is not an average of sentence peaks, a reading-time average, or a sum of everything mentioned in the passage.

**Peak** is the maximum clause count. It still drives the comparison with the selected slot budget. A low average cannot conceal a high peak. Both scores update when grouping membership changes; selecting another budget changes only the comparison.

When primary counts are missing, Average is unavailable and the remaining maximum is labeled **Highest assessed**. Missing values are never filled with zero. A clause with no recognized candidates also stays unavailable until an educator explicitly reviews its empty grouping. An unresolved supplementary relationship audit does not erase a valid primary Jev estimate: that count combines the primary groups with accepted extra relationship units and is labeled provisional with Low confidence. Unknown or rejected relationships do not add invented units. The estimate may change in either direction after review; it is not a verified total or guaranteed minimum.

## What confidence means

Confidence is an unvalidated, qualitative evidence-review rule under the stated grouping assumptions. It is not an accuracy percentage, a confidence interval, or a probability of learner overload. It does not average or multiply Jev confidence values into a new probability.

**Low** means the evidence, learner context, coverage, or grouping review is insufficient for the stronger label. **Moderate** requires complete usable evidence and reviewed groupings. Uncertain annotations remain uncertain even after an educator confirms a grouping. There is no High label because this method has not been calibrated against learner outcomes.

The same conservative evidence grade can apply to both scores: a trustworthy maximum also requires checking that another clause was not underestimated. An unavailable score has no confidence grade.

Open **More → Analysis details** for the reasons and calculation method. JSON and readable exports retain the numbers, confidence labels, reasons, provisional status, and method version. Current relationship-aware scores use `relational-provisional-counts-v2`; older responses keep their legacy counting method.

## Practical limit

The numerical result is an estimate conditional on the grouping. Counting source phrases does not establish how many chunks a particular student holds simultaneously. These scores support review of teaching material; the existing source evidence and editable assumptions remain part of the result.

## Original score-interface verification

- 64 frontend tests pass, including averaging, grouping replacement, missing counts, confidence gates, budget independence, and exports. The production build succeeds.
- A live Jev check of “Fold the paper.” returned Average 2.0 and Peak 2. Selecting a one-slot budget changed the comparison and preserved both scores. Reviewing the supported grouping changed confidence from Low to Moderate; merging its two elements changed both scores to 1 and reset confidence to Low pending review.
- The osmosis passage was checked through the live interface with its original text and learner context preserved. Desktop and 390-pixel layouts were visually inspected; no horizontal overflow appeared.
- These checks establish software behavior, not accuracy against student outcomes.

The original checks above predate the active-group correction. See [active-memory.md](active-memory.md) and [active-memory-evaluation.md](active-memory-evaluation.md) for the current behavior and its checks.
