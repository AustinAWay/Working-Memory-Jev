"""Transport regressions for dense prose; these tests never contact Jev."""
import copy
import hashlib
import json

import pytest

from backend.errors import AnalysisError
from backend.jev import check_request_size, split_request
from backend.prompts import build_request, FEATURES, _fit_individual_questions

PROFILE = {'goal': 'Understand which components to compare.', 'known_concepts': 'The learner knows components, water, and membranes.', 'presentation': 'visible'}


@pytest.fixture(autouse=True)
def legacy_request_cap(monkeypatch):
    # The dense inputs below are sized against the original 28,000-byte cap so
    # that compaction and broadening boundaries stay exercised; the mechanism
    # is cap-relative and unchanged by the larger live-verified cap.
    from backend import jev
    monkeypatch.setattr(jev, 'MAX_REQUEST_BYTES', 28000)


def dense_input(count):
    prefix = 'Water enters a membrane. '
    clause = 'Compare ' + ', '.join(f'component {index}' for index in range(count)) + '.'
    passage = prefix + clause
    segment = {'id': 's2', 'index': 1, 'text': clause, 'start': len(prefix), 'end': len(passage), '_start': len(prefix), '_end': len(passage)}
    concepts = [
        {'id': 'prior-water', 'label': 'Water', 'kind': 'concept', 'start': 0, 'end': 5, 'segment_id': 's1'},
        {'id': 'prior-membrane', 'label': 'a membrane', 'kind': 'concept', 'start': 13, 'end': 23, 'segment_id': 's1'},
    ]
    cursor = len(prefix)
    for index in range(count):
        label = f'component {index}'
        start = passage.index(label, cursor)
        concepts.append({'id': f'c{index}', 'label': label, 'kind': 'concept', 'start': start, 'end': start + len(label), 'segment_id': 's2'})
        cursor = start + len(label)
    return passage, segment, concepts


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def test_normal_request_does_not_take_a_lossy_fallback():
    passage, segment, concepts = dense_input(3)
    state, questions, warnings = build_request(passage, segment, concepts, PROFILE)
    assert len(state['current_candidate_occurrences']) == 3
    assert len(state['prior_candidate_occurrences']) == 2
    assert all(set(questions[kind]['criteria']) == {'c0', 'c1', 'c2', 'clause', 'none', 'unknown'} for kind in FEATURES if kind != 'condition')
    assert set(questions['condition']['criteria']) == {'clause', 'none', 'unknown'}
    assert set(questions['condition_locus']['criteria']) == {'c0', 'c1', 'c2', 'clause', 'none', 'unknown'}
    assert warnings == []


@pytest.mark.parametrize('count', [110, 300])
def test_dense_english_preserves_all_candidates_questions_and_complete_context(count):
    passage, segment, concepts = dense_input(count)
    original_concepts = copy.deepcopy(concepts)
    state, questions, warnings = build_request(passage, segment, concepts, PROFILE)
    assert state['passage_prefix'] == passage
    assert state['current_clause'] == segment['text']
    assert state['learner_profile'] == {**PROFILE, 'reading_grade': 6}
    assert concepts == original_concepts
    expected_ids = (set(FEATURES) | {f'familiarity_c{i}' for i in range(count)} | {'dependency_prior-water', 'dependency_prior-membrane'}
                    | {f'memory_{c["id"]}' for c in concepts}
                    | {f'coordination_{c["id"]}' for c in concepts if c['kind'] == 'concept'})
    # Condition localization is a candidate selector; it is dropped, not
    # truncated, when it cannot fit, leaving whole-clause condition evidence.
    if count == 110:
        expected_ids.add('condition_locus')
    assert set(questions) == expected_ids
    for key, question in questions.items():
        check_request_size(state, {key: question})
        assert len(question['criteria']) <= 255
    chunks = split_request(state, questions)
    assert [key for _, chunk in chunks for key in chunk] == list(questions)
    assert all(chunk_state == state for chunk_state, _ in chunks)
    if count == 300:
        assert all(set(questions[k]['criteria']) == {'clause', 'none', 'unknown'} for k in FEATURES)
        assert all('whole-clause' in questions[k]['instructions'].lower() for k in FEATURES if k != 'condition')
        assert any('whole-clause evidence' in warning.lower() for warning in warnings)
        assert 'current_candidate_occurrences' not in state
        assert 'prior_candidate_occurrences' not in state


def test_familiarity_dependency_and_memory_questions_are_unchanged_by_fallback():
    passage, segment, concepts = dense_input(300)
    state, questions, _ = build_request(passage, segment, concepts, PROFILE)
    unchanged = copy.deepcopy({key: q for key, q in questions.items() if key not in FEATURES})
    # Force a redundant catalog to be compacted, retaining all substantive
    # non-feature instructions and every complete question schema exactly.
    state['current_candidate_occurrences'] = ['redundant'] * 5000
    fitted_state, fitted_questions, _ = _fit_individual_questions(state, questions, segment, json.dumps(segment['text']), [])
    assert 'current_candidate_occurrences' not in fitted_state
    assert {key: q for key, q in fitted_questions.items() if key not in FEATURES} == unchanged


def test_impossible_complete_state_is_rejected_instead_of_truncated():
    passage = '水' * 5000
    segment = {'id': 's1', 'index': 0, 'text': passage, 'start': 0, 'end': 5000, '_start': 0, '_end': 5000}
    with pytest.raises(AnalysisError) as error:
        build_request(passage, segment, [], PROFILE)
    assert error.value.code == 'context_limit'


def test_catalog_compaction_keeps_precise_feature_choices_when_they_fit():
    passage, segment, concepts = dense_input(180)
    state, questions, warnings = build_request(passage, segment, concepts, PROFILE)
    assert 'current_candidate_occurrences' not in state
    assert 'prior_candidate_occurrences' not in state
    assert state['passage_prefix'] == passage
    for kind in [kind for kind in FEATURES if kind != 'condition'] + ['condition_locus']:
        assert len(questions[kind]['criteria']) == 183
        check_request_size(state, {kind: questions[kind]})
    assert not any('whole-clause evidence' in warning for warning in warnings)


def test_only_feature_selectors_that_remain_oversized_are_broadened():
    # Exact occurrence offsets add disambiguating context; this size straddles
    # the per-question boundary while retaining the shorter precise selectors.
    passage, segment, concepts = dense_input(187)
    state, questions, warnings = build_request(passage, segment, concepts, PROFILE)
    broadened = {kind for kind in FEATURES if set(questions[kind]['criteria']) == {'clause', 'none', 'unknown'}}
    assert broadened and broadened < set(FEATURES)
    for kind in set(FEATURES) - broadened:
        assert len(questions[kind]['criteria']) == 190
    for kind in FEATURES:
        check_request_size(state, {kind: questions[kind]})
    assert len([warning for warning in warnings if 'whole-clause evidence' in warning]) == 1
    assert any('Precise candidate localization is unavailable' in warning for warning in warnings)


def test_provider_option_ceiling_applies_even_when_serialized_body_fits(monkeypatch):
    from backend import jev
    monkeypatch.setattr(jev, 'MAX_REQUEST_BYTES', 100000)
    passage, segment, concepts = dense_input(300)
    _, questions, warnings = build_request(passage, segment, concepts, PROFILE)
    assert all(len(q['criteria']) <= 255 for q in questions.values())
    assert all(set(questions[k]['criteria']) == {'clause', 'none', 'unknown'} for k in FEATURES)
    assert len([key for key in questions if key.startswith('familiarity_')]) == 300
    assert warnings


def test_oversized_condition_localization_is_dropped_with_whole_clause_evidence():
    passage, segment, concepts = dense_input(300)
    _, questions, warnings = build_request(passage, segment, concepts, PROFILE)
    assert 'condition_locus' not in questions
    assert set(questions['condition']['criteria']) == {'clause', 'none', 'unknown'}
    assert any('Precise candidate localization is unavailable' in warning for warning in warnings)
