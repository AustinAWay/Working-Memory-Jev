"""Fixed-origin Jev adapter. Diagnostics log fixed reason codes, never source or wire data."""
import asyncio
import json
import logging
import math
from enum import Enum
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

import httpx
from .errors import AnalysisError

MODEL = 'jev-1.13.0'
ENDPOINT = 'https://api.typesafe.ai/v1/systemone'
CALL_TIMEOUT_SECONDS = 20
MAX_REQUEST_BYTES = 28000
INPUT_USD_PER_MILLION = 0.042  # https://docs.typesafe.ai/models, checked 2026-09-17.
logger = logging.getLogger(__name__)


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
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1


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


def check_request_size(state, questions):
    body = {'model': MODEL, 'state': state, 'questions': questions}
    if len(json.dumps(body, ensure_ascii=False).encode('utf-8')) > MAX_REQUEST_BYTES:
        raise AnalysisError('context_limit', 'This passage produces a decision batch beyond the conservative context limit. Shorten the passage or learner notes and try again; nothing was sent.')
    return body


def split_request(state: dict, questions: dict) -> list[tuple[dict, dict]]:
    """Partition independent questions without changing their state or wording.

    Every single question is preflighted first. A long set can therefore be
    delivered in full; only a question that cannot fit with its state is rejected.
    """
    if not questions:
        check_request_size(state, questions)
        return []
    for key, question in questions.items():
        check_request_size(state, {key: question})
    chunks = []
    pending = {}
    for key, question in questions.items():
        proposed = {**pending, key: question}
        try:
            check_request_size(state, proposed)
        except AnalysisError as error:
            if error.code != 'context_limit':
                raise
            chunks.append((state, pending))
            pending = {key: question}
        else:
            pending = proposed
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


class JevClient:
    def __init__(self, api_key: str, *, transport=None, retry_delay: float = 0.75):
        if not isinstance(api_key, str) or not api_key.strip():
            raise AnalysisError('key_missing', 'The server has no TypeSafe API key configured.', 503)
        self._client = httpx.AsyncClient(headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}, timeout=httpx.Timeout(CALL_TIMEOUT_SECONDS), follow_redirects=False, trust_env=False, transport=transport, limits=httpx.Limits(max_connections=4, max_keepalive_connections=4))
        self.request_count = 0
        self.invalid_response_retries = 0
        self.retry_delay = retry_delay

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self._client.aclose()

    async def evaluate(self, state: dict, questions: dict) -> dict:
        body = check_request_size(state, questions)
        pending = questions
        answers = {}
        usage = {'input_tokens': 0, 'output_tokens': 0}
        for attempt in range(2):
            try:
                self.request_count += 1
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
