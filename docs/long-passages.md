# Longer-passage fix

The extraction stage still enforced old 100-candidate and 24-clause caps even after question batching was implemented. Both gates are removed. The existing 6,000-character input limit remains; source spans, sentence membership, and candidate occurrences are preserved.

Dense clauses first remove redundant candidate catalogs from model state. Their full text, prefix, learner profile, and every familiarity/dependency question remain. Feature selectors that still exceed a request's size or the documented 255-choice limit use explicit whole-clause judgments. Those cases carry a coverage warning and cannot appear fully assessed. Candidate-level familiarity still runs for every occurrence. Source text and learner notes are never shortened to force a request through. Prompt version is now `passage-2026-09-17.3`; ordinary requests are unchanged.

The overall analysis deadline is 300 seconds, with a 305-second HTTP deadline, to allow bounded requests to queue. At most four provider calls run concurrently across analyses. Cancellation and failure still discard incomplete results.

## Verification

111 backend tests passed, including regressions for more than 100 occurrences, more than 24 clauses, exact Unicode offsets, the end of a near-6,000-character passage, unchanged ordinary questions, dense fallback assembly, and cancellation. The UI was unchanged.

Two real localhost → Jev checks succeeded after restarting the server:

| Passage | Sentences | Clauses | Candidates | Requests | Time |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1,683-character prose | 31 | 61 | 182 | 118 | 8.6s |
| 4,410-character dense sentence | 1 | 1 | 304 | 103 | 7.4s |

Both returned HTTP 200, preserved the full source, and returned a familiarity judgment for every candidate. Both appropriately reported limited coverage. These checks validate transport and completeness, not working-memory prediction accuracy.

Provider constraint: [TypeSafe Choice reference](https://docs.typesafe.ai/primitives/choice#good-practice-ask-more-than-one-question-per-call).
