# Active groups and reading grade

## Why the old scores were inflated

The previous implementation treated every relevant source occurrence as a separate assumed element. Its prompt distinguished semantic dependency from continuous retention, but response assembly still added every supported earlier occurrence to the counting scenario. A current “Maya” and “cup” could therefore count alongside earlier mentions of the same Maya and cup.

The saved development baseline for the osmosis passage was 10, 13, 12, and 7 elements across its four clauses (average 10.5, peak 13). A familiar action sequence produced 4, 6, 5, and 3. These are outputs of the faulty counting rule, not measured learner requirements.

## Revised representation

Source occurrences and semantic connections remain available as evidence. Separate typed decisions assign each candidate to one of four roles at the current clause:

- **Separate:** a distinct representation needed together with the current step.
- **Grouped:** represented within the same coherent idea as a named source anchor.
- **Background:** completed, irrelevant, or unnecessary as a separate active representation now.
- **Unknown:** the role cannot be established.

Current candidates precede earlier candidates in the anchor pool, allowing a historical referent to join its present representation. The current clause's subject is additionally offered its most recent earlier occurrence as an anchor; choosing it keeps the entity represented under the current mention, which the earlier occurrence is then expected to join. Groups preserve every included source ID. Ordinary code counts groups; the model is not asked to generate a slot number. Role decisions are reevaluated at each clause. A source may be relevant again after becoming background, without implying it stayed continuously active between mentions.

A separate check asks which source occurrences might represent distinct operands, new bindings, or unfinished conditions. This is review evidence, not an instruction to add slots. Live development checks found that using it to override activity decisions reactivated completed/background material and duplicated references. Primary active-role choices now determine the tentative grouping; conflicting coordination choices lower confidence and remain available for review. A person and the value assigned to that person are endpoints of one binding, rather than automatically two bindings. Both classifications remain semantic and fallible.

Two earlier values retrieved for a comparison can still be separate operands. A repeated name or pronoun already represented in the current idea does not add another copy. Unfinished conditions can remain relevant through their outcome. A full stop, elapsed word count, or shared word is not itself a rule for releasing or merging information.

The reading-grade assumption ranges from 1 through 12 and defaults to grade 6. It informs ordinary vocabulary and reading patterns; it does not establish specialist knowledge. Explicit learner notes still matter. Grade does not multiply, cap, or otherwise directly alter the numerical scores.

## Uncertainty and limits

Weak grouping or retention decisions remain provisional, with reduced confidence. The numerical point estimate follows the model's selected active roles; weak joins do not automatically split into extra items, and low confidence alone does not reactivate an item. Later mentions can join an already counted provisional group without creating additional units merely because its root is uncertain. Explicit unknowns and conflicting anchors remain visible for review. No usable active representation produces an unavailable automatic score rather than a confident zero. Source candidates, prior-candidate selection, bounded anchor choices, and semantic judgments can all miss something. The groupings remain editable.

When multiple active members select the same background anchor, the first member becomes a tentative active representative and the later members can join it. The background source remains excluded. Original anchor choices remain in the raw judgments, and the conflict remains uncertain. This avoids counting one extra group per member solely because their common anchor was classified as background; it does not establish that the model chose the correct shared meaning.

Average and Peak use the current grouping counts. The peak still drives the budget comparison; budgets stay 1–5 while estimates can be larger. The method remains an unvalidated teaching aid. Passing software or semantic regression checks does not establish calibrated working-memory accuracy.

## Research basis for the distinction

Direct retrieval of earlier sentence information does not require treating every earlier mention as continuously active ([McElree, Foraker & Dyer, 2003](https://www.colinphillips.net/wp-content/uploads/2020/04/mcelree2003.pdf)). Competing retrieval cues can interfere with comprehension, which is a reason to preserve distinct bindings when the text requires them ([Van Dyke & McElree, 2006](https://pubmed.ncbi.nlm.nih.gov/18209744/)). Learned chunks depend on task and established associations; familiar words alone do not prove a learned compound representation ([Chen & Cowan, 2005](https://pmc.ncbi.nlm.nih.gov/articles/PMC2673719/)).

These findings motivate the representation; they do not supply a validated text-to-slot formula.

## Evaluation

The osmosis and Maya passages reproduce the development fault. A separate fixed suite checks repetition, topic changes, jointly required bindings, unresolved conditions, and learner-profile changes. See [active-memory-evaluation.md](active-memory-evaluation.md) for results and access limits.

## Final application checks

Revision `passage-2026-09-17.7` passed 167 backend and 87 frontend tests. The production interface build succeeded. Browser checks verified grade selection, preservation of the selected grade when switching examples, invalidation after a grade change, the independent 1–5 slot control, and score updates after splitting and resetting a grouping. A 390-pixel viewport had no horizontal overflow.

The final live browser run retained the user's osmosis passage, learning goal, prior-knowledge notes, visible-text mode, and grade 6. It displayed average **1.5**, peak **3**, both **Low confidence**, with **Needs review** because coverage and judgments remain limited. The [desktop capture](active-memory-desktop.png) shows this result. This is a verified software output, not an independently established memory requirement. The local service remains available at `http://127.0.0.1:8765`; the separate evaluation service was stopped.
