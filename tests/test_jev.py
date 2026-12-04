import asyncio
import copy
import json
import httpx
import pytest
from backend.errors import AnalysisError
from backend.jev import JevClient, MODEL, MAX_REQUEST_BYTES, SAMPLES_ENV, validate_response, samples_per_question

QUESTIONS = {'q': {'type': 'choice', 'instructions': 'Decide.', 'criteria': {'present': 'Evidence', 'none': 'No evidence', 'unknown': 'Uncertain'}}}


@pytest.fixture(autouse=True)
def single_sample(monkeypatch):
    # The legacy adapter tests describe one request per evaluate. Sampling
    # tests below override this with an explicit ``samples`` argument.
    monkeypatch.setenv(SAMPLES_ENV, '1')


def wire(choice='none'):
    return {'model': MODEL, 'answers': {'q': {'type': 'choice', 'choice': choice, 'probabilities': {k: (1.0 if k == choice else 0.0) for k in QUESTIONS['q']['criteria']}, 'confidence': 1.0}}, 'usage': {'input_tokens': 100, 'output_tokens': 10}}


@pytest.mark.asyncio
@pytest.mark.parametrize('recover', [True, False])
async def test_nested_provider_json_obeys_invalid_response_retry_contract(recover):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if recover and calls == 2:
            return httpx.Response(200, json=wire())
        return httpx.Response(200, content=b'[' * 10000 + b'0' + b']' * 10000)

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        if recover:
            result = await client.evaluate({}, QUESTIONS)
            assert result['answers']['q']['choice'] == 'none'
            assert result['usage'] == {'input_tokens': None, 'output_tokens': None}
        else:
            with pytest.raises(AnalysisError) as exc:
                await client.evaluate({}, QUESTIONS)
            assert exc.value.code == 'upstream_invalid_response'
            assert exc.value.diagnostic_reason == 'invalid_json'
        assert client.request_count == 2
        assert client.invalid_response_retries == 1


@pytest.mark.parametrize('choice', ['none', 'unknown'])
def test_escape_choices_are_not_reclassified(choice):
    assert validate_response(wire(choice), QUESTIONS)['answers']['q']['choice'] == choice


@pytest.mark.parametrize('mutation', [
    lambda b: b['answers'].pop('q'),
    lambda b: b['answers']['q'].update(choice='fabricated'),
    lambda b: b['answers']['q']['probabilities'].update(none=float('nan')),
    lambda b: b['answers']['q']['probabilities'].update(none=1.2),
    lambda b: b['answers']['q']['probabilities'].update(none=10**400),
    lambda b: b['answers']['q']['probabilities'].update(present=0.8),
    lambda b: b['answers']['q']['probabilities'].pop('unknown'),
    lambda b: b['answers']['q'].update(confidence=float('inf')),
    lambda b: b['answers']['q'].update(confidence=-0.2),
    lambda b: b['answers']['q'].update(type='score'),
    lambda b: b['answers']['q'].update(choice='present'),
    lambda b: b.update(model='unrequested-model'),
    lambda b: b['usage'].update(input_tokens=-1),
])
def test_malformed_contract_is_rejected(mutation):
    body = wire()
    mutation(body)
    with pytest.raises(AnalysisError) as exc:
        validate_response(body, QUESTIONS)
    assert exc.value.code == 'upstream_invalid_response'
    assert exc.value.status == 502


def test_optional_unreported_usage_is_unknown_not_zero():
    body = wire()
    body['usage'] = {'input_tokens': None, 'output_tokens': None}
    validated = validate_response(body, QUESTIONS)
    assert validated['usage']['input_tokens'] is None


@pytest.mark.asyncio
async def test_adapter_uses_fixed_origin_and_preserves_success():
    def handler(request):
        assert str(request.url) == 'https://api.typesafe.ai/v1/systemone'
        assert request.headers['authorization'] == 'Bearer unit-test-key'
        assert json.loads(request.content)['model'] == MODEL
        return httpx.Response(200, json=wire())
    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        result = await client.evaluate({'passage_prefix': 'Water moves.'}, QUESTIONS)
        assert result['answers']['q']['choice'] == 'none'
        assert client.request_count == 1


@pytest.mark.asyncio
async def test_documented_transient_retry_is_bounded_and_counted():
    calls = []
    def handler(request):
        calls.append(1)
        return httpx.Response(529 if len(calls) == 1 else 200, json=wire(), headers={'retry-after': '0'})
    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), retry_delay=0) as client:
        await client.evaluate({}, QUESTIONS)
        assert client.request_count == 2
        assert len(calls) == 2


@pytest.mark.asyncio
async def test_errors_are_sanitized_not_successful_low_risk():
    async with JevClient('unit-test-key', transport=httpx.MockTransport(lambda _: httpx.Response(401, text='secret-error-body'))) as client:
        with pytest.raises(AnalysisError) as exc:
            await client.evaluate({}, QUESTIONS)
        assert exc.value.code == 'upstream_auth'
        assert 'secret' not in exc.value.message
        assert client.request_count == 1


@pytest.mark.asyncio
async def test_timeout_and_cancellation_propagate_without_retry():
    async def handler(request):
        raise httpx.ReadTimeout('private diagnostic', request=request)
    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(AnalysisError) as exc:
            await client.evaluate({}, QUESTIONS)
        assert exc.value.code == 'upstream_timeout'
        assert client.request_count == 1
    async def canceled(request):
        raise asyncio.CancelledError()
    async with JevClient('unit-test-key', transport=httpx.MockTransport(canceled)) as client:
        with pytest.raises(asyncio.CancelledError):
            await client.evaluate({}, QUESTIONS)


@pytest.mark.asyncio
async def test_retry_limit_and_unsafe_redirect_do_not_leak_or_succeed():
    for status in (429, 529, 302):
        async with JevClient('unit-test-key', transport=httpx.MockTransport(lambda _: httpx.Response(status, headers={'location': 'https://evil.invalid/', 'retry-after': '0'})), retry_delay=0) as client:
            with pytest.raises(AnalysisError):
                await client.evaluate({}, QUESTIONS)
            assert client.request_count == (2 if status in (429, 529) else 1)


def test_observed_two_decimal_wire_rounding_is_preserved():
    # Sanitized real C07 distribution: nine rounded options sum to .99.
    probabilities = {'c1': .01, 'c4': .03, 'c2': 0.0, 'unknown': .01, 'clause': .55, 'c5': .08, 'none': .02, 'c6': .07, 'c3': .22}
    questions = {'q': {'type': 'choice', 'criteria': {k: k for k in probabilities}}}
    body = {'model': MODEL, 'answers': {'q': {'type': 'choice', 'choice': 'clause', 'confidence': .5, 'probabilities': probabilities}}, 'usage': {'input_tokens': 100, 'output_tokens': 10}}
    actual = validate_response(body, questions)
    assert actual['answers']['q']['probabilities'] == probabilities
    assert sum(actual['answers']['q']['probabilities'].values()) == pytest.approx(.99)


@pytest.mark.parametrize('probabilities', [
    {'present': .49, 'none': .49, 'unknown': 0.0},  # .02 exceeds 3*.005 rounding envelope
    {'present': .4901, 'none': .5, 'unknown': 0.0},  # not a two-decimal wire distribution
])
def test_rounding_tolerance_does_not_allow_bad_sums(probabilities):
    body = wire()
    body['answers']['q']['probabilities'] = probabilities
    with pytest.raises(AnalysisError):
        validate_response(body, QUESTIONS)


def test_request_splitting_preserves_all_questions_and_shared_state():
    from backend.jev import split_request, check_request_size
    state = {'passage_prefix': 'Exact source. 😀', 'learner_profile': {'known_concepts': 'unknown'}}
    questions = {f'q{i}': {**QUESTIONS['q'], 'instructions': 'Decide about this supplied candidate. ' * 70} for i in range(80)}
    chunks = split_request(state, questions)
    assert len(chunks) > 1
    flattened = [key for chunk_state, chunk in chunks for key in chunk]
    assert flattened == list(questions)
    assert len(flattened) == len(set(flattened))
    for chunk_state, chunk in chunks:
        assert chunk_state is state
        check_request_size(chunk_state, chunk)
        assert all(chunk[key] == questions[key] for key in chunk)


def test_single_question_that_cannot_fit_is_rejected():
    from backend.jev import split_request
    with pytest.raises(AnalysisError) as exc:
        split_request({'passage_prefix': 'x' * 100000}, QUESTIONS)
    assert exc.value.code == 'context_limit'


def test_request_cap_boundary_is_96000_bytes():
    from backend.jev import check_request_size
    assert MAX_REQUEST_BYTES == 96000
    overhead = len(json.dumps({'model': MODEL, 'state': {'passage_prefix': ''}, 'questions': QUESTIONS}).encode('utf-8'))
    check_request_size({'passage_prefix': 'x' * (MAX_REQUEST_BYTES - overhead)}, QUESTIONS)
    with pytest.raises(AnalysisError) as exc:
        check_request_size({'passage_prefix': 'x' * (MAX_REQUEST_BYTES - overhead + 1)}, QUESTIONS)
    assert exc.value.code == 'context_limit'


@pytest.mark.parametrize(('raw', 'expected'), [(None, 2), ('', 2), ('1', 1), ('3', 3), ('0', 1), ('9', 5), ('two', 2)])
def test_sample_count_env_is_clamped_with_default_two(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv(SAMPLES_ENV, raising=False)
    else:
        monkeypatch.setenv(SAMPLES_ENV, raw)
    assert samples_per_question() == expected


def sampled_wire(probabilities, choice=None):
    choice = choice or max(probabilities, key=probabilities.get)
    n = len(probabilities)
    return {'model': MODEL, 'answers': {'q': {'type': 'choice', 'choice': choice, 'probabilities': probabilities, 'confidence': (n * max(probabilities.values()) - 1) / (n - 1)}}, 'usage': {'input_tokens': 100, 'output_tokens': 10}}


@pytest.mark.asyncio
async def test_two_samples_are_averaged_with_argmax_and_documented_confidence():
    bodies = [sampled_wire({'present': .70, 'none': .20, 'unknown': .10}), sampled_wire({'present': .40, 'none': .50, 'unknown': .10})]
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=bodies[len(requests) - 1])

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), samples=2) as client:
        result = await client.evaluate({'passage_prefix': 'Exact source. 😀'}, QUESTIONS)
    answer = result['answers']['q']
    assert set(answer) == {'type', 'choice', 'confidence', 'probabilities'}
    assert answer['probabilities'] == {'present': .55, 'none': .35, 'unknown': .10}
    assert answer['choice'] == 'present'
    assert answer['confidence'] == pytest.approx((3 * .55 - 1) / 2)
    assert result['unavailable'] == {}
    assert result['usage'] == {'input_tokens': 200, 'output_tokens': 20}
    assert client.request_count == 2
    assert client.samples_per_question == 2
    assert client.sample_agreement == .5  # one of two argmaxes matched 'present'
    assert requests[0] == requests[1]
    validate_response({'model': MODEL, 'answers': result['answers']}, QUESTIONS)


@pytest.mark.asyncio
async def test_aggregated_probabilities_are_renormalized_to_sum_one():
    bodies = [sampled_wire({'present': .55, 'none': .22, 'unknown': .22}), sampled_wire({'present': .60, 'none': .19, 'unknown': .20})]
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200, json=bodies[len(calls) - 1])

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), samples=2) as client:
        result = await client.evaluate({}, QUESTIONS)
    probabilities = result['answers']['q']['probabilities']
    assert sum(probabilities.values()) == pytest.approx(1.0, abs=1e-9)
    assert all(round(p, 4) == p for p in probabilities.values())
    assert result['answers']['q']['choice'] == 'present'
    validate_response({'model': MODEL, 'answers': result['answers']}, QUESTIONS)


@pytest.mark.asyncio
async def test_one_unavailable_sample_falls_back_to_the_valid_sample():
    malformed = wire('present')
    malformed['answers']['q']['choice'] = 'none'  # contradicts the distribution
    calls = []

    def handler(request):
        calls.append(1)
        # Whichever sample sends first is valid; the other is malformed on both attempts.
        return httpx.Response(200, json=wire('present') if len(calls) == 1 else malformed)

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), samples=2) as client:
        result = await client.evaluate({}, QUESTIONS)
    assert result['answers']['q']['choice'] == 'present'
    assert result['answers']['q']['probabilities'] == {'present': 1.0, 'none': 0.0, 'unknown': 0.0}
    assert result['unavailable'] == {}
    assert client.sample_agreement == 1.0
    assert client.invalid_response_retries == 1
    assert client.request_count == 3


@pytest.mark.asyncio
async def test_question_is_unavailable_only_when_every_sample_leaves_it_unavailable():
    malformed = wire()
    malformed['answers']['q']['choice'] = 'present'
    async with JevClient('unit-test-key', transport=httpx.MockTransport(lambda _: httpx.Response(200, json=malformed)), samples=2) as client:
        result = await client.evaluate({}, QUESTIONS)
    assert result['answers'] == {}
    assert result['unavailable'] == {'q': 'choice_not_maximal'}
    assert result['usage'] == {'input_tokens': 400, 'output_tokens': 40}
    assert client.request_count == 4
    assert client.invalid_response_retries == 2
    assert client.sample_agreement is None


@pytest.mark.asyncio
async def test_agreement_is_the_mean_over_questions_of_matching_sample_fractions():
    questions = {'a': copy.deepcopy(QUESTIONS['q']), 'b': copy.deepcopy(QUESTIONS['q'])}
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            answers = {'a': sampled_wire({'present': .9, 'none': .1, 'unknown': 0.0})['answers']['q'], 'b': sampled_wire({'present': .6, 'none': .4, 'unknown': 0.0})['answers']['q']}
        else:
            answers = {'a': sampled_wire({'present': .8, 'none': .2, 'unknown': 0.0})['answers']['q'], 'b': sampled_wire({'present': .3, 'none': .7, 'unknown': 0.0})['answers']['q']}
        return httpx.Response(200, json={'model': MODEL, 'answers': answers, 'usage': {'input_tokens': 100, 'output_tokens': 10}})

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), samples=2) as client:
        result = await client.evaluate({}, questions)
    assert result['answers']['a']['choice'] == 'present'
    assert result['answers']['b']['choice'] == 'none'  # mean .45 vs .55
    assert client.agreement_fractions == [1.0, .5]
    assert client.sample_agreement == .75


@pytest.mark.asyncio
async def test_request_count_is_samples_times_batches_and_hard_errors_propagate():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200, json=wire())

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), samples=3) as client:
        await asyncio.gather(client.evaluate({'batch': 1}, QUESTIONS), client.evaluate({'batch': 2}, QUESTIONS))
        assert client.request_count == len(calls) == 6
        assert client.sample_agreement == 1.0
    async with JevClient('unit-test-key', transport=httpx.MockTransport(lambda _: httpx.Response(401)), samples=2) as client:
        with pytest.raises(AnalysisError) as exc:
            await client.evaluate({}, QUESTIONS)
        assert exc.value.code == 'upstream_auth'


@pytest.mark.asyncio
async def test_single_sample_keeps_wire_values_and_reports_no_agreement():
    body = wire()
    body['answers']['q']['probabilities'] = {'present': .01, 'none': .98, 'unknown': 0.0}
    async with JevClient('unit-test-key', transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)), samples=1) as client:
        result = await client.evaluate({}, QUESTIONS)
    assert result['answers']['q']['probabilities'] == {'present': .01, 'none': .98, 'unknown': 0.0}
    assert client.samples_per_question == 1
    assert client.sample_agreement is None


@pytest.mark.parametrize(('reason', 'mutate'), [
    ('response_type', lambda b: 'private-provider-body'),
    ('model_mismatch', lambda b: b.update(model='private-provider-body')),
    ('answers_type', lambda b: b.update(answers='private-provider-body')),
    ('answer_keys', lambda b: b['answers'].clear()),
    ('answer_type', lambda b: b['answers']['q'].update(type='private-provider-body')),
    ('choice_invalid', lambda b: b['answers']['q'].update(choice='private-provider-body')),
    ('probability_keys', lambda b: b['answers']['q']['probabilities'].update({'private-provider-body': 0.0})),
    ('probability_value', lambda b: b['answers']['q']['probabilities'].update(none='private-provider-body')),
    ('probability_sum', lambda b: b['answers']['q']['probabilities'].update(none=0.5)),
    ('choice_not_maximal', lambda b: b['answers']['q'].update(choice='present')),
    ('confidence_invalid', lambda b: b['answers']['q'].update(confidence='private-provider-body')),
    ('usage_type', lambda b: b.update(usage='private-provider-body')),
    ('usage_count', lambda b: b['usage'].update(input_tokens='private-provider-body')),
])
def test_invalid_responses_have_safe_distinguishable_diagnostics(reason, mutate, caplog):
    body = wire()
    replacement = mutate(body)
    if replacement is not None:
        body = replacement
    with caplog.at_level('WARNING', logger='backend.jev'):
        with pytest.raises(AnalysisError) as caught:
            validate_response(body, QUESTIONS)
    assert getattr(caught.value, 'diagnostic_reason', None) == reason
    assert caught.value.code == 'upstream_invalid_response'
    assert caught.value.status == 502
    assert caught.value.message == 'The analysis service returned an incomplete or invalid decision. No analysis was accepted. Please try again.'
    assert [record.getMessage() for record in caplog.records] == [f'Jev response rejected: {reason}']
    assert 'private-provider-body' not in caplog.text + str(caught.value)


@pytest.mark.asyncio
async def test_invalid_json_has_safe_diagnostic_without_response_or_key_logging(caplog):
    async with JevClient('private-test-credential', transport=httpx.MockTransport(
            lambda _: httpx.Response(200, text='private-response-text-that-is-not-json'))) as client:
        with caplog.at_level('WARNING', logger='backend.jev'):
            with pytest.raises(AnalysisError) as caught:
                await client.evaluate({'passage_prefix': 'private-passage-text'}, QUESTIONS)
        assert getattr(caught.value, 'diagnostic_reason', None) == 'invalid_json'
        assert client.request_count == 2
        assert client.invalid_response_retries == 1
    assert [record.getMessage() for record in caplog.records] == ['Jev response rejected: invalid_json'] * 2
    assert 'private-' not in caplog.text + str(caught.value)


def test_validated_responses_do_not_emit_rejection_diagnostics(caplog):
    with caplog.at_level('WARNING', logger='backend.jev'):
        assert validate_response(wire(), QUESTIONS)['answers']['q']['choice'] == 'none'
    assert not caplog.records


@pytest.mark.asyncio
@pytest.mark.parametrize('invalid_kind', ['contradictory_choice', 'invalid_json'])
async def test_single_invalid_answer_retry_preserves_state_and_accounts_valid_usage(invalid_kind):
    requests = []

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            if invalid_kind == 'invalid_json':
                return httpx.Response(200, text='not-json')
            malformed = wire()
            malformed['answers']['q']['choice'] = 'present'
            return httpx.Response(200, json=malformed)
        return httpx.Response(200, json=wire('present'))

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        result = await client.evaluate({'passage_prefix': 'Exact source. 😀'}, QUESTIONS)
        assert result['answers']['q']['choice'] == 'present'
        assert result['usage'] == ({'input_tokens': None, 'output_tokens': None} if invalid_kind == 'invalid_json' else {'input_tokens': 200, 'output_tokens': 20})
        assert result['unavailable'] == {}
        assert client.request_count == 2
        assert client.invalid_response_retries == 1
    assert requests[0].content == requests[1].content
    assert all(str(request.url) == 'https://api.typesafe.ai/v1/systemone' for request in requests)


@pytest.mark.asyncio
async def test_repeated_contradictory_choice_is_unavailable_after_two_attempts():
    malformed = wire()
    malformed['answers']['q']['choice'] = 'present'
    async with JevClient('unit-test-key', transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json=malformed))) as client:
        result = await client.evaluate({}, QUESTIONS)
        assert result['answers'] == {}
        assert result['unavailable'] == {'q': 'choice_not_maximal'}
        assert result['usage'] == {'input_tokens': 200, 'output_tokens': 20}
        assert client.request_count == 2
        assert client.invalid_response_retries == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('recover', [True, False])
async def test_only_bad_question_is_retried_and_valid_sibling_is_preserved(recover):
    questions = {'good': copy.deepcopy(QUESTIONS['q']), 'bad': copy.deepcopy(QUESTIONS['q'])}
    state = {'passage_prefix': 'Exact source. 😀', 'learner_profile': {'reading_grade': 6}}
    requests = []
    first_good = wire('none')['answers']['q']

    def handler(request):
        request_body = json.loads(request.content)
        requests.append(request_body)
        answer = wire('present' if recover and len(requests) == 2 else 'none')['answers']['q']
        if not recover or len(requests) == 1:
            answer['choice'] = 'present'  # Contradicts the unchanged distribution.
        answers = {'bad': answer}
        if len(requests) == 1:
            answers['good'] = first_good
        return httpx.Response(200, json={'model': MODEL, 'answers': answers, 'usage': {'input_tokens': 100, 'output_tokens': 10}})

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        result = await client.evaluate(state, questions)
        assert result['answers']['good'] == first_good
        if recover:
            assert result['answers']['bad']['choice'] == 'present'
            assert result['unavailable'] == {}
        else:
            assert 'bad' not in result['answers']
            assert result['unavailable'] == {'bad': 'choice_not_maximal'}
        assert client.request_count == 2
        assert client.invalid_response_retries == 1
        assert result['usage'] == {'input_tokens': 200, 'output_tokens': 20}
    assert requests[0]['questions'] == questions
    assert requests[1]['questions'] == {'bad': questions['bad']}
    assert all(request['state'] == state for request in requests)


@pytest.mark.asyncio
async def test_missing_answer_is_retried_without_accepting_provider_unavailable_metadata():
    questions = {'good': copy.deepcopy(QUESTIONS['q']), 'missing': copy.deepcopy(QUESTIONS['q'])}
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={
            'model': MODEL,
            'answers': {'good': wire()['answers']['q']} if len(requests) == 1 else {},
            'usage': {'input_tokens': 10, 'output_tokens': None},
            'unavailable': {'good': 'fabricated-provider-reason', 'missing': 'fabricated-provider-reason'},
        })

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        result = await client.evaluate({}, questions)
    assert list(result['answers']) == ['good']
    assert result['unavailable'] == {'missing': 'answer_keys'}
    assert result['usage'] == {'input_tokens': 20, 'output_tokens': None}
    assert list(requests[1]['questions']) == ['missing']


@pytest.mark.asyncio
@pytest.mark.parametrize('mutation, reason', [
    (lambda b: b.update(model='different-model'), 'model_mismatch'),
    (lambda b: b['answers'].update(extra=wire()['answers']['q']), 'answer_keys'),
    (lambda b: b.update(answers=[]), 'answers_type'),
    (lambda b: b.update(usage='untrusted'), 'usage_type'),
    (lambda b: b['usage'].update(input_tokens=-1), 'usage_count'),
])
async def test_partial_recovery_does_not_accept_invalid_envelopes(mutation, reason):
    body = wire()
    mutation(body)
    async with JevClient('unit-test-key', transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body))) as client:
        with pytest.raises(AnalysisError) as caught:
            await client.evaluate({}, QUESTIONS)
        assert caught.value.diagnostic_reason == reason
        assert client.request_count == 2
        assert client.invalid_response_retries == 1


@pytest.mark.asyncio
async def test_busy_first_attempt_does_not_add_third_attempt_for_bad_answer():
    requests = []
    malformed = wire()
    malformed['answers']['q']['choice'] = 'present'

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={'retry-after': '0'})
        return httpx.Response(200, json=malformed)

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), retry_delay=0) as client:
        result = await client.evaluate({}, QUESTIONS)
        assert result['answers'] == {}
        assert result['unavailable'] == {'q': 'choice_not_maximal'}
        assert client.request_count == 2
        assert client.invalid_response_retries == 0


@pytest.mark.asyncio
async def test_invalid_retry_envelope_does_not_return_a_misleading_partial_success():
    questions = {'good': copy.deepcopy(QUESTIONS['q']), 'missing': copy.deepcopy(QUESTIONS['q'])}
    requests = []

    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            body = wire()
            body['answers'] = {'good': body['answers']['q']}
            return httpx.Response(200, json=body)
        return httpx.Response(200, json={'model': 'unrequested-model', 'answers': {}})

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(AnalysisError) as caught:
            await client.evaluate({}, questions)
        assert caught.value.diagnostic_reason == 'model_mismatch'
        assert client.request_count == 2


@pytest.mark.asyncio
async def test_answer_conflicts_do_not_log_question_ids_or_state(caplog):
    questions = {'private-question-id': QUESTIONS['q']}
    malformed = wire()
    malformed['answers'] = {'private-question-id': malformed['answers']['q']}
    malformed['answers']['private-question-id']['choice'] = 'private-invalid-option'
    async with JevClient('private-api-key', transport=httpx.MockTransport(lambda _: httpx.Response(200, json=malformed))) as client:
        with caplog.at_level('WARNING', logger='backend.jev'):
            result = await client.evaluate({'passage': 'private-passage-text'}, questions)
    assert result['unavailable'] == {'private-question-id': 'choice_invalid'}
    assert result['answers'] == {}
    assert 'private-' not in caplog.text
    assert [record.getMessage() for record in caplog.records] == ['Jev response rejected: choice_invalid'] * 2


@pytest.mark.asyncio
@pytest.mark.parametrize('invalid_first', [True, False])
async def test_invalid_and_busy_responses_share_two_attempt_limit(invalid_first):
    calls = []

    def handler(request):
        calls.append(request)
        is_invalid = (len(calls) == 1) == invalid_first
        if is_invalid:
            return httpx.Response(200, text='not-json')
        return httpx.Response(529, headers={'retry-after': '0'})

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler), retry_delay=0) as client:
        with pytest.raises(AnalysisError) as caught:
            await client.evaluate({}, QUESTIONS)
        assert caught.value.code == ('upstream_busy' if invalid_first else 'upstream_invalid_response')
        assert client.request_count == len(calls) == 2
        assert client.invalid_response_retries == (1 if invalid_first else 0)


@pytest.mark.asyncio
async def test_retry_usage_is_local_to_failed_batch_on_shared_client():
    attempts = {}

    async def handler(request):
        batch = json.loads(request.content)['state']['batch']
        attempts[batch] = attempts.get(batch, 0) + 1
        await asyncio.sleep(0)
        if batch == 'retry' and attempts[batch] == 1:
            return httpx.Response(200, text='not-json')
        return httpx.Response(200, json=wire())

    async with JevClient('unit-test-key', transport=httpx.MockTransport(handler)) as client:
        retried, clean = await asyncio.gather(
            client.evaluate({'batch': 'retry'}, QUESTIONS),
            client.evaluate({'batch': 'clean'}, QUESTIONS),
        )
        assert retried['usage'] == {'input_tokens': None, 'output_tokens': None}
        assert clean['usage'] == {'input_tokens': 100, 'output_tokens': 10}
        assert client.request_count == 3
        assert client.invalid_response_retries == 1


@pytest.mark.parametrize('extra_bytes, expected_batches', [(0, 1), (1, 2)])
def test_batch_size_accounts_for_utf8_escapes_and_key_separators(extra_bytes, expected_batches):
    from backend.jev import split_request

    questions = {'😀': QUESTIONS['q'], '"quoted"': QUESTIONS['q']}
    state = {'passage_prefix': ''}
    body = {'model': MODEL, 'state': state, 'questions': questions}
    overhead = len(json.dumps(body, ensure_ascii=False).encode('utf-8'))
    state['passage_prefix'] = 'x' * (MAX_REQUEST_BYTES - overhead + extra_bytes)
    batches = split_request(state, questions)
    assert len(batches) == expected_batches
    assert [key for _, batch in batches for key in batch] == list(questions)
