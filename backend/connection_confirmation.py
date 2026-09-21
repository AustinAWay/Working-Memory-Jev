"""Audit each positive relation against its exact endpoints and source prefix.

This is a separate model judgment, not an independent human measurement or
calibrated probability that a displayed relation is correct. Earlier model votes
are deliberately absent from the confirmation context.
"""
import json

from .errors import AnalysisError
from .prompts import COMMON, occurrence_context

VERSION = 'connection-confirmation-v1'

AUDIT_RULES = {
    'same_referent': (
        'The two complete endpoint expressions must identify the SAME particular entity, set, event, state, or place in this context. '
        'A container and its contents are different referents. An object and the place holding it are different referents. '
        'A location can contain an entity without becoming that entity. A locative there can refer to a stated place, '
        'but it is not the object, material, or quantity located there. Existential there has no such referent. '
        'A general category and a particular instance, subset, or quantity are not the same referent without explicit identity evidence. '
        'Matching descriptive words, shared properties, proximity, and a common topic do not establish identity. '
        'An unambiguous pronoun or demonstrative resuming the same specific entity can be confirmed. '
        'Reject the proposed identity if it substitutes contents for their container, a location for an occupant, or a different entity for an ambiguous pronoun.'
    ),
    'predicate_argument': (
        'One exact endpoint must itself name the actual predicate: an action, relation, or state expressed here. '
        'The other must be its participant, object, location, or recipient in this particular proposition. '
        'Two entity nouns or two participants do not become a predicate and argument merely because an unwritten endpoint '
        '(a third verb elsewhere in the sentence) relates them. For example, person and parcel are participants of carries; '
        'carries with person or parcel can qualify, but person with parcel does not. '
        'Read the real word usage: a mistaken parser verb tag cannot make an entity noun a predicate. '
        'A prepositional argument can qualify when one endpoint names the governing action and the text directly attaches the other endpoint to it. '
        'When the only verb between the endpoints is a bare linking verb (is, are, was, becomes), the subject noun that names the state or event '
        '(movement, growth, pressure) counts as the predicate and its stated complement, location, direction, or recipient counts as the argument: '
        'in "net water movement is toward the side", movement with the side qualifies. '
        'Reject an association that requires replacing either endpoint with a different, contentful predicate elsewhere in the sentence.'
    ),
    'property': (
        'One exact endpoint must itself express the attribute, description, quality, or value directly assigned to the other endpoint. '
        'The assigned attribute and its bearer must both be identifiable from these precise expressions in context. '
        'Two bearers of the same attribute do not qualify. A container and its contents do not automatically qualify. '
        'Do not borrow an attribute from neighboring words that belong to neither endpoint or substitute a neighboring predicate for an entity. '
        'Reject the proposal when the pair contains only entities and the supposedly qualifying attribute is absent from both endpoints.'
    ),
    'condition': (
        'The source must explicitly make the state or event anchored by one endpoint a condition for the outcome anchored by the other. '
        'Use the source clauses to resolve the stated state of the named entity or the stated action; do not substitute a different entity. '
        'A participant can anchor its explicitly described condition, but it must be THAT participant and THAT condition. '
        'The condition endpoint may be the word that states the condition (empty in "if the tray is empty", equal in "if pressure is equal"), '
        'and the outcome endpoint may be the outcome action or the thing that action is done to (START in "press START", movement in "movement is toward the side"). '
        'Two bare auxiliary or linking verbs (such as is paired with is, or has paired with is) do not identify the meaningful condition and outcome. '
        'Reject a bare auxiliary-to-auxiliary pair even when their larger clauses have a conditional relationship. '
        'A familiar topic, shared vocabulary, ordinary participant relation, temporal succession, or a merely possible prerequisite is insufficient.'
    ),
    'comparison': (
        'Both endpoints must be the actual operands of an explicit comparison or contrast in the available text. '
        'The comparison may distinguish two different entities; it does not imply they have the same referent. '
        'The comparison instruction or relation must apply to these two operands, not merely to surrounding or similarly named items. '
        'Separate mentions, separate assignments, or matching properties without an explicit comparison do not qualify.'
    ),
    'cause': (
        'The text must explicitly assert a causal relationship between the states or events anchored by these exact endpoints. '
        'Use source clauses to identify the stated events without replacing the endpoints with different participants or entities. '
        'A spatial relationship, temporal order, common topic, co-occurrence, or scientific background knowledge alone does not establish the asserted cause. '
        'A conditional instruction does not by itself assert that its condition causes its outcome. '
        'Two bare auxiliary or linking verbs do not identify a meaningful causal mechanism; reject that endpoint pair.'
    ),
}

AUDIT_INSTRUCTIONS = (
    'Audit one proposed word-to-word relation. The proposed label is a claim to test, not a fact to accept. '
    'Read both complete endpoint expressions at their exact offsets, then check their real roles in the available source clauses. '
    'Ask whether the source actually establishes THIS relation between THESE endpoints, or only relates neighboring words, '
    'other entities, or broader clauses. Shared memory-group membership is not evidence. '
    'Grammar hints are fallible; the source meaning overrides them. Preserve negation and distinctions between particular entities. '
    'Confirm only when the proposed relation meets every relevant requirement below. '
    'Choose contradicted when the exact pair fails the relation definition, lacks the required source support, or connects different semantic roles. '
    'Choose unknown when ambiguity in the source genuinely prevents deciding. '
    'Do not choose a different relation or infer a slot count. '
)


def _invalid_pair():
    return AnalysisError('upstream_invalid_response', 'The proposed connection source could not be verified. Please try again.', 502)


def build_confirmation_request(passage, segment, concepts, profile, source_segments):
    """Return typed confirmation questions for the first pass's positive edges."""
    encoded = passage.encode('utf-16-le')
    reading_end = segment['end']
    prefix = encoded[:reading_end * 2].decode('utf-16-le')
    available = [source for source in source_segments if source['end'] <= reading_end]
    by_id = {candidate['id']: candidate for candidate in concepts}
    state = {
        'task': VERSION, 'passage_prefix': prefix, 'current_clause': segment['text'],
        'reading_point': {key: segment[key] for key in ('id', 'start', 'end', 'sentence_id')},
        'learner_profile': {**{key: profile.get(key, '') for key in ('goal', 'known_concepts', 'presentation')},
                            'reading_grade': profile.get('reading_grade', 6)},
    }
    questions = {}
    for edge in segment.get('semantic_connections', {}).get('connections', []):
        relation = edge.get('relation')
        if edge.get('certainty') != 'supported' or relation in {'none', 'unknown'}:
            continue
        if relation not in AUDIT_RULES:
            raise _invalid_pair()
        judgment_key = edge.get('judgment_key')
        if not isinstance(judgment_key, str) or not judgment_key.startswith('connection_'):
            raise _invalid_pair()
        question_key = 'verify_' + judgment_key
        if question_key in questions:
            raise _invalid_pair()
        pair = {}
        for endpoint in ('from', 'to'):
            candidate = by_id.get(edge.get(endpoint + '_concept_id'))
            if (candidate is None or not 0 <= candidate['start'] < candidate['end'] <= reading_end
                    or encoded[candidate['start'] * 2:candidate['end'] * 2].decode('utf-16-le') != candidate['label']):
                raise _invalid_pair()
            pair[endpoint] = occurrence_context(candidate, reading_end, available)
        if pair['from']['id'] == pair['to']['id']:
            raise _invalid_pair()
        questions[question_key] = {
            'type': 'choice',
            'instructions': COMMON + AUDIT_INSTRUCTIONS + ' PROPOSED RELATION: ' + relation + '. '
                            + AUDIT_RULES[relation] + ' EXACT ENDPOINTS: ' + json.dumps(pair, ensure_ascii=False),
            'criteria': {
                'confirmed': 'The available source establishes the proposed relation between these exact endpoints and satisfies its stated requirements.',
                'contradicted': 'The exact endpoints do not satisfy the proposed relation: required support is absent, their semantic roles differ, or the claim substitutes another entity or neighboring words.',
                'unknown': 'Source ambiguity or missing context prevents a reliable decision about this exact proposed relation.',
            },
        }
    return state, questions
