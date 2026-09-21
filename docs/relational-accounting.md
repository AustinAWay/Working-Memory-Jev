# Relationship accounting update

This update implements the [research review's](relational-memory-research.md) main correction: a relationship can require its own representation, but a drawn line is not automatically another slot.

## What changed

- Standalone values, attributes, and states now survive extraction: “red,” “left,” “cold,” “on,” and “8 cm” can supply exact evidence. Numeric identifiers stay with their nouns, such as “component 2.” Attributes already inside a noun phrase are not duplicated.
- A condition in the same sentence receives priority when selecting earlier source candidates. The source pool remains bounded and its limitations are disclosed.
- Semantic discovery includes initially backgrounded candidates. An early grouping decision cannot prevent those candidates from being checked for a relationship.
- A separate pass accounts for complete relationships against named existing groups. It can propose an additional unit, identify an existing representation, mark a completed/background relationship, or preserve uncertainty. Several participant lines can describe one representation.
- The final check for omitted relationships receives the actual earlier accounting decisions. It is not asked to guess which earlier proposals were counted.
- A separate semantic check challenges each accounting claim: whether an allegedly completed relationship is still needed, whether an alias means the same complete relationship, and whether an additional unit duplicates existing content. Rejected or unresolved relationship claims never create additional units. They make the displayed estimate provisional and lower confidence, without erasing usable primary Jev grouping estimates.
- The whole-step coverage check includes conditions and assignments needed while the current clause is understood, even when the current action itself is already grouped. Matching one action is insufficient to prove complete coverage.
- A disputed step receives one source-based correction attempt. The original choices and checks remain in the JSON review history. Coverage is recalculated after corrections, and every relationship claim in the affected step is checked again because one changed representation can affect others. The app does not keep retrying until it gets a desired count.

The activity window is **during interpretation or execution of the current clause, before completing it and releasing its inputs**. A condition can therefore remain necessary while its consequence is interpreted, while a later unrelated step can release it. This remains a clause-level approximation, not a measurement at each word or millisecond.

## One calculation throughout the app

Average, peak, the passage colors, detailed scenarios, and downloads use the same proposed units: initial word/idea groups plus accepted relationship units. A relationship unit is accepted only when its own `separate` decision passes the support gate (confidence ≥ 0.55, top probability ≥ 0.60, margin ≥ 0.15) and, in current responses, its source check confirms it; a confirmed but weak separate claim is listed with `accepted: false` and a reason for review and adds nothing to the count. Relationships represented by existing groups add no duplicate. Educator merges replace their selected units; splits and removals update the same totals.

Relationship evidence is separate from ownership of a word group. A word can support more than one relationship without being counted as several independent lexical items. Selecting an added connection unit highlights its exact evidence and supported lines. A line still requires its own source-relation classification and confirmation.

An unknown or unconfirmed accounting decision prevents a claim of complete relationship coverage. The interface nevertheless shows a provisional estimate from valid primary Jev groups plus accepted additional units. Missing or invalid primary analysis still makes a count unavailable; the remaining maximum is then labeled “Highest assessed.” Educators can review the assumptions explicitly. The confidence labels remain conditional, uncalibrated model-review judgments, not probabilities that a student's capacity was measured correctly. See [the score-restoration correction](provisional-estimates.md).

## Evaluation record

The previous `.10` version, the first `.11` implementation, and the revised `.12` implementation were compared on 13 frozen authored diagnostics. Their raw records remain in the workspace. These are development comparisons, not a student study.

The `.11` run exposed duplicate counting: a familiar folding instruction received a lexical unit, a duplicate predicate unit, and a duplicate coverage unit. Completed prior conditions also reappeared. That version was not deployed as the replacement. Directly quoting source clauses and group meanings, shortening the audit instructions, and asking coverage after the earlier decisions removed those particular failures in the `.12` controls. Remaining errors included lost joint mappings and mistaken aliases between different assignments.

Ten focused confirmation probes then challenged those remaining errors alongside correct controls. All selected the expected confirmation or contradiction; seven met the existing support threshold. This motivated the semantic guard, not a claim that all counts had become correct. The `.13` guard caught false identity and premature release, but left only 4 of 37 development reading steps assessable. This exposed a usability problem and motivated clearer source questions plus the bounded correction attempt. Full application and transfer-check outcomes are recorded in [the verification report](relational-verification.md).

## Practical limits

This fixes structural omissions, duplicate-accounting paths, and misleading acceptance of some disputed decisions. It does not establish a calibrated mapping from prose to a student's memory slots. Grouping and relationship judgments can still fail or disagree; the app exposes unresolved cases for review. Testing against actual learners and held-out comprehension outcomes remains necessary to measure prediction accuracy.
