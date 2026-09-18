# Reading map

Current connection behavior is described in [Semantic connection correction](semantic-connections.md). It supersedes the original grouping-anchor lines below: only separately classified and confirmed semantic relationships now draw a line.

The [provisional-score correction](provisional-estimates.md) separates usable Jev grouping estimates from complete relationship accounting. An unresolved supplementary connection audit lowers confidence but no longer grays out every otherwise available reading-step estimate. Missing primary analysis remains gray. Drawn lines still require the same independent source checks.

The existing results gain one continuous highlighted passage. Color represents the current estimated active group count relative to the selected 1–5 slot budget. Clicking text opens its reading step: numbered groups, exact source words, and the explicit connections between them. Earlier source words remain selectable. Average, peak, confidence, grouping edits, downloads, and grade remain available.

The model evaluates meaningful reading steps, not every word. A step has one estimated load; word marks show membership in its proposed groups. This avoids inventing a precise word-by-word memory measurement. No extra slot is charged merely for a line connecting words. Unknown assessments are gray, never zero. Only an explicit background decision establishes a proposed release; absence from a bounded candidate pool is not a release.

## Implementation plan

1. Extend `backend/extraction.py` to split complete predicate/subordinate boundaries while preserving noun phrases and UTF-16 source spans. Keep Jev as the semantic judge, with improved coherent-idea instructions. Add `reading_trace` source provenance and test releases, unavailable decisions, conditions, lists, and Unicode.
2. Add `web/src/lib/memory-trace.js`: derive source groups from current editable scenarios, divide the exact passage into reading-step parts, preserve explicit anchor links, and distinguish releases from untracked earlier sources. Test exact text reconstruction, merge/split effects, noncumulative counts, partial decisions, and source membership.
3. Add `PassageHeatmap.jsx` and `heatmap.css` in the existing white, restrained design. Keep the initial view broad; reveal detail on click with keyboard-accessible step controls and source groups. Connect the existing sentence review via one detail action.
4. Integrate in `AnalysisPanel.jsx`; run existing tests and production build. Restart localhost and check a live passage, click/step/group interactions, capacity changes, unavailable behavior, desktop and narrow layout.

No new provider, credentials, public deployment, or decorative UI is required. Finer segmentation and clearer provenance improve inspectability; they do not establish scientific accuracy of the slot estimates.

## Verification

- 205 backend tests and 108 frontend tests pass; the production build passes.
- Live osmosis analysis produced eight reading steps and changes within sentences. A second final check encountered a provider timeout; the error remained visible and no fabricated result was accepted. Retrying succeeded on the final build: counts `[1, 2, 1, 1, 2, 1, 1, 1]`, average displayed as 1.3, peak 2, both Low confidence.
- Live ordinary actions produced four one-group steps. Exact earlier source IDs were explicitly released as the next action began; no cumulative count was added.
- Browser checks cover selecting a step, selecting a group, exact earlier-word highlights, proposed links, advancing from two groups to one, and changing the slot budget without a new request.
- A 390 px viewport had a 390 px document width and a 358 px reading surface: no horizontal overflow. Source words and rails wrap; step controls remain available.
- Independent review caught and corrected repaired-anchor links, release claims across missing assessments, omitted custom members, and keyboard focus restoration.
- Closing the inspector returned focus to the selected text in the actual browser. The final narrow view was inspected visually after replacing atomic button boxes with inline reading text; highlights flow continuously and sentence peak badges stay with the sentence.

The existing design is preserved: white page, serif passage, small sans-serif controls, green selection, and open rows rather than new cards. Heat colors progress from pale yellow to red. Detail starts closed. Overlapping source spans show one group badge, and occupied slot numbers stay compact after release. Native inline reading text preserves continuous wrapping; Enter and Space activate each step.

The semantic limitations in `active-memory-evaluation.md` still apply. In particular, multiple bindings may be grouped too broadly, parser errors remain possible, and fewer fragments are not proof of a more accurate memory estimate.

## Word-to-word lines — 18 September 2026

Selecting a reading step now selects its group with the most explicit links and draws those links over the source passage. Selecting another numbered group changes the lines. SVG paths attach to exact UTF-16 text ranges, excluding slot badges; cross-line connections use the side margins. Endpoints are dots: these are grouping relationships, not causal arrows. Uncertain links are dashed and identified individually in the accessible text list. A drawn line does not add a slot.

The overlay does not intercept pointer events. Positions update after wrapping, resizing, scrolling, fonts loading, grouping edits, and new analyses. Closing details removes the lines and returns focus to the selected reading step. The production build and 114 frontend tests passed; an independent review checked source offsets, explicit-edge filtering, layout cleanup, and accessibility. Live browser verification matched four drawn connections to four listed connections and confirmed exact source slices.

At 390 px, the settled document width was also 390 px and the SVG width was 358 px. Three drawn links matched the three listed links after selecting another group. Toggling that group off removed all paths. Desktop and mobile screenshots are saved as `connection-lines-desktop.png` and `connection-lines-mobile.png`; temporary viewport settings were reset.

See [Research and use](research-and-use.md) for the evidence behind the design and a practical workflow. This visualization adds inspectability; it does not change or validate the underlying slot estimates.
