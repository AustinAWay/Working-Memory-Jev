"""Source and learner context shared by Jev prompt builders."""


def learner_profile(profile):
    return {
        'goal': profile.get('goal', ''),
        'known_concepts': profile.get('known_concepts', ''),
        'presentation': profile.get('presentation', ''),
        'reading_grade': profile.get('reading_grade', 6),
    }


class ReadingSource:
    """Verify quoted occurrences against their owning clause at a reading point."""

    def __init__(self, passage, segment, concepts, source_segments, invalid):
        self._invalid = invalid
        self._encoded = passage.encode('utf-16-le')
        self._end = segment['end']
        self.concepts = {concept['id']: concept for concept in concepts}
        self.clauses = {clause['id']: clause for clause in source_segments if clause['end'] <= self._end}

        current = self.clauses.get(segment['id'])
        if current is None or any(current[field] != segment[field] for field in ('start', 'end', 'text')):
            raise invalid()
        self.prefix = self._slice(0, self._end)
        for clause in self.clauses.values():
            if self._slice(clause['start'], clause['end']) != clause['text']:
                raise invalid()

    def _slice(self, start, end):
        if not 0 <= start < end <= self._end <= len(self._encoded) // 2:
            raise self._invalid()
        try:
            return self._encoded[2 * start:2 * end].decode('utf-16-le')
        except UnicodeDecodeError:
            raise self._invalid() from None

    def occurrence(self, concept_id):
        concept = self.concepts.get(concept_id)
        if concept is None:
            raise self._invalid()
        clause = self.clauses.get(concept['segment_id'])
        start, end = concept['start'], concept['end']
        if clause is None or not clause['start'] <= start < end <= clause['end']:
            raise self._invalid()
        if self._slice(start, end) != concept['label']:
            raise self._invalid()
        return concept

    def source_words(self, concept_ids):
        words = []
        for concept_id in concept_ids:
            concept = self.occurrence(concept_id)
            words.append([concept['label'], concept['segment_id'], concept['start'], concept['end']])
        return words

    def occurrence_context(self, concept_id):
        concept = self.occurrence(concept_id)
        return occurrence_context(concept, self._end, [self.clauses[concept['segment_id']]])


def occurrence_context(candidate, reading_end, source_segments=None):
    """Exact occurrence metadata with parser references bounded by read position."""
    context = {'id': candidate['id'], 'text': candidate['label'], 'kind': candidate['kind'],
               'start': candidate['start'], 'end': candidate['end'], 'source_clause': candidate['segment_id']}
    if candidate.get('sentence_id'):
        context['sentence_id'] = candidate['sentence_id']
    source = next((s for s in source_segments or [] if s['id'] == candidate['segment_id'] and s['end'] <= reading_end), None)
    if source is not None and source['end'] < reading_end:
        context['source_clause_text'] = source['text']
    grammar = candidate.get('grammar_hint')
    if grammar:
        # The parser has seen the passage; do not send its future head/root or
        # even dependency-role inference when that dependency reaches beyond
        # the available reading prefix.
        visible = {key: value for key, value in grammar.items() if key in {'root', 'head'}
                   and isinstance(value, dict) and value.get('end', reading_end + 1) <= reading_end}
        head_parent = grammar.get('head_parent')
        if ('head' in visible and isinstance(head_parent, dict)
                and head_parent.get('end', reading_end + 1) <= reading_end):
            visible['head_parent'] = head_parent
        if 'head' in visible and 'root' in visible:
            visible.update({key: grammar[key] for key in ('role', 'pos') if key in grammar})
        if visible:
            context['grammar_hint'] = visible
    return context
