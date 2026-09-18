"""Scripted service tests: semantic repair changes evidence, never bypasses proof."""
import copy

import pytest

from backend import analysis
from backend.analysis import analyze
from backend.jev import MODEL


PAYLOAD = {
    'passage': 'Fold the paper in half.',
    'goal': 'Follow the familiar instruction.',
    'known_concepts': 'paper, folding, halves',
    'presentation': 'visible', 'reading_grade': 6, 'capacity': 3,
}


def choice_answer(choice, options):
    assert choice in options
    return {'type': 'choice', 'choice': choice, 'confidence': .95,
            'probabilities': {option: float(option == choice) for option in options}}


class ScriptedRecoveryClient:
    """A single-clause fake with independently controlled first and final proof."""
    def __init__(self, *, dispute='base', final_base='confirmed', final_coverage='confirmed', repair_unavailable=False):
        self.dispute = dispute
        self.final_base = final_base
        self.final_coverage = final_coverage
        self.repair_unavailable = repair_unavailable
        self.request_count = 0
        self.calls = []
        self.proof_counts = {}
        self.coverage_count = 0
        self.first_base_key = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def evaluate(self, state, questions):
        self.request_count += 1
        task = state.get('task')
        answers, unavailable = {}, {}
        if task == 'relational-memory-v1' and any(key.endswith('_coverage') for key in questions):
            self.coverage_count += 1
        first_source = next((key.removeprefix('memory_') for key in questions if key.startswith('memory_')), None)
        for key, question in questions.items():
            options = question['criteria']
            if task == 'relational-memory-v1':
                if key.endswith('_coverage'):
                    choice = 'separate' if self.dispute == 'coverage' and self.coverage_count == 1 else 'background'
                else:
                    self.first_base_key = self.first_base_key or key
                    disputed = self.dispute == 'base' or (self.dispute == 'first-base' and key == self.first_base_key)
                    choice = 'separate' if disputed else next(option for option in options if option.startswith('with_group_'))
            elif task == 'relational-repair-v1':
                assert not key.endswith('_coverage'), 'Coverage is re-evaluated after corrected base accounting.'
                if self.repair_unavailable:
                    unavailable[key] = 'answer_keys'
                    continue
                choice = next(option for option in options if option.startswith('with_group_'))
            elif task == 'relational-confirmation-v1':
                self.proof_counts[key] = self.proof_counts.get(key, 0) + 1
                first = self.proof_counts[key] == 1
                coverage = key.endswith('_coverage')
                disputed = self.dispute == ('coverage' if coverage else 'base') or (
                    self.dispute == 'first-base' and key == 'verify_' + self.first_base_key)
                choice = ('contradicted' if disputed else 'confirmed') if first else self.final_coverage if coverage else self.final_base
            elif key.startswith('memory_'):
                anchor = f'with_{first_source}'
                choice = anchor if anchor in options else 'separate'
            else:
                choice = next((option for option in ('none', 'known', 'ordinary', 'confirmed', 'unknown') if option in options), next(iter(options)))
            answers[key] = choice_answer(choice, options)
        # Distinct usage for each call detects omitted repair/coverage/proof passes.
        usage = {'input_tokens': 100 + self.request_count, 'output_tokens': 10 + self.request_count}
        self.calls.append({'state': copy.deepcopy(state), 'questions': copy.deepcopy(questions),
                           'answers': copy.deepcopy(answers), 'unavailable': dict(unavailable), 'usage': dict(usage)})
        return {'model': MODEL, 'answers': answers, 'unavailable': unavailable, 'usage': usage}


@pytest.fixture
def scripted(monkeypatch):
    def install(**options):
        client = ScriptedRecoveryClient(**options)
        monkeypatch.setattr(analysis, 'JevClient', lambda api_key: client)
        return client
    return install


def calls_for(client, task):
    return [call for call in client.calls if call['state'].get('task') == task]


def coverage_calls(client):
    return [call for call in calls_for(client, 'relational-memory-v1')
            if any(key.endswith('_coverage') for key in call['questions'])]


def assert_usage_complete(result, client):
    assert result['usage']['request_count'] == client.request_count == len(client.calls)
    for key in ('input_tokens', 'output_tokens'):
        assert result['usage'][key] == sum(call['usage'][key] for call in client.calls)


def assert_one_cycle(client):
    repairs = calls_for(client, 'relational-repair-v1')
    assert repairs
    question_keys = [key for call in repairs for key in call['questions']]
    assert len(question_keys) == len(set(question_keys)), 'A disputed base may be corrected only once.'
    assert len(coverage_calls(client)) == 2
    assert max(client.proof_counts.values()) == 2


@pytest.mark.asyncio
async def test_disputed_base_is_corrected_then_independently_confirmed(scripted):
    client = scripted()
    result = await analyze(PAYLOAD, 'unit-test-key')
    segment, = result['segments']
    memory = segment['relational_memory']
    assert memory['assessable'] is True
    assert memory['units'] == [], 'A corrected represented relationship must not retain the rejected extra unit.'
    base = [decision for decision in memory['decisions'] if not decision['proposal_id'].endswith('_coverage')]
    assert base and all(decision['role'] == 'represented' for decision in base)
    for decision in base:
        assert segment['judgments'][decision['judgment_key']]['choice'].startswith('with_group_')
        assert segment['judgments'][decision['verification_key']]['choice'] == 'confirmed'
    assert segment['reading_trace']['assessable'] is True
    assert segment['reading_trace']['relational_groups'] == []
    assert_one_cycle(client)
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_coverage_rechecks_actual_corrected_accounting_before_final_proof(scripted):
    client = scripted()
    result = await analyze(PAYLOAD, 'unit-test-key')
    before, after = coverage_calls(client)
    assert set(before['state']['relationship_accounting_before_coverage'].values()) == {'separate'}
    corrected = after['state']['relationship_accounting_before_coverage']
    assert corrected and all(role.startswith('represented:') for role in corrected.values())
    repair_indices = [index for index, call in enumerate(client.calls) if call['state'].get('task') == 'relational-repair-v1']
    after_index = client.calls.index(after)
    assert max(repair_indices) < after_index
    assert all(call['state'].get('task') == 'relational-confirmation-v1' for call in client.calls[after_index + 1:])
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_history_preserves_rejected_original_votes_independently_of_final_score(scripted):
    client = scripted()
    result = await analyze(PAYLOAD, 'unit-test-key')
    segment, = result['segments']
    history, = segment['relational_review_history']
    assert history['reason']
    assert history['proposals']
    assert all(key.startswith(('relational_', 'verify_relational_')) for key in history['judgments'])
    base = next(decision for decision in segment['relational_memory']['decisions'] if not decision['proposal_id'].endswith('_coverage'))
    assert history['judgments'][base['judgment_key']]['choice'] == 'separate'
    assert history['judgments'][base['verification_key']]['choice'] == 'contradicted'
    assert segment['judgments'][base['judgment_key']]['choice'].startswith('with_group_')
    assert segment['judgments'][base['verification_key']]['choice'] == 'confirmed'
    # History is a snapshot, not an alias to the canonical decisions or proposals.
    original_label = segment['relational_memory']['proposals'][0]['label']
    history['proposals'][0]['label'] = 'Changed historical label'
    history['judgments'][base['verification_key']]['choice'] = 'unknown'
    assert segment['relational_memory']['proposals'][0]['label'] == original_label
    assert segment['judgments'][base['verification_key']]['choice'] == 'confirmed'
    assert segment['relational_memory']['assessable'] is True


@pytest.mark.asyncio
@pytest.mark.parametrize('final_base', ['contradicted', 'unknown'])
async def test_repair_never_bypasses_a_failed_final_check_or_repeats_itself(scripted, final_base):
    client = scripted(final_base=final_base)
    result = await analyze(PAYLOAD, 'unit-test-key')
    segment, = result['segments']
    assert segment['relational_memory']['assessable'] is False
    assert segment['reading_trace']['assessable'] is False
    assert segment['relational_memory']['units'] == []
    assert any(decision['role'] == 'unknown' for decision in segment['relational_memory']['decisions'])
    assert len(segment['relational_review_history']) == 1
    assert_one_cycle(client)
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_newly_failed_final_coverage_does_not_trigger_another_repair_cycle(scripted):
    client = scripted(final_coverage='contradicted')
    result = await analyze(PAYLOAD, 'unit-test-key')
    segment, = result['segments']
    coverage = next(decision for decision in segment['relational_memory']['decisions'] if decision['proposal_id'].endswith('_coverage'))
    assert segment['relational_review_history'][0]['judgments'][coverage['verification_key']]['choice'] == 'confirmed'
    assert coverage['role'] == 'unknown'
    assert segment['relational_memory']['assessable'] is False
    assert segment['reading_trace']['assessable'] is False
    assert_one_cycle(client)
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_coverage_only_dispute_reasks_coverage_without_repairing_accepted_bases(scripted):
    client = scripted(dispute='coverage')
    result = await analyze(PAYLOAD, 'unit-test-key')
    segment, = result['segments']
    assert calls_for(client, 'relational-repair-v1') == []
    before, after = coverage_calls(client)
    assert before['state']['relationship_accounting_before_coverage'] == after['state']['relationship_accounting_before_coverage']
    assert segment['relational_memory']['assessable'] is True
    assert segment['relational_memory']['units'] == []
    assert len(segment['relational_review_history']) == 1
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_unavailable_repair_withholds_count_and_removes_stale_confirmation(scripted):
    client = scripted(repair_unavailable=True)
    result = await analyze(PAYLOAD, 'unit-test-key')
    segment, = result['segments']
    base = [decision for decision in segment['relational_memory']['decisions'] if not decision['proposal_id'].endswith('_coverage')]
    assert base and all(decision['role'] == 'unknown' for decision in base)
    for decision in base:
        assert segment['judgments'][decision['judgment_key']]['type'] == 'unavailable'
        assert decision['verification_key'] is None
        assert 'verify_relational_' + decision['proposal_id'] not in segment['judgments']
    assert segment['relational_memory']['assessable'] is False
    assert segment['reading_trace']['assessable'] is False
    assert result['meta']['unavailable_decision_count'] >= len(base)
    assert_one_cycle(client)
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_complete_confirmed_accounting_does_not_trigger_repair_or_history(scripted):
    client = scripted(dispute=None)
    result = await analyze(PAYLOAD, 'unit-test-key')
    segment, = result['segments']
    assert segment['relational_memory']['assessable'] is True
    assert calls_for(client, 'relational-repair-v1') == []
    assert 'relational_review_history' not in segment
    assert len(coverage_calls(client)) == 1
    assert set(client.proof_counts.values()) == {1}
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_all_claims_in_an_affected_step_are_reverified_even_if_only_one_base_changes(scripted):
    client = scripted(dispute='first-base')
    result = await analyze({**PAYLOAD, 'passage': 'Remember that Maya folded the paper.'}, 'unit-test-key')
    segment, = result['segments']
    base = [decision for decision in segment['relational_memory']['decisions'] if not decision['proposal_id'].endswith('_coverage')]
    assert len(base) >= 2, 'The fixture needs an unchanged later relationship.'
    repaired = [key for call in calls_for(client, 'relational-repair-v1') for key in call['questions']]
    assert repaired == [client.first_base_key]
    assert all(client.proof_counts[decision['verification_key']] == 2 for decision in base)
    for decision in base:
        if decision['judgment_key'] != client.first_base_key:
            assert segment['relational_review_history'][0]['judgments'][decision['verification_key']]['choice'] == 'confirmed'
    assert segment['relational_memory']['assessable'] is True
    assert_one_cycle(client)
    assert_usage_complete(result, client)


@pytest.mark.asyncio
async def test_repair_history_and_extra_checks_are_limited_to_affected_segments(scripted):
    client = scripted(dispute='first-base')
    result = await analyze({**PAYLOAD, 'passage': 'Maya folds paper. Omar draws.'}, 'unit-test-key')
    affected = [segment for segment in result['segments'] if 'relational_review_history' in segment]
    healthy = [segment for segment in result['segments'] if 'relational_review_history' not in segment]
    assert len(affected) == len(healthy) == 1
    for decision in healthy[0]['relational_memory']['decisions']:
        assert client.proof_counts[decision['verification_key']] == 1
    for decision in affected[0]['relational_memory']['decisions']:
        assert client.proof_counts[decision['verification_key']] == 2
    assert all(segment['relational_memory']['assessable'] for segment in result['segments'])
    assert_usage_complete(result, client)
