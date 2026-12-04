"""Conservative English clause and lexical-candidate extraction, with source fidelity.

Candidate spans are occurrences, not assertions about cognitive chunks or identity.
All public offsets use UTF-16; private _start/_end offsets use Python characters.
"""
from functools import lru_cache
from itertools import accumulate
import re
import threading
import unicodedata

from .errors import AnalysisError

MAX_CHARACTERS = 6000
_PARSER_LOCK = threading.Lock()
_VARIABLE_NAME = re.compile(r'^[A-Za-z]\d*$')
_ASSIGNMENT_LEMMAS = {'be', 'equal', 'let', 'set', 'assign', 'define', 'denote'}


def _is_variable(token):
    """A single-letter name bound by a copula or assignment ("x is 3", "let x be 4").

    spaCy tags such a name as punctuation or a list marker, so it never reaches
    the nominal candidates. Articles and other function words never qualify.
    """
    if not _VARIABLE_NAME.match(token.text) or token.dep_ == 'det':
        return False
    if token.head.lemma_ in _ASSIGNMENT_LEMMAS and token.dep_ in {'nsubj', 'nsubjpass', 'dobj', 'obj', 'attr', 'oprd', 'pobj'}:
        return True
    # "x is 3": the mis-tagged name directly precedes a copula that has no
    # other subject. The parser can attach the name itself elsewhere.
    following = token.doc[token.i + 1] if token.i + 1 < len(token.doc) else None
    return (token.pos_ in {'PUNCT', 'X', 'SYM'} and following is not None
            and following.pos_ in {'AUX', 'VERB'} and following.lemma_ in _ASSIGNMENT_LEMMAS
            and not any(child.dep_ in {'nsubj', 'nsubjpass', 'csubj'} for child in following.children))


@lru_cache(maxsize=1)
def get_parser():
    try:
        import spacy
        return spacy.load('en_core_web_sm', disable=['ner'])
    except (ImportError, OSError):
        raise AnalysisError('parser_unavailable', 'The English parser is unavailable. Install en_core_web_sm and restart the app.', 503) from None


def parser_ready():
    try:
        return get_parser().has_pipe('parser')
    except AnalysisError:
        return False


def utf16_offset(text, position):
    return len(text[:position].encode('utf-16-le')) // 2


def _trim(text, start, end):
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _clause_bounds(doc):
    """Reading checkpoints at predicate boundaries, never individual noun parts.

    These spans are places to recompute active meaning, not claimed cognitive
    chunks. Protect complete nominal candidates and contiguous verb auxiliaries.
    """
    bounds = []
    protected = [(chunk.start_char, chunk.end_char) for chunk in doc.noun_chunks]

    def after_punctuation(index, sentence):
        while index < sentence.end and doc[index].is_punct:
            index += 1
        return doc[index].idx if index < sentence.end else sentence.end_char

    for sentence in doc.sents:
        cuts = {sentence.start_char, sentence.end_char}
        for token in sentence:
            if token.text == ';' and token.i + 1 < sentence.end:
                cuts.add(token.idx + len(token))
            if token.pos_ in {'VERB', 'AUX'} and token.dep_ in {'conj', 'advcl', 'relcl'}:
                left = min(t.i for t in token.subtree)
                # A comma plus an independent subject distinguishes an overt clause
                # from "water and salt" or an ordinary coordinated predicate.
                if left > sentence.start and doc[left - 1].text == ',':
                    subject = any(t.dep_ in {'nsubj', 'nsubjpass', 'csubj'} for t in token.children)
                    if subject or token.dep_ == 'advcl':
                        cuts.add(doc[left].idx)
            if token.pos_ in {'VERB', 'AUX'} and token.dep_ in {'advcl', 'relcl'}:
                subtree = list(token.subtree)
                left, right = min(t.i for t in subtree), max(t.i for t in subtree)
                # Restrict relatives to overt relative markers. Parser errors
                # such as "the pressure there can increase" must not turn
                # ordinary subject + predicate into a fabricated relative.
                marked = any(c.dep_ == 'mark' for c in token.children) if token.dep_ == 'advcl' else any(
                    t.lower_ in {'that', 'which', 'who', 'whom', 'whose', 'where'}
                    for t in subtree if t.i <= token.i)
                if marked:
                    cuts.add(doc[left].idx)
                    if right + 1 < sentence.end:
                        cuts.add(after_punctuation(right + 1, sentence))
            if token.pos_ in {'VERB', 'AUX'} and token.dep_ == 'conj':
                left = min(t.i for t in token.subtree)
                while left < token.i and doc[left].is_punct:
                    left += 1
                conjunctions = [t for t in doc[token.head.i + 1:left + 1]
                                if t.dep_ == 'cc' and t.lower_ in {'and', 'but', 'or', 'yet', 'so'}]
                # A second predicate with its own argument is a useful reading
                # step; "salt and sugar" never enters this predicate branch.
                has_argument = any(c.dep_ in {'dobj', 'obj', 'attr', 'acomp', 'oprd', 'prep', 'nsubj', 'nsubjpass'} for c in token.children)
                if conjunctions and has_argument:
                    cuts.add(conjunctions[-1].idx)
            # spaCy attaches a coordinating conjunction to the previous predicate.
            if token.text == ',' and token.i + 1 < sentence.end:
                following = doc[token.i + 1]
                if following.pos_ == 'CCONJ':
                    tail = list(doc[token.i + 2:sentence.end])
                    if any(t.pos_ in {'VERB', 'AUX'} and any(c.dep_ in {'nsubj', 'nsubjpass'} and c.i > following.i for c in t.children) for t in tail):
                        cuts.add(following.idx)
                elif following.pos_ == 'VERB' and following.tag_ == 'VB':
                    # An imperative consequence can be parsed as a coordination
                    # with the condition: "If ..., open the valve".
                    cuts.add(following.idx)
                elif following.lower_ in {'then', 'therefore', 'afterward', 'afterwards'}:
                    tail = list(doc[token.i + 2:sentence.end])
                    if any(t.pos_ in {'VERB', 'AUX'} and any(c.dep_ in {'nsubj', 'nsubjpass'} and c.i > following.i for c in t.children) for t in tail):
                        cuts.add(following.idx)
        # No source occurrence should disappear merely because a newly proposed
        # reading boundary lands inside its noun phrase.
        ordered = sorted(cut for cut in cuts if not any(a < cut < b for a, b in protected))
        pieces = [_trim(doc.text, a, b) for a, b in zip(ordered, ordered[1:])]
        # Keep very short fragments with their neighbor. Full short sentences stay.
        merged = []
        for start, end in pieces:
            if start == end:
                continue
            if merged and len(re.findall(r'\w+', doc.text[start:end])) < 3:
                merged[-1] = (merged[-1][0], end)
            else:
                merged.append((start, end))
        if len(merged) > 1 and len(re.findall(r'\w+', doc.text[merged[0][0]:merged[0][1]])) < 3:
            merged[1] = (merged[0][0], merged[1][1])
            merged.pop(0)
        bounds.extend(merged)
    return bounds


def _coverage_warnings(text, doc):
    warnings = ['English prose coverage is provisional: parser candidates are editable suggestions, not measured memory units.']
    coverage_notes = []
    letters = [c for c in text if c.isalpha()]
    nonlatin = sum('LATIN' not in unicodedata.name(c, '') for c in letters)
    if letters and nonlatin / len(letters) > 0.15:
        coverage_notes.append('This passage includes substantial non-English-script content. The English parser cannot establish complete concept or dependency coverage.')
    elif len(doc) > 8:
        common_english = sum(t.lower_ in {'the', 'a', 'an', 'is', 'are', 'of', 'to', 'and', 'in', 'for', 'if', 'it', 'this', 'that', 'with', 'by', 'as', 'be'} for t in doc)
        if common_english == 0:
            coverage_notes.append('English language coverage is uncertain for this passage. Language detection is not validated; review every candidate and flag.')
    if re.search(r'[=<>^{}\\]|\*\*|[∑∫√≤≥→]', text):
        coverage_notes.append('Mathematical notation or code was detected. Symbol meanings, formulas, and code dependencies are outside reliable parser coverage.')
    if any(len(token.text) > 90 for token in doc):
        coverage_notes.append('A very long token may be a URL, identifier, or unsupported notation; its internal concepts were not decomposed.')
    return warnings + coverage_notes, coverage_notes


def extract_passage(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise AnalysisError('passage_required', 'Enter a passage before analyzing.')
    try:
        length = len(text.encode('utf-16-le')) // 2
    except UnicodeEncodeError:
        raise AnalysisError('invalid_unicode', 'The passage contains an invalid Unicode character. Paste it again as plain text.') from None
    if length > MAX_CHARACTERS:
        raise AnalysisError('coverage_limit', f'This version supports at most {MAX_CHARACTERS:,} characters. Analyze a shorter passage.')
    # Parser indexes are code points. Only astral characters require a map
    # to the browser's UTF-16 coordinates.
    offsets = (range(length + 1) if length == len(text) else
               list(accumulate((2 if ord(char) > 0xffff else 1 for char in text), initial=0)))
    # spaCy's shared vocabulary is mutated during parsing; serialize this short step.
    with _PARSER_LOCK:
        doc = get_parser()(text)
        bounds = _clause_bounds(doc)
        sentence_bounds = [_trim(text, sentence.start_char, sentence.end_char) for sentence in doc.sents]
        sentence_bounds = [(start, end) for start, end in sentence_bounds if start < end]
    sentences = [
        {'id': f'sentence-{i + 1}', 'index': i, 'text': text[start:end],
         'start': offsets[start], 'end': offsets[end], 'segment_ids': []}
        for i, (start, end) in enumerate(sentence_bounds)
    ]
    segments = []
    for i, (start, end) in enumerate(bounds):
        sentence_index = next(index for index, (left, right) in enumerate(sentence_bounds) if left <= start < end <= right)
        sentence = sentences[sentence_index]
        segment_id = f's{i + 1}'
        sentence['segment_ids'].append(segment_id)
        segments.append({'id': segment_id, 'index': i, 'text': text[start:end], 'start': offsets[start], 'end': offsets[end], 'sentence_id': sentence['id'], '_start': start, '_end': end})
    spans = set()
    for chunk in doc.noun_chunks:
        start, end = chunk.start_char, chunk.end_char
        # Keep direct postnominal identifiers with their referent. The parser
        # often emits just "component" for "component 2" as a noun chunk.
        for child in chunk.root.children:
            if child.dep_ == 'nummod' and child.i == chunk.end:
                end = child.idx + len(child)
        # A leading emoji or bullet is not part of a nominal concept.
        while start < end and not (text[start].isalnum() or text[start] in "'\""):
            start += 1
        start, end = _trim(text, start, end)
        if start < end:
            spans.add((start, end, 'concept'))
    for token in doc:
        if token.pos_ in {'NOUN', 'PROPN', 'PRON'} and not any(a <= token.idx < b and kind == 'concept' for a, b, kind in spans):
            # Some measurement complements are not emitted as noun chunks.
            # Preserve the quantity with its unit rather than losing its value.
            numbers = [child for child in token.children if child.dep_ == 'nummod' and child.i < token.i]
            start = min([token.idx] + [min(t.idx for t in child.subtree) for child in numbers])
            suffixes = [child for child in token.children if child.dep_ == 'nummod' and child.i == token.i + 1]
            end = max([token.idx + len(token)] + [child.idx + len(child) for child in suffixes])
            spans.add((start, end, 'concept'))
        elif _is_variable(token) and not any(a <= token.idx < b and kind == 'concept' for a, b, kind in spans):
            spans.add((token.idx, token.idx + len(token), 'concept'))
        if token.pos_ in {'VERB', 'AUX'} and token.dep_ not in {'aux', 'auxpass'}:
            # spaCy can tag an attributive participle as VERB even when it is
            # already part of a noun phrase ("more dissolved particles"). Its
            # complete meaning is retained there; do not duplicate the adjective
            # as an independent predicate. Genuine ROOT/relcl/acl verbs remain.
            if token.dep_ == 'amod' and any(a <= token.idx and token.idx + len(token) <= b and kind == 'concept'
                                           for a, b, kind in spans):
                continue
            relatives = [token] + [c for c in token.children if c.dep_ in {'aux', 'auxpass', 'neg', 'prt'}]
            left, right = min(t.i for t in relatives), max(t.i for t in relatives)
            # Include contiguous auxiliaries/negation, never swallow a subject.
            if all(t.pos_ not in {'NOUN', 'PROPN', 'PRON'} for t in doc[left:right + 1]):
                spans.add((doc[left].idx, doc[right].idx + len(doc[right]), 'relation'))
            else:
                spans.add((token.idx, token.idx + len(token), 'relation'))
    # Predicate attributes and standalone values can supply the meaning of a
    # binding even when no noun phrase covers them ("is cold", "red with left",
    # "light is on"). They are source candidates, not automatically new units.
    for token in doc:
        state_complement = (token.dep_ in {'acomp', 'attr', 'oprd'}
                            or token.dep_ == 'advmod' and token.head.lemma_ == 'be')
        if (token.pos_ in {'ADJ', 'NUM'} or token.pos_ in {'ADV', 'ADP'} and state_complement):
            if not any(a <= token.idx and token.idx + len(token) <= b for a, b, _ in spans):
                spans.add((token.idx, token.idx + len(token), 'concept'))
    # Passage length bounds parsing work. The request planner batches decisions;
    # neither sentence count nor candidate density should discard valid input.
    warnings, coverage_notes = _coverage_warnings(text, doc)
    def token_source(token):
        return {'text': token.text, 'start': offsets[token.idx],
                'end': offsets[token.idx + len(token)], 'lemma': token.lemma_}

    concepts = []
    for start, end, kind in sorted(spans):
        segment = next((s for s in segments if s['_start'] <= start < end <= s['_end']), None)
        if segment is None:
            note = 'A candidate crossed a clause boundary and could not be represented as a single occurrence; review the adjoining clauses.'
            warnings.append(note)
            coverage_notes.append(note)
            continue
        source_span = doc.char_span(start, end, alignment_mode='expand')
        root = source_span.root

        grammar_hint = {'role': root.dep_, 'pos': root.pos_, 'root': token_source(root), 'head': token_source(root.head)}
        if root.head.head != root.head:
            grammar_hint['head_parent'] = token_source(root.head.head)
        concepts.append({'id': f'c{len(concepts) + 1}', 'label': text[start:end], 'kind': kind, 'start': offsets[start], 'end': offsets[end], 'segment_id': segment['id'], 'sentence_id': segment['sentence_id'], 'familiarity': 'unknown', 'origin': 'parser',
                         'grammar_hint': grammar_hint})
    if not concepts:
        note = 'No reliable lexical candidates were found. Only broad clause judgments are available; candidate coverage needs educator review.'
        warnings.append(note)
        coverage_notes.append(note)
    parser = get_parser()
    return {'sentences': sentences, 'segments': segments, 'concepts': concepts, 'warnings': list(dict.fromkeys(warnings)), 'coverage_notes': list(dict.fromkeys(coverage_notes)), 'parser': f'spaCy en_core_web_sm {parser.meta.get("version", "unknown")}'}
