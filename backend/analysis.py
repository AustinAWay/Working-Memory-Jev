"""Source-linked instructional annotations; no student-capacity inference."""
import asyncio
import copy
import time
import uuid
import weakref

from .errors import AnalysisError
from .extraction import extract_passage
from .jev import JevClient, MODEL, INPUT_USD_PER_MILLION, validate_response, split_request
from .prompts import build_request, PROMPT_VERSION, FEATURES
from .memory import assemble_memory
from .reading_trace import attach_reading_traces
from .semantic_connections import build_connection_request, assemble_connections
from .connection_confirmation import build_confirmation_request
from .relational_memory import build_relational_request, assemble_relational_memory
from .relational_confirmation import build_relational_confirmation_request
from .relational_repair import build_relational_repair_request

# Longer passages can queue many bounded requests behind the shared semaphore.
ANALYSIS_TIMEOUT_SECONDS = 300
MAX_CONCURRENT_REQUESTS = 4
_REQUEST_LIMITS = weakref.WeakKeyDictionary()
UNAVAILABLE_REASONS = frozenset({
    'answer_keys', 'answer_type', 'choice_invalid', 'probability_keys',
    'probability_value', 'probability_sum', 'choice_not_maximal', 'confidence_invalid',
})


def _validate_evaluation(response, questions):
    """Validate the adapter's explicit valid/unavailable partition, not wire guesses."""
    if not isinstance(response, dict):
        return validate_response(response, questions)
    unavailable = response.get('unavailable', {})
    if (not isinstance(unavailable, dict) or not set(unavailable) <= set(questions)
            or any(not isinstance(reason, str) or reason not in UNAVAILABLE_REASONS
                   for reason in unavailable.values())):
        raise AnalysisError('upstream_invalid_response', 'The service decision coverage could not be verified. Please try again.', 502)
    remaining = {key: question for key, question in questions.items() if key not in unavailable}
    # Exact-key validation rejects unaccounted omissions and overlapping answers.
    validated = validate_response(response, remaining)
    validated['unavailable'] = dict(unavailable)
    return validated


def _request_limit():
    # One semaphore for the service event loop, shared by all active analyses.
    # Separate loops in tests must not inherit a semaphore bound to a closed loop.
    loop = asyncio.get_running_loop()
    if loop not in _REQUEST_LIMITS:
        _REQUEST_LIMITS[loop] = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    return _REQUEST_LIMITS[loop]

TEMPLATES = {
    'terminology': ('Unfamiliar terminology', 'A term or operation may be unfamiliar and lacks enough explanation in the available text.', 'Define the highlighted term in plain language, then connect it to a concrete example.'),
    'prerequisite': ('Missing prerequisite', 'This step may depend on background knowledge or an inferential step that has not been established for this learner.', 'State the prerequisite or add a worked intermediate step before this clause.'),
    'reference': ('Unclear reference', 'The referring expression may have more than one plausible meaning, or its antecedent is not established.', 'Replace the referring expression with the intended entity or concept.'),
    'condition': ('Conditional connection', 'The condition and its consequence may need to be considered together; a nested rule or exception can make this harder to follow.', 'Make the condition and outcome explicit, and work through one case at a time.'),
    'integration': ('Ideas to connect', 'Understanding this relation may require coordinating distinct ideas or states under the stated learner assumptions.', 'Show the connection with a worked example or diagram, then check understanding.'),
}


def _supported(answer):
    """Conservative annotation heuristic, not calibrated learner probability."""
    if answer.get('type') != 'choice':
        return False
    probabilities = sorted(answer['probabilities'].values(), reverse=True)
    margin = probabilities[0] - (probabilities[1] if len(probabilities) > 1 else 0)
    return answer['confidence'] >= 0.55 and probabilities[0] >= 0.6 and margin >= 0.15


def _evidence(item):
    return {'text': item.get('label', item.get('text')), 'start': item['start'], 'end': item['end']}


def _flag(segment, kind, item, supported, suffix='', detail=None):
    label, reason, action = TEMPLATES[kind]
    broad = item.get('id') == segment['id']
    if detail:
        reason = detail
    if not supported:
        reason = 'Needs review: this feature could not be established confidently from the text and learner assumptions. ' + reason
        action = 'If educator review confirms this issue, ' + action[0].lower() + action[1:]
    if broad:
        reason += ' The whole clause is shown because the decision does not reliably isolate a narrower source span.'
    return {'id': f'{segment["id"]}-{kind}{suffix}', 'kind': {'terminology': 'vocabulary', 'condition': 'syntax'}.get(kind, kind), 'label': label if supported else f'{label} · needs review', 'detail': reason, 'suggestion': action, 'certainty': 'supported' if supported else 'uncertain', 'evidence': [_evidence(item)]}


def _assemble_segment(segment, concepts, response):
    current = [c for c in concepts if c['segment_id'] == segment['id']]
    lookup = {c['id']: c for c in concepts}
    answers = dict(response['answers'])
    unavailable = response.get('unavailable', {})
    for key, reason in unavailable.items():
        # This is an explicit local absence record, never an invented model
        # probability distribution or a replacement selected from bad evidence.
        answers[key] = {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                        'probabilities': {}, 'reason': reason}
    flags, dependencies = [], []
    if unavailable:
        flags.append({'id': f'{segment["id"]}-service-review', 'kind': 'service_review',
            'label': 'Analysis incomplete',
            'detail': 'Some service decisions remained unavailable after a retry. Valid decisions are retained; unavailable decisions are not evidence of low memory demand.',
            'suggestion': 'Review the affected grouping or check this passage again.',
            'certainty': 'uncertain', 'evidence': [_evidence(segment)]})
    unknown_familiarity = []
    for candidate in current:
        answer = answers[f'familiarity_{candidate["id"]}']
        choice = answer['choice']
        reliable = _supported(answer)
        familiarity = 'unknown'
        if reliable and choice == 'known':
            familiarity = 'known'
        elif reliable and choice in {'explained_new', 'undefined_new'}:
            familiarity = 'new'
        candidate['familiarity'] = familiarity
        if familiarity == 'unknown' and (choice != 'none' or not reliable):
            unknown_familiarity.append(candidate)
    for kind in FEATURES:
        answer = answers[kind]
        choice = answer['choice']
        reliable = _supported(answer)
        if choice == 'none' and reliable:
            continue
        if choice in {'unknown', 'none'}:
            flag = _flag(segment, kind, segment, False)
            if choice == 'none':
                flag['kind'] = 'uncertain_decision'
                check_name = {'terminology': 'Vocabulary', 'prerequisite': 'Prerequisite', 'reference': 'Reference', 'condition': 'Condition', 'integration': 'Integration'}[kind]
                flag['label'] = f'{check_name} check is uncertain'
                flag['suggestion'] = f'Check this clause before making a change; the model did not establish a {check_name.lower()} problem.'
                flag['detail'] = 'The model selected no feature but its decision was uncertain. Review this clause; this is not evidence that the feature is present.'
            flags.append(flag)
            continue
        item = lookup.get(choice, segment)
        if kind == 'condition':
            # The binary condition check is localized by its own follow-up
            # decision; an unsupported or absent localization keeps the clause.
            locus = answers.get('condition_locus')
            if locus is not None and _supported(locus) and locus['choice'] in lookup:
                item = lookup[locus['choice']]
        # Only a reliable opposing judgment establishes a conflict. A low-
        # confidence familiarity guess must not override supported term evidence.
        if kind == 'terminology' and choice in lookup:
            familiarity_answer = answers[f'familiarity_{choice}']
            if _supported(familiarity_answer) and familiarity_answer['choice'] in {'known', 'explained_new', 'none'}:
                flags.append({
                    'id': f'{segment["id"]}-term-conflict', 'kind': 'conflicting_term_review',
                    'label': 'Terminology checks disagree',
                    'detail': 'The term check suggests unfamiliar or unexplained content, but the independent candidate check judged it familiar, already explained, or without distinct instructional content. These decisions conflict; a vocabulary problem has not been established.',
                    'suggestion': 'Check whether the learner knows this meaning and whether the available text explains it before adding a definition.',
                    'certainty': 'uncertain', 'evidence': [_evidence(item)],
                })
                continue
        flags.append(_flag(segment, kind, item, reliable))
    # Per-candidate questions identify additional unintroduced terms without asking
    # Jev to generate or count them. Only those exact selected spans are highlighted.
    highlighted_terms = {(ev['start'], ev['end']) for f in flags if f['kind'] == 'vocabulary' for ev in f['evidence']}
    for candidate in current:
        answer = answers[f'familiarity_{candidate["id"]}']
        if answer['choice'] == 'undefined_new' and _supported(answer) and (candidate['start'], candidate['end']) not in highlighted_terms:
            # If the independent term detector abstains or disagrees, retain review.
            term_answer = answers['terminology']
            reliable = term_answer['choice'] not in {'none', 'unknown'} and _supported(term_answer)
            flags.append(_flag(segment, 'terminology', candidate, reliable, '-' + candidate['id']))
    if unknown_familiarity:
        flags.append({'id': f'{segment["id"]}-learner', 'kind': 'learner_assumption', 'label': 'Learner knowledge needs review', 'detail': 'The stated learner knowledge does not establish familiarity with these candidate meanings. The source phrases are examples to review, not a claim that the learner cannot understand them.', 'suggestion': 'Clarify the learner’s prior knowledge and mark the relevant candidates as known, new, or unknown.', 'certainty': 'uncertain', 'evidence': [_evidence(c) for c in unknown_familiarity[:3]]})
    uncertain_negative_dependencies = False
    for key, answer in answers.items():
        if not key.startswith('dependency_'):
            continue
        choice = answer['choice']
        if choice == 'none':
            uncertain_negative_dependencies |= not _supported(answer)
            continue
        candidate = lookup[key.removeprefix('dependency_')]
        supported = choice == 'needed' and _supported(answer)
        dependencies.append({'concept_id': candidate['id'], 'source_segment_id': candidate['segment_id'], 'label': candidate['label'], 'decision': 'needed' if supported else 'uncertain', 'confidence': answer['confidence']})
    if uncertain_negative_dependencies:
        flags.append({'id': f'{segment["id"]}-dependency-review', 'kind': 'dependency_review', 'label': 'Earlier connections need review', 'detail': 'The model selected no dependency for one or more prior occurrences, but those negative decisions were uncertain. No source connection has been asserted.', 'suggestion': 'Check which earlier ideas or entity states this clause requires; add them to a scenario only after review.', 'certainty': 'uncertain', 'evidence': [_evidence(segment)]})
    units, memory = assemble_memory(segment, concepts, answers, _supported)
    if memory['uncertain']:
        flags.append({'id': f'{segment["id"]}-memory-review', 'kind': 'memory_review',
            'label': 'Active grouping needs review', 'detail': ' '.join(memory['notes']),
            'suggestion': 'Review which ideas are active together, which source phrases form one familiar operation, and which earlier states are still needed.',
            'certainty': 'uncertain', 'evidence': [_evidence(segment)]})
    flags.sort(key=lambda f: (f['evidence'][0]['start'], f['id']))
    uncertain_dependencies = any(d['decision'] == 'uncertain' for d in dependencies)
    status = 'attention' if any(f['certainty'] == 'supported' for f in flags) else 'review' if flags or uncertain_dependencies else 'clear'
    return {
        **{key: segment[key] for key in ('id', 'index', 'text', 'start', 'end', 'sentence_id')},
        'status': status, 'concept_ids': [c['id'] for c in current],
        'suggested_unit_ids': [cid for unit in units for cid in unit['concept_ids']],
        'suggested_units': units, 'memory': memory,
        'flags': flags, 'dependencies': dependencies, 'judgments': answers,
    }


def _validate_payload(payload):
    if not isinstance(payload, dict):
        raise AnalysisError('invalid_input', 'The analysis request must be an object.')
    for key in ('passage', 'goal', 'known_concepts'):
        if not isinstance(payload.get(key), str):
            raise AnalysisError('invalid_input', f'The {key.replace("_", " ")} field must be text.')
    try:
        for key in ('passage', 'goal', 'known_concepts'):
            payload[key].encode('utf-8')
    except UnicodeEncodeError:
        raise AnalysisError('invalid_unicode', 'The passage or learner notes contain an invalid Unicode character. Paste them again as plain text.') from None
    if len(payload['goal']) > 1000 or len(payload['known_concepts']) > 1500:
        raise AnalysisError('profile_limit', 'Keep the learning goal under 1,000 characters and learner notes under 1,500 characters.')
    if payload.get('presentation') not in {'visible', 'spoken'}:
        raise AnalysisError('invalid_input', 'Choose visible text or spoken presentation.')
    reading_grade = payload.get('reading_grade', 6)
    if not isinstance(reading_grade, int) or isinstance(reading_grade, bool) or not 1 <= reading_grade <= 12:
        raise AnalysisError('invalid_input', 'Choose a reading grade from 1 through 12.')
    capacity = payload.get('capacity')
    if not isinstance(capacity, int) or isinstance(capacity, bool) or not 1 <= capacity <= 5:
        raise AnalysisError('invalid_input', 'Choose a scenario budget from 1 through 5.')


async def analyze(payload: dict, api_key: str) -> dict:
    _validate_payload(payload)
    if not isinstance(api_key, str) or not api_key.strip():
        raise AnalysisError('key_missing', 'The server has no TypeSafe API key configured.', 503)
    started = time.monotonic()
    try:
        async with asyncio.timeout(ANALYSIS_TIMEOUT_SECONDS):
            return await _analyze(payload, api_key, started)
    except TimeoutError:
        raise AnalysisError('analysis_timeout', 'The passage analysis exceeded its time limit. Try a shorter passage. No partial analysis was accepted.', 504) from None


async def _analyze(payload, api_key, started):
    extracted = await asyncio.to_thread(extract_passage, payload['passage'])
    concepts = extracted['concepts']
    warnings = list(extracted['warnings'])
    coverage_notes = list(extracted['coverage_notes'])

    def add_coverage_note(note):
        warnings.append(note)
        coverage_notes.append(note)

    if not payload['goal'].strip():
        add_coverage_note('No learning goal was supplied. Relevance and prerequisite judgments need educator review.')
    if payload['known_concepts'].strip().lower() in {'', 'unknown', 'not sure', 'unsure'}:
        add_coverage_note('Learner knowledge is unknown. Familiarity judgments are provisional and must be checked with the learner.')
    if payload['presentation'] == 'spoken':
        add_coverage_note('Spoken presentation is unvalidated. The supplied text does not capture pacing, repetition, intonation, or access to notes.')
    warnings.append('These are unvalidated instructional annotations. Model confidence describes its choice distribution, never a student’s probability of understanding or overload.')
    # Preflight all batches before opening a client, so a coverage error cannot
    # send an earlier prefix and then silently truncate the rest.
    batches = []
    expected_questions = {}
    for segment in extracted['segments']:
        state, questions, batch_warnings = build_request(payload['passage'], segment, concepts, payload, extracted['segments'])
        expected_questions[segment['id']] = questions
        batches.extend((segment, chunk_state, chunk_questions) for chunk_state, chunk_questions in split_request(state, questions))
        for note in batch_warnings:
            add_coverage_note(note)
    semaphore = _request_limit()
    async with JevClient(api_key) as client:
        async def evaluate_batch(batch):
            segment, state, questions = batch
            async with semaphore:
                response = await client.evaluate(state, questions)
                return segment, _validate_evaluation(response, questions)
        async def evaluate_batches(items):
            tasks = [asyncio.create_task(evaluate_batch(batch)) for batch in items]
            try:
                return await asyncio.gather(*tasks)
            except BaseException:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise

        responses = await evaluate_batches(batches)
        merged = {segment['id']: {'model': MODEL, 'answers': {}, 'unavailable': {}, 'usage': {'input_tokens': 0, 'output_tokens': 0}} for segment in extracted['segments']}
        for segment, response in responses:
            target = merged[segment['id']]
            target['answers'].update(response['answers'])
            target['unavailable'].update(response['unavailable'])
            for key in ('input_tokens', 'output_tokens'):
                count = response['usage'][key]
                target['usage'][key] = target['usage'][key] + count if target['usage'][key] is not None and count is not None else None
        # Every requested decision is either validated or explicitly unavailable.
        segments = [_assemble_segment(segment, concepts, _validate_evaluation(merged[segment['id']], expected_questions[segment['id']])) for segment in extracted['segments']]

        # Group membership only nominates pairs. A second independent decision
        # establishes whether a direct source relation warrants a visible line.
        connection_batches, proposals = [], {}
        for segment in segments:
            state, questions, pairs = build_connection_request(payload['passage'], segment, concepts, payload, extracted['segments'])
            proposals[segment['id']] = pairs
            if questions:
                connection_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        connection_responses = await evaluate_batches(connection_batches)
        for segment, response in connection_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})
        for segment in segments:
            segment['semantic_connections'] = assemble_connections(proposals[segment['id']], segment['judgments'], _supported, require_confirmation=False)
        responses.extend(connection_responses)
        confirmation_batches = []
        for segment in segments:
            state, questions = build_confirmation_request(payload['passage'], segment, concepts, payload, extracted['segments'])
            if questions:
                confirmation_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        confirmation_responses = await evaluate_batches(confirmation_batches)
        for segment, response in confirmation_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})
        for segment in segments:
            segment['semantic_connections'] = assemble_connections(proposals[segment['id']], segment['judgments'], _supported)
        responses.extend(confirmation_responses)

        # Reconcile complete relationships with the proposed lexical groups.
        # Evidence words are reusable; only independently needed, otherwise
        # unrepresented relationships add a provisional unit. Unknown is never
        # treated as a zero-cost relationship.
        relational_batches, relational_proposals = [], {}
        for segment in segments:
            state, questions, items = build_relational_request(
                payload['passage'], segment, concepts, payload, extracted['segments'])
            relational_proposals[segment['id']] = items
            # Coverage depends on the completed accounting, not merely the list
            # of proposed relationships. Asking it simultaneously can add the
            # same relation once as a predicate and again as "missing" coverage.
            coverage_keys = {'relational_' + item['id'] for item in items if item['basis'] == ['coverage']}
            questions = {key: question for key, question in questions.items() if key not in coverage_keys}
            if questions:
                relational_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        relational_responses = await evaluate_batches(relational_batches)
        for segment, response in relational_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})
        coverage_batches = []
        for segment in segments:
            base_proposals = [item for item in relational_proposals[segment['id']] if item['basis'] != ['coverage']]
            initial = assemble_relational_memory(segment, base_proposals, segment['judgments'], _supported)
            accounting = {}
            for decision in initial['decisions']:
                reference = decision['represented_by_group_id'] or decision['represented_by_relation_id']
                accounting[decision['proposal_id']] = decision['role'] + (':' + reference if reference else '')
            state, questions, items = build_relational_request(
                payload['passage'], segment, concepts, payload, extracted['segments'], coverage_accounting=accounting)
            relational_proposals[segment['id']] = base_proposals + [item for item in items if item['basis'] == ['coverage']]
            if questions:
                coverage_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        coverage_responses = await evaluate_batches(coverage_batches)
        for segment, response in coverage_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})
        relational_confirmation_batches = []
        for segment in segments:
            state, questions = build_relational_confirmation_request(
                payload['passage'], segment, concepts, payload, extracted['segments'],
                relational_proposals[segment['id']])
            if questions:
                relational_confirmation_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        relational_confirmation_responses = await evaluate_batches(relational_confirmation_batches)
        for segment, response in relational_confirmation_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})

        # One bounded correction attempt can recover a disputed representation.
        # Keep the first decisions for review; corrected choices still require
        # the same source check. Neither a rejected claim nor a retry itself is
        # evidence for a replacement count.
        repair_segments, repair_batches = [], []
        for segment in segments:
            items = relational_proposals[segment['id']]
            initial = assemble_relational_memory(segment, items, segment['judgments'], _supported, require_confirmation=True)
            if initial['assessable']:
                continue
            repair_segments.append(segment)
            segment['relational_review_history'] = [{
                'reason': 'Unresolved relationship accounting prompted one source-based correction attempt.',
                'proposals': copy.deepcopy(items),
                'judgments': copy.deepcopy({key: answer for key, answer in segment['judgments'].items()
                    if key.startswith(('relational_', 'verify_relational_'))}),
            }]
            state, questions = build_relational_repair_request(
                payload['passage'], segment, concepts, payload, extracted['segments'], items, _supported)
            if questions:
                repair_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        repair_responses = await evaluate_batches(repair_batches)
        for segment, response in repair_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})
        repair_coverage_batches = []
        for segment in repair_segments:
            base_proposals = [item for item in relational_proposals[segment['id']] if item['basis'] != ['coverage']]
            provisional = assemble_relational_memory(segment, base_proposals, segment['judgments'], _supported)
            accounting = {}
            for decision in provisional['decisions']:
                reference = decision['represented_by_group_id'] or decision['represented_by_relation_id']
                accounting[decision['proposal_id']] = decision['role'] + (':' + reference if reference else '')
            state, questions, items = build_relational_request(
                payload['passage'], segment, concepts, payload, extracted['segments'], coverage_accounting=accounting)
            relational_proposals[segment['id']] = base_proposals + [item for item in items if item['basis'] == ['coverage']]
            if questions:
                repair_coverage_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        repair_coverage_responses = await evaluate_batches(repair_coverage_batches)
        for segment, response in repair_coverage_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})
        repair_confirmation_batches = []
        for segment in repair_segments:
            # Other claims can depend on an earlier corrected representation.
            # Recheck the whole affected step, removing superseded proofs even
            # when a corrected decision is now unknown and needs no proof.
            for key in list(segment['judgments']):
                if key.startswith('verify_relational_'):
                    segment['judgments'].pop(key)
            state, questions = build_relational_confirmation_request(
                payload['passage'], segment, concepts, payload, extracted['segments'],
                relational_proposals[segment['id']])
            if questions:
                repair_confirmation_batches.extend((segment, chunk_state, chunk_questions)
                    for chunk_state, chunk_questions in split_request(state, questions))
        repair_confirmation_responses = await evaluate_batches(repair_confirmation_batches)
        for segment, response in repair_confirmation_responses:
            segment['judgments'].update(response['answers'])
            segment['judgments'].update({key: {'type': 'unavailable', 'choice': 'unknown', 'confidence': 0,
                'probabilities': {}, 'reason': reason} for key, reason in response['unavailable'].items()})
        for segment in segments:
            memory = assemble_relational_memory(segment, relational_proposals[segment['id']], segment['judgments'], _supported, require_confirmation=True)
            segment['relational_memory'] = memory
            if memory['uncertain'] or not memory['assessable']:
                segment['flags'].append({'id': f'{segment["id"]}-relational-review', 'kind': 'relational_review',
                    'label': 'Connection demand needs review', 'detail': ' '.join(memory['notes']),
                    'suggestion': 'Check which relationships are already represented, independently needed, completed, or unresolved.',
                    'certainty': 'uncertain', 'evidence': [_evidence(segment)]})
                if segment['status'] == 'clear':
                    segment['status'] = 'review'
        responses.extend(relational_responses)
        responses.extend(coverage_responses)
        responses.extend(relational_confirmation_responses)
        responses.extend(repair_responses)
        responses.extend(repair_coverage_responses)
        responses.extend(repair_confirmation_responses)
        request_count = client.request_count
        invalid_response_retries = getattr(client, 'invalid_response_retries', 0)
        samples_per_question = getattr(client, 'samples_per_question', 1)
        sample_agreement = getattr(client, 'sample_agreement', None)
    attach_reading_traces(segments, concepts)
    unavailable_count = sum(answer.get('type') == 'unavailable' for segment in segments for answer in segment['judgments'].values())
    if unavailable_count:
        add_coverage_note(f'{unavailable_count} service decisions remained unavailable after retry. Valid results are retained; unavailable grouping or relational accounting decisions leave memory estimates unassessed, and unavailable connection decisions draw no line.')
    usage = {}
    for key in ('input_tokens', 'output_tokens'):
        counts = [response['usage'][key] for _, response in responses]
        usage[key] = sum(counts) if all(c is not None for c in counts) else None
    if usage['input_tokens'] is None or usage['output_tokens'] is None:
        warnings.append('TypeSafe did not report complete token usage; unknown usage and cost are shown as unavailable, not zero.')
    if invalid_response_retries:
        warnings.append('Invalid or missing service decisions were retried. Only validated answers are used; any unresolved decisions are explicitly unavailable.')
    usage.update({'request_count': request_count, 'invalid_response_retries': invalid_response_retries, 'samples_per_question': samples_per_question, 'sample_agreement': sample_agreement, 'estimated_cost_usd': round(usage['input_tokens'] * INPUT_USD_PER_MILLION / 1_000_000, 8) if usage['input_tokens'] is not None else None, 'seconds': round(time.monotonic() - started, 3)})
    return {'id': str(uuid.uuid4()), 'passage': payload['passage'], 'profile': {**{key: payload[key] for key in ('goal', 'known_concepts', 'presentation')}, 'reading_grade': payload.get('reading_grade', 6)}, 'sentences': extracted['sentences'], 'segments': segments, 'concepts': concepts, 'usage': usage, 'warnings': list(dict.fromkeys(warnings)), 'meta': {'model': MODEL, 'prompt_version': PROMPT_VERSION, 'parser': extracted['parser'], 'unvalidated': True, 'unavailable_decision_count': unavailable_count, 'coverage_limited': bool(coverage_notes), 'coverage_notes': list(dict.fromkeys(coverage_notes))}}
