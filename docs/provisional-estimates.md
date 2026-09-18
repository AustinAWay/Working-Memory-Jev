# Restoring Jev estimates after the blank-score regression

The app was calling Jev, but the complete-relationship-accounting gate erased otherwise usable grouping estimates. A live reproduction of the original osmosis passage returned valid primary Jev groupings at all eight reading steps and unresolved supplementary relationship audits at all eight. The interface converted every count to unavailable.

The reproduction used the normal localhost endpoint and the existing server-side key. It returned HTTP 200 from the local service, model `jev-1.13.0`, prompt `passage-2026-09-17.14`, and recorded 148 upstream Jev requests with no invalid-response retries. The provider request path remains the real TypeSafe API; no fixture, local-only parser count, or substitute provider supplies the live estimate.

## Corrected distinction

An estimate and a complete relationship audit answer different questions. The current proposed estimate is the number of usable primary Jev groups plus the additional relationship units that passed their source checks. The supplementary audit records whether its accounting is complete and whether particular connections remain disputed.

When the primary analysis is usable but the supplementary audit is unresolved, show **Provisional Jev estimates** with **Low confidence**. Preserve the review flags. Do not insert a new unit for an unknown or rejected relationship. The current grouping can change in either direction after review; its count is neither a verified total nor a guaranteed minimum.

Missing or invalid primary analysis still has no automatic count. Malformed response data, corrupt source references, rejected connection proofs, and unjustified automatic empty groupings retain their existing protections. No model support threshold was lowered. A line still needs a separately classified and confirmed source relationship.

Average, peak, sentence estimates, highlighted reading steps, edits, and exports use the same calculation. The calculation is versioned as `relational-provisional-counts-v2`; the Jev prompts and API adapter are unchanged. The original audit decisions and correction history remain available in JSON exports, and actual provider requests and tokens remain under **More → Analysis details**.

## Reproduced numbers

The captured live reproduction supplied primary counts `[2, 2, 3, 1, 3, 1, 1, 1]` and one accepted extra relationship at the second step. The proposed combined counts are `[2, 3, 3, 1, 3, 1, 1, 1]`: average **1.875**, displayed as **1.9**, and peak **3**, with Low confidence. Previously these same data produced two dashes and an entirely gray passage.

Repeated Jev runs can produce different groupings; these numbers document one real response, not a hardcoded expected output for this passage. Restoring availability does not establish better psychological accuracy. The known semantic failures in the [relationship evaluation](relational-verification.md) remain review targets.

## Regression verification

All 215 frontend tests pass and the production build succeeds. The new regression uses the actual live response that previously blanked every score. It checks the combined counts, average and peak, Low confidence, provisional metadata, preserved source lines, non-clear review status, edits and exports. Negative cases preserve missing-primary-data handling, reject corrupted relationship data, and prevent empty unknown groupings from becoming zero.

An independent integration audit passed on 14 actual saved responses and five negative controls. The fresh browser check also returned **1.9 average / 3 peak / Low confidence**, with `jev-1.13.0`, 149 recorded upstream requests, and a 10.9-second analysis. Selecting the water-entry step drew two source-linked paths. The 892-pixel browser viewport had a matching 892-pixel document width, with no horizontal overflow. The original passage, grade 6, learner context, and four-slot setting remain in the live page. See [the live browser check](provisional-estimates-live.png).
