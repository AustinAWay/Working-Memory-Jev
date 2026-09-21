"""Active-group semantics: deterministic assembly of typed source decisions."""
import copy

import pytest

from backend.analysis import _assemble_segment
from backend.extraction import extract_passage
from backend.prompts import build_request
from backend.jev import split_request, check_request_size

PROFILE = {'goal': 'Understand the current action.', 'known_concepts': 'Maya, cups, water, filling, carrying and putting are familiar.', 'presentation': 'visible'}


def assembled(passage, index, overrides=None, weak=()):
    extracted = extract_passage(passage)
    segment = extracted['segments'][index]
    _, questions, _ = build_request(passage, segment, extracted['concepts'], PROFILE)
    answers = {}
    for key, question in questions.items():
        choice = ('background' if key.startswith('memory_') else 'ordinary' if key.startswith('coordination_')
                  else 'known' if key.startswith('familiarity_') else 'none')
        choice = (overrides or {}).get(key, choice)
        answers[key] = {'type': 'choice', 'choice': choice, 'confidence': 0.1 if key in weak else 1.0,
                        'probabilities': {option: float(option == choice) for option in question['criteria']}}
    return _assemble_segment(segment, copy.deepcopy(extracted['concepts']), {'answers': answers}), extracted


def test_repeated_antecedents_join_current_representations_not_extra_slots():
    passage = 'Maya fills a cup. Maya carries the cup.'
    result, _ = assembled(passage, 1, {'memory_c4': 'separate', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4',
        'memory_c1': 'with_c4', 'memory_c3': 'with_c6', 'dependency_c1': 'needed', 'dependency_c3': 'needed'})
    assert 'suggested_units' in result, 'Source mentions must be assembled into active groups.'
    assert len(result['suggested_units']) == 1
    assert set(result['suggested_units'][0]['concept_ids']) == {'c4', 'c5', 'c6', 'c1', 'c3'}
    assert set(result['suggested_unit_ids']) == {'c4', 'c5', 'c6', 'c1', 'c3'}
    assert [d['concept_id'] for d in result['dependencies']] == ['c1', 'c3']
    assert result['memory']['uncertain'] is False
    assert result['memory']['assessable'] is True
    assert 'c2' not in result['suggested_unit_ids']


def test_current_subject_joining_its_earlier_occurrence_heads_one_supported_group():
    passage = 'Maya fills a cup. Maya carries the cup.'
    result, _ = assembled(passage, 1, {'memory_c4': 'with_c1', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4', 'memory_c1': 'with_c4'})
    assert len(result['suggested_units']) == 1
    assert result['suggested_unit_ids'] == ['c4', 'c5', 'c6', 'c1']
    assert result['memory']['uncertain'] is False
    head = next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c4')
    assert head['role'] == 'separate' and head['anchor_id'] is None and head['joined_prior_id'] == 'c1'
    assert head['certainty'] == 'supported'


@pytest.mark.parametrize('earlier_choice', ['background', 'separate'])
def test_earlier_occurrence_disputing_the_subject_join_keeps_the_group_uncertain(earlier_choice):
    result, _ = assembled('Maya fills a cup. Maya carries the cup.', 1,
        {'memory_c4': 'with_c1', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4', 'memory_c1': earlier_choice})
    assert result['memory']['uncertain'] is True
    assert any('did not join the current subject' in note for note in result['memory']['notes'])
    assert ['c4', 'c5', 'c6'] in [unit['concept_ids'] for unit in result['suggested_units']]
    assert all(d['certainty'] == 'uncertain' for d in result['memory']['decisions'] if d['concept_id'] in {'c4', 'c5', 'c6'})
    assert next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c1')['role'] == earlier_choice


def test_semantic_dependency_does_not_add_a_background_element():
    result, _ = assembled('Maya fills a cup. Maya carries the cup.', 1,
        {'memory_c4': 'separate', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4', 'dependency_c3': 'needed'})
    assert result['dependencies'][0]['concept_id'] == 'c3'
    assert 'c3' not in result['suggested_unit_ids'], 'Needed semantic evidence must not imply an additional active unit.'
    assert len(result['suggested_units']) == 1


def test_background_is_recomputed_without_period_flush_or_accumulated_union():
    passage = 'Remember the code. Compare the code with the key. Close the window.'
    extracted = extract_passage(passage)
    first_code = next(c for c in extracted['concepts'] if c['segment_id'] == 's1' and 'code' in c['label'])
    middle = extracted['segments'][1]
    current = [c for c in extracted['concepts'] if c['segment_id'] == middle['id']]
    overrides = {f'memory_{c["id"]}': 'separate' for c in current}
    overrides[f'memory_{first_code["id"]}'] = 'separate'
    active, _ = assembled(passage, 1, overrides)
    assert first_code['id'] in active['suggested_unit_ids'], 'A sentence boundary must not flush a required earlier state.'
    last = [c for c in extracted['concepts'] if c['segment_id'] == 's3']
    retired, _ = assembled(passage, 2, {f'memory_{c["id"]}': 'separate' for c in last})
    assert set(retired['suggested_unit_ids']) == {c['id'] for c in last}


def test_distinct_bindings_and_open_conditions_remain_separate_even_if_familiar():
    passage = 'The red cup holds salt. The blue cup holds sugar. Compare both cups if the lid is open.'
    extracted = extract_passage(passage)
    last_index = len(extracted['segments']) - 1
    _, questions, _ = build_request(passage, extracted['segments'][last_index], extracted['concepts'], PROFILE)
    active_ids = [c['id'] for c in extracted['concepts'] if c['label'] in {'The red cup', 'salt', 'The blue cup', 'sugar', 'the lid'}]
    overrides = {f'memory_{cid}': 'separate' for cid in active_ids if f'memory_{cid}' in questions}
    result, _ = assembled(passage, last_index, overrides)
    assert 'suggested_units' in result
    assert len(result['suggested_units']) == len(overrides) >= 4
    assert all(len(unit['concept_ids']) == 1 for unit in result['suggested_units'])


def test_explicit_unknown_memory_decision_is_provisional_not_dropped():
    result, _ = assembled('Maya carries the cup.', 0, {'memory_c1': 'unknown'})
    assert 'memory' in result
    assert result['memory']['uncertain'] is True
    assert 'c1' in result['suggested_unit_ids']
    decision = next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c1')
    assert decision['role'] == 'unknown'
    assert decision['anchor_id'] is None


def test_weak_group_and_supported_descendants_remain_one_tentative_group():
    result, _ = assembled('Maya carries the cup.', 0,
        {'memory_c1': 'separate', 'memory_c2': 'with_c1', 'memory_c3': 'with_c2'}, weak=('memory_c2',))
    assert len(result['suggested_units']) == 1, 'One weak grouping decision must not explode a coherent proposition into extra point-estimate units.'
    assert result['suggested_units'][0]['concept_ids'] == ['c1', 'c2', 'c3']
    decisions = result['memory']['decisions']
    assert [d['role'] for d in decisions] == ['separate', 'grouped', 'grouped']
    assert [d['certainty'] for d in decisions] == ['supported', 'uncertain', 'uncertain']
    assert result['memory']['uncertain'] is True


def test_weak_background_stays_background_without_reactivating_old_mentions():
    result, _ = assembled('Maya fills a cup. Maya carries the cup.', 1,
        {'memory_c4': 'separate', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4'},
        weak=('memory_c1', 'memory_c2', 'memory_c3'))
    assert len(result['suggested_units']) == 1
    assert result['suggested_unit_ids'] == ['c4', 'c5', 'c6']
    assert result['memory']['uncertain'] is True
    prior = [d for d in result['memory']['decisions'] if d['concept_id'] in {'c1', 'c2', 'c3'}]
    assert len(prior) == 3
    assert all(d['role'] == 'background' and d['certainty'] == 'uncertain' for d in prior)


def test_uncertain_separate_anchor_does_not_split_its_descendants():
    result, _ = assembled('Maya carries the cup.', 0,
        {'memory_c1': 'separate', 'memory_c2': 'with_c1', 'memory_c3': 'with_c2'}, weak=('memory_c1',))
    assert len(result['suggested_units']) == 1
    assert result['suggested_unit_ids'] == ['c1', 'c2', 'c3']
    assert all(d['certainty'] == 'uncertain' for d in result['memory']['decisions'])


def test_grouping_into_background_anchor_remains_an_explicit_conflict():
    result, _ = assembled('Maya carries the cup.', 0, {'memory_c1': 'background', 'memory_c2': 'with_c1'})
    assert 'memory' in result
    assert result['memory']['uncertain'] is True
    assert any(unit['concept_ids'] == ['c2'] for unit in result['suggested_units'])
    assert not any(set(unit['concept_ids']) == {'c1', 'c2'} for unit in result['suggested_units'])


def test_selected_children_of_unknown_root_form_one_uncertain_group_not_a_count_cascade():
    result, _ = assembled('Maya carries the cup.', 0,
        {'memory_c1': 'unknown', 'memory_c2': 'with_c1', 'memory_c3': 'with_c2'})
    assert len(result['suggested_units']) == 1, 'An already-counted unknown root can retain its selected coherent members without creating extra units.'
    assert result['suggested_unit_ids'] == ['c1', 'c2', 'c3']
    assert [d['role'] for d in result['memory']['decisions']] == ['unknown', 'grouped', 'grouped']
    assert [d['anchor_id'] for d in result['memory']['decisions']] == [None, 'c1', 'c2']
    assert all(d['certainty'] == 'uncertain' for d in result['memory']['decisions'])
    assert result['memory']['uncertain'] is True
    assert result['judgments']['memory_c1']['choice'] == 'unknown'


def test_coordination_conflict_on_unknown_root_does_not_rewrite_primary_group():
    result, _ = assembled('Maya carries the cup.', 0, {'memory_c1': 'unknown',
        'memory_c2': 'with_c1', 'memory_c3': 'with_c2',
        'coordination_c1': 'independent', 'coordination_c3': 'independent'})
    membership = {cid: unit['id'] for unit in result['suggested_units'] for cid in unit['concept_ids']}
    assert membership['c1'] == membership['c3']
    assert result['memory']['uncertain'] is True


def test_children_selecting_same_background_anchor_share_one_provisional_replacement():
    result, _ = assembled('Maya carries the cup.', 0,
        {'memory_c1': 'background', 'memory_c2': 'with_c1', 'memory_c3': 'with_c1'})
    assert len(result['suggested_units']) == 1
    assert result['suggested_unit_ids'] == ['c2', 'c3']
    assert [d['role'] for d in result['memory']['decisions']] == ['background', 'unknown', 'grouped']
    assert result['memory']['decisions'][2]['anchor_id'] == 'c2'
    assert result['judgments']['memory_c3']['choice'] == 'with_c1'
    assert result['memory']['uncertain'] is True
    assert all(d['certainty'] == 'uncertain' for d in result['memory']['decisions'][1:])


def test_substantive_all_background_is_unassessable_but_reliable_noncontent_can_be_zero():
    result, _ = assembled('Maya carries the cup.', 0)
    assert 'memory' in result
    assert result['suggested_units'] == []
    assert result['memory']['assessable'] is False
    assert result['memory']['uncertain'] is True
    noncontent, _ = assembled('Maya carries the cup.', 0, {f'familiarity_c{i}': 'none' for i in (1, 2, 3)})
    assert noncontent['suggested_units'] == []
    assert noncontent['memory']['assessable'] is True


def test_memory_pool_is_current_first_acyclic_and_every_source_is_identified():
    passage = 'Maya fills a cup. Maya carries the cup.'
    extracted = extract_passage(passage)
    state, questions, _ = build_request(passage, extracted['segments'][1], extracted['concepts'], PROFILE)
    memory = {key.removeprefix('memory_'): q for key, q in questions.items() if key.startswith('memory_')}
    assert list(memory) == ['c4', 'c5', 'c6', 'c1', 'c2', 'c3']
    earlier = set()
    for cid, question in memory.items():
        # The current subject "Maya" is also offered its earlier occurrence.
        nominated = {'with_c1'} if cid == 'c4' else set()
        assert set(question['criteria']) - {'separate', 'background', 'unknown'} == {f'with_{x}' for x in earlier} | nominated
        earlier.add(cid)
    assert state['learner_profile']['reading_grade'] == 6
    assert state['passage_prefix'] == passage


def test_dense_memory_decisions_and_full_context_survive_bounded_batching():
    passage = 'Compare ' + ', '.join(f'component {i}' for i in range(300)) + '.'
    extracted = extract_passage(passage)
    original = copy.deepcopy(extracted)
    state, questions, warnings = build_request(passage, extracted['segments'][0], extracted['concepts'], {**PROFILE, 'reading_grade': 9})
    memory = {key: q for key, q in questions.items() if key.startswith('memory_')}
    assert set(memory) == {f'memory_{c["id"]}' for c in extracted['concepts']}
    assert state['learner_profile']['reading_grade'] == 9
    assert state['passage_prefix'] == passage
    assert extracted == original
    assert all(len(q['criteria']) <= 27 for q in memory.values())
    chunks = split_request(state, questions)
    assert [key for _, chunk in chunks for key in chunk] == list(questions)
    for chunk_state, chunk in chunks:
        check_request_size(chunk_state, chunk)
    assert any('grouping anchors' in note for note in warnings)


def test_memory_requests_do_not_depend_on_slot_capacity():
    passage = 'Maya fills a cup. Maya carries the cup.'
    extracted = extract_passage(passage)
    first = build_request(passage, extracted['segments'][1], extracted['concepts'], {**PROFILE, 'capacity': 1})
    second = build_request(passage, extracted['segments'][1], extracted['concepts'], {**PROFILE, 'capacity': 5})
    assert first == second
    assert any(key.startswith('memory_') for key in first[1])


def conflicting_assignments(weak_family):
    passage = 'Nia wears red. Omar wears blue. Luz wears green. Match all people to their colors.'
    extracted = extract_passage(passage)
    current = [c['id'] for c in extracted['concepts'] if c['segment_id'] == 's4']
    people = [c['id'] for c in extracted['concepts'] if c['label'] in {'Nia', 'Omar', 'Luz'}]
    anchor = current[0]
    overrides = {f'memory_{cid}': f'with_{anchor}' for cid in current[1:] + people}
    overrides[f'memory_{anchor}'] = 'separate'
    overrides.update({f'coordination_{cid}': 'independent' for cid in people})
    result, extracted = assembled(passage, 3, overrides, weak=tuple(f'{weak_family}_{cid}' for cid in people))
    return result, extracted, people, anchor


def test_conflicting_independent_checks_require_review_without_mutating_primary_group():
    result, extracted, people, anchor = conflicting_assignments('memory')
    groups = {cid: unit['id'] for unit in result['suggested_units'] for cid in unit['concept_ids']}
    assert len({groups[cid] for cid in people}) == 1, 'Coordination is review evidence, not an automatic count override.'
    assert set(groups) <= {c['id'] for c in extracted['concepts']}
    assert result['memory']['uncertain'] is True  # The two model judgments conflict.
    assert result['judgments'][f'memory_{people[0]}']['choice'] == f'with_{anchor}'
    assert next(d for d in result['memory']['decisions'] if d['concept_id'] == people[1])['role'] == 'grouped'
    assert any('independent' in note for note in result['memory']['notes'])


def test_conflicting_condition_check_is_preserved_without_reactivating_background():
    passage = 'If the latch is loose, and if the seal is torn, close the lid only when the light is green.'
    result, _ = assembled(passage, 1, {'memory_c3': 'separate', 'memory_c1': 'background',
        'memory_c2': 'with_c1', 'coordination_c1': 'independent'})
    condition = next((unit for unit in result['suggested_units'] if 'c1' in unit['concept_ids']), None)
    assert condition is None, 'A review check must not silently reactivate background against the primary activity decision.'
    assert result['judgments']['memory_c1']['choice'] == 'background'
    assert any('independent' in note for note in result['memory']['notes'])
    decision = next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c1')
    assert decision['coordination']['choice'] == 'independent'
    assert decision['coordination']['certainty'] == 'supported'
    assert decision['role'] == 'background'
    assert decision['certainty'] == 'uncertain'


def test_ordinary_and_represented_coordination_do_not_split_repeated_entity():
    result, _ = assembled('Maya fills a cup. Maya carries the cup.', 1, {
        'memory_c4': 'separate', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4', 'memory_c1': 'with_c4',
        'coordination_c4': 'ordinary', 'coordination_c1': 'represented',
    })
    assert len(result['suggested_units']) == 1
    assert result['memory']['uncertain'] is False
    prior = next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c1')
    assert prior.get('coordination', {}).get('choice') == 'represented'


def test_unknown_coordination_lowers_confidence_without_reactivating_background():
    result, _ = assembled('Maya fills a cup. Maya carries the cup.', 1,
        {'memory_c4': 'separate', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4', 'coordination_c1': 'unknown'})
    assert result['memory']['uncertain'] is True
    assert len(result['suggested_units']) == 1
    assert 'c1' not in result['suggested_unit_ids']
    prior = next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c1')
    assert prior['role'] == 'background'
    assert prior['coordination']['certainty'] == 'uncertain'


def test_tentative_coordination_conflict_keeps_primary_role_and_low_confidence():
    passage = 'If the latch is loose, and if the seal is torn, close the lid only when the light is green.'
    result, _ = assembled(passage, 1, {'memory_c3': 'separate', 'memory_c1': 'background',
        'coordination_c1': 'independent'}, weak=('coordination_c1',))
    assert 'c1' not in result['suggested_unit_ids']
    decision = next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c1')
    assert decision['role'] == 'background'
    assert decision['certainty'] == decision['coordination']['certainty'] == 'uncertain'
    assert result['memory']['uncertain'] is True
    assert result['judgments']['memory_c1']['choice'] == 'background'


def test_tentative_independent_checks_do_not_split_primary_group():
    result, _, people, anchor = conflicting_assignments('coordination')
    groups = {cid: unit['id'] for unit in result['suggested_units'] for cid in unit['concept_ids']}
    assert len(result['suggested_units']) == 1
    assert groups[anchor] == groups[people[0]]
    assert len({groups[cid] for cid in people}) == 1
    assert result['memory']['uncertain'] is True
    assert all(d['coordination']['certainty'] == 'uncertain' for d in result['memory']['decisions'] if d['concept_id'] in people)


def test_two_endpoints_of_one_assignment_keep_the_selected_primary_group():
    result, _ = assembled('Put the red card beside Nia and the blue card beside Omar.', 0, {
        'memory_c1': 'separate', 'memory_c2': 'with_c1', 'memory_c3': 'with_c2',
        'memory_c4': 'separate', 'memory_c5': 'with_c4',
        'coordination_c2': 'independent', 'coordination_c3': 'represented',
        'coordination_c4': 'independent', 'coordination_c5': 'represented',
    })
    assert [unit['concept_ids'] for unit in result['suggested_units']] == [['c1', 'c2', 'c3'], ['c4', 'c5']]


def test_wrong_independent_reviews_do_not_reactivate_background_or_split_repeated_water():
    result, _ = assembled('Water fills a tank. Water leaves the tank.', 1, {
        'memory_c4': 'separate', 'memory_c5': 'with_c4', 'memory_c6': 'with_c4',
        'memory_c1': 'with_c4', 'memory_c2': 'background', 'memory_c3': 'background',
        'coordination_c4': 'independent', 'coordination_c6': 'independent',
        'coordination_c1': 'independent', 'coordination_c3': 'independent',
    })
    assert len(result['suggested_units']) == 1
    assert result['suggested_unit_ids'] == ['c4', 'c5', 'c6', 'c1']
    assert result['memory']['uncertain'] is True
    assert next(d for d in result['memory']['decisions'] if d['concept_id'] == 'c3')['role'] == 'background'
    assert result['judgments']['coordination_c3']['choice'] == 'independent'


def test_dense_coordination_covers_every_concept_but_not_predicates_without_losing_source():
    passage = 'Compare ' + ', '.join(f'component {i}' for i in range(300)) + '.'
    extracted = extract_passage(passage)
    state, questions, _ = build_request(passage, extracted['segments'][0], extracted['concepts'], PROFILE)
    coordination = {key: q for key, q in questions.items() if key.startswith('coordination_')}
    assert set(coordination) == {f'coordination_{c["id"]}' for c in extracted['concepts'] if c['kind'] == 'concept'}
    assert all(set(q['criteria']) == {'independent', 'represented', 'ordinary', 'background', 'unknown'} for q in coordination.values())
    assert state['passage_prefix'] == passage
    chunks = split_request(state, questions)
    assert [key for _, chunk in chunks for key in chunk] == list(questions)
    for chunk_state, chunk in chunks:
        check_request_size(chunk_state, chunk)
