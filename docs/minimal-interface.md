# Minimal interface

September 17, 2026. The user's second simplification request supersedes the visible copy and layout in the earlier concept. This is a pruning pass within the same design system.

The default surface now contains the source field, five slot choices, Check, and a small Context disclosure. After analysis it adds a short result, Sentences, and More. The header, title, subtitle, duplicate source labels, large result panel, repeated instructions, repeated sentence quotation, and duplicate familiarity editor are removed.

Context contains learner assumptions, examples, and brief help. More contains both exports and analysis details. Sentence review retains exact highlighted evidence, uncertainty, teaching actions, earlier-source navigation, and grouping controls. Familiarity is edited once in the grouping panel. Accessible names remain even where visible labels were removed. The backend, Jev prompt, source extraction, scenario rules, and export payloads are unchanged.

Validation: 30 existing frontend tests passed and the production build passed. Live browser checks covered analysis, sentence/evidence/grouping disclosures, access to both export formats, context and help, and cancellation. The compact action swaps Check for Cancel; cancellation explicitly suppresses form submission and uses separate button instances so it cannot inadvertently start another check. The cancelled state remained stable after the provider could have returned. Desktop and mobile screenshots are `minimal-desktop.png` and `minimal-mobile.png`.

Results retain conditional wording, assumed-element counts, and a coverage qualifier where needed. Full limitations remain available in help and analysis details. This interface reduction does not validate the underlying working-memory estimate.
