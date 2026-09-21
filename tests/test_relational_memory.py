"""Relational accounting invariants; model judgments here are mocked, not accuracy evidence."""
import copy
import json
from pathlib import Path

import pytest

from backend.analysis import _supported
from backend.errors import AnalysisError
from backend.extraction import extract_passage
from backend.jev import check_request_size, split_request
from backend.relational_memory import (
    assemble_relational_memory, build_relational_request, propose_relational_memory,
    MAX_GROUP_OPTIONS, MAX_RELATION_OPTIONS, UNACCEPTED_UNIT_NOTE,
)

PROFILE = {'goal': 'Explain the relationships.', 'known_concepts': 'Everyday vocabulary only.',
           'presentation': 'visible', 'reading_grade': 6, 'capacity': 2}


def fixture(text='Maya carries a cup.', index=-1):
    data = extract_passage(text)
    segment = copy.deepcopy(data['segments'][index])
    available = [c for c in data['concepts'] if c['end'] <= segment['end']]
    segment.update(suggested_units=[], semantic_connections={'connections': []},
        memory={'assessable': True, 'decisions': [
            {'concept_id': c['id'], 'role': 'background', 'certainty': 'supported'} for c in available]})
    return data, segment


def concept(data, label, occurrence=0):
    return [c for c in data['concepts'] if c['label'] == label][occurrence]


def edge(segment, left, right, relation='predicate_argument', supported=True):
    key = 'connection_' + left['id'] + '_' + right['id']
    segment['semantic_connections']['connections'].append({
        'from_concept_id': left['id'], 'to_concept_id': right['id'], 'relation': relation,
        'certainty': 'supported' if supported else 'uncertain',
        'judgment_key': key, 'verification_key': 'verify_' + key,
    })
    return key


def group(segment, *concepts, group_id='g1', certainty='supported'):
    ids = [c['id'] for c in concepts]
    segment['suggested_units'].append({'id': group_id, 'label': ' · '.join(c['label'] for c in concepts), 'concept_ids': ids})
    for decision in segment['memory']['decisions']:
        if decision['concept_id'] in ids:
            decision.update(role='separate', certainty=certainty)
    return group_id


def judgment(choice, confidence=1):
    return {'type': 'choice', 'choice': choice, 'confidence': confidence,
            'probabilities': {choice: 1.0}}


def assemble(segment, proposals, choices):
    return assemble_relational_memory(segment, proposals,
        {'relational_' + p['id']: (choice if isinstance(choice, dict) else judgment(choice))
         for p, choice in zip(proposals, choices) if choice is not None}, _supported)


def test_one_predicate_family_covers_many_confirmed_participant_lines():
    data, segment = fixture()
    maya, carries, cup = [concept(data, label) for label in ('Maya', 'carries', 'a cup')]
    keys = [edge(segment, maya, carries), edge(segment, carries, cup)]
    proposals = propose_relational_memory(segment, data['concepts'])
    assert len(proposals) == 2  # One complete predicate family plus the coverage check.
    assert proposals[0]['evidence_concept_ids'] == [maya['id'], carries['id'], cup['id']]
    assert proposals[0]['connection_keys'] == keys
    assert proposals[0]['basis'] == ['predicate', 'predicate_argument']
    assert proposals[-1]['basis'] == ['coverage']
    assert proposals[-1]['label'] == segment['text']
    result = assemble(segment, proposals, ['separate', 'with_relation_' + proposals[0]['id']])
    assert result['assessable'] is True
    assert len(result['units']) == 1
    assert result['units'][0]['proposal_ids'] == [p['id'] for p in proposals]


def test_background_lexical_choices_cannot_suppress_current_or_selected_prior_relations():
    text = 'Maya carries a cup. She puts it down. A dragon dances.'
    data, segment = fixture(text, index=1)
    prior = concept(data, 'carries')
    segment['memory']['decisions'] = [{'concept_id': prior['id'], 'role': 'background', 'certainty': 'supported'}]
    proposals = propose_relational_memory(segment, data['concepts'])
    assert any(p['id'].endswith('_' + prior['id']) for p in proposals)
    allowed = {c['id'] for c in data['concepts'] if c['segment_id'] == segment['id']} | {prior['id']}
    assert all(set(p['evidence_concept_ids']) <= allowed for p in proposals)
    assert all('dragon' not in p['label'] for p in proposals)


def test_identity_edges_add_no_binding_and_unconfirmed_lines_add_no_evidence():
    data, segment = fixture()
    maya, carries, cup = [concept(data, label) for label in ('Maya', 'carries', 'a cup')]
    edge(segment, maya, cup, 'same_referent')
    edge(segment, carries, cup, supported=False)
    proposals = propose_relational_memory(segment, data['concepts'])
    assert len(proposals) == 2
    assert proposals[0]['evidence_concept_ids'] == [carries['id']]
    assert proposals[0]['connection_keys'] == []


def test_direct_bindings_are_distinct_even_with_shared_evidence():
    data, segment = fixture()
    maya, carries, cup = [concept(data, label) for label in ('Maya', 'carries', 'a cup')]
    edge(segment, maya, cup, 'comparison')
    edge(segment, maya, carries, 'condition')
    proposals = propose_relational_memory(segment, data['concepts'])
    assert sum(p['basis'] == ['comparison'] for p in proposals) == 1
    assert sum(p['basis'] == ['condition'] for p in proposals) == 1
    result = assemble(segment, proposals, ['separate'] * (len(proposals) - 1) + ['background'])
    assert len(result['units']) == 3
    assert result['assessable'] is True


def test_existing_complete_group_and_alias_chain_add_nothing():
    data, segment = fixture()
    gid = group(segment, *data['concepts'])
    proposals = propose_relational_memory(segment, data['concepts'])
    result = assemble(segment, proposals, ['with_group_' + gid, 'with_relation_' + proposals[0]['id']])
    assert result['units'] == []
    assert result['assessable'] is True
    assert result['uncertain'] is False
    assert result['decisions'][1]['represented_by_relation_id'] == proposals[0]['id']
    assert result['decisions'][1]['represented_by_group_id'] is None


def test_evidence_can_support_lexical_group_and_independent_relational_unit():
    data, segment = fixture()
    group(segment, concept(data, 'Maya'))
    edge(segment, concept(data, 'Maya'), concept(data, 'carries'))
    proposals = propose_relational_memory(segment, data['concepts'])
    original = copy.deepcopy(segment['suggested_units'])
    result = assemble(segment, proposals, ['separate', 'background'])
    assert len(result['units']) == 1
    assert concept(data, 'Maya')['id'] in result['units'][0]['evidence_concept_ids']
    assert segment['suggested_units'] == original


def test_alias_chain_merges_only_into_root_and_preserves_direct_audit_references():
    data, segment = fixture('Maya carries a cup and fills a bowl.')
    proposals = propose_relational_memory(segment, data['concepts'])
    assert len(proposals) >= 3
    choices = ['separate'] + ['with_relation_' + proposals[i-1]['id'] for i in range(1, len(proposals))]
    result = assemble(segment, proposals, choices)
    assert len(result['units']) == 1
    assert result['units'][0]['proposal_ids'] == [p['id'] for p in proposals]
    expected = list(dict.fromkeys(cid for p in proposals for cid in p['evidence_concept_ids']))
    assert result['units'][0]['evidence_concept_ids'] == expected
    assert result['decisions'][-1]['represented_by_relation_id'] == proposals[-2]['id']


@pytest.mark.parametrize('first,second', [('background', 'alias'), ('unknown', 'alias'), ('future', 'alias'), ('self', 'alias')])
def test_unresolved_background_forward_and_cyclic_aliases_withhold_count(first, second):
    data, segment = fixture()
    proposals = propose_relational_memory(segment, data['concepts'])
    if first == 'future':
        first = 'with_relation_' + proposals[1]['id']
        proposals[0]['relation_option_ids'].append(proposals[1]['id'])
    elif first == 'self':
        first = 'with_relation_' + proposals[0]['id']
        proposals[0]['relation_option_ids'].append(proposals[0]['id'])
    result = assemble(segment, proposals, [first, 'with_relation_' + proposals[0]['id']])
    assert result['units'] == []
    assert result['assessable'] is False
    assert result['decisions'][1]['role'] == 'unknown'
    assert result['decisions'][1]['confidence'] == 1
    assert result['decisions'][1]['represented_by_relation_id'] is None


def test_unknown_or_unavailable_audit_never_becomes_zero_complete_demand():
    data, segment = fixture()
    proposals = propose_relational_memory(segment, data['concepts'])
    for choice in ('unknown', None, {'type': 'unavailable', 'choice': 'unknown'}):
        result = assemble(segment, proposals, ['separate', choice])
        assert len(result['units']) == 1  # Retain provisional evidence while withholding completeness.
        assert result['assessable'] is False
        assert result['uncertain'] is True


def test_weak_valid_choice_and_group_uncertainty_propagate_without_fabricating_units():
    data, segment = fixture()
    gid = group(segment, *data['concepts'], certainty='uncertain')
    proposals = propose_relational_memory(segment, data['concepts'])
    result = assemble(segment, proposals, ['with_group_' + gid, 'with_relation_' + proposals[0]['id']])
    assert result['assessable'] is True and result['uncertain'] is True
    assert all(d['certainty'] == 'uncertain' for d in result['decisions'])
    result = assemble(segment, proposals, [judgment('separate', .2), 'with_relation_' + proposals[0]['id']])
    assert len(result['units']) == 1  # Listed for review, not counted.
    assert result['units'][0]['accepted'] is False
    assert 'did not pass the support gate' in result['units'][0]['reason']
    assert result['decisions'][0]['role'] == 'separate' and result['decisions'][0]['confidence'] == .2
    assert all(d['certainty'] == 'uncertain' for d in result['decisions'])
    assert result['assessable'] is True and result['uncertain'] is True
    assert UNACCEPTED_UNIT_NOTE in result['notes']


def gated(choice, confidence, top, options=('separate', 'background')):
    return {'type': 'choice', 'choice': choice, 'confidence': confidence,
            'probabilities': {option: top if option == choice else round(1 - top, 2) for option in options}}


def test_unit_exactly_at_the_support_threshold_is_accepted_and_just_below_is_not():
    data, segment = fixture()
    proposals = propose_relational_memory(segment, data['concepts'])
    at_threshold = assemble(segment, proposals, [gated('separate', .55, .6), 'background'])
    assert at_threshold['units'][0]['accepted'] is True and 'reason' not in at_threshold['units'][0]
    assert at_threshold['decisions'][0]['certainty'] == 'supported'
    assert UNACCEPTED_UNIT_NOTE not in at_threshold['notes']
    for weak in (gated('separate', .54, .6), gated('separate', .55, .59)):
        below = assemble(segment, proposals, [weak, 'background'])
        assert below['units'][0]['accepted'] is False
        assert below['units'][0]['reason'].startswith('The separate decision proposing this unit did not pass the support gate')
        assert below['decisions'][0]['role'] == 'separate' and below['decisions'][0]['certainty'] == 'uncertain'
        assert UNACCEPTED_UNIT_NOTE in below['notes']


def test_saved_osmosis_response_lists_its_weak_extra_unit_without_counting_it():
    saved = json.loads(Path(__file__).resolve().parents[1].joinpath('web/tests/fixtures/provisional-osmosis.json').read_text())
    segment = next(item for item in saved['segments'] if item['id'] == 's2')
    result = assemble_relational_memory(segment, segment['relational_memory']['proposals'], segment['judgments'],
                                        _supported, require_confirmation=True)
    assert [unit['id'] for unit in result['units']] == ['relunit_r_s2_c3']
    unit = result['units'][0]
    assert unit['accepted'] is False
    assert unit['reason'] == ('The separate decision proposing this unit did not pass the support gate '
                              '(confidence 0.22, top probability 0.37); the unit is shown for review and excluded from the count.')
    assert sum(unit['accepted'] for unit in result['units']) == 0
    assert len(segment['suggested_units']) + sum(unit['accepted'] for unit in result['units']) == 2  # Was 3 before the gate.
    assert UNACCEPTED_UNIT_NOTE in result['notes']


def test_background_reassessment_releases_prior_relation_without_accumulation():
    data, segment = fixture()
    proposals = propose_relational_memory(segment, data['concepts'])
    held = assemble(segment, proposals, ['separate', 'background'])
    released = assemble(segment, proposals, ['background', 'background'])
    assert len(held['units']) == 1
    assert released['units'] == [] and released['assessable'] is True


def test_direct_occurrences_are_exact_utf16_and_future_context_never_leaks():
    text = '😀 Maya carries a cup. A dragon dances.'
    data, segment = fixture(text, index=0)
    group(segment, *[c for c in data['concepts'] if c['end'] <= segment['end']])
    state, questions, proposals = build_relational_request(text, segment, data['concepts'], PROFILE, data['segments'])
    assert state['passage_prefix'] == segment['text']
    assert state['learner_profile'] == {k: v for k, v in PROFILE.items() if k != 'capacity'}
    wire = json.dumps((state, questions))
    assert 'capacity' not in wire and 'dragon' not in wire
    for proposal in proposals:
        question = questions['relational_' + proposal['id']]
        assert set(question['criteria']) == {'separate', 'background', 'unknown'} | {
            'with_group_' + gid for gid in proposal['group_option_ids']} | {
            'with_relation_' + rid for rid in proposal['relation_option_ids']}
        catalog = json.loads(question['instructions'].split(' source_occurrences: ', 1)[1])
        for cid, (label, kind, start, end, clause) in catalog.items():
            assert text.encode('utf-16-le')[start*2:end*2].decode('utf-16-le') == label
            assert kind == next(c['kind'] for c in data['concepts'] if c['id'] == cid)
            assert clause == segment['id']
    assert 'Maya' in wire and 'carries' in wire


def test_misparsed_nominal_clause_still_receives_full_coverage_audit():
    text = 'Match red with left and blue with right.'
    data, segment = fixture(text)
    for candidate in data['concepts']:
        candidate['kind'] = 'concept'  # Deliberately simulate a parser missing all predicates.
    state, questions, proposals = build_relational_request(text, segment, data['concepts'], PROFILE, data['segments'])
    assert len(proposals) == 1 and proposals[0]['basis'] == ['coverage']
    assert proposals[0]['label'] == segment['text']
    assert 'multiple missing relationships' in next(iter(questions.values()))['instructions']
    assert assemble(segment, proposals, ['unknown'])['assessable'] is False


def test_empty_candidate_scope_does_not_fabricate_a_source_anchor():
    segment = {'id': 's1', 'text': '...', 'start': 0, 'end': 3, 'sentence_id': 'sentence-1',
               'suggested_units': [], 'memory': {'assessable': False, 'decisions': []}}
    assert propose_relational_memory(segment, []) == []
    result = assemble(segment, [], [])
    assert result['units'] == [] and result['decisions'] == []


def test_dense_source_all_proposals_and_exact_context_survive_long_group_labels():
    text = 'Compare ' + ', '.join(f'component {i}' for i in range(390)) + '.'
    assert len(text) < 6000
    data, segment = fixture(text)
    for index, candidate in enumerate(data['concepts']):
        group(segment, candidate, group_id='g' + str(index))
        segment['suggested_units'][-1]['label'] = 'LONG LABEL ' * 1000
    state, questions, proposals = build_relational_request(text, segment, data['concepts'], PROFILE, data['segments'])
    assert state['passage_prefix'] == text
    assert len(proposals) == len([c for c in data['concepts'] if c['kind'] == 'relation']) + 1
    assert proposals[-1]['evidence_concept_ids'] == [c['id'] for c in data['concepts']]
    assert 'LONG LABEL' not in json.dumps((state, questions))
    assert all(len(p['group_option_ids']) <= MAX_GROUP_OPTIONS for p in proposals)
    for key, question in questions.items():
        check_request_size(state, {key: question})
    batches = split_request(state, questions)
    assert [key for _, batch in batches for key in batch] == list(questions)
    result = assemble(segment, proposals, ['background'] * len(proposals))
    assert result['uncertain'] is True  # Explicitly disclose bounded alias choices.
    assert any('bounded' in note for note in result['notes'])


def test_every_predicate_gets_a_question_even_when_alias_choices_are_bounded():
    text = ' '.join('Maya runs.' for _ in range(45))
    data, segment = fixture(text)
    # All preceding predicates deliberately selected as possible current context.
    state, questions, proposals = build_relational_request(text, segment, data['concepts'], PROFILE, data['segments'])
    expected = sum(c['kind'] == 'relation' for c in data['concepts'])
    assert len(proposals) == expected + 1
    assert len(questions) == len(proposals)
    assert len(proposals[-1]['relation_option_ids']) <= MAX_RELATION_OPTIONS
    assert all(set(p['relation_option_ids']) <= {previous['id'] for previous in proposals[:i]}
               for i, p in enumerate(proposals))


def test_mismatched_source_or_future_verified_edge_is_rejected():
    text = 'Maya carries a cup. A dragon dances.'
    data, segment = fixture(text, index=0)
    bad = copy.deepcopy(data['concepts'])
    bad[0]['label'] = 'fabricated'
    with pytest.raises(AnalysisError):
        build_relational_request(text, segment, bad, PROFILE, data['segments'])
    edge(segment, data['concepts'][0], data['concepts'][-1])
    with pytest.raises(AnalysisError):
        propose_relational_memory(segment, data['concepts'])


def test_later_coverage_audit_receives_actual_prior_accounting_and_only_its_question():
    text = 'Maya carries a cup.'
    data, segment = fixture(text)
    group(segment, *data['concepts'])
    _, base_questions, base_proposals = build_relational_request(text, segment, data['concepts'], PROFILE, data['segments'])
    accounting = {base_proposals[0]['id']: {'role': 'represented', 'group_id': 'g1', 'certainty': 'supported'}}
    state, coverage_questions, proposals = build_relational_request(text, segment, data['concepts'], PROFILE,
        data['segments'], coverage_accounting=accounting)
    assert list(coverage_questions) == ['relational_' + proposals[-1]['id']]
    assert state['relationship_accounting_before_coverage'] == accounting
    assert len(proposals) == len(base_proposals)
    assert state['source_clauses'][segment['id']]['text'] == text
    assert base_proposals[0]['id'] in proposals[-1]['relation_option_ids']
    assert 'actual earlier accounting hypotheses' in next(iter(coverage_questions.values()))['instructions']
    assert len(base_questions) == 2


def test_source_clauses_supply_direct_complete_meaning_for_repeated_bare_verbs():
    text = 'The lamp is on. The switch is beside the door. A dragon is dancing.'
    data, segment = fixture(text, index=1)
    state, questions, proposals = build_relational_request(text, segment, data['concepts'], PROFILE, data['segments'])
    clauses = list(state['source_clauses'].values())
    assert [clause['text'] for clause in clauses] == ['The lamp is on.', 'The switch is beside the door.']
    first = questions['relational_' + next(p['id'] for p in proposals if p['basis'] == ['predicate'])]
    assert data['segments'][0]['id'] in first['instructions']
    assert 'dragon' not in json.dumps((state, questions))
