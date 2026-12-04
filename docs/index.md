# Documentation guide

Passage is an experimental Jev-powered teaching review tool. Current guides describe the source in this repository. Historical research, evaluation reports, and screenshots document earlier decisions and failures; they are retained for traceability and are not all descriptions of the present interface.

## Start here

| Guide | Use it for |
|---|---|
| [README](../README.md) | Purpose, installation, configuration, running the app, and repository policies |
| [Setup](setup.md) | Installation, server configuration, and first launch |
| [Troubleshooting](troubleshooting.md) | Diagnosing setup, provider, analysis, and interface problems |
| [Architecture](architecture.md) | Analysis phases, source identity, relationship accounting, scoring, confidence, and trust boundaries |
| [Domain glossary](../GLOSSARY.md) | Shared meanings for occurrences, reading steps, groups, connections, accounting claims, and educator scenarios |
| [Local API](api.md) | Health/analyze requests, response contracts, UTF-16 offsets, limits, cancellation, and errors |
| [Development](development.md) | Source layout, local tests, builds, live evaluation, and safe changes |
| [Research and practical use](research-and-use.md) | How to supply learner context and interpret estimates |
| [Provisional estimates](provisional-estimates.md) | Current behavior when usable Jev primary groups coexist with unresolved relationship checks |
| [Connection lines](connection-lines.md) | What the lines between words mean, their colors, which ones indicate load, and known parser limits |
| [Changelog](../CHANGELOG.md) | What changed, by date |

The selected prompt is `passage-2026-09-21.2`. Current frontend scoring uses `relational-provisional-counts-v2`: primary Jev groups plus accepted extra relationship units, with Low confidence and provisional labels when supplementary accounting is unresolved. Missing primary analysis still has no automatic count.

## Repository policies

- [Security](../SECURITY.md): credential handling, data boundaries, and reporting a security concern.
- [Licensing](licensing.md): ownership, access permissions, and the applicable license terms.
- [Contributing](../CONTRIBUTING.md): contribution expectations and review workflow.
- [Third-party notices](../THIRD_PARTY_NOTICES.md): dependencies and their separate notices.

## Research and model development

| Record | Status and scope |
|---|---|
| [Relational memory research](relational-memory-research.md) | Research review and motivation; its version `.10` observations are historical |
| [Relationship cases](relational-memory-cases.md) | Authored structural diagnostics and proposed discriminating comparisons |
| [Relationship accounting](relational-accounting.md) | Implementation history and rationale for explicit extra relationship units and checks |
| [Relationship verification](relational-verification.md) | Historical strict-gate evaluation, known semantic failures, rejected revisions, and remaining validation needs |
| [Semantic connections](semantic-connections.md) | Source-confirmed lines and the earlier `.10` connection work |
| [Active memory](active-memory.md) | Earlier active/background grouping design and assumptions |
| [Active-memory evaluation](active-memory-evaluation.md) | Earlier live evaluation, not measured student performance |
| [Load estimates](load-estimates.md) | Original average/peak scoring design; current availability behavior is in provisional estimates |
| [2026-09-21 live benchmark](evaluation/2026-09-21-live-benchmark.md) | Current record: the live measurements behind sampling, gated units, prompt fixes, and connection proposals, with raw JSON |

The strict-gate report includes unavailable averages that the current provisional-scoring fix restores. That repair improves usability; it does not erase the report's semantic errors or establish empirical accuracy. A green software test is not a validated working-memory prediction.

## Historical interface and engineering records

- [Reading map](reading-map.md), [minimal interface](minimal-interface.md), [simplification](simplification.md), and [design system](design-system.md) explain successive interface decisions. Associated screenshots show those versions.
- [Long passages](long-passages.md) explains replacing the old candidate-occurrence cap with bounded request batching.
- [Service recovery](service-recovery.md) explains malformed-answer handling and preservation of valid decisions.
- [Earlier verification](verification.md) records initial software/browser checks; later test totals are in the development guide and provisional-estimate report.
- [`evaluation/`](evaluation/) contains earlier authored cases, rubrics, live development records, and evaluation reviews. These records are development evidence, not a benchmark of measured student overload.

For the current answer to “why did this number appear?”, inspect the local JSON export: it preserves the model and prompt revision, raw validated decisions, primary groups, accepted relationship units, review history, current educator edits, source references, and scoring-method version. The average and peak are derived in the frontend; there is no hidden numeric overload score returned by the provider.
