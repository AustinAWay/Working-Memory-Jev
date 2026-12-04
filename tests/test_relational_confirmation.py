"""Source guard controls and non-cumulative accounting; no live API calls."""
import copy
import json
import pytest

from backend.analysis import _supported
from backend.errors import AnalysisError
from backend.jev import check_request_size, split_request
from backend.relational_confirmation import build_relational_confirmation_request
from backend.relational_memory import propose_relational_memory, assemble_relational_memory
from test_relational_memory import fixture, group, concept, judgment, PROFILE


def setup(text='Maya carries a cup.', choices=None, index=-1, grouped=True):
    data, segment = fixture(text, index)
    if grouped:
        group(segment, *[c for c in data['concepts'] if c['segment_id'] == segment['id']])
    proposals = propose_relational_memory(segment, data['concepts'])
    choices = choices or ['background'] * len(proposals)
    segment['judgments'] = {'relational_' + p['id']: judgment(choice) for p, choice in zip(proposals, choices)}
    return data, segment, proposals


def build(text, data, segment, proposals):
    return build_relational_confirmation_request(text, segment, data['concepts'], PROFILE, data['segments'], proposals)


def confirmation(choice='confirmed', confidence=1):
    return {'type': 'choice', 'choice': choice, 'confidence': confidence,
            'probabilities': {k: float(k == choice) for k in ('confirmed', 'contradicted', 'unknown')}}


def confirm_all(segment, proposals, choice='confirmed', confidence=1):
    segment['judgments'].update({'verify_relational_' + p['id']: confirmation(choice, confidence) for p in proposals})


def context(question):
    return json.loads(question['instructions'].split(' CLAIM CONTEXT: ', 1)[1])


def test_exact_condition_source_is_checked_during_outcome_without_initial_probability_leak():
    text = 'If the lamp is on, open the gate. A dragon flies.'
    data, segment, proposals = setup(text, index=1)
    state, questions = build(text, data, segment, proposals)
    first = next(p for p in proposals if concept(data, 'is')['id'] in p['evidence_concept_ids'])
    question = questions['verify_relational_' + first['id']]
    target = context(question)['target']
    assert target['complete_source_clauses'][0]['text'] == 'If the lamp is on,'
    assert 'DURING' in question['instructions'] and 'before' in question['instructions']
    assert state['current_clause'] == 'open the gate.'
    wire = json.dumps((state, questions))
    assert all(word not in wire for word in ('dragon', 'probabilities', 'confidence', 'capacity'))
    assert all(set(q['criteria']) == {'confirmed', 'contradicted', 'unknown'} for q in questions.values())


def test_different_person_assignments_are_not_reduced_to_the_repeated_verb():
    text = 'Maya has the red card. Omar has the blue card.'
    data, segment, proposals = setup(text)
    prior = next(p for p in proposals if concept(data, 'has', 0)['id'] in p['evidence_concept_ids'])
    segment['judgments']['relational_' + prior['id']] = judgment('with_group_g1')
    _, questions = build(text, data, segment, proposals)
    q = questions['verify_relational_' + prior['id']]
    claim = context(q)
    assert claim['target']['complete_source_clauses'][0]['text'] == 'Maya has the red card.'
    words = claim['named_counted_representation']['quoted_words_by_source_clause']
    assert list(words.values()) == [['Omar', 'has', 'the blue card']]
    assert 'Sharing a verb' in q['instructions']
    assert 'Maya' not in json.dumps(words)


def test_separate_check_excludes_itself_and_later_roots_but_includes_earlier_extra():
    text = 'Maya carries a cup and fills a bowl.'
    data, segment, proposals = setup(text)
    segment['judgments'] = {'relational_' + p['id']: judgment('separate') for p in proposals}
    _, questions = build(text, data, segment, proposals)
    for index, proposal in enumerate(proposals):
        claim = context(questions['verify_relational_' + proposal['id']])
        assert [p['id'] for p in claim['earlier_extra_relationships']] == [p['id'] for p in proposals[:index]]


def test_coverage_background_checks_omitted_demand_not_irrelevance_of_current_clause():
    text = 'Fold the paper.'
    data, segment, proposals = setup(text, ['with_group_g1', 'background'])
    state, questions = build(text, data, segment, proposals)
    coverage = questions['verify_relational_' + proposals[-1]['id']]
    assert 'NO omitted' in coverage['instructions']
    assert 'not a claim that the current clause is irrelevant' in coverage['instructions']
    assert 'target relationship is not required' not in coverage['criteria']['confirmed']
    assert state['already_counted_groups_by_source_clauses'] == {'s1': [[['Fold', 'the paper']]]}


def test_unknown_unavailable_and_unoffered_initial_choices_have_no_confirmation_question():
    text = 'Fold the paper.'
    data, segment, proposals = setup(text, ['unknown', 'background'])
    segment['judgments']['relational_' + proposals[-1]['id']] = {'type': 'unavailable', 'choice': 'unknown'}
    _, questions = build(text, data, segment, proposals)
    assert questions == {}
    segment['judgments']['relational_' + proposals[0]['id']] = judgment('with_group_missing')
    _, questions = build(text, data, segment, proposals)
    assert questions == {}


def test_even_weak_initial_roles_receive_a_source_check():
    text = 'Fold the paper.'
    data, segment, proposals = setup(text, ['with_group_g1', 'background'])
    segment['judgments']['relational_' + proposals[0]['id']]['confidence'] = .1
    _, questions = build(text, data, segment, proposals)
    assert 'verify_relational_' + proposals[0]['id'] in questions


@pytest.mark.parametrize('initial', ['separate', 'background', 'with_group_g1'])
@pytest.mark.parametrize('proof', [confirmation('contradicted'), confirmation('unknown'), confirmation('confirmed', .2), None, {'type': 'unavailable', 'choice': 'unknown'}])
def test_rejected_weak_or_missing_proof_withholds_without_inventing_a_replacement(initial, proof):
    data, segment, proposals = setup(choices=[initial, 'background'])
    confirm_all(segment, proposals)
    key = 'verify_relational_' + proposals[0]['id']
    if proof is None:
        segment['judgments'].pop(key)
    else:
        segment['judgments'][key] = proof
    result = assemble_relational_memory(segment, proposals, segment['judgments'], _supported, require_confirmation=True)
    assert result['confirmation_required'] is True
    assert result['assessable'] is False and result['uncertain'] is True
    first = result['decisions'][0]
    assert first['role'] == 'unknown'
    assert first['represented_by_group_id'] is None and first['represented_by_relation_id'] is None
    assert first['certainty'] == 'uncertain' and first['confidence'] == 1
    assert first['verification_key'] == key
    assert result['units'] == []
    assert segment['judgments']['relational_' + proposals[0]['id']]['choice'] == initial


def test_confirmed_alias_to_rejected_root_still_cannot_establish_coverage():
    data, segment, proposals = setup()
    segment['judgments']['relational_' + proposals[0]['id']] = judgment('separate')
    segment['judgments']['relational_' + proposals[1]['id']] = judgment('with_relation_' + proposals[0]['id'])
    confirm_all(segment, proposals)
    segment['judgments']['verify_relational_' + proposals[0]['id']] = confirmation('contradicted')
    result = assemble_relational_memory(segment, proposals, segment['judgments'], _supported, require_confirmation=True)
    assert result['units'] == [] and result['assessable'] is False
    assert all(d['role'] == 'unknown' for d in result['decisions'])


def test_supported_confirmations_preserve_roles_but_not_promote_weak_initial_certainty():
    data, segment, proposals = setup(choices=['separate', 'background'])
    segment['judgments']['relational_' + proposals[0]['id']]['confidence'] = .2
    confirm_all(segment, proposals)
    result = assemble_relational_memory(segment, proposals, segment['judgments'], _supported, require_confirmation=True)
    assert result['assessable'] is True and len(result['units']) == 1
    assert result['decisions'][0]['certainty'] == 'uncertain'
    assert result['decisions'][0]['confidence'] == .2
    assert result['decisions'][1]['certainty'] == 'supported'


def test_legacy_unguarded_roles_and_initial_unknown_verification_metadata():
    data, segment, proposals = setup(choices=['separate', 'unknown'])
    old = assemble_relational_memory(segment, proposals, segment['judgments'], _supported)
    assert len(old['units']) == 1 and 'confirmation_required' not in old
    assert all(d['verification_key'] is None for d in old['decisions'])
    guarded = assemble_relational_memory(segment, proposals, segment['judgments'], _supported, require_confirmation=True)
    assert guarded['decisions'][1]['verification_key'] is None


def test_dense_confirmation_retains_every_counted_group_without_repeating_large_display_labels():
    text = 'Compare ' + ', '.join(f'component {i}' for i in range(390)) + '.'
    data, segment, proposals = setup(text, grouped=False)
    for i,candidate in enumerate(data['concepts']):
        group(segment, candidate, group_id=f's1-memory-c{i}')
        segment['suggested_units'][-1]['label'] = 'DISPLAY LABEL ' * 1000
    proposals = propose_relational_memory(segment, data['concepts'])
    segment['judgments'] = {'relational_' + p['id']: judgment('separate') for p in proposals}
    state, questions = build(text, data, segment, proposals)
    assert state['passage_prefix'] == state['current_clause'] == text
    assert len(state['already_counted_groups_by_source_clauses']['s1']) == len(data['concepts'])
    assert 'DISPLAY LABEL' not in json.dumps((state, questions))
    assert len(questions) == len(proposals)
    for key,q in questions.items():
        check_request_size(state, {key:q})
    assert [key for _,qs in split_request(state,questions) for key in qs] == list(questions)


def test_unicode_source_fidelity_and_future_evidence_rejection():
    text = '😀 Maya carries a cup. A dragon dances.'
    data, segment, proposals = setup(text,index=0)
    state, questions = build(text, data, segment, proposals)
    for question in questions.values():
        for word in context(question)['target'].get('source_words',[]):
            label,_,start,end = word
            assert text.encode('utf-16-le')[start*2:end*2].decode('utf-16-le') == label
    assert 'dragon' not in json.dumps((state,questions))
    broken = copy.deepcopy(proposals)
    broken[0]['evidence_concept_ids'].append(data['concepts'][-1]['id'])
    with pytest.raises(AnalysisError):
        build(text,data,segment,broken)


def test_represented_coverage_must_check_earlier_condition_as_well_as_matching_current_action():
    text = 'If the lamp is on, open the gate.'
    data, segment, proposals = setup(text)
    for proposal in proposals:
        segment['judgments']['relational_' + proposal['id']] = judgment(
            'separate' if concept(data, 'is')['id'] in proposal['evidence_concept_ids']
            else 'with_group_g1')
    _, questions = build(text, data, segment, proposals)
    coverage = questions['verify_relational_' + proposals[-1]['id']]
    claim = context(coverage)
    assert claim['named_counted_representation']['quoted_words_by_source_clause'] == {segment['id']: ['open', 'the gate']}
    assert len(claim['earlier_extra_relationships']) == 1
    assert claim['earlier_extra_relationships'][0]['complete_source_clauses'][0]['text'] == 'If the lamp is on,'
    assert 'Matching the current action alone does not establish complete coverage' in coverage['instructions']
    assert 'every other relationship required' in coverage['criteria']['confirmed']
    assert 'another required relationship is omitted' in coverage['criteria']['contradicted']


@pytest.mark.parametrize('choice', ['separate', 'background', 'with_group_g1'])
def test_every_coverage_role_audits_all_required_inputs_before_release(choice):
    text = 'Maya carries a cup.'
    data, segment, proposals = setup(text, ['background', choice])
    _, questions = build(text, data, segment, proposals)
    coverage = questions['verify_relational_' + proposals[-1]['id']]
    assert 'ALL inputs needed during this complete step' in coverage['instructions']
    assert 'earlier conditions or assignments' in coverage['instructions']
    assert 'earlier_extra_relationships' in context(coverage)
    if choice == 'separate':
        assert 'leaves no other relationship' in coverage['criteria']['confirmed']
        assert 'multiple unidentified omissions' in coverage['criteria']['unknown']


def test_short_complete_condition_is_quoted_directly_with_its_named_group():
    text = 'If the lamp is on, open the gate.'
    data, segment, proposals = setup(text, ['with_group_g1', 'with_group_g1'], index=0)
    _, questions = build(text, data, segment, proposals)
    for question in questions.values():
        assert 'CURRENT READING STEP: "If the lamp is on,"' in question['instructions']
        assert 'TARGET SOURCE CLAUSE(S): ["If the lamp is on,"]' in question['instructions']
        assert 'NAMED COUNTED GROUP, ONLY THESE WORDS: [["the lamp", "is", "on"]]' in question['instructions']


def test_relationship_confirmation_rejects_a_real_quote_assigned_to_another_clause():
    text = 'Maya holds a cup. Omar holds a bowl.'
    data, segment, proposals = setup(text)
    concept(data, 'Omar')['segment_id'] = data['segments'][0]['id']
    with pytest.raises(AnalysisError) as exc:
        build(text, data, segment, proposals)
    assert exc.value.code == 'upstream_invalid_response'
