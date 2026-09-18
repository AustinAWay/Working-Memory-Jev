"""Reading traces expose source-backed decisions, not inferred word timing."""
from backend.reading_trace import attach_reading_traces


def concept(cid, start, end, segment):
    return {'id': cid, 'start': start, 'end': end, 'segment_id': segment}


def step(sid, start, end, groups, decisions, *, assessable=True):
    return {'id': sid, 'start': start, 'end': end,
            'suggested_units': [{'id': f'{sid}-{i}', 'concept_ids': ids} for i, ids in enumerate(groups)],
            'memory': {'assessable': assessable, 'uncertain': not assessable, 'decisions': [
                {'concept_id': cid, 'role': role, 'anchor_id': anchor, 'certainty': 'supported'}
                for cid, role, anchor in decisions]},
            'judgments': {f'memory_{cid}': {'type': 'choice', 'choice': f'with_{anchor}' if role == 'grouped' else role}
                          for cid, role, anchor in decisions}}


def test_familiar_proposition_is_one_group_but_grouping_alone_never_establishes_a_line():
    concepts = [concept('a', 0, 4, 's1'), concept('b', 5, 10, 's1'), concept('c', 11, 16, 's1')]
    segment = step('s1', 0, 17, [['a', 'b', 'c']], [('a', 'separate', None), ('b', 'grouped', 'a'), ('c', 'grouped', 'b')])
    attach_reading_traces([segment], concepts)
    trace = segment['reading_trace']
    assert trace['version'] == 'reading-trace-v1'
    assert trace['timing'] == 'estimated-step'
    assert (trace['start'], trace['end']) == (0, 17)
    assert len(trace['groups']) == 1
    assert trace['groups'][0]['current_source_ids'] == ['a', 'b', 'c']
    assert trace['connections'] == []
    assert trace['previous_segment_id'] is None


def test_release_requires_explicit_background_and_same_source_carry_requires_active_membership():
    concepts = [concept('a', 0, 4, 's1'), concept('b', 5, 9, 's1'), concept('c', 10, 14, 's1'), concept('d', 16, 20, 's2')]
    first = step('s1', 0, 15, [['a'], ['b'], ['c']], [('a', 'separate', None), ('b', 'separate', None), ('c', 'separate', None)])
    second = step('s2', 16, 21, [['d', 'a']], [('d', 'separate', None), ('a', 'grouped', 'd'), ('b', 'background', None)])
    second['semantic_connections'] = {'connections': [{'from_concept_id': 'a', 'to_concept_id': 'd', 'relation': 'same_referent', 'certainty': 'supported', 'judgment_key': 'connection_a_d'}]}
    attach_reading_traces([first, second], concepts)
    trace = second['reading_trace']
    assert trace['previous_segment_id'] == 's1'
    assert trace['carried_concept_ids'] == ['a']
    assert trace['released_concept_ids'] == ['b']
    assert trace['no_longer_assessed_concept_ids'] == ['c']
    assert trace['groups'][0]['prior_source_ids'] == ['a']
    assert trace['connections'][0]['kind'] == 'prior'


def test_repaired_background_anchor_never_turns_into_an_invented_connection():
    concepts = [concept('a', 0, 4, 's1'), concept('b', 5, 9, 's1'), concept('c', 10, 14, 's1')]
    segment = step('s1', 0, 15, [['b', 'c']], [('a', 'background', None), ('b', 'unknown', None), ('c', 'grouped', 'b')])
    segment['judgments']['memory_c']['choice'] = 'with_a'
    attach_reading_traces([segment], concepts)
    assert segment['reading_trace']['connections'] == []


def test_unavailable_trace_never_claims_an_assessable_empty_count_or_release():
    concepts = [concept('a', 0, 4, 's1'), concept('b', 6, 10, 's2')]
    first = step('s1', 0, 5, [['a']], [('a', 'separate', None)])
    second = step('s2', 6, 11, [['b'], ['a']], [('b', 'unknown', None), ('a', 'unknown', None)], assessable=False)
    second['judgments'] = {f'memory_{cid}': {'type': 'unavailable', 'choice': 'unknown'} for cid in ('a', 'b')}
    attach_reading_traces([first, second], concepts)
    trace = second['reading_trace']
    assert trace['assessable'] is False
    assert trace['released_concept_ids'] == []
    assert trace['unavailable_concept_ids'] == ['b', 'a']
    assert trace['connections'] == []


def test_unresolved_condition_is_retained_across_a_reading_step():
    concepts = [concept('condition', 3, 16, 's1'), concept('valve', 23, 32, 's2')]
    first = step('s1', 0, 18, [['condition']], [('condition', 'separate', None)])
    second = step('s2', 19, 33, [['valve'], ['condition']], [('valve', 'separate', None), ('condition', 'separate', None)])
    attach_reading_traces([first, second], concepts)
    assert second['reading_trace']['carried_concept_ids'] == ['condition']
    assert second['reading_trace']['released_concept_ids'] == []
    assert len(second['reading_trace']['groups']) == 2


def test_unassessable_previous_or_current_group_does_not_establish_a_release():
    concepts = [concept('a', 0, 4, 's1'), concept('b', 6, 10, 's2')]
    for previous_assessable, current_assessable in ((False, True), (True, False)):
        first = step('s1', 0, 5, [['a']], [('a', 'separate', None)], assessable=previous_assessable)
        second = step('s2', 6, 11, [['b']] if current_assessable else [],
                      [('b', 'separate' if current_assessable else 'background', None), ('a', 'background', None)],
                      assessable=current_assessable)
        attach_reading_traces([first, second], concepts)
        assert second['reading_trace']['released_concept_ids'] == []


def test_relational_evidence_is_reusable_without_changing_lexical_ownership():
    concepts = [concept('a', 0, 4, 's1'), concept('b', 5, 10, 's1')]
    segment = step('s1', 0, 11, [['a'], ['b']], [('a', 'separate', None), ('b', 'separate', None)])
    segment['relational_memory'] = {'assessable': True, 'uncertain': True, 'units': [
        {'id': 'binding-1', 'evidence_concept_ids': ['a', 'b'], 'proposal_ids': ['p1'], 'connection_keys': []}]}
    attach_reading_traces([segment], concepts)
    trace = segment['reading_trace']
    assert [group['concept_ids'] for group in trace['groups']] == [['a'], ['b']]
    assert trace['relational_groups'] == [{'unit_id': 'binding-1', 'evidence_concept_ids': ['a', 'b'],
                                           'proposal_ids': ['p1'], 'connection_keys': []}]
    assert trace['uncertain'] is True


def test_unassessed_relation_does_not_allow_trace_to_claim_complete_assessment():
    concepts = [concept('a', 0, 4, 's1')]
    segment = step('s1', 0, 5, [['a']], [('a', 'separate', None)])
    segment['relational_memory'] = {'assessable': False, 'uncertain': True, 'units': []}
    attach_reading_traces([segment], concepts)
    assert segment['reading_trace']['assessable'] is False
