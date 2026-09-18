# Semantic connection correction

18 September 2026. Current prompt version: `passage-2026-09-17.10`.

The earlier display treated a selected memory-group anchor as a semantic connection. That was too strong: several phrases can be grouped without every pair referring to the same thing or having a direct relationship. In the user's osmosis passage, it connected generic particles to a later particular quantity, and connected unrelated occurrences of “is.”

The current pipeline separates those decisions:

1. Each reading step receives the complete available passage prefix, grade, goal, stated prior knowledge, and presentation mode. Source occurrences carry exact UTF-16 offsets, sentence/clause references, and fallible grammar hints. Future clauses and future parser heads are excluded from the model context. Memory groups are recomputed at each step.
2. Group anchors, available grammatical dependencies, and possible references nominate word pairs. Explicit comparison operands can be proposed across different memory groups. Proposal generation is bounded by the active candidate pool and is not an exhaustive semantic parse.
3. Jev classifies each proposed pair as a particular referent relationship, predicate/participant, property, condition, comparison, cause, none, or unknown. Repeated vocabulary and group membership alone do not establish any of those relationships.
4. A separate, relation-specific check challenges every supported positive classification against its exact endpoints. It checks distinctions such as container versus contents, location versus occupant, and actual predicate versus two participants in an omitted predicate. The first decision's confidence is withheld from this check.
5. A line requires supported positive decisions in both checks. A rejection, uncertainty, or unavailable decision does not draw a line. Each accepted line retains both decisions in the downloadable analysis. The check does not merge groups, add slots, or alter the memory count.

The interface keeps the existing source highlights and lines, adding the relationship label in the selected group's compact link list. A verified relationship may cross two memory groups. Removing either endpoint during an educator edit removes its line; editing a group cannot create new semantic evidence. Missing legacy semantic data draws no links.

“Supported” uses the existing engineering thresholds: confidence at least .55, winning probability at least .6, and a margin of at least .15. These are filtering rules, not calibrated correctness probabilities. Two model checks can share errors. More context and verification do not establish psychological validity or an exact student memory requirement.

## Preserved evaluation

Ten authored pair checks were frozen before the first live connection run (fixture SHA-256 `5a6e8ecb5914271387df27d1b58d6853bbd32e884f1b30e03671a96d03d34810`). They include five positive and five negative examples. The first `.9` classification-only run matched nine expected labels and displayed all five intended positive links. It also confidently misclassified two bare “is” occurrences as a condition link. The full osmosis run revealed additional false identities, including a quantity of particles versus its side and a location word versus pressure. Those results are retained in the workspace; they motivated the separate confirmation step rather than being discarded.

The later confirmation checks reuse those cases and are regression checks, not a fresh held-out benchmark. Pair audits test classification separately from candidate-proposal coverage. A positive pair omitted by the active candidate pool remains a missed connection even if a forced audit would classify it correctly. No student outcome study has been performed.

The `.10` replay displayed none of the five unwanted negative pairs and four of the five intended positive pairs. The valid conditional pair was classified correctly but its confirmation was too uncertain (.43 confidence), so the line was omitted. The false bare-auxiliary condition was explicitly rejected by confirmation. These outcomes disclose both the reduction in false lines and the cost in missed links; thresholds were not lowered to make the remaining positive pass.

The full osmosis replay removed the generic-particles link, the contents-to-side identity, the location-to-pressure identity, and the noun-to-noun predicate claim. It retained direct action/participant links, the side→that side reference, and pressure→This pressure. Its suggested group counts were `[1, 1, 3, 1, 2, 1, 1, 1]`, showing that connection filtering does not simply force a lower memory score. The fragment around “blocks dissolved particles” still exposes parser/grouping uncertainty; no accuracy claim is made for that peak.

Verification: 233 backend tests, 156 frontend tests, and the production build passed. The saved full provider response passed the frontend's source and decision validation. Browser checks on the user's passage showed the corrected word links, matched three SVG paths to three listed relations, verified every highlighted source slice, and found no horizontal overflow at 390 pixels. Decorative connector strokes between mere group members were removed so only checked relationships are drawn as lines.

Repeated live browser checks also showed grouping variability: one run reported a peak of 3, another 2, both with Low confidence. The reported particle connection stayed absent. This variability is another reason not to treat the numerical estimates as calibrated measurements.
