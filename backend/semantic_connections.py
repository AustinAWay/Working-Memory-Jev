"""Verify proposed word relations independently of memory-group membership.

Proposal generation is deliberately bounded by the assessed candidate pool. It is
not a complete semantic parse. A grouping anchor, parser hint, or repeated word
only nominates a pair; none of these is evidence sufficient to draw a line.
"""
import json
import re

from .prompts import COMMON, occurrence_context

VERSION = 'semantic-connections-v1'
# Arguments sharing one head are paired pairwise; a long list is a coordination
# or enumeration, not evidence that every member relates to every other.
MAX_SHARED_HEAD_MEMBERS = 5
RELATIONS = {
    'same_referent': 'Both occurrences unambiguously identify the SAME particular entity, set, event, or state; the text establishes identity or an antecedent, not just the same category or vocabulary.',
    'predicate_argument': 'One occurrence names an action or state and the other its direct participant, object, location, or recipient in that very proposition. This includes an explicit prepositional argument; no multi-hop or topic-only links.',
    'property': 'One occurrence directly describes, qualifies, or assigns an attribute to the other in this occurrence. Not a shared attribute of two different entities.',
    'condition': 'The two occurrences anchor an explicitly stated condition and its dependent outcome. Their source clauses establish the conditional relationship; neither is merely a participant in an unrelated event.',
    'comparison': 'The two occurrences are the distinct operands in an explicit comparison or contrast at this point. A similar name, separate quantities, or separate assignments alone do not establish a comparison.',
    'cause': 'The text explicitly states that the event or state anchored by one occurrence causes the event or state anchored by the other. Temporal order, a shared topic, and background scientific knowledge alone are insufficient.',
}
INSTRUCTIONS = (
    'Independently check ONE proposed direct semantic link between the exact two source occurrences below. '
    'The proposal is a hypothesis, not an established connection. A memory group can contain several source phrases without a direct link between every pair. '
    'Use the intact passage prefix, each occurrence\'s source clause and offsets, and the current reading point to interpret them. '
    'Grammar hints can be wrong, including noun/verb confusion. Read the actual sentence; never treat a parser tag or grouping choice as proof. '
    'Choose a relation only if these exact endpoints directly support that relation. Use their source clauses to resolve what state or action each endpoint anchors; do not substitute a different entity or import an unstated relationship. '
    'A generic class and a particular instance or quantity of that class do not establish same_referent. '
    'For example, "A sieve blocks pebbles. The left tray has more pebbles" does not establish that the two pebble mentions name the same particular set. '
    '"Red marbles in bag A" and "red marbles in bag B" are different sets unless the text explicitly identifies them. '
    'Repeated is/has tokens in different propositions are not the same event and do not themselves express a causal, conditional, or referent link. '
    'By contrast, "Maya picked up a cup. She washed it" supports cup–it and Maya–She referent links when unambiguous; picked up–cup is a predicate_argument link. '
    'In "If the valve is open, water flows", the open-state predicate and flows can anchor condition; valve–open is a participant relation, not itself cause. '
    'Two participants in one action need not have a direct edge to each other: in "Maya carries a cup", connect carries to its participants rather than labeling Maya–cup same_referent. '
    'Read negation and entity/value bindings exactly. Do not use the learner grade or familiar wording to assume two entities are identical. '
    'Choose none when the pair has no supported direct relationship of the specified kinds. Choose unknown for genuinely ambiguous attachment or antecedence. '
    'When multiple labels could fit, choose the most direct relation, not a remote inferred relation. No slot counts or capacity decisions are requested. '
)


def _words(label):
    return set(re.findall(r'[a-z]{3,}', label.lower())) - {'the', 'this', 'that', 'these', 'those', 'with', 'more', 'some', 'other', 'and', 'are', 'was', 'were', 'has', 'have'}


def source_candidates(segment, concepts):
    """Current and explicitly assessed prior occurrences, regardless of activity."""
    selected = {decision['concept_id'] for decision in segment.get('memory', {}).get('decisions', [])}
    return sorted((candidate for candidate in concepts
                   if candidate['end'] <= segment['end']
                   and (candidate['segment_id'] == segment['id']
                        or (candidate['id'] in selected and candidate['end'] <= segment['start']))),
                  key=lambda c: (c['start'], c['end'], c['id']))


def propose_connections(segment, concepts):
    by_id = {c['id']: c for c in concepts}
    # A lexical background guess must not prevent checking a real relationship.
    # Activity is reconciled later; a semantic line is not itself a counted unit.
    active = {candidate['id'] for candidate in source_candidates(segment, concepts)}
    pairs = {}

    def add(a, b, basis):
        if a == b or a not in active or b not in active:
            return
        if not any(by_id[c]['segment_id'] == segment['id'] for c in (a, b)):
            return
        a, b = sorted((a, b), key=lambda cid: (by_id[cid]['start'], by_id[cid]['end'], cid))
        key = (a, b)
        pairs.setdefault(key, set()).add(basis)

    for decision in segment['memory']['decisions']:
        cid = decision['concept_id']
        answer = segment['judgments'].get(f'memory_{cid}', {})
        choice = answer.get('choice', '')
        if (answer.get('type') == 'choice' and choice.startswith('with_')
                and decision['role'] == 'grouped' and decision['anchor_id'] == choice[5:]):
            add(choice[5:], cid, 'grouping')

    # Exact token containment connects dependency heads to candidate occurrences.
    # Use only available hints, and never invent an edge from this proposal.
    roots = {}
    for cid in active:
        c = by_id[cid]
        root = c.get('grammar_hint', {}).get('root')
        if root and root['end'] <= segment['end']:
            roots.setdefault((root['start'], root['end']), []).append(cid)
    for cid in sorted(active, key=lambda item: by_id[item]['start']):
        c = by_id[cid]
        grammar = c.get('grammar_hint', {})
        for name in ('head', 'head_parent'):
            head = grammar.get(name)
            if head and head['end'] <= segment['end']:
                for target in roots.get((head['start'], head['end']), []):
                    add(cid, target, 'syntax')

    # Two explicit comparison operands can be distinct memory groups. Nominate
    # the pair even when neither is the other's grouping anchor. Larger lists
    # do not justify assuming every member is directly compared with every other.
    for predicate_id in active:
        predicate = by_id[predicate_id]
        root = predicate.get('grammar_hint', {}).get('root', {})
        if root.get('lemma') not in {'compare', 'contrast'}:
            continue
        operands = []
        for cid in active:
            hint = by_id[cid].get('grammar_hint', {})
            if hint.get('role') not in {'dobj', 'obj', 'pobj'}:
                continue
            if any(hint.get(name, {}).get('start') == root.get('start')
                   and hint.get(name, {}).get('end') == root.get('end') for name in ('head', 'head_parent')):
                operands.append(cid)
        if len(operands) == 2:
            add(*operands, 'syntax')

    # Arguments that share a head are related through it when that head is a
    # bare copula ("the ball is round", "movement is toward the side"), is not
    # itself a candidate (a preposition or a mis-tagged token), or is the
    # clause a subordinate clause conditions or causes ("If pressure is equal,
    # movement is ...", "As water enters, the pressure can increase"). Pairing
    # only dependency neighbours never asks about these head-to-argument
    # relations, so the copula becomes an endpoint and the real pair is lost.
    def effective_head(cid):
        grammar = by_id[cid].get('grammar_hint', {})
        head = grammar.get('head')
        if grammar.get('role') == 'pobj' and grammar.get('head_parent'):
            head = grammar['head_parent']
        if not head or head['end'] > segment['end']:
            return None
        return (head['start'], head['end'], head.get('lemma'))

    by_head = {}
    for cid in active:
        key = effective_head(cid)
        if key:
            by_head.setdefault(key, []).append(cid)

    def clause_content(cid):
        """A subordinate copula clause is represented by its complement, else its subject."""
        grammar = by_id[cid].get('grammar_hint', {})
        root = grammar.get('root', {})
        if grammar.get('role') != 'advcl' or root.get('lemma') != 'be':
            return [cid]
        dependents = by_head.get((root['start'], root['end'], root.get('lemma')), [])
        complements = [d for d in dependents if by_id[d].get('grammar_hint', {}).get('role') in {'acomp', 'attr', 'oprd', 'advmod', 'pobj'}]
        subjects = [d for d in dependents if by_id[d].get('grammar_hint', {}).get('role') in {'nsubj', 'nsubjpass', 'csubj'}]
        return complements or subjects or [cid]

    for (start, end, lemma), members in by_head.items():
        if len(members) < 2:
            continue
        via_copula = lemma == 'be'
        transparent = (start, end) not in roots
        clauses = {cid for cid in members if by_id[cid].get('grammar_hint', {}).get('role') == 'advcl'}
        if not (via_copula or transparent or clauses):
            continue
        ordered = sorted(members, key=lambda cid: (by_id[cid]['start'], by_id[cid]['end']))[:MAX_SHARED_HEAD_MEMBERS]
        for index, first in enumerate(ordered):
            for second in ordered[index + 1:]:
                if not (via_copula or transparent or first in clauses or second in clauses):
                    continue
                for a in clause_content(first):
                    for b in clause_content(second):
                        add(a, b, 'syntax')

    # The assessed prior pool is already bounded by the main analysis. These
    # proposals supply actual antecedent alternatives instead of a single hub.
    prior = [by_id[cid] for cid in active if by_id[cid]['segment_id'] != segment['id']]
    for cid in active:
        current = by_id[cid]
        if current['segment_id'] != segment['id']:
            continue
        grammar = current.get('grammar_hint', {})
        referring = (grammar.get('pos') == 'PRON'
                     or bool(re.match(r'^(this|that|these|those|it|they|he|she|them|him|her)\b', current['label'], re.I)))
        for previous in prior:
            if ((referring and previous['kind'] == 'concept')
                    or (_words(current['label']) & _words(previous['label']))):
                add(cid, previous['id'], 'reference')
    return [{'id': f'connection_{a}_{b}', 'from_concept_id': a, 'to_concept_id': b,
             'basis': sorted(bases)}
            for (a, b), bases in sorted(pairs.items(), key=lambda item: (by_id[item[0][0]]['start'], by_id[item[0][1]]['start']))]


def build_connection_request(passage, segment, concepts, profile, source_segments):
    proposals = propose_connections(segment, concepts)
    prefix = passage.encode('utf-16-le')[:segment['end'] * 2].decode('utf-16-le')
    available = [s for s in source_segments if s['end'] <= segment['end']]
    by_id = {c['id']: c for c in concepts}
    state = {
        'task': VERSION,
        'passage_prefix': prefix, 'current_clause': segment['text'],
        'reading_point': {key: segment[key] for key in ('id', 'start', 'end', 'sentence_id')},
        'learner_profile': {**{key: profile.get(key, '') for key in ('goal', 'known_concepts', 'presentation')}, 'reading_grade': profile.get('reading_grade', 6)},
    }
    questions = {}
    for proposal in proposals:
        pair = {name: occurrence_context(by_id[proposal[name + '_concept_id']], segment['end'], available)
                for name in ('from', 'to')}
        questions[proposal['id']] = {
            'type': 'choice', 'instructions': COMMON + INSTRUCTIONS + ' EXACT PAIR: ' + json.dumps(pair, ensure_ascii=False),
            'criteria': {**RELATIONS, 'none': 'No supported direct relation of these kinds connects these exact occurrences.',
                         'unknown': 'The intended relation or referent is ambiguous or cannot be established from the available prefix.'},
        }
    return state, questions, proposals


def assemble_connections(proposals, judgments, supported, *, require_confirmation=True):
    connections, unresolved = [], 0
    for proposal in proposals:
        answer = judgments[proposal['id']]
        choice = answer.get('choice')
        if not supported(answer) or choice == 'unknown':
            unresolved += 1
        elif choice in RELATIONS:
            verification_key = 'verify_' + proposal['id']
            if require_confirmation:
                verification = judgments[verification_key]
                if not supported(verification) or verification.get('choice') == 'unknown':
                    unresolved += 1
                    continue
                if verification.get('choice') != 'confirmed':
                    continue
            edge = {key: proposal[key] for key in ('from_concept_id', 'to_concept_id')} | {
                'relation': choice, 'certainty': 'supported', 'judgment_key': proposal['id'],
            }
            if require_confirmation:
                edge['verification_key'] = verification_key
            connections.append(edge)
    return {'version': VERSION, 'proposals': proposals, 'connections': connections, 'unresolved_count': unresolved}
