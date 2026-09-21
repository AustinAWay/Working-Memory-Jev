# 2026-09-21 live accuracy benchmark

This record covers the changes made on 2026-09-21 (sampling, gated relationship units, prompt fixes, connection proposals, and the confirmation rules) and the live measurements that justified them. All numbers come from real Jev calls with the shipped code at each stage. Raw per-metric results are in [`2026-09-21-bench-baseline.json`](2026-09-21-bench-baseline.json) and [`2026-09-21-bench-final.json`](2026-09-21-bench-final.json).

Like every other record in this directory, these are development evidence about the software's behavior. They do not measure a student's working memory.

## Method

Each benchmark pass ran the ten authored cases in [`evaluation-cases.json`](evaluation-cases.json) with their recorded learner context, plus four probe passages written to expose specific failures:

- a two-sentence grade-2 passage ("The cat sat on the warm mat. Then it fell asleep in the sun."), at reading grades 2 and 6;
- a four-sentence science passage with a pending condition ("If the water is above 100 degrees, it turns into steam.");
- two assignments ("x is 3, y is 5, add them.");
- a repeated noun phrase ("The red ball is round. The red ball is soft. ..." six times).

Every pass ran twice, so run-to-run stability could be measured. Metrics:

- **Firm expectations:** the 13 structural expectations in the rubric; **review-strength:** the 2 softer ones.
- **Probe checks:** how often the current clause's subject was judged "background" (of 11 continuation clauses); whether `x` is a candidate with a real role; supported "Missing prerequisite" flags on everyday words in the ball passage (of 6 clauses); whether the condition question reaches support on the If-clause.
- **Assessable:** fraction of clauses where relationship accounting fully resolved.
- **Support rate:** fraction of all answers passing the support rule, overall and per question family.
- **Stability:** fraction of count-determining decisions whose choice changed between the two runs, whose supported status flipped, and steps whose slot count changed.
- **Cost:** Jev requests, input tokens, estimated dollars, and backend seconds for both runs together.

## Results

| Metric | Baseline (a3317bb, prompt .14) | After first merge (b5e988b) | Final (0f12d85, prompt .2) |
|---|---|---|---|
| Firm expectations passed (of 13), run 1 / run 2 | 13 / 13 | 13 / 13 | 13 / 13 |
| Review-strength passed (of 2) | 0 / 0 | 0 / 0 | 0 / 0 |
| Subject judged "background" (of 11) | 8 / 9 | 0 / 0 | 0 / 0 |
| `x` is a candidate with a real role | no | yes | yes |
| Everyday-word prerequisite flags (of 6) | 4 / 4 | 0 / 0 | 0 / 0 |
| Condition supported on the If-clause | no | yes | yes |
| Relationship accounting assessable | 10.5% | 7.0% | 9.3% |
| Support rate, all answers | 0.709 | 0.720 | 0.717 |
| Support rate, coordination / relational | 0.41 / 0.51 | 0.42 / 0.52 | 0.41 / 0.50 |
| Support rate, prerequisite | 0.70 | 0.84 | 0.84 |
| Choice changed between runs | 6.4% | 2.4% | 2.9% |
| Supported status flipped between runs | 6.5% | 5.3% | 5.7% |
| Steps whose slot count changed | 11 of 43 | 7 of 43 | 3 of 43 |
| Unavailable decisions | 0 | 0 | 0 |
| Requests (both runs) | 1,241 | 1,642 | 1,638 |
| Input tokens (both runs) | 5.6M | 9.3M | 9.5M |
| Estimated cost (both runs) | $0.24 | $0.39 | $0.40 |
| Backend seconds (both runs) | 123 | 135 | 140 |

Connection lines drawn across the 15 analyses in run 1: 94 at baseline, 102 at final. Property lines rose from 1 to 10; participant and same-referent counts were unchanged within noise.

### Isolating the doubled sampling

The first merge was also run with `PASSAGE_JEV_SAMPLES=1` to separate the effect of averaging two calls from the prompt changes:

| Metric | Merged code, 1 sample | Merged code, 2 samples |
|---|---|---|
| Choice changed between runs | 4.5% | 2.4% |
| Supported status flipped | 7.2% | 5.3% |
| Assessable | 5.8% | 7.0% |
| Requests (both runs) | 821 | 1,642 |
| Backend seconds (both runs) | 104 | 135 |

The doubled calls buy roughly half the choice flips for about 30 percent more wall time and twice the requests. The 96,000-byte request cap keeps the request count from doubling in practice on longer passages.

### The default sample passage

The four-line osmosis passage that loads in the editor:

| | Baseline | Final |
|---|---|---|
| Jev requests | 148 | 166 |
| Input tokens | 0.78M | 1.2M |
| Cost | $0.033 | $0.050 |
| Seconds | 9.2 | 12 to 15 |
| Lines drawn | 15 | 18 |

The three lines added are the ones the passage's meaning depends on: "equal → net water movement" (the condition), "enters → can increase" (the cause), and "net water movement → the side" (the main claim of sentence 2).

## What did not improve

- The two review-strength expectations (C09_E1, P03) fail at every stage, as they did in the recorded prompt .2 run.
- Relationship accounting remains unassessable on about nine clauses in ten. Coordination and relational questions pass the support rule under half the time. This needs a prompt redesign rather than a rule change.
- Parser errors are unchanged; see [connection lines](../connection-lines.md) for the specific cases.

## Reproducing

The benchmark harness was a session script and is not part of the repository. The procedure is fully described above and in [development](../development.md): run `backend.analysis.analyze` on each case twice with the recorded profile, score against the rubric, and compute the stability metrics from the `memory_*`, `relational_*`, and `coordination_*` judgments. A full pass costs about 20 cents at current Jev pricing.
