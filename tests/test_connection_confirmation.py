"""Transport/source checks for independently auditing proposed semantic edges."""
import copy
import json

import pytest

from backend.connection_confirmation import build_confirmation_request
from backend.errors import AnalysisError
from backend.extraction import extract_passage
from backend.jev import check_request_size, split_request

PROFILE = {'goal': 'Explain the actions and their participants.', 'known_concepts': 'Everyday objects and actions.',
           'reading_grade': 6, 'presentation': 'visible', 'capacity': 4}


def fixture(passage, from_text, to_text, relation, *, segment_index=-1):
    extracted = extract_passage(passage)
    segment = copy.deepcopy(extracted['segments'][segment_index])
    first = next(c for c in extracted['concepts'] if c['label'] == from_text)
    second = next(c for c in extracted['concepts'] if c['label'] == to_text and c['id'] != first['id'])
    edge = {'from_concept_id': first['id'], 'to_concept_id': second['id'], 'relation': relation,
            'certainty': 'supported', 'judgment_key': f'connection_{first["id"]}_{second["id"]}'}
    segment['semantic_connections'] = {'connections': [edge]}
    return extracted, segment, edge


def test_confirmation_preserves_exact_pair_and_profile_without_prior_vote_or_capacity():
    text = '🧪 Maya lifts a cup. She carries it to a shelf.'
    extracted, segment, edge = fixture(text, 'a cup', 'it', 'same_referent')
    segment['judgments'] = {edge['judgment_key']: {'confidence': .99, 'probabilities': {'same_referent': .99}}}
    original = copy.deepcopy((segment, extracted))
    state, questions = build_confirmation_request(text, segment, extracted['concepts'], PROFILE, extracted['segments'])
    assert set(questions) == {'verify_' + edge['judgment_key']}
    question = next(iter(questions.values()))
    assert set(question['criteria']) == {'confirmed', 'contradicted', 'unknown'}
    assert question['type'] == 'choice'
    assert 'a cup' in question['instructions'] and '"text": "it"' in question['instructions']
    assert 'same_referent' in question['instructions']
    assert 'confidence' not in json.dumps((state, questions))
    assert state['learner_profile'] == {key: value for key, value in PROFILE.items() if key != 'capacity'}
    assert 'capacity' not in json.dumps(state)
    assert state['passage_prefix'] == text
    assert (segment, extracted) == original
    for chunk_state, chunk in split_request(state, questions):
        check_request_size(chunk_state, chunk)


def test_reading_prefix_excludes_later_text_and_future_parser_ancestors():
    text = 'The book that Maya borrowed from Lee fell off the table. Tomorrow the dragon sings.'
    extracted, segment, _ = fixture(text, 'Maya', 'borrowed', 'predicate_argument', segment_index=0)
    state, questions = build_confirmation_request(text, segment, extracted['concepts'], PROFILE, extracted['segments'])
    serialized = json.dumps((state, questions))
    assert 'fell' not in serialized and 'dragon' not in serialized
    assert state['passage_prefix'] == segment['text']


def test_future_or_mismatched_endpoint_is_rejected_instead_of_confirmed():
    text = 'Maya lifts a cup. The dragon breathes fire.'
    extracted, segment, edge = fixture(text, 'Maya', 'The dragon', 'same_referent', segment_index=0)
    with pytest.raises(AnalysisError):
        build_confirmation_request(text, segment, extracted['concepts'], PROFILE, extracted['segments'])
    data, segment, edge = fixture(text, 'Maya', 'lifts', 'predicate_argument', segment_index=0)
    data['concepts'][0]['label'] = 'Other person'
    with pytest.raises(AnalysisError):
        build_confirmation_request(text, segment, data['concepts'], PROFILE, data['segments'])


@pytest.mark.parametrize(('relation', 'needed_rules'), [
    ('same_referent', ['container', 'contents', 'there', 'category', 'particular']),
    ('predicate_argument', ['predicate', 'two participants', 'unwritten']),
    ('property', ['attribute', 'neighboring']),
    ('condition', ['condition', 'bare auxiliary', 'outcome']),
    ('comparison', ['operands', 'explicit']),
    ('cause', ['causal', 'temporal order']),
])
def test_each_proposed_relation_gets_its_own_discriminating_audit(relation, needed_rules):
    text = 'Maya lifts a cup.'
    extracted, segment, _ = fixture(text, 'Maya', 'lifts', relation)
    _, questions = build_confirmation_request(text, segment, extracted['concepts'], PROFILE, extracted['segments'])
    instructions = next(iter(questions.values()))['instructions']
    assert all(rule in instructions for rule in needed_rules)
    assert 'Grammar hints are fallible' in instructions


def test_only_supported_positive_edges_are_audited_and_duplicate_keys_fail():
    text = 'Maya lifts a cup.'
    extracted, segment, edge = fixture(text, 'Maya', 'lifts', 'predicate_argument')
    segment['semantic_connections']['connections'].extend([
        {**edge, 'certainty': 'uncertain', 'judgment_key': 'connection_uncertain'},
        {**edge, 'relation': 'none', 'judgment_key': 'connection_none'},
    ])
    _, questions = build_confirmation_request(text, segment, extracted['concepts'], PROFILE, extracted['segments'])
    assert list(questions) == ['verify_' + edge['judgment_key']]
    segment['semantic_connections']['connections'].append(dict(edge))
    with pytest.raises(AnalysisError):
        build_confirmation_request(text, segment, extracted['concepts'], PROFILE, extracted['segments'])


def test_no_positive_edges_need_no_confirmation_questions():
    extracted = extract_passage('Maya lifts a cup.')
    state, questions = build_confirmation_request('Maya lifts a cup.', extracted['segments'][0], extracted['concepts'], PROFILE, extracted['segments'])
    assert questions == {}
    assert state['learner_profile']['reading_grade'] == 6
