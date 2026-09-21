# Connection lines

The passage view draws a line between two source occurrences when Jev classified a direct relation between them and a separate source check confirmed it. This page explains what a line is, what it is not, how to read the drawing, and where the lines are known to be wrong or missing.

## What a line is

A line is one accepted **semantic connection**: an exact pair of source occurrences, a relation kind, and two Jev decisions behind it. The first decision classifies the pair (`connection_*` judgment). The second audits that claim against the source text (`verify_connection_*` judgment). A line is drawn only when both pass the support rule (confidence at least 0.55, top probability at least 0.60, margin at least 0.15) and the audit answers `confirmed`. Both decisions are averaged over `PASSAGE_JEV_SAMPLES` calls (default 2).

Relation kinds and their colors:

| Kind | Color | Meaning | Example |
|---|---|---|---|
| Participant (`predicate_argument`) | green | an action or state and its subject, object, location, or recipient | water → crosses; crosses → a membrane |
| Same referent (`same_referent`) | dotted blue | two occurrences that name the same particular thing | the side → that side; the cat → it |
| Property (`property`) | purple | an attribute assigned to its bearer | The red ball → round; pressure → equal |
| Condition or cause (`condition`, `cause`) | orange | a stated condition and its outcome, or a stated cause and its effect | equal → net water movement; enters → can increase |
| Comparison (`comparison`) | red | the two operands of an explicit comparison | |

Every accepted line in the passage is drawn as soon as the analysis lands, at reduced opacity. Selecting a slot in the inspector narrows the drawing to that slot's lines at full strength; closing the inspector brings them all back. Hover any line to read it as "from — relation — to". The legend beside the load key names the colors.

Lines that span text lines are routed through the left or right margin. Each text line gets its own lane per path, so two routes never share a horizontal run.

## What a line is not

A line is not a slot. The count at each reading step is primary active groups plus accepted extra relationship units, and a connection only becomes an extra unit when relationship accounting judges it a separate binding that no counted group already represents (see [architecture](architecture.md)). Most lines describe structure inside a group that is already counted once.

A line is also not a load indicator on its own. What costs working memory in sentence processing is holding a dependency open and resolving it across intervening material (dependency locality). By that account:

- **Adjacent bindings carry almost no load.** "lets → water" and "water → crosses" close the moment the second word arrives. They are correct, and the app needs them to form groups, but they tell an educator little.
- **Lines that cross a clause or a sentence carry the load.** The condition "equal" held open until "net water movement", the cause "enters" resolved at "can increase", and "the side" retrieved again as "that side" in the next sentence are the relations a reader has to keep active.

A future refinement is to weight each line by the number of candidates between its ends, which the response already makes possible because every endpoint and candidate carries exact offsets.

## How pairs are proposed

Jev only judges pairs the local parser nominates. Pairs come from four sources (backend/semantic_connections.py, `propose_connections`):

1. **Grouping:** an occurrence and the anchor it was grouped with.
2. **Dependency neighbours:** an occurrence with its parser head or grandparent.
3. **Shared head:** arguments that share one head are paired directly when that head is a bare copula ("the ball is round"), is not itself a candidate (a preposition), or is the clause a subordinate clause conditions or causes. A subordinate copula clause is represented by its complement ("equal" in "if pressure is equal"). Without this rule the copula becomes an endpoint and pairs like "movement → the side" or "equal → net water movement" are never asked. At most five arguments per head are paired.
4. **Reference:** a pronoun, demonstrative, or repeated wording with each assessed prior mention.

## Known limits

These are measured on the live model with the shipped prompt (`passage-2026-09-21.2`) and are documented so that a missing or odd line can be recognised for what it is.

- **Parser errors survive into the lines.** In "water crosses a membrane that lets water through but blocks dissolved particles", spaCy tags "dissolved" as a past-tense verb with "blocks" as its subject. The result is a "dissolved → particles" line and no line from "blocks" to its object. A rule that merged the participle into the noun was tried and reverted because it also swallowed real clauses such as "but rivers carved valleys". In "Mark the satellite's position at perigee on the orbit diagram", the parser attaches "on the orbit diagram" to "perigee", so "Mark → the orbit diagram" is never proposed.
- **Repeated mass nouns are rarely linked.** Four mentions of "water" in one passage score 0.42 to 0.51 for same referent, below the gate. The prompt deliberately refuses identity from shared vocabulary alone.
- **Some good pairs sit at the gate.** In the nested-condition evaluation case, "on → START" confirms at about 0.51 and "empty → START" is contradicted at low confidence. "y → 5" classifies as a property at about 0.54. Averaging two samples keeps these from flipping at random but does not move their mean.
- **Answers vary between runs.** Identical requests return probabilities that differ by up to 0.08, so a re-run can add or drop a line near the threshold. The sampled average halves the rate of such flips; it does not remove them.

## Accuracy record

On 2026-09-21, all accepted lines from a live run of the ten evaluation cases and four probe passages were checked by hand against the source text: 90 of 94 held up, and the four doubtful ones were an idiom split into verb and object ("Keep → mind", twice), a parser split of "the blue token", and one repeated-verb identity line. After the shared-head proposal rule and the confirmation-rule changes, the same set draws 102 lines, with property lines rising from 1 to 10 and every firm evaluation expectation still passing. Details are in the [2026-09-21 benchmark record](evaluation/2026-09-21-live-benchmark.md).
