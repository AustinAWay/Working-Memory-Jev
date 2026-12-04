"""A memory grouping never proves a semantic relation between its members."""
import json

import pytest

from backend.analysis import _supported
from backend.errors import AnalysisError
from backend.extraction import extract_passage
from backend.semantic_connections import build_connection_request, assemble_connections, RELATIONS


def fixture(text):
    data = extract_passage(text)
    data['passage'] = text
    source = data['segments'][-1]
    ids = [c['id'] for c in data['concepts'] if c['end'] <= source['end']]
    segment = {**source, 'suggested_units': [{'id': 'one', 'concept_ids': ids}],
               'memory': {'decisions': []}, 'judgments': {}}
    for cid in ids[1:]:
        segment['judgments'][f'memory_{cid}'] = {'type': 'choice', 'choice': 'with_' + ids[0]}
        segment['memory']['decisions'].append({'concept_id': cid, 'anchor_id': ids[0], 'role': 'grouped'})
    profile = {'goal': 'Understand the passage.', 'known_concepts': 'Everyday vocabulary.', 'reading_grade': 6, 'presentation': 'visible'}
    return data, segment, profile


def answer(choice, confidence=1):
    return {'type': 'choice', 'choice': choice, 'confidence': confidence,
            'probabilities': {key: float(key == choice) for key in [*RELATIONS, 'none', 'unknown']}}


@pytest.mark.parametrize('mutation', ['invented-quote', 'wrong-clause', 'changed-current-clause'])
def test_classification_rejects_unverified_source_context(mutation):
    data, segment, profile = fixture('The pump moves water. The pump lifts water.')
    waters = [concept for concept in data['concepts'] if concept['label'] == 'water']
    if mutation == 'invented-quote':
        waters[-1]['label'] = 'invented water'
    elif mutation == 'wrong-clause':
        waters[-1].update(start=waters[0]['start'], end=waters[0]['end'])
    else:
        segment['text'] = 'A different source clause.'
    with pytest.raises(AnalysisError) as exc:
        build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    assert exc.value.code == 'upstream_invalid_response'
    assert exc.value.status == 502


def test_grouping_is_only_a_proposal_and_never_an_edge():
    data, segment, profile = fixture('Red marbles are in bag A. Other red marbles are in bag B.')
    state, questions, proposals = build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    assert proposals
    assert all('none' in q['criteria'] and 'unknown' in q['criteria'] for q in questions.values())
    segment['judgments'].update({key: answer('none') for key in questions})
    result = assemble_connections(proposals, segment['judgments'], _supported)
    assert result['connections'] == []
    assert result['unresolved_count'] == 0
    assert 'capacity' not in json.dumps(state)
    instructions = next(iter(questions.values()))['instructions']
    assert 'generic class' in instructions
    assert 'group' in instructions


def test_predicate_argument_has_separate_evidence_and_cross_group_support():
    data, segment, profile = fixture('The pump moves water.')
    segment['suggested_units'] = [{'id': cid, 'concept_ids': [cid]} for cid in segment['suggested_units'][0]['concept_ids']]
    segment['memory']['decisions'] = []
    segment['judgments'] = {}
    _, questions, proposals = build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    assert any('syntax' in p['basis'] for p in proposals)
    segment['judgments'] = {key: answer('predicate_argument') for key in questions}
    segment['judgments'].update({'verify_' + key: {'type': 'choice', 'choice': 'confirmed', 'confidence': 1,
        'probabilities': {'confirmed': 1, 'contradicted': 0, 'unknown': 0}} for key in questions})
    result = assemble_connections(proposals, segment['judgments'], _supported)
    assert len(result['connections']) == len(proposals)
    assert all(c['relation'] == 'predicate_argument' and c['certainty'] == 'supported' for c in result['connections'])


def test_uncertain_unknown_and_missing_decisions_never_draw_lines():
    proposals = [{'id': 'connection_a_b', 'from_concept_id': 'a', 'to_concept_id': 'b', 'basis': ['grouping']}]
    for judgment in (answer('unknown'), answer('same_referent', .1), {'type': 'unavailable', 'choice': 'unknown'}):
        result = assemble_connections(proposals, {'connection_a_b': judgment}, _supported)
        assert result['connections'] == []
        assert result['unresolved_count'] == 1


def test_no_future_text_and_only_current_active_endpoints():
    data, segment, profile = fixture('A child picks up a cup. The child puts it down. Later the dragon dances.')
    source = data['segments'][1]
    segment.update(source)
    segment['suggested_units'][0]['concept_ids'] = [c['id'] for c in data['concepts'] if c['end'] <= source['end']]
    state, questions, proposals = build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    assert 'dragon' not in json.dumps((state, questions))
    by_id = {c['id']: c for c in data['concepts']}
    for proposal in proposals:
        endpoints = [by_id[proposal[k]] for k in ('from_concept_id', 'to_concept_id')]
        assert all(c['end'] <= source['end'] for c in endpoints)
        assert any(c['segment_id'] == source['id'] for c in endpoints)


def test_repaired_anchor_does_not_propose_a_replacement_link():
    data, segment, profile = fixture('The pump moves water.')
    a, b, c = [item['id'] for item in data['concepts']]
    segment['judgments'] = {f'memory_{c}': {'type': 'choice', 'choice': 'with_' + a}}
    segment['memory']['decisions'] = [{'concept_id': c, 'role': 'grouped', 'anchor_id': b}]
    _, _, proposals = build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    assert not any('grouping' in p['basis'] for p in proposals)


def test_distinct_comparison_operands_are_proposed_without_grouping_them():
    data, segment, profile = fixture('Compare the red cup with the blue cup.')
    segment['memory']['decisions'] = []
    segment['judgments'] = {}
    segment['suggested_units'] = [{'id': c['id'], 'concept_ids': [c['id']]} for c in data['concepts']]
    _, _, proposals = build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    lookup = {c['id']: c['label'] for c in data['concepts']}
    assert any({lookup[p[k]] for k in ('from_concept_id', 'to_concept_id')} == {'the red cup', 'the blue cup'} for p in proposals)


def test_confident_semantic_claim_still_requires_independent_confirmation():
    proposals = [{'id': 'connection_a_b', 'from_concept_id': 'a', 'to_concept_id': 'b', 'basis': ['reference']}]
    for choice, confidence, unresolved in [('contradicted', 1, 0), ('unknown', 1, 1), ('confirmed', .1, 1)]:
        judgments = {'connection_a_b': answer('same_referent'), 'verify_connection_a_b': {
            'type': 'choice', 'choice': choice, 'confidence': confidence,
            'probabilities': {key: float(choice == key) for key in ('confirmed', 'contradicted', 'unknown')}}}
        result = assemble_connections(proposals, judgments, _supported)
        assert result['connections'] == []
        assert result['unresolved_count'] == unresolved


def test_background_decisions_cannot_hide_current_predicate_argument_connections():
    data, segment, profile = fixture('Maya carries a cup.')
    segment['suggested_units'] = []
    segment['memory']['decisions'] = [{'concept_id': c['id'], 'role': 'background', 'anchor_id': None} for c in data['concepts']]
    segment['judgments'] = {f'memory_{c["id"]}': {'type': 'choice', 'choice': 'background'} for c in data['concepts']}
    _, _, proposals = build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    labels = {c['id']: c['label'] for c in data['concepts']}
    assert any({labels[p['from_concept_id']], labels[p['to_concept_id']]} == {'carries', 'a cup'} for p in proposals)


def test_only_explicitly_assessed_prior_candidates_enter_expanded_pool():
    from backend.semantic_connections import source_candidates
    data, segment, profile = fixture('Maya carries a cup. She puts it down. A dragon breathes fire.')
    segment.update(data['segments'][1])
    prior = data['concepts'][0]
    future = data['concepts'][-1]
    segment['memory']['decisions'] = [{'concept_id': c['id'], 'role': 'background', 'anchor_id': None} for c in (prior, future)]
    pool = source_candidates(segment, data['concepts'])
    assert prior['id'] in {c['id'] for c in pool}
    assert all(c['segment_id'] == segment['id'] or c['id'] == prior['id'] for c in pool)
    assert all(c['end'] <= segment['end'] for c in pool)


def _pairs(text):
    data, segment, profile = fixture(text)
    labels = {c['id']: c['label'] for c in data['concepts']}
    _, _, proposals = build_connection_request(data['passage'], segment, data['concepts'], profile, data['segments'])
    return {frozenset((labels[p['from_concept_id']], labels[p['to_concept_id']])) for p in proposals if 'syntax' in p['basis']}


def test_copula_arguments_are_paired_directly_instead_of_through_is():
    assert frozenset({'The red ball', 'round'}) in _pairs('The red ball is round.')
    pairs = _pairs('Net water movement is toward the side with more dissolved particles.')
    assert frozenset({'Net water movement', 'the side'}) in pairs
    assert frozenset({'Net water movement', 'more dissolved particles'}) in pairs


def test_subordinate_clause_pairs_its_content_with_the_clause_it_conditions():
    pairs = _pairs('If pressure is equal on both sides, net water movement is toward the side.')
    assert frozenset({'equal', 'net water movement'}) in pairs, pairs
    assert frozenset({'equal', 'the side'}) in pairs, pairs
    pairs = _pairs('As water enters that side, the pressure there can increase.')
    assert frozenset({'enters', 'can increase'}) in pairs, pairs


def test_shared_head_pairs_are_capped_and_plain_verbs_do_not_fan_out():
    # A plain verb already pairs with each argument through the head rule; its
    # arguments are not paired with each other.
    pairs = _pairs('Then it fell asleep in the sun.')
    assert frozenset({'it', 'the sun'}) not in pairs
    assert frozenset({'asleep', 'the sun'}) not in pairs
    from backend import semantic_connections
    assert semantic_connections.MAX_SHARED_HEAD_MEMBERS == 5
