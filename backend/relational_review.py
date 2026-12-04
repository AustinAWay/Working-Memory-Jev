"""Own relationship accounting, its correction history, and renewed source proofs."""
import copy

from .relational_memory import build_relational_request, assemble_relational_memory
from .relational_confirmation import build_relational_confirmation_request
from .relational_repair import build_relational_repair_request


class _StepReview:
    def __init__(self, segment, concepts, profile, source_segments, supported):
        self.segment = segment
        self._context = (profile['passage'], segment, concepts, profile, source_segments)
        self._supported = supported
        self._proposals = []

    def propose(self):
        state, questions, self._proposals = build_relational_request(*self._context)
        # Coverage must see completed accounting rather than simultaneous guesses.
        coverage_keys = {'relational_' + item['id'] for item in self._proposals if item['basis'] == ['coverage']}
        questions = {key: question for key, question in questions.items() if key not in coverage_keys}
        return self.segment, state, questions

    def coverage(self):
        base = [item for item in self._proposals if item['basis'] != ['coverage']]
        initial = assemble_relational_memory(self.segment, base, self.segment['judgments'], self._supported)
        accounting = {}
        for decision in initial['decisions']:
            reference = decision['represented_by_group_id'] or decision['represented_by_relation_id']
            accounting[decision['proposal_id']] = decision['role'] + (':' + reference if reference else '')
        state, questions, items = build_relational_request(*self._context, coverage_accounting=accounting)
        self._proposals = base + [item for item in items if item['basis'] == ['coverage']]
        return self.segment, state, questions

    def confirmation(self):
        state, questions = build_relational_confirmation_request(*self._context, self._proposals)
        return self.segment, state, questions

    def begin_correction(self):
        initial = self._memory()
        if initial['assessable']:
            self.finish(initial)
            return None
        self.segment['relational_review_history'] = [{
            'reason': 'Unresolved relationship accounting prompted one source-based correction attempt.',
            'proposals': copy.deepcopy(self._proposals),
            'judgments': copy.deepcopy({key: answer for key, answer in self.segment['judgments'].items()
                if key.startswith(('relational_', 'verify_relational_'))}),
        }]
        state, questions = build_relational_repair_request(*self._context, self._proposals, self._supported)
        return self.segment, state, questions

    def renewed_confirmation(self):
        # Other claims can depend on a corrected representation. None inherit
        # the old proof, including a corrected claim that is now unknown.
        judgments = self.segment['judgments']
        for key in list(judgments):
            if key.startswith('verify_relational_'):
                judgments.pop(key)
        return self.confirmation()

    def _memory(self):
        return assemble_relational_memory(self.segment, self._proposals, self.segment['judgments'],
                                          self._supported, require_confirmation=True)

    def finish(self, memory=None):
        if memory is None:
            memory = self._memory()
        segment = self.segment
        segment['relational_memory'] = memory
        if memory['uncertain'] or not memory['assessable']:
            segment['flags'].append({'id': f'{segment["id"]}-relational-review', 'kind': 'relational_review',
                'label': 'Connection demand needs review', 'detail': ' '.join(memory['notes']),
                'suggestion': 'Check which relationships are already represented, independently needed, completed, or unresolved.',
                'certainty': 'uncertain', 'evidence': [{key: segment[key] for key in ('text', 'start', 'end')}]})
            if segment['status'] == 'clear':
                segment['status'] = 'review'


async def review_relationships(segments, concepts, profile, source_segments, runner, supported):
    """Account, confirm, and perform at most one correction per affected step."""
    reviews = [_StepReview(segment, concepts, profile, source_segments, supported) for segment in segments]
    await runner.apply(review.propose() for review in reviews)
    await runner.apply(review.coverage() for review in reviews)
    await runner.apply(review.confirmation() for review in reviews)

    corrections, requests = [], []
    for review in reviews:
        request = review.begin_correction()
        if request is not None:
            corrections.append(review)
            requests.append(request)
    await runner.apply(requests)
    await runner.apply(review.coverage() for review in corrections)
    await runner.apply(review.renewed_confirmation() for review in corrections)
    for review in corrections:
        review.finish()
