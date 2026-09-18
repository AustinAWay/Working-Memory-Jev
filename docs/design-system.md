# Passage design system

Current interface: see `minimal-interface.md`. The later user request removes the header, hero, visible field headings, result framing, and repeated copy from the earlier concept below. Preserve its white background, restrained green controls, source typography, and progressive disclosure. The current default surface is source → slots and Check → compact result, with everything else tucked away.

Current reference: `simple-design-concept.png`, generated with the built-in image tool. The user-authorized simplified design replaces the earlier two-column reference. No screenshot or generated image is used as interactive UI.

- Page: true white. Thin cool-gray #d5dde7 borders and restrained 6–7px corners; optional learner context sits on near-white #f7f8fa.
- Accent: forest green #285d52. Text: ink #152030 with muted blue-gray details. Amber denotes a suggested budget crossing, blue-gray denotes review, and pale green is reserved for complete-coverage results with no flagged issue.
- Type: Georgia serif wordmark, headings, source passage, sentence text, and primary controls. Native system sans-serif is used for secondary notes and detailed context. Main heading is 36px on desktop; source text is 18px with generous leading.
- Composition: small header above one centered 850px column. The source editor comes first, followed by five memory-slot buttons (1–5, default 4), Check passage, and collapsed optional learner context. No tabs, rail, slider, steppers, or side-by-side result panel.
- Core copy: Passage; How it works; Check the load.; Start with the whole passage. Look closer only where needed.; Your text; Example; Memory slots; Check passage; Learner context; Whole passage; Show N sentences; Sentences to review; Review words & connections; Download review.
- Hierarchy: after a real request, show only the whole-passage summary. Show N sentences reveals original sentence rows, all initially closed. Opening a sentence reveals exact source evidence and a teaching action. Word/connection review and editable grouping assumptions remain under deeper disclosures.
- The concept's illustrative “Potential overload” is intentionally narrowed to “May exceed your N-slot budget” for draft groupings. Sentence and passage counts use the largest current clause grouping, never a sum or average across sequential clauses. Suggested elements are a starting point, not measured memory load.
- Functional extensions: live progress/cancel and errors; local slot changes; optional goal, familiarity and presentation; exact UTF-16 source validation; grouping/splitting and confirmation; user-triggered downloads. Technical coverage notes, usage, and methodology remain inside collapsed details.
- Responsive behavior: retain the same single-column order; place Check passage below the five slot choices on small screens. Long source text and deeper review content wrap within the viewport.
- Example text in the concept is illustrative; implementation examples must be scientifically coherent and results must come from actual Jev responses. No fixed illustrative count is presented as a real result.

Visual direction: a restrained editorial teaching tool with a broad-to-narrow review flow. No decorative media, gradients, fake metrics, or additional navigation. Previous-run comparisons are not displayed because separate checks may concern unrelated passages.
