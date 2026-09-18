# Active grouping regression evaluation

Eight authored prose cases were frozen before inspecting any response from the revised active-group model. All request reading grade 6, visible text, and the same arbitrary four-slot display setting. These are engineering checks of source-linked distinctions, not learner measurements or a calibrated memory benchmark. The cases are visible to implementers, so they are not a hidden holdout.

**Publication note:** This is a historical evaluation narrative. The five raw JSON work records named below are unpublished local records and are not included in this repository. The source-controlled cases, rubrics, responses, and reviews available for reproducible inspection are in [`docs/evaluation/`](evaluation/); those published records cover earlier evaluations and do not substitute for the missing raw records described here. No claim of independently reproducing these five historical records follows from cloning the repository.

Fixture version: `active-memory-cases-v1`.

Frozen SHA-256: `54719481c3c4f34d1afdcbfb361a40a06e13c1f8177d82fdc60a908828a7a980`.

| Case | Required distinction |
|---|---|
| AM01: familiar sequence | Completed familiar actions need not accumulate as unfinished obligations. |
| AM02: repeated entity | Repeated mentions of the same notebook do not introduce extra notebooks or increase the final action merely through history length. |
| AM03: topic reset | A finished card-sorting task must not remain active during the unrelated notebook instruction. |
| AM04: joint fresh bindings | Three newly assigned person–code mappings must remain distinguishable at their simultaneous comparison. Familiar words do not establish a learned combined chunk. |
| AM05: nested conditions | Unfinished red-on and blue-off constraints must survive until the shared gate outcome. |
| AM06: single condition | The gate/bell comparator must not invent the switch conditions mentioned only in the learner profile. |
| AM07: unfamiliar osmosis | Reading grade does not override the explicit absence of technical knowledge. |
| AM08: familiar osmosis | Identical text and grade, with explicit relevant knowledge, must not be described as lacking the meaning of osmosis. |

The paired screens compare the same final action after short versus repeated history, fresh simultaneous mappings versus familiar sequential actions, nested versus single conditions, and the fixed-text knowledge contrast. No case assigns an exact correct slot count. An all-one-unit model fails to distinguish the bindings and nested conditions; uniformly lower scores are not a success criterion.

For every completed response, the runner preserves the full returned analysis, raw judgments, current groups, source members, usage, prompt version, and elapsed time. It checks exact UTF-16 spans, source provenance, prefix-only references, group membership IDs, the active-group response contract, and echoed learner settings. Each run gets a new file; there are no automatic retries or selective replacement of failures. Network mode makes at most eight requests to the localhost `/api/analyze` endpoint and never reads credentials.

Independent review must inspect each group's source members and memory decisions. Report firm expectations as pass, fail, or not assessable; report less determinate grouping judgments as supported, unsupported, or indeterminate. A numerical direction alone receives only “direction met, review required.” Uncertain, incomplete, failed, or contract-invalid results cannot count as successful low-load analyses. Report failures and partial coverage explicitly; do not compute an overall accuracy percentage.

Fixtures must not be adjusted after results are observed. A general implementation repair can be assessed with a documented reused-suite run while preserving the original results. Any genuine fixture defect is reported separately and remains visible.

The design distinguishes retrievable earlier information from assumptions about what must be coordinated at the current point. Direct-access retrieval experiments support that distinction, without validating this app's count conversion. [McElree, Foraker and Dyer (2003)](https://www.colinphillips.net/wp-content/uploads/2020/04/mcelree2003.pdf)

Narrative event-boundary experiments motivate checking whether completed situations remain unnecessarily active; the authors also caution that slower responses alone do not prove reduced memory availability. [Speer and Zacks (2005)](https://bpb-us-e2.wpmucdn.com/sites.wustl.edu/dist/e/952/files/2017/09/speermemlang05-20ut2xs.pdf)

Retrieval interference and trained-chunk experiments motivate retaining distinct bindings and avoiding automatic mastery from an explanation or familiar component words. Their findings do not establish exact slot counts for these passages. [Van Dyke and McElree (2006)](https://pubmed.ncbi.nlm.nih.gov/18209744/), [Chen and Cowan (2005)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2673719/)

## First frozen run: 17 September 2026

All eight cases completed against the isolated localhost server using `passage-2026-09-17.4` and `active-groups-v1`. The fixture hash above was unchanged. Full responses are preserved in the work record `active-memory-live-first.json` (unpublished historical local record); no case was retried or replaced. Source-span, group-member, prefix-reference, profile-echo, and response-contract checks found no defects.

**The current grouping model fails two important semantic tests.** It handles completed familiar actions and a topic reset, but collapses fresh mappings at their comparison and discards an unfinished condition. Favorable passage-level numerical directions obscure both failures. These concern the proposed software grouping, not measured learner performance.

| Case | Mean / peak of selected clause groups | Target groups | Independent assessment |
|---|---:|---:|---|
| AM01: familiar sequence | 1 / 1 | 1 | Pass AM01_E1: writing the name is background at the final closing action. AM01_E2 supported: familiar action/object occurrences share a group. |
| AM02: repeated entity | 1 / 1 | 1 | Pass AM02_E1: repeated notebook mentions coalesce; completed actions do not create extra counted units. Some historical membership decisions remain uncertain. |
| AM03: topic reset | 1.5 / 2 | 1 | Pass AM03_E1: every old card/person assignment is background when opening the notebook. The intermediate completion sentence has two provisional groups from conflicting anchor choices; the reset target itself is correct. |
| AM04: joint fresh bindings | 2 / 3 | 1 at “Compare…”; 2 at “keeping…” | Fail AM04_E1 and AM04_E2: the comparison merges all three novel mappings; the continuation drops Ava and Ben. The earlier introduction produces the misleading passage peak of 3. |
| AM05: nested conditions | 2 / 3 | 3 | Fail AM05_E1; AM05_E2 unsupported: the final three groups are blue switch, gate action, and bell. The unresolved red-switch condition is missing. |
| AM06: single condition | 2 / 2 | 2 | Pass AM06_E1: no switch condition is invented from the profile. Gate and bell remain represented. |
| AM07: unfamiliar osmosis | 4 / 4 | 4 | Pass AM07_E1: osmosis receives supported vocabulary and prerequisite flags. AM07_E2 supported narrowly: the water/cell relation shares a group and outside salty water remains distinct. This does not validate four slots. |
| AM08: familiar osmosis | 4 / 4 | 4 | Pass AM08_E1: osmosis is judged known and the supported unfamiliar-term concern disappears. AM08_E2 supported narrowly: extra profile detail introduces no new source units; the unchanged count does not establish a familiarity benefit. |

The nine firm expectations yield six passes and three failures, with no transport-based exclusions. This small visible authored suite has no aggregate accuracy interpretation. The four qualitative per-case reviews are three supported and one unsupported, within the narrow claims described above.

### Decisive failed group memberships

In AM04, clause `s3` says “Compare all three person-code pairs at the same time,”. Its only group, `s3-memory-c8`, contains `Compare`, `all three person-code pairs`, `the same time`, `Ava's code`, `Ben's code`, and `Cora's code`. The three earlier bindings join the collective noun phrase, which joins `Compare`. The next clause `s4` marks Ava's and Ben's codes as background and retains Cora's code inside the matching action. The explicit simultaneous-mapping requirement is therefore lost. Group labels also do not expose the numerical values because the parser did not extract those values as candidates; the original source clauses retain them for inspection.

In AM05, clause `s2` contains the blue-switch condition and the gate outcome. Its groups contain blue switch/`is`, open/gate, and bell/`is`. The earlier red-switch occurrence `c1` and its predicate `c2` both receive background choices, with reported decision confidences of 0.47 and 0.25. Uncertainty is correctly retained, but the displayed tentative grouping still omits the open condition. This is a semantic role-selection failure, not a frontend arithmetic error.

### Paired screens and uncertainty

All eight responses contain at least one uncertain active-role decision. Under the frozen strict rule, all four confidence-qualified numerical pair judgments are **unassessable**. The selected-group behavior can still be described separately:

| Pair | Selected values | Direction | Source-based interpretation |
|---|---:|---|---|
| Repeated vs short history, identical final action | 1 vs 1 | Meets non-growth screen | Completed repetition does not inflate this final action. |
| Joint mappings vs familiar sequence, passage peak | 3 vs 1 | Meets numerical screen | Semantic failure: the peak occurs during introduction; the actual comparison collapses the mappings. |
| Nested vs single condition, passage peak | 3 vs 2 | Meets numerical screen | Semantic failure: the red-switch condition was dropped at the outcome. |
| Familiar vs unfamiliar osmosis, target peak | 4 vs 4 | Meets non-increase screen | The firm knowledge distinction works: unfamiliar profile selects `undefined_new` with confidence 0.97; familiar profile selects `known` with confidence 1.0. Equal group counts are permitted and do not prove cognitive equivalence. |

This distinction prevents a favorable numerical comparison from overriding visibly wrong membership. No thresholds or expectations were changed after seeing these results.

### Usage and timing

The eight localhost requests made 52 reported provider requests, using 253,663 input tokens and 27,834 output tokens. Reported estimated cost totals **$0.01065385**. Summed client-request elapsed time is **7.022226 seconds**; summed backend-reported analysis time is **6.947 seconds**. Every completed response supplied these usage fields. These are returned usage estimates, not an independent billing audit.

The next discriminating check is the unchanged suite after a general repair that preserves distinct operands of collective comparisons and unresolved conditions across clause boundaries. Such a run must be recorded as a reused check, retaining this first failure record. No learner calibration or validated memory-demand claim follows from either run.

## Separately frozen fresh challenges

Two additional authored cases were frozen before the next revised-model run, without sharing their inputs with the backend implementer. One tests several distinct new role/value assignments when they are jointly used. The other tests an unfinished condition at its outcome and release after explicit completion and an unrelated task. They use the same source-membership principles as the original rubric and assign no exact correct slot totals.

Challenge version: `active-memory-challenge-v1`.

Challenge SHA-256: `ff9abff724e1d49274dbaad30a1530276d277a24d3c409d1823b41637b326dea`.

The next run is limited to the eight original cases, now labeled reused regressions, plus these two fresh challenges. The runner records any expected prompt-version override separately; both fixture hashes remain fixed. The strict uncertainty-qualified pair method is unchanged. Selected-group directions and source-membership judgments will be reported separately, with the first failed run above preserved.

The fresh challenges have not been run yet.

## Second run: reused regressions plus fresh challenges

The authorized ten-case run used `passage-2026-09-17.5` on 17 September 2026. The eight original cases were explicitly recorded as reused regressions and the two additional cases as fresh challenges. Both frozen fixture hashes were unchanged. Full responses, including the error, are retained in `active-memory-live-second.json` (unpublished historical local record). No calls were retried and neither the first-run record nor its judgments above were replaced.

**The unfinished-condition failure improved, but the joint-mapping collapse remains.** Nine of ten calls completed. Fresh case AC01 returned HTTP 502 with `upstream_invalid_response`; the server accepted no analysis, so both of its semantic expectations are not assessable. The nine completed responses had no source-span, provenance, prefix-reference, profile-echo, or response-contract defects.

| Case | Selected mean / peak in .5 | Target behavior and assessment |
|---|---:|---|
| AM01: familiar sequence | 1 / 1 | Final action remains one group; completed writing is background. AM01_E1 passes; AM01_E2 remains supported. |
| AM02: repeated entity | 1 / 1 | Final action remains one group despite longer history. AM02_E1 passes. |
| AM03: topic reset | 2 / 4 | Final notebook action remains one group and excludes the completed card/person assignments. AM03_E1 passes. The initial card instruction now splits into four groups instead of two; this is an additional grouping sensitivity, not proof of higher human demand. |
| AM04: joint fresh bindings | 2.25 / 4 | Actual comparison still has one group; the continuation has two and omits Ben's mapping. AM04_E1 and AM04_E2 still fail. The peak of four occurs during introduction and includes the generic phrase “this task.” |
| AM05: nested conditions | 2.5 / 4 | Outcome retains red switch, blue switch, bell, and gate action as distinct groups. AM05_E1 now passes; AM05_E2 is supported as a source-membership distinction, not an exact four-slot claim. |
| AM06: single condition | 2 / 2 | No profile-only switch conditions are invented. AM06_E1 passes. |
| AM07: unfamiliar osmosis | 4 / 4 | Supported unfamiliar-term/prerequisite concerns remain. AM07_E1 passes; AM07_E2 remains supported in its narrow membership sense. |
| AM08: familiar osmosis | 4 / 4 | The explicit technical knowledge still removes the supported unfamiliar-term concern. AM08_E1 passes; AM08_E2 remains supported narrowly. Equal counts are permitted. |
| AC01: fresh joint assignments | Unavailable | `upstream_invalid_response`; AC01_E1 and AC01_E2 are not assessable. No accepted result and no retry. |
| AC02: fresh condition then release | 2 / 3 | Lamp and door conditions remain represented at the package action; final circle-drawing group contains only the current drawing action/object. AC02_E1 and AC02_E2 pass, with the segmentation limitation below. |

For the reused set, seven of nine firm expectations pass and two fail, compared with six passes and three failures in the first run. All four qualitative per-case reviews are supported within their stated narrow scope. For the fresh set, two firm expectations pass and two are not assessable because the entire AC01 request failed. These descriptive counts are not a learner-accuracy estimate or a benchmark success rate.

### The remaining comparison failure

AM04 clause `s3` still groups `Compare`, `all three person-code pairs`, the timing phrase, and all three prior person-code references under `s3-memory-c8`. The new coordination judgments select `independent` for Ava, Ben, and Cora, but their reported confidences are 0.17, 0.52, and 0.45; those judgments do not pass the override gate. The original grouping choices therefore continue to merge the bindings. In the next clause, Ava and Cora share the generic matching-action group, while Ben becomes background. Uncertainty is surfaced correctly, but the tentative point grouping still violates the explicit simultaneous-mapping instruction.

The larger passage peak does not repair this failure: clause `s2` introduces a separate group for the generic discourse phrase `this task`, alongside the three person-code groups. That increase is a diagnostic sign of possible over-separation, not evidence that the intended comparison is modeled correctly. Likewise, the card-placement instruction in AM03 now separates Ava and Ben from their corresponding card groups after the new guard classifies those names as independent. The frozen tests impose no exact total on that instruction, but this change should not be described as established greater demand.

### Condition retention, release, and the fresh-test limit

In reused AM05, the earlier red-switch occurrence `c1` is now retained as a separate group at the outcome. Its coordination judgment is `independent` with reported confidence 0.95, while the conflicting original background judgment remains visible through uncertainty. This fixes the specific missing-source-member failure from the first run.

Fresh AC02 includes the green-lamp condition, package-moving action, and door-unlocked condition at the outcome, then backgrounds every delivery-related source occurrence by `Draw a circle.` The final group is `Draw` plus `a circle`. This supports retention and eventual release for that input. However, the parser kept its initial conditional and action inside one analysis segment. It therefore does **not** independently establish generalization of the cross-segment fix; the original AM05 remains the relevant reused cross-segment check. No fixture was rewritten to remove this limitation after inspection.

### Numerical screens and usage

Every completed case still contains active-role uncertainty. All four strict confidence-qualified pair judgments consequently remain **unassessable**, not failed solely for having Low confidence. Separately, the selected-group directions are 1 versus 1 for repeated history, 4 versus 1 for joint mappings, 4 versus 2 for nested conditions, and 4 versus 4 for the knowledge contrast. They meet their numerical direction screens. Source inspection supports the history and condition distinctions, while it directly contradicts the intended joint-mapping distinction.

The nine completed responses report **368,968 input tokens**, **39,788 output tokens**, **75 provider requests**, and **$0.01549666** estimated cost. Their backend-reported times sum to **8.294 seconds**. Client elapsed time across all ten attempts, including the error, sums to **9.171398 seconds**. The failed request returned no usage, so these token/request/cost totals are incomplete for the full ten-attempt run; missing usage is not counted as zero.

The result supports a limited repair for the observed unfinished condition, alongside continued failure to preserve distinct mappings at their joint use. The fresh mapping challenge remains unevaluated. No claim of calibrated working-memory demand or broadly reliable semantic grouping is warranted by this run.

## Third run: all ten cases reused

The authorized ten-case run used `passage-2026-09-17.6` on 17 September 2026. All ten requests completed and their full responses are preserved in `active-memory-live-third.json` (unpublished historical local record). Both fixture hashes remain unchanged. The original eight and the two challenges are all reused checks in this run; even the previously rejected AC01 is not newly authored validation. No runner retries or replacement calls were made. Mechanical source-span, group-membership, prefix-reference, profile-echo, and response-contract checks found no defects. An independent frontend replay also preserved all ten returned groupings and their uncertainty.

**Completed tasks are released in these examples, but complex comparison grouping remains unreliable.** AM04 still collapses three distinct mappings at their joint use. AC01 now returns a result, but fragments its earlier assignments into separate key, locker, and label groups. The former can understate differentiation; the latter can inflate the displayed count. Neither result establishes a learner's actual memory requirement.

| Case | Selected mean / peak in .6 | Target behavior and assessment |
|---|---:|---|
| AM01: familiar sequence | 1 / 1 | Final closing action excludes unfinished writing. AM01_E1 passes; AM01_E2 remains supported. |
| AM02: repeated entity | 1 / 1 | Repeated notebook mentions share the current group instead of adding separate units. AM02_E1 passes. |
| AM03: topic reset | 1.5 / 2 | Final notebook instruction excludes the completed card/person assignments. AM03_E1 passes. The initial instruction now preserves two card/person groupings rather than the four fragments in .5. |
| AM04: joint fresh bindings | 2 / 3 | Comparison has one group; continuation has two, with all three mappings still inside the same matching-action group. AM04_E1 fails. AM04_E2 now passes narrowly because none of the three earlier code references is discarded as background at either target clause. |
| AM05: nested conditions | 3 / 5 | Red and blue conditions survive at the gate outcome. AM05_E1 passes; AM05_E2 is supported for the distinction between open conditions. An additional group containing only the earlier predicate `is` is a fragmentation concern, not evidence for five slots. |
| AM06: single condition | 2 / 2 | No switch conditions are invented from the profile. AM06_E1 passes. |
| AM07: unfamiliar osmosis | 4 / 4 | Supported vocabulary/prerequisite concerns remain for the explicitly unfamiliar term. AM07_E1 passes; AM07_E2 remains supported narrowly. |
| AM08: familiar osmosis | 4 / 4 | Explicit osmosis knowledge removes the supported unfamiliar-term concern. AM08_E1 passes; AM08_E2 remains supported narrowly. Equal selected counts are allowed. |
| AC01: joint key assignments, reused | 13/3 / 9 | AC01_E1 and AC01_E2 pass the narrow separation/retention constraints: distinct earlier assignment endpoints remain present and are not collapsed into one collective group or discarded. Their fragmentation does not establish coherent learned chunks or a correct nine-slot estimate; see below. |
| AC02: condition then release, reused | 2 / 3 | Both conditions remain at the package action; final drawing contains only `Draw` and `a circle`. AC02_E1 and AC02_E2 pass. The initial conditional remains one parser segment, limiting the cross-segment claim. |

For the original set, eight of nine firm expectations pass and one fails; all four qualitative reviews are supported within their stated narrow scope. The two reused challenge cases meet four firm separation/retention checks, with the material fragmentation limitation described here. These are descriptive judgments of selected source membership, not confidence-qualified count endorsements or an accuracy estimate. A rubric that only asks whether distinct source material remains separate cannot also certify that every separation is useful.

### Remaining collapse and fragmentation

AM04 clause `s3` still places `Compare`, the collective person-code phrase, the timing phrase, and `Ava's code`, `Ben's code`, and `Cora's code` in the single group `s3-memory-c8`. This time the coordination choices for those prior references are `ordinary`, `represented`, and `independent`, with confidences 0.41, 0.35, and 0.35. The revised assembly can preserve multiple independently selected bindings, but the semantic classifier does not select multiple independent representatives here. Clause `s4` now retains all three code references, improving the earlier deletion problem, while still merging them into the generic matching group. The introduction's peak of three again masks failure at actual joint use.

At AC01's inspection, the brass key, its earlier `locker` occurrence, and label `P.` occupy three separate groups. The silver key, its earlier `locker`, and `Q.` likewise occupy three separate groups. The black key and `locker R.` share another group; inspection/action words and the generic `assignments` phrase form two additional groups. Thus all distinct endpoints remain available, satisfying the frozen no-collapse/no-deletion checks, but the nine groups are not a principled estimate of nine independent cognitive chunks. Generic mentions of key and locker also join the black-key group. This is a concrete representation limitation that favorable retention checks do not resolve. The parser combines the black-key sentence and inspection in one segment, so the comparison also coincides with introduction of the third mapping.

AM05's red-switch condition remains active, but its earlier `is` is now a separate provisional group, yielding five rather than four groups at the outcome. AC02 similarly has provisional predicate-only groups during its completion sentence, though they disappear by the unrelated drawing task. These patterns show that the revised model can still count grammatical fragments without a demonstrated independent memory obligation. The frozen fixtures assert no exact correct count, so these are documented concerns rather than retrospectively added slot-total failures.

### Uncertainty and selected numerical directions

Every case contains at least one uncertain memory decision. All four strict pair judgments remain **unassessable** under the unchanged whole-case rule. Selected-group directions are nevertheless observable: repeated versus short history is **1 versus 1**; joint bindings versus familiar actions is **3 versus 1**; nested versus single condition is **5 versus 2**; familiar versus unfamiliar osmosis is **4 versus 4**. All meet the numerical screens, while source inspection still rejects the AM04 comparison grouping and raises inflation concerns elsewhere.

Requiring every decision in both complete cases to be confident is too restrictive as the sole engineering check of these numerical directions: one weak background judgment unrelated to a target makes the entire pair unassessable. It remains the frozen confidence-qualified rule for this report. Reporting the selected direction and inspecting the relevant memberships separately is useful; it neither removes uncertainty nor treats Low confidence alone as a semantic failure. Future evaluation can preregister more local confidence criteria, but none were substituted here after the results were seen.

### Usage, error diagnostics, and bounded retry

The ten accepted responses report **471,693 input tokens**, **47,625 output tokens**, **93 provider requests**, and **$0.01981111** estimated cost. Summed backend analysis time is **10.167 seconds** and summed client elapsed time is **10.250787 seconds**. All ten responses supplied usage; these remain provider-reported estimates. No additional evaluation calls were made after this ten-case run.

The cause of AC01's earlier .5 rejection remains unknown: that response predates the safe diagnostic reason codes, and no detailed provider log was retained. Separately, the root task observed an osmosis UI rejection on .6 with the fixed diagnostic code `choice_not_maximal`, identifying a selected choice inconsistent with the returned probability maximum. That observation does not retrospectively identify AC01's cause. No source text, probability values, credentials, or provider payloads are logged by the new diagnostics.

After this third run, the adapter gained one bounded retry for an invalid provider response, sharing the existing two-attempt limit with transient service errors. It sends the same body to the fixed origin and validates the replacement fully; another invalid result still fails closed. Successful replacement reports token usage as unknown because accounting from the discarded response is not trusted, and records the invalid-response retry count. Seven focused regression failures were observed before implementation; all 46 adapter tests then passed. This robustness change does not alter any saved result or repair the semantic grouping failures above.

The completed checks support improved release of completed material and retention of the tested open condition, while leaving a documented limitation for complex comparisons and chunk boundaries. Reused authored examples and uncalibrated decision confidences cannot establish accurate average or peak working-memory demand for learners.

## Subsequent osmosis diagnosis: assembly adds unsupported groups

A separately captured .6 response for the user's four-sentence osmosis passage is preserved in `active-memory-osmosis-final-diagnosis.json` (unpublished historical local record). Its selected clause-group counts are **1, 11, 1, 1**. This is a different request from the user's reported UI peak of 12; the saved response directly establishes the eleven-group instance only.

In its second clause, the primary memory answers select three separate roots: `pressure` (`c11`), `net water movement` (`c14`), and `the side` (`c16`). The remaining selected roles group with those roots or mark earlier material as background. The additional coordination guard changes these choices: it reactivates earlier `osmosis`, `a membrane`, `that`, and `blocks` despite their primary background decisions, and splits additional members including a repeated `water` occurrence away from their selected groups. These overrides turn three selected primary groups into eleven assembled groups. The increase is caused by software arbitration between conflicting model judgments, rather than by an explicit primary decision that eleven separate ideas are active.

This supplies concrete evidence that the added guard can manufacture count inflation while attempting to protect independent bindings. It does not establish that three is the true human working-memory requirement, or that every primary grouping is semantically correct. The earlier AM04 collapse is still a known counterexample to trusting primary grouping unconditionally. The next change is therefore being checked offline as an assembly change with conflicting coordination judgments retained for review, not as a new successful learner calibration. All previous live results above remain unchanged.

## Offline .7 assembly review of eleven saved responses

The revised assembly was applied through `_assemble_segment` to all ten saved third-run responses and the separately captured osmosis response. This made **zero network calls** and generated no new model decisions. The distinct work record `active-memory-offline-v7.json` (unpublished historical local record) records the assembly revision and file hash, source-record hashes, unchanged fixture hashes, full rebuilt responses, and before/after group counts. Original response prompt metadata and usage still identify their original .6 service calls; this is an offline counterfactual, not a live .7 validation run. All raw judgments and decision source IDs were preserved, and the mechanical source/group checks found no defects.

In .7, coordination judgments add review notes without reactivating background material or splitting primary groups. An already counted unknown root can receive tentative members. Multiple members selecting the same background anchor can share a provisional active representative while the background source itself stays excluded. These rules remove some assembly inflation; they do not correct wrong primary semantic choices.

| Saved case | .6 groups by clause | .7 offline groups by clause | .7 selected mean / peak |
|---|---|---|---:|
| AM01: familiar sequence | 1, 1, 1 | 1, 1, 1 | 1 / 1 |
| AM02: repeated entity | 1, 1, 1, 1, 1, 1, 1 | 1, 1, 1, 1, 1, 1, 1 | 1 / 1 |
| AM03: topic reset | 2, 2, 1, 1 | 2, 1, 1, 1 | 1.25 / 2 |
| AM04: joint fresh bindings | 2, 3, 1, 2 | 2, 3, 1, 2 | 2 / 3 |
| AM05: nested conditions | 1, 5 | 1, 5 | 3 / 5 |
| AM06: single condition | 2 | 2 | 2 / 2 |
| AM07: unfamiliar osmosis | 4 | 4 | 4 / 4 |
| AM08: familiar osmosis | 4 | 4 | 4 / 4 |
| AC01: joint key assignments | 1, 3, 9 | 1, 3, 7 | 11/3 / 7 |
| AC02: condition then release | 3, 3, 1, 1 | 3, 1, 1, 1 | 1.5 / 3 |
| Separately saved osmosis diagnosis | 1, 11, 1, 1 | 1, 3, 1, 1 | 1.5 / 3 |

For the captured osmosis passage, the second clause now follows its three primary groups: pressure/both-sides relation; net movement with the repeated water references; and the destination side with its dissolved-particle references. Earlier osmosis, membrane, `that`, and `blocks` remain background as originally selected. This is a verified removal of the identified override-driven inflation. Every clause remains uncertain; neither the revised mean of 1.5 nor the peak of 3 is validated human demand.

The original eight cases retain their third-run firm judgments: eight pass and AM04_E1 fails. The actual comparison still merges all three mappings. AM05 still retains the red-switch condition, but also retains the extra predicate-only `is` group because both were already selected as separate by the primary model. Removing the guard does not remove this primary fragmentation. All four strict pair judgments remain unassessable; their selected values remain 1 versus 1, 3 versus 1, 5 versus 2, and 4 versus 4. The four narrow qualitative reviews are unchanged.

AC01 exposes a tradeoff that must not be presented as successful simplification. At inspection, the earlier `locker` occurrence from the P assignment (`c3`) and the earlier `locker` occurrence from the Q assignment (`c7`) now join the generic locker reference `c15`, which joins the black-key/locker-R group. Brass and silver keys and the P and Q labels remain separate fragments. Thus the result keeps all endpoint source IDs, but merges distinct locker representations across assignments and does not preserve coherent separate pairings. **AC01_E1 fails for assignment preservation. AC01_E2 passes its no-deletion part but fails its non-interchangeability requirement, so its full firm expectation fails.** These replace neither the .6 result nor its recorded narrow passes; they are findings of the separate offline .7 assembly. A lower peak of seven does not demonstrate a better representation.

AC02's two firm expectations still pass: the lamp and door constraints remain at the action, and the final drawing excludes the completed delivery task. Its initial one-segment limitation remains. The intermediate completion sentence now groups its tentative predicate members instead of counting each separately. AM03 has a similar reduction in its completion sentence while its final topic-reset target stays unchanged.

The offline change resolves a reproducible software source of overcounting, while leaving known primary-model errors and a loss of assignment separation in the reused challenge. It is appropriate to describe the displayed values as uncertain grouping estimates. This replay supplies no new evidence of learner calibration, and it does not establish that systematically lower counts are preferable.
