"""The model sees grounded occurrence context without future source leakage."""
import copy
import json

import pytest

from backend.errors import AnalysisError
from backend.extraction import extract_passage
from backend.prompts import build_request
from backend.source_context import occurrence_context

PROFILE = {'goal': 'Explain which person holds which marble.', 'known_concepts': 'Names, bags, and colors are familiar.',
           'reading_grade': 6, 'presentation': 'spoken', 'capacity': 3}


def test_public_reading_point_alone_bounds_the_prefix():
    passage = 'Water flows. Future secrets appear.'
    extracted = extract_passage(passage)
    first = extracted['segments'][0]
    first['_end'] = len(passage)
    state, questions, _ = build_request(passage, first, extracted['concepts'], PROFILE, extracted['segments'])
    assert state['passage_prefix'] == first['text']
    assert 'Future secrets' not in json.dumps((state, questions))


@pytest.mark.parametrize('mutation', ['invented-quote', 'wrong-clause'])
def test_primary_requests_verify_occurrences_in_their_source_clause(mutation):
    passage = 'Water fills a cup. Water fills a bag.'
    extracted = extract_passage(passage)
    waters = [concept for concept in extracted['concepts'] if concept['label'] == 'Water']
    if mutation == 'invented-quote':
        waters[-1]['label'] = 'invented water'
    else:
        waters[-1].update(start=waters[0]['start'], end=waters[0]['end'])
    with pytest.raises(AnalysisError) as exc:
        build_request(passage, extracted['segments'][-1], extracted['concepts'], PROFILE, extracted['segments'])
    assert exc.value.code == 'upstream_invalid_response'


def text_at(text, start, end):
    return text.encode('utf-16-le')[start * 2:end * 2].decode('utf-16-le')


def test_repeated_words_keep_exact_source_clause_and_sentence_identity():
    passage = '🧪 Water is in a cup. Water is in a bag.'
    extracted = extract_passage(passage)
    original = copy.deepcopy(extracted)
    state, questions, _ = build_request(passage, extracted['segments'][-1], extracted['concepts'], PROFILE, extracted['segments'])
    waters = [c for c in extracted['concepts'] if c['label'] == 'Water']
    assert len(waters) == 2
    assert waters[0]['sentence_id'] != waters[1]['sentence_id']
    contexts = state['current_candidate_occurrences'] + state['prior_candidate_occurrences']
    for candidate in contexts:
        assert text_at(passage, candidate['start'], candidate['end']) == candidate['text']
        clause = state['source_clauses'][candidate['source_clause']]
        assert clause['start'] <= candidate['start'] < candidate['end'] <= clause['end']
        sentence = state['source_sentences'][candidate['sentence_id']]
        assert sentence['start'] <= candidate['start'] < candidate['end'] <= sentence['end']
        if candidate['source_clause'] == 's1':
            assert candidate['source_clause_text'] == extracted['segments'][0]['text']
    for water in waters:
        request = questions[f'memory_{water["id"]}']['instructions']
        assert f'"start": {water["start"]}' in request
        assert water['sentence_id'] in request
    assert state['learner_profile'] == {key: value for key, value in PROFILE.items() if key != 'capacity'}
    assert 'capacity' not in json.dumps(state)
    assert extracted == original


def test_root_and_head_hints_are_source_exact_and_predicate_heads_distinguish_repeats():
    passage = '🧪 Water fills the cup. Water enters the bag.'
    extracted = extract_passage(passage)
    waters = [c for c in extracted['concepts'] if c['label'] == 'Water']
    assert [c['grammar_hint']['head']['text'] for c in waters] == ['fills', 'enters']
    for candidate in extracted['concepts']:
        for key in ('root', 'head'):
            source = candidate['grammar_hint'][key]
            assert text_at(passage, source['start'], source['end']) == source['text']
            assert isinstance(source['lemma'], str)
        root = candidate['grammar_hint']['root']
        assert candidate['start'] <= root['start'] < root['end'] <= candidate['end']


def test_reading_point_has_only_current_sentence_prefix_not_later_predicate_or_definition():
    passage = 'The book that Maya borrowed from Lee fell off the table. Zorbin means a tiny planet.'
    extracted = extract_passage(passage)
    first = extracted['segments'][0]
    assert first['text'] == 'The book that Maya borrowed from Lee'
    state, questions, _ = build_request(passage, first, extracted['concepts'], PROFILE, extracted['segments'])
    assert state['passage_prefix'] == first['text']
    serialized = json.dumps([state, questions])
    assert 'fell' not in serialized and 'Zorbin' not in serialized and 'tiny planet' not in serialized
    assert state['reading_point'] == {'segment_id': first['id'], 'start': first['start'], 'end': first['end'],
                                      'sentence_id': first['sentence_id'], 'sentence_start': first['start']}
    assert state['source_sentences'][first['sentence_id']]['end'] == first['end']
    book = next(c for c in extracted['concepts'] if c['label'] == 'The book')
    assert book['grammar_hint']['head']['text'] == 'fell'  # The local parser saw the complete passage.
    bounded = occurrence_context(book, first['end'], extracted['segments'])
    assert 'head' not in bounded['grammar_hint']
    assert 'role' not in bounded['grammar_hint']


def test_general_grouping_contrasts_separate_shared_words_from_entity_identity():
    passage = 'Red marbles fill one bag. Red marbles fill another bag.'
    extracted = extract_passage(passage)
    _, questions, _ = build_request(passage, extracted['segments'][-1], extracted['concepts'], PROFILE, extracted['segments'])
    memory = next(q for key, q in questions.items() if key.startswith('memory_'))
    assert 'Repeated wording does not establish the same entity' in memory['instructions']
    assert 'generic class description does not identify a later particular instance' in memory['instructions']
    assert 'Grammar hints are fallible parser guesses' in memory['instructions']


def test_prepositional_object_exposes_exact_head_parent_and_filters_future_ancestors():
    passage = 'Water moves across a membrane.'
    extracted = extract_passage(passage)
    membrane = next(c for c in extracted['concepts'] if c['label'] == 'a membrane')
    grammar = membrane['grammar_hint']
    assert grammar['head']['text'] == 'across'
    assert grammar['head_parent']['text'] == 'moves'
    for source in grammar['root'], grammar['head'], grammar['head_parent']:
        assert text_at(passage, source['start'], source['end']) == source['text']
    fixture = copy.deepcopy(membrane)
    fixture['grammar_hint']['head_parent'] = {'text': 'future-secret', 'start': 80, 'end': 93, 'lemma': 'secret'}
    bounded = occurrence_context(fixture, len(passage), extracted['segments'])
    assert 'head_parent' not in bounded['grammar_hint']
    assert 'future-secret' not in json.dumps(bounded)


def test_long_same_sentence_condition_is_not_dropped_only_because_recent_words_fill_pool():
    passage = ('If the green light is on, lift the box, inspect the tray, turn the dial, close the lid, '
               'count the beads, wash the spoon, fold the paper, and open the gate.')
    extracted = extract_passage(passage)
    state, _, warnings = build_request(passage, extracted['segments'][-1], extracted['concepts'], PROFILE, extracted['segments'])
    selected = state['prior_candidate_occurrences']
    assert len(selected) == 12
    assert {'the green light', 'is', 'on'} <= {item['text'] for item in selected}
    assert all(item['end'] <= extracted['segments'][-1]['start'] for item in selected)
    assert any('conditional' in note for note in warnings)


def test_continuing_subject_is_offered_its_earlier_occurrence_as_an_anchor():
    passage = 'The red ball is round. The red ball is soft. Then it rolls far.'
    extracted = extract_passage(passage)
    concepts = extracted['concepts']
    balls = [c for c in concepts if c['label'] == 'The red ball']
    _, second, _ = build_request(passage, extracted['segments'][1], concepts, PROFILE, extracted['segments'])
    subject = second[f'memory_{balls[1]["id"]}']
    assert f'with_{balls[0]["id"]}' in subject['criteria']
    assert list(subject['criteria'])[:3] == ['separate', 'background', 'unknown']
    others = [q for key, q in second.items() if key.startswith('memory_') and key != f'memory_{balls[1]["id"]}'
              and concepts[int(key.removeprefix('memory_c')) - 1]['segment_id'] == 's2']
    assert others and all(f'with_{balls[0]["id"]}' not in q['criteria'] for q in others), 'Only the subject is nominated a later-listed anchor.'
    _, third, _ = build_request(passage, extracted['segments'][2], concepts, PROFILE, extracted['segments'])
    pronoun = next(c for c in concepts if c['label'] == 'it')
    offered = {key for key in third[f'memory_{pronoun["id"]}']['criteria'] if key.startswith('with_')}
    assert offered == {f'with_{balls[1]["id"]}'}, 'A pronoun subject is offered the most recent earlier subject.'
    assert 'may additionally be offered an earlier occurrence' in third[f'memory_{pronoun["id"]}']['instructions']


def test_condition_check_is_a_binary_gate_with_separate_localization():
    passage = 'If the water is above 100 degrees, it turns into steam.'
    extracted = extract_passage(passage)
    _, questions, _ = build_request(passage, extracted['segments'][0], extracted['concepts'], PROFILE, extracted['segments'])
    assert set(questions['condition']['criteria']) == {'clause', 'none', 'unknown'}
    assert 'if/unless/only-when/provided' in questions['condition']['instructions']
    locus = questions['condition_locus']
    current = [c['id'] for c in extracted['concepts'] if c['segment_id'] == 's1']
    assert set(locus['criteria']) == set(current) | {'clause', 'none', 'unknown'}
    assert 'Assume the current clause states a condition' in locus['instructions']
    for kind in ('terminology', 'reference', 'integration'):
        assert set(questions[kind]['criteria']) == set(current) | {'clause', 'none', 'unknown'}


def test_prerequisite_question_treats_learner_notes_as_examples_not_a_boundary():
    passage = 'The red ball is mine.'
    extracted = extract_passage(passage)
    _, questions, _ = build_request(passage, extracted['segments'][0], extracted['concepts'], PROFILE, extracted['segments'])
    instructions = questions['prerequisite']['instructions']
    assert 'examples of established knowledge, not its boundary' in instructions
    assert 'never a missing prerequisite' in instructions
    assert 'at or below the reading grade' in questions['prerequisite']['criteria']['none']
    assert questions['terminology']['criteria']['none'] != questions['prerequisite']['criteria']['none']
