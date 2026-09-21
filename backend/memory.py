"""Resolve acyclic source-role decisions into fresh, reviewable active groups.

Semantic dependencies remain evidence. Only explicit active-role decisions enter
these groups; neither source occurrence counts nor familiarity imply occupancy.
"""

VERSION = 'active-groups-v1'


def assemble_memory(segment, concepts, answers, supported):
    current = [c for c in concepts if c['segment_id'] == segment['id']]
    prior = [c for c in concepts if c['segment_id'] != segment['id']
             and c['end'] <= segment['start'] and f'memory_{c["id"]}' in answers]
    pool = current + prior
    lookup = {c['id']: c for c in pool}
    groups, roots, decisions, active_certainty = {}, {}, [], {}
    independent_representatives = {}
    background_ids, inactive_replacements = set(), {}
    processed, pending_joins = set(), {}
    notes = []

    def provisional(candidate, confidence, note):
        cid = candidate['id']
        groups[cid] = [cid]
        roots[cid] = cid
        active_certainty[cid] = False
        notes.append(note)
        return {'concept_id': cid, 'role': 'unknown', 'anchor_id': None, 'confidence': confidence, 'certainty': 'uncertain'}

    for candidate in pool:
        cid = candidate['id']
        answer = answers.get(f'memory_{cid}')
        confidence = answer['confidence'] if answer else 0
        choice = answer['choice'] if answer else 'unknown'
        reliable = bool(answer and supported(answer))
        if not reliable and choice != 'unknown':
            notes.append('Some active-role choices are tentative. The suggested grouping follows those choices; uncertainty does not add extra elements or reactivate background information.')
        coordination = None
        independent = False
        if candidate['kind'] == 'concept':
            coordination_answer = answers.get(f'coordination_{cid}')
            coordination_choice = coordination_answer['choice'] if coordination_answer else 'unknown'
            coordination_reliable = bool(coordination_answer and supported(coordination_answer) and coordination_choice != 'unknown')
            coordination = {'choice': coordination_choice,
                'confidence': coordination_answer['confidence'] if coordination_answer else 0,
                'certainty': 'supported' if coordination_reliable else 'uncertain'}
            if not coordination_reliable:
                notes.append('Some coordination checks are uncertain. They require review without changing the primary active grouping.')
                reliable = False
            independent = coordination_choice == 'independent'
        certainty = 'supported' if reliable else 'uncertain'
        if not answer or choice == 'unknown':
            decisions.append(provisional(candidate, confidence,
                'Some active roles are unknown. They remain provisional active representations; selected coherent members may join them with uncertainty.'))
        elif choice == 'background':
            background_ids.add(cid)
            decisions.append({'concept_id': cid, 'role': 'background', 'anchor_id': None, 'confidence': confidence, 'certainty': certainty})
        elif choice == 'separate':
            groups[cid] = [cid]
            roots[cid] = cid
            active_certainty[cid] = reliable
            decisions.append({'concept_id': cid, 'role': 'separate', 'anchor_id': None, 'confidence': confidence, 'certainty': certainty})
        elif (choice.startswith('with_') and choice.removeprefix('with_') in lookup
                and choice.removeprefix('with_') not in processed and candidate['segment_id'] == segment['id']):
            # The current subject joined an earlier occurrence of its entity that
            # is listed later. The current mention heads that representation;
            # the earlier occurrence's own decision must join it in turn, or
            # the join is disputed and stays uncertain.
            selected_anchor = choice.removeprefix('with_')
            groups[cid] = [cid]
            roots[cid] = cid
            active_certainty[cid] = reliable
            pending_joins[selected_anchor] = cid
            decisions.append({'concept_id': cid, 'role': 'separate', 'anchor_id': None, 'joined_prior_id': selected_anchor,
                              'confidence': confidence, 'certainty': certainty})
        elif choice.startswith('with_'):
            selected_anchor = choice.removeprefix('with_')
            anchor = inactive_replacements.get(selected_anchor, selected_anchor)
            # Follow the selected active grouping even when tentative; otherwise
            # one weak link would inflate the conditional point estimate. An
            # already-counted unknown root stays joinable with uncertainty.
            # A background root stays excluded: its first selected active child
            # can act as the shared tentative replacement for later siblings.
            # Forward references and cycles cannot enter this acyclic map.
            if anchor not in active_certainty or anchor not in roots:
                decisions.append(provisional(candidate, confidence,
                    'Some grouping decisions point to an inactive or unresolved anchor. Those conflicting occurrences remain separate for review.'))
                if selected_anchor in background_ids:
                    inactive_replacements[selected_anchor] = cid
            else:
                if anchor != selected_anchor:
                    notes.append('Members selecting the same background anchor share a provisional active representative. The background source stays excluded, and the original anchor choices remain available for review.')
                    reliable = False
                root = roots[anchor]
                groups[root].append(cid)
                roots[cid] = root
                active_certainty[cid] = reliable and active_certainty[anchor]
                decisions.append({'concept_id': cid, 'role': 'grouped', 'anchor_id': anchor, 'confidence': confidence,
                                  'certainty': 'supported' if active_certainty[cid] else 'uncertain'})
        else:
            decisions.append(provisional(candidate, confidence,
                'An active-role decision could not be interpreted. Its source occurrence remains provisional.'))
        processed.add(cid)
        if cid in pending_joins and roots.get(cid) != pending_joins[cid]:
            root = pending_joins[cid]
            notes.append('An earlier occurrence did not join the current subject that selected it. The current representation is retained and the disputed join requires review.')
            active_certainty[root] = False
            for decision in decisions:
                if roots.get(decision['concept_id']) == root:
                    decision['certainty'] = 'uncertain'
        if coordination is not None:
            decisions[-1]['coordination'] = coordination
            review_conflict = False
            if independent:
                if decisions[-1]['role'] == 'background':
                    notes.append('An independent-binding or condition check conflicts with a primary background choice. The primary role is retained and the disagreement requires review.')
                    review_conflict = True
                elif cid in roots:
                    root = roots[cid]
                    if root in independent_representatives:
                        notes.append('Coordination checks suggest independent distinctions within one primary group. The grouping is retained pending review; these checks do not automatically add or split elements.')
                        review_conflict = True
                    independent_representatives.setdefault(root, cid)
            elif coordination['choice'] == 'represented' and decisions[-1]['role'] == 'separate':
                notes.append('A coordination check suggests that a separate primary element may already be represented elsewhere. The grouping is retained pending review.')
                review_conflict = True
            if review_conflict:
                decisions[-1]['certainty'] = 'uncertain'
                if cid in active_certainty:
                    active_certainty[cid] = False

    units = []
    for root, members in groups.items():
        # Labels use supplied source phrases only. All source occurrence IDs stay
        # available even when identical wording is displayed once in the label.
        labels = list(dict.fromkeys(lookup[cid]['label'] for cid in members))
        units.append({'id': f'{segment["id"]}-memory-{root}', 'label': ' · '.join(labels), 'concept_ids': members})

    noncontent = bool(current) and all(
        (answer := answers.get(f'familiarity_{c["id"]}')) is not None
        and answer['choice'] == 'none' and supported(answer) for c in current)
    unavailable_memory = any(key.startswith('memory_') and answer.get('type') == 'unavailable'
                             for key, answer in answers.items())
    assessable = (bool(units) or noncontent) and not unavailable_memory
    if unavailable_memory:
        notes.append('Some active-role service decisions are unavailable. Suggested source members remain reviewable, but this clause has no automatic memory count.')
    if not assessable:
        notes.append('No assessable active grouping was established for this clause. An empty suggestion is not evidence of zero memory demand.')
    return units, {
        'version': VERSION, 'uncertain': bool(notes), 'assessable': assessable,
        'decisions': decisions, 'notes': list(dict.fromkeys(notes)),
    }
