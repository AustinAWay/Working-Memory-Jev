"""One reconsideration keeps the original schema and cannot dictate a count."""
import copy
import json

from backend.analysis import _supported
from backend.jev import check_request_size
from backend.relational_repair import build_relational_repair_request
from test_relational_confirmation import setup, confirm_all, confirmation
from test_relational_memory import PROFILE, judgment, group


def repair(text, data, segment, proposals):
    return build_relational_repair_request(text, segment, data['concepts'], PROFILE, data['segments'], proposals, _supported)


def test_supported_unchanged_base_and_coverage_are_never_repaired():
    text = 'Fold the paper.'
    data, segment, proposals = setup(text, ['with_group_g1', 'with_group_g1'])
    confirm_all(segment, proposals)
    assert repair(text, data, segment, proposals)[1] == {}
    segment['judgments']['verify_relational_' + proposals[-1]['id']] = confirmation('contradicted')
    assert repair(text, data, segment, proposals)[1] == {}


def test_wrong_person_alias_gets_source_based_reconsideration_with_all_original_options():
    text = 'Maya has the red card. Omar has the blue card.'
    data, segment, proposals = setup(text)
    first = proposals[0]
    segment['judgments']['relational_' + first['id']] = judgment('with_group_g1')
    confirm_all(segment, proposals)
    segment['judgments']['verify_relational_' + first['id']] = confirmation('contradicted')
    before = copy.deepcopy(segment['judgments'])
    state, questions = repair(text, data, segment, proposals)
    q = questions['relational_' + first['id']]
    assert state['task'] == 'relational-repair-v1' and state['attempt'] == 1
    assert state['source_clauses']['s1']['text'] == 'Maya has the red card.'
    assert state['source_clauses']['s2']['text'] == 'Omar has the blue card.'
    assert 'contradicted the previous claim' in q['instructions']
    assert 'Keep the original choice if the source supports it' in q['instructions']
    assert set(q['criteria']) == {'separate', 'background', 'unknown'} | {
        'with_group_' + gid for gid in first['group_option_ids']} | {
        'with_relation_' + rid for rid in first['relation_option_ids']}
    assert 'Omar' in q['criteria']['with_group_g1']
    assert segment['judgments'] == before
    assert all(word not in json.dumps((state, questions)) for word in ('probabilities', 'confidence', 'capacity'))


def test_weak_contradiction_does_not_ban_correct_condition_group():
    text = 'If the lamp is on, open the gate.'
    data, segment, proposals = setup(text, index=0)
    segment['judgments']['relational_' + proposals[0]['id']] = judgment('with_group_g1')
    confirm_all(segment, proposals)
    segment['judgments']['verify_relational_' + proposals[0]['id']] = confirmation('contradicted', .3)
    _, questions = repair(text, data, segment, proposals)
    q = questions['relational_' + proposals[0]['id']]
    assert 'not been established as either correct or wrong' in q['instructions']
    assert 'with_group_g1' in q['criteria']
    assert 'open the gate' not in json.dumps(questions)


def test_alias_with_confirmed_identity_is_repaired_if_its_root_was_rejected():
    text = 'Maya carries a cup and fills a bowl.'
    data, segment, proposals = setup(text)
    segment['judgments']['relational_' + proposals[0]['id']] = judgment('separate')
    segment['judgments']['relational_' + proposals[1]['id']] = judgment('with_relation_' + proposals[0]['id'])
    confirm_all(segment, proposals)
    segment['judgments']['verify_relational_' + proposals[0]['id']] = confirmation('contradicted')
    _, questions = repair(text, data, segment, proposals)
    assert 'referenced representation is unresolved' in questions['relational_' + proposals[1]['id']]['instructions']
    assert len(questions) == 2


def test_unknown_base_gets_one_typed_question_and_future_source_never_leaks():
    text = '😀 Maya carries a cup. A dragon dances.'
    data, segment, proposals = setup(text, index=0)
    segment['judgments']['relational_' + proposals[0]['id']] = judgment('unknown')
    confirm_all(segment, proposals)
    state, questions = repair(text, data, segment, proposals)
    assert len(questions) == 1
    assert 'dragon' not in json.dumps((state, questions))
    assert state['passage_prefix'] == segment['text']


def test_dense_failed_base_keeps_exact_schema_and_complete_prefix():
    text = 'Compare ' + ', '.join(f'component {i}' for i in range(300)) + '.'
    data, segment, proposals = setup(text, grouped=False)
    for index, candidate in enumerate(data['concepts']):
        group(segment, candidate, group_id='g' + str(index))
    from backend.relational_memory import build_relational_request
    _, original, proposals = build_relational_request(text, segment, data['concepts'], PROFILE, data['segments'])
    segment['judgments'] = {'relational_' + p['id']: judgment('unknown') for p in proposals}
    state, questions = repair(text, data, segment, proposals)
    assert state['passage_prefix'] == text
    assert len(questions) == len(proposals)-1
    for key, q in questions.items():
        assert set(q['criteria']) == set(original[key]['criteria'])
        check_request_size(state, {key:q})
