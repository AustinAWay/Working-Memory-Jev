"""Fixed-origin Jev adapter. Diagnostics log fixed reason codes, never source or wire data."""
import asyncio
import json
import logging
import math
import os
import weakref
from enum import Enum
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

import httpx
from .errors import AnalysisError

MODEL = 'jev-1.13.0'
ENDPOINT = 'https://api.typesafe.ai/v1/systemone'
CALL_TIMEOUT_SECONDS = 20
# Live-verified 2026-09-21: 96,470-byte (29 questions) and 247,008-byte
# (49 questions) batches returned 200 in under 0.7 s with choices identical
# to small batches. 96,000 keeps a wide margin below the larger observed size.
MAX_REQUEST_BYTES = 96000
SAMPLES_ENV = 'PASSAGE_JEV_SAMPLES'
DEFAULT_SAMPLES, MIN_SAMPLES, MAX_SAMPLES = 2, 1, 5
INPUT_USD_PER_MILLION = 0.042  # https://docs.typesafe.ai/models, checked 2026-09-17.
logger = logging.getLogger(__name__)


MAX_CONCURRENT_POSTS = 4
_POST_LIMITS = weakref.WeakKeyDictionary()


def _post_limit():
    """Share the provider-request cap across clients on this event loop."""
    loop = asyncio.get_running_loop()
    if loop not in _POST_LIMITS:
        _POST_LIMITS[loop] = asyncio.Semaphore(MAX_CONCURRENT_POSTS)
    return _POST_LIMITS[loop]


class InvalidResponseReason(str, Enum):
    RESPONSE_TYPE = 'response_type'
    MODEL_MISMATCH = 'model_mismatch'
    ANSWERS_TYPE = 'answers_type'
    ANSWER_KEYS = 'answer_keys'
    ANSWER_TYPE = 'answer_type'
    CHOICE_INVALID = 'choice_invalid'
    PROBABILITY_KEYS = 'probability_keys'
    PROBABILITY_VALUE = 'probability_value'
    PROBABILITY_SUM = 'probability_sum'
    CHOICE_NOT_MAXIMAL = 'choice_not_maximal'
    CONFIDENCE_INVALID = 'confidence_invalid'
    USAGE_TYPE = 'usage_type'
    USAGE_COUNT = 'usage_count'
    INVALID_JSON = 'invalid_json'


def _invalid(reason: InvalidResponseReason):
    # Every reason is a fixed internal enum. Do not add question IDs, provider
    # values, response snippets, request data, headers, or exception tracebacks.
    logger.warning('Jev response rejected: %s', reason.value)
    error = AnalysisError('upstream_invalid_response', 'The analysis service returned an incomplete or invalid decision. No analysis was accepted. Please try again.', 502)
    error.diagnostic_reason = reason.value
    return error


def _probability(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1


def validate_response(body: dict, questions: dict) -> dict:
    """Validate the whole response before any choice can affect a result."""
    if not isinstance(body, dict):
        raise _invalid(InvalidResponseReason.RESPONSE_TYPE)
    if body.get('model') != MODEL:
        raise _invalid(InvalidResponseReason.MODEL_MISMATCH)
    answers = body.get('answers')
    if not isinstance(answers, dict):
        raise _invalid(InvalidResponseReason.ANSWERS_TYPE)
    if set(answers) != set(questions):
        raise _invalid(InvalidResponseReason.ANSWER_KEYS)
    for key, question in questions.items():
        answer = answers[key]
        options = question['criteria']
        if not isinstance(answer, dict) or answer.get('type') != 'choice':
            raise _invalid(InvalidResponseReason.ANSWER_TYPE)
        choice, probabilities = answer.get('choice'), answer.get('probabilities')
        if not isinstance(choice, str) or choice not in options:
            raise _invalid(InvalidResponseReason.CHOICE_INVALID)
        if not isinstance(probabilities, dict) or set(probabilities) != set(options):
            raise _invalid(InvalidResponseReason.PROBABILITY_KEYS)
        if not all(_probability(p) for p in probabilities.values()):
            raise _invalid(InvalidResponseReason.PROBABILITY_VALUE)
        # The live API rounds probabilities to hundredths. Accept only the
        # resulting rounding envelope, capped at .03; keep original values.
        # Higher-precision or malformed values retain the strict sum check.
        two_decimal_wire = all(abs(p * 100 - round(p * 100)) < 1e-8 for p in probabilities.values())
        sum_tolerance = min(0.03, len(probabilities) * 0.005) + 1e-8 if two_decimal_wire else 1e-4
        if not math.isclose(sum(probabilities.values()), 1.0, rel_tol=0, abs_tol=sum_tolerance):
            raise _invalid(InvalidResponseReason.PROBABILITY_SUM)
        if probabilities[choice] + 1e-7 < max(probabilities.values()):
            raise _invalid(InvalidResponseReason.CHOICE_NOT_MAXIMAL)
        if not _probability(answer.get('confidence')):
            raise _invalid(InvalidResponseReason.CONFIDENCE_INVALID)
    usage = body.get('usage')
    if usage is None:
        usage = {}
    if not isinstance(usage, dict):
        raise _invalid(InvalidResponseReason.USAGE_TYPE)
    clean_usage = {}
    for key in ('input_tokens', 'output_tokens'):
        count = usage.get(key)
        if count is not None and (not isinstance(count, int) or isinstance(count, bool) or count < 0):
            raise _invalid(InvalidResponseReason.USAGE_COUNT)
        clean_usage[key] = count
    # Return only supported fields; never forward unexpected upstream material.
    return {'model': MODEL, 'answers': {key: {field: value[field] for field in ('type', 'choice', 'confidence', 'probabilities')} for key, value in answers.items()}, 'usage': clean_usage}


def _validate_partial_response(body: dict, questions: dict) -> dict:
    """Isolate bad answers without weakening the provider's wire contract.

    The envelope must be trustworthy before any sibling answer can survive.
    Only this adapter constructs ``unavailable``; provider metadata never does.
    """
    if not isinstance(body, dict):
        raise _invalid(InvalidResponseReason.RESPONSE_TYPE)
    if body.get('model') != MODEL:
        raise _invalid(InvalidResponseReason.MODEL_MISMATCH)
    answers = body.get('answers')
    if not isinstance(answers, dict):
        raise _invalid(InvalidResponseReason.ANSWERS_TYPE)
    if set(answers) - set(questions):
        raise _invalid(InvalidResponseReason.ANSWER_KEYS)
    envelope = validate_response({**body, 'answers': {}}, {})
    valid, unavailable = {}, {}
    for key, question in questions.items():
        try:
            if key not in answers:
                raise _invalid(InvalidResponseReason.ANSWER_KEYS)
            checked = validate_response(
                {'model': MODEL, 'answers': {key: answers[key]}}, {key: question})
        except AnalysisError as error:
            unavailable[key] = error.diagnostic_reason
        else:
            valid[key] = checked['answers'][key]
    return {'model': MODEL, 'answers': valid, 'usage': envelope['usage'], 'unavailable': unavailable}


def _json_size(value):
    return len(json.dumps(value, ensure_ascii=False).encode('utf-8'))


def _require_request_size(size):
    if size > MAX_REQUEST_BYTES:
        raise AnalysisError('context_limit', 'This passage produces a decision batch beyond the conservative context limit. Shorten the passage or learner notes and try again; nothing was sent.')


def check_request_size(state, questions):
    body = {'model': MODEL, 'state': state, 'questions': questions}
    _require_request_size(_json_size(body))
    return body


def split_request(state: dict, questions: dict) -> list[tuple[dict, dict]]:
    """Keep whole questions in order and preflight every batch before dispatch."""
    envelope_size = _json_size({'model': MODEL, 'state': state, 'questions': {}})
    _require_request_size(envelope_size)
    chunks = []
    pending = {}
    size = envelope_size
    for key, question in questions.items():
        # The envelope already includes the braces around the questions object.
        entry_size = _json_size({key: question}) - len('{}')
        _require_request_size(envelope_size + entry_size)
        separator_size = len(', ') if pending else 0
        if size + separator_size + entry_size > MAX_REQUEST_BYTES:
            chunks.append((state, pending))
            pending = {}
            size = envelope_size
            separator_size = 0
        pending[key] = question
        size += separator_size + entry_size
    if pending:
        chunks.append((state, pending))
    return chunks


def _retry_seconds(header, fallback):
    if header:
        try:
            seconds = float(header)
        except ValueError:
            try:
                seconds = (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                seconds = fallback
        if math.isfinite(seconds):
            return max(fallback, seconds, 0)
    return fallback


def samples_per_question() -> int:
    """Read the self-consistency sample count from the environment, clamped to [1, 5]."""
    raw = os.environ.get(SAMPLES_ENV, '').strip()
    try:
        value = int(raw) if raw else DEFAULT_SAMPLES
    except ValueError:
        value = DEFAULT_SAMPLES
    return min(MAX_SAMPLES, max(MIN_SAMPLES, value))


def _confidence(probabilities: dict) -> float:
    # TypeSafe's documented formula, (n*max-1)/(n-1), applied to the mean.
    n = len(probabilities)
    if n < 2:
        return 1.0
    return round(min(1.0, max(0.0, (n * max(probabilities.values()) - 1) / (n - 1))), 4)


def _aggregate_answers(answers: list[dict], question: dict) -> tuple[dict, float]:
    """Average valid samples of one question into a single wire-shaped answer.

    Returns the answer and the fraction of samples whose argmax equals the
    aggregated choice. Rounded options are renormalized so they sum to exactly
    1, and the choice is recomputed from the final distribution, so it is
    always maximal and downstream validation is unchanged.
    """
    options = list(question['criteria'])
    means = {option: sum(answer['probabilities'][option] for answer in answers) / len(answers) for option in options}
    total = sum(means.values())
    means = {option: value / total if total > 0 else 1 / len(options) for option, value in means.items()}
    leader = max(options, key=means.get)
    rounded = {option: round(means[option], 4) for option in options if option != leader}
    rounded[leader] = round(1 - sum(rounded.values()), 4)
    probabilities = {option: rounded[option] for option in options}
    choice = max(options, key=probabilities.get)
    agreement = sum(answer['choice'] == choice for answer in answers) / len(answers)
    return {'type': 'choice', 'choice': choice, 'confidence': _confidence(probabilities), 'probabilities': probabilities}, agreement


async def _gather_or_cancel(tasks):
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


class JevClient:
    def __init__(self, api_key: str, *, transport=None, retry_delay: float = 0.75, samples: int | None = None):
        if not isinstance(api_key, str) or not api_key.strip():
            raise AnalysisError('key_missing', 'The server has no TypeSafe API key configured.', 503)
        self._client = httpx.AsyncClient(headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}, timeout=httpx.Timeout(CALL_TIMEOUT_SECONDS), follow_redirects=False, trust_env=False, transport=transport, limits=httpx.Limits(max_connections=4, max_keepalive_connections=4))
        self.request_count = 0
        self.invalid_response_retries = 0
        self.retry_delay = retry_delay
        self.samples_per_question = samples_per_question() if samples is None else min(MAX_SAMPLES, max(MIN_SAMPLES, samples))
        self.agreement_fractions = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self._client.aclose()

    @property
    def sample_agreement(self):
        """Mean over aggregated questions of the sample fraction agreeing with the choice; None with one sample."""
        if self.samples_per_question < 2 or not self.agreement_fractions:
            return None
        return round(sum(self.agreement_fractions) / len(self.agreement_fractions), 4)

    async def evaluate(self, state: dict, questions: dict) -> dict:
        """Answer each batch SAMPLES times concurrently and average the valid samples.

        Jev answers are not deterministic. A question is unavailable only when
        every sample left it unavailable; a hard error in any sample propagates.
        """
        check_request_size(state, questions)
        if self.samples_per_question == 1:
            return await self._evaluate_once(state, questions)
        tasks = [asyncio.create_task(self._evaluate_once(state, questions)) for _ in range(self.samples_per_question)]
        samples = await _gather_or_cancel(tasks)
        answers, unavailable = {}, {}
        for key, question in questions.items():
            valid = [sample['answers'][key] for sample in samples if key in sample['answers']]
            if not valid:
                unavailable[key] = next(sample['unavailable'][key] for sample in samples if key in sample['unavailable'])
                continue
            answers[key], agreement = _aggregate_answers(valid, question)
            self.agreement_fractions.append(agreement)
        usage = {'input_tokens': 0, 'output_tokens': 0}
        for sample in samples:
            for field, count in sample['usage'].items():
                usage[field] = None if usage[field] is None or count is None else usage[field] + count
        return {'model': MODEL, 'answers': answers, 'usage': usage, 'unavailable': unavailable}

    async def _evaluate_once(self, state: dict, questions: dict) -> dict:
        body = check_request_size(state, questions)
        pending = questions
        answers = {}
        usage = {'input_tokens': 0, 'output_tokens': 0}
        for attempt in range(2):
            async with _post_limit():
                self.request_count += 1
                try:
                    async with asyncio.timeout(CALL_TIMEOUT_SECONDS):
                        response = await self._client.post(ENDPOINT, json=body)
                except (httpx.TimeoutException, TimeoutError):
                    raise AnalysisError('upstream_timeout', 'The analysis service timed out. No analysis was accepted. Try a shorter passage or retry.', 504) from None
                except httpx.RequestError:
                    raise AnalysisError('upstream_connection', 'The analysis service could not be reached. Check your connection and retry.', 502) from None
            status = response.status_code
            if status in {429, 529}:
                delay = _retry_seconds(response.headers.get('retry-after'), self.retry_delay)
                # Honor long Retry-After values by returning, not retrying too early.
                if attempt == 0 and delay <= 3:
                    await asyncio.sleep(delay)
                    continue
                raise AnalysisError('upstream_busy', 'The analysis service is busy or rate limited. Please wait and try again.', 503)
            if status in {401, 403}:
                raise AnalysisError('upstream_auth', 'TypeSafe rejected the server API key. Check its configuration and account access.', 502)
            if status != 200:
                raise AnalysisError('upstream_error', 'The analysis service could not complete the request. No analysis was accepted.', 502)
            try:
                try:
                    result = response.json()
                except (ValueError, UnicodeDecodeError):
                    raise _invalid(InvalidResponseReason.INVALID_JSON) from None
                validated = _validate_partial_response(result, pending)
            except AnalysisError as error:
                # Invalid and transient responses share the same two-attempt
                # budget. An invalid envelope cannot supply trusted usage.
                if error.code != 'upstream_invalid_response' or attempt != 0:
                    raise
                self.invalid_response_retries += 1
                usage = {'input_tokens': None, 'output_tokens': None}
                continue
            answers.update(validated['answers'])
            for field, count in validated['usage'].items():
                usage[field] = None if usage[field] is None or count is None else usage[field] + count
            unavailable = validated['unavailable']
            if unavailable and attempt == 0:
                # Keep valid siblings unchanged and retry only unresolved
                # questions, with their original wording and complete state.
                self.invalid_response_retries += 1
                pending = {key: pending[key] for key in unavailable}
                body = check_request_size(state, pending)
                continue
            return {'model': MODEL, 'answers': answers, 'usage': usage, 'unavailable': unavailable}
        raise AnalysisError('upstream_busy', 'The analysis service is busy. Please try again.', 503)
