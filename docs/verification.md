# Passage verification — September 17, 2026

This records the original interface. The subsequent 1–5-slot, whole-passage-first revision is documented in [simplification.md](simplification.md). The original semantic evaluation below remains unchanged.

Passage is installed and running on `http://127.0.0.1:8765`, using the configured TypeSafe key and real Jev responses. The delivered application is a working experimental teaching aid. It has not been validated against educators or student outcomes.

## Engineering checks

- **83 backend checks passed** in 3.04 seconds. These cover original-source evidence, UTF-16 offsets including emoji and repeated phrases, prefix isolation, input limits, response validation, bounded batching, shared concurrency, retries, cancellation, safe errors, and loopback request protections.
- **15 frontend checks passed**. They cover exact highlighting, stale-source rejection, source occurrence identity, grouping and splitting, confirmation invalidation, local budget comparisons, draft exports, unavailable usage, and uncertainty-only presentation.
- The production frontend build passed. Launch scripts passed shell syntax checks. The installed runtime and language model were exercised by real analyses; a fresh installation on another machine was not tested.
- Two warnings concern deprecated interfaces in the development test client. No test failed.
- A credential-pattern scan found no supplied API key in the delivered source, built frontend, documentation, or evaluation records. Configuration remains in the private workspace file outside this folder.

## Real Jev evaluation

The final run used **jev-1.13.0**, prompt **passage-2026-09-17.2**, and **spaCy en_core_web_sm 3.8.0**. All ten authored passages completed. These are reused synthetic checks following recorded repairs, not an untouched benchmark or student validation.

| Recorded result | Final run |
|---|---:|
| Completed cases | 10 of 10 |
| Targeted firm textual expectations met | 11 of 11 |
| API requests | 24 |
| Input / output tokens | 111,501 / 16,369 |
| Estimated list-price cost | $0.00468304 |
| Median case duration | 0.533 seconds |
| Case duration range | 0.403–2.051 seconds |

The cost is calculated from returned usage, not verified billing. It excludes earlier attempts, diagnostic requests, and browser testing. Timing describes these short passages on this machine, not a performance guarantee for maximum-size inputs.

The tests observed the intended distinctions between an unfamiliar and explicitly known term, a definition before and after its use, ambiguous references, nested conditions, and repeated versus distinct assignments. Independent inspection found no source-anchor defects in 22 segments, 93 candidate spans, 37 flag-evidence spans, and 32 backward source links.

The expectation passes do **not** mean all suggestions were correct. Review prompts remain on some familiar prose, generic integration explanations can overstate what a selected phrase establishes, and one ambiguous-reference case still privileges one possible earlier entity. The repetition example retains separate source occurrences; the software does not automatically prove that those occurrences form one cognitive unit. Jev judgments can vary between runs. No slot-count or overload ground truth was supplied by these fixtures.

The final output includes auxiliary uncertainty categories beyond the original five-feature fixture allowlist. The evaluation records this schema deviation separately; those categories are review notices, not established student difficulties.

See the [full final evaluation](evaluation/live-v2-evaluation-review.md), [original evaluation](evaluation/live-evaluation-review.md), [unchanged fixtures](evaluation/evaluation-cases.json), [rubric](evaluation/evaluation-rubric.md), and [final returned data](evaluation/live-v2-reused-full.json). Earlier failed attempts remain in the same folder.

## Repairs driven by testing

- Rounded Jev probability distributions could total 0.99 and fail an overly strict validator. The validator now accepts a bounded rounding envelope for hundredth-precision wire values, preserving the values and rejecting malformed answers.
- Ordinary paragraphs could exceed a request-size limit because many independent questions repeated their context. Requests now split into bounded batches while preserving every question and its available source prefix. The default example covers 81 questions in eight requests; no question is silently dropped.
- Cancelling an outer web request could leave an occupied analysis slot. Cleanup now releases it even if cancellation interrupts cleanup itself.
- Uncertain negative and conflicting decisions could appear as positive repair instructions. These now use neutral review wording. Version 2 also distinguishes reference ambiguity from unfamiliar vocabulary and missing background knowledge. This removed the extra categories from the tested ambiguous-pronoun clause.
- Scenario additions originally exposed later source concepts, and missing usage could appear as zero or crash formatting. Both were corrected before delivery.

## Browser verification

The final production interface was exercised in the in-app browser using real API results, including the full default paragraph.

| Flow | Observed result |
|---|---|
| Analyze and inspect exact source | Real flags and earlier-source links displayed |
| Change learner profile | Existing analysis cleared immediately |
| Cancel a running analysis | Canceled state displayed; source/profile preserved |
| Four-element scenario, budget four then three | Confirmed count remained four; comparison changed to budget crossed |
| Group two elements, then split | Count changed four → three → four; edits required confirmation |
| Confirm grouped scenario at budget three | Displayed “Within this scenario” |
| Readable export | Download action exercised; report structure checked by automated tests |
| Help dialog on mobile | Opened, fit within the viewport, closed normally |
| Responsive layout | No horizontal overflow at 1280px, 1536px, or 390px CSS widths |

The browser viewport was reset after responsive checks. Screenshots capture the native 1280×720 desktop view and the 390×844 mobile view. The 1536×1024 CSS layout was also checked; the browser's large-viewport screenshot did not preserve that framing, so it is not used as the final screenshot.

## Design comparison

The generated [design concept](design-concept.png) and final [desktop view](desktop.png) were visually inspected. The app implements the design with HTML/CSS, not a flattened image.

| Element | Comparison and intentional change |
|---|---|
| Wordmark and heading | Forest-colored serif wordmark, serif main heading, and restrained sans-serif controls retained |
| Main composition | White canvas, two balanced columns, cool panel backgrounds, thin borders, and compact corners retained |
| Passage editor | Large source field, learner context, slot controls, and full-width green action retained; presentation and privacy details added |
| Pressure map | Numbered rail and source rows retained; persistent amber/blue indicators distinguish supported suggestions from uncertainty |
| Evidence and actions | Source chips and teaching guidance retained; uncertain checks collapse beneath supported findings to reduce noise |
| Content and state | The example was corrected to qualified osmosis/pressure wording; results appear only after a real analysis, with genuine empty, loading, cancellation, and error states |
| Mobile | Columns stack, fields remain within the viewport, and the presentation selector remains readable; see [mobile](mobile.png) and [mobile results](mobile-analysis.png) |

## Practical limits

The initial scope is English instructional prose: 6,000 UTF-16 characters, 24 segments, and 100 candidate occurrences. Learner knowledge and the teaching goal are assumptions. Spoken delivery does not model timing or intonation. Detailed dependency checks select at most twelve earlier candidate occurrences per clause, with an explicit coverage note when that selection narrows the check; the available prefix still informs the other judgments.

Slot scenarios compare educator-confirmed membership and grouping against the chosen budget. They do not transform model confidence or word counts into measured working-memory occupancy. Real educator annotation and learner studies are still needed to establish instructional usefulness and calibrated overload prediction.
