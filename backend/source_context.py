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
