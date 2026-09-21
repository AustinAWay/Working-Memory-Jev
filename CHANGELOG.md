# Changelog

## 2026-09-21

Prompt `passage-2026-09-17.14` → `passage-2026-09-21.2`. Backend tests 316 → 348, frontend tests 215 → 220. Live benchmark record: [docs/evaluation/2026-09-21-live-benchmark.md](docs/evaluation/2026-09-21-live-benchmark.md).

### Accuracy

- **Every Jev batch is asked twice and averaged** (`PASSAGE_JEV_SAMPLES`, default 2, range 1 to 5). Probabilities are averaged, the choice is the argmax of the mean, and confidence is recomputed with TypeSafe's formula. Run-to-run choice flips fell from 6.4% to 2.4% on the benchmark. Usage now reports `samples_per_question` and `sample_agreement`.
- **Extra relationship units count only when their `separate` decision passes the support rule** (and confirmation, where required). Weaker units stay visible with `accepted: false` and a reason. On the shipped fixture, step s2 drops from 3 to 2 slots and the average from 1.875 to 1.75.
- **Subject anchoring:** the current clause's subject is offered its earlier mention as a grouping anchor, so a continuing subject joins its group instead of being judged background (was 8 of 11 continuation clauses; now 0).
- **Single-letter variables** ("x is 3") are extracted as candidates.
- **Prerequisite question** no longer treats the "Familiar with" notes as a whitelist; everyday words at or below the reading grade are never missing prerequisites (was 4 of 6 clauses flagged on a grade-12 ball passage; now 0).
- **Condition question** is a yes/no gate plus a separate localization question; a textbook If-clause now reaches support.
- **Connection proposals** pair arguments through a bare copula, a non-candidate head, or a subordinate clause, so pairs like "movement → the side" and "equal → net water movement" are asked instead of "is → the side". Property lines across the benchmark rose from 1 to 10.
- **Confirmation rules** accept copula-linked arguments and condition outcomes that the classifier's definitions already allowed.

### Interface

- **Connection lines are visible by default** for the whole passage; selecting a slot narrows to its lines.
- **Lines are colored by relation** (participant, same referent dotted, property, condition or cause), routed in per-line lanes so cross-sentence routes never merge, and labeled on hover. A legend sits beside the load key. See [docs/connection-lines.md](docs/connection-lines.md).

### Requests

- Request cap raised from 28,000 to 96,000 bytes after live verification that the API answers 247 KB batches identically to small ones. The doubled sampling therefore costs about 30 percent more requests rather than twice as many.

### License

- Replaced the evaluation-only license with the Working Memory Jev License 2.0: free for individuals, one-person organizations, and non-commercial use; permission first (email austin.way@alpha.school) for organizations with more than one employee and for commercial use.

### Documentation

- Added [connection lines](docs/connection-lines.md), the [2026-09-21 benchmark record](docs/evaluation/2026-09-21-live-benchmark.md), and this changelog. Updated architecture, API, development, index, licensing, and contributing pages.

## 2026-09-18

- Initial public release: prompt `passage-2026-09-17.14`, frontend scoring `relational-provisional-counts-v2`.
