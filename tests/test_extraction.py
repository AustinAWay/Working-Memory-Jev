import pytest
from backend.extraction import extract_passage
from backend.errors import AnalysisError


def js_slice(text, start, end):
    return text.encode('utf-16-le')[start * 2:end * 2].decode('utf-16-le')


def test_unicode_repeated_terms_keep_exact_occurrence_identity():
    text = '🧪 The membrane moves water. The membrane stops salt.\nWater moves again.'
    result = extract_passage(text)
    for item in result['segments'] + result['concepts']:
        assert js_slice(text, item['start'], item['end']) == item.get('text', item.get('label'))
    membranes = [x for x in result['concepts'] if 'membrane' in x['label'].lower()]
    assert len(membranes) == 2
    assert membranes[0]['id'] != membranes[1]['id']
    assert membranes[0]['start'] != membranes[1]['start']
    assert membranes[0]['start'] == 3
    assert all(c['origin'] == 'parser' for c in result['concepts'])


def test_grammatical_clauses_but_not_noun_coordination():
    result = extract_passage('The pump moves water, and the valve controls pressure. Salt and sugar dissolve in water.')
    assert len(result['segments']) == 3
    assert result['segments'][0]['text'] == 'The pump moves water,'
    assert result['segments'][1]['text'] == 'and the valve controls pressure.'
    assert result['segments'][2]['text'] == 'Salt and sugar dissolve in water.'
    assert any(c['kind'] == 'relation' and 'controls' in c['label'] for c in result['concepts'])


def test_negation_stays_with_relation():
    result = extract_passage('The valve does not release pressure.')
    assert any(c['kind'] == 'relation' and 'not release' in c['label'] for c in result['concepts'])


def test_every_nonwhitespace_source_character_has_segment_coverage():
    text = 'First heat the rod; then cool the water.\n\nIf ice melts, water flows.'
    result = extract_passage(text)
    covered = set()
    for s in result['segments']:
        covered.update(range(s['start'], s['end']))
    assert all(i in covered for i, c in enumerate(text) if not c.isspace())


@pytest.mark.parametrize('text', ['', ' ' * 9, 'a' * 6001])
def test_explicit_coverage_rejection(text):
    with pytest.raises(AnalysisError):
        extract_passage(text)


def test_dense_passage_keeps_every_candidate_beyond_one_hundred():
    text = 'The teacher compares ' + ', '.join(f'component {i}' for i in range(110)) + '.'
    result = extract_passage(text)
    assert len(result['concepts']) > 100
    # Preserve the numeric identifiers as part of the named source occurrences;
    # a long list cannot silently discard values or candidates beyond 100.
    occurrences = [c for c in result['concepts'] if c['label'].startswith('component ')]
    assert len(occurrences) == 110
    assert [c['label'] for c in occurrences] == [f'component {i}' for i in range(110)]
    assert [c['start'] for c in occurrences] == [text.index(f'component {i},' if i < 109 else f'component {i}.') for i in range(110)]
    assert len({c['id'] for c in result['concepts']}) == len(result['concepts'])
    for candidate in result['concepts']:
        assert js_slice(text, candidate['start'], candidate['end']) == candidate['label']


def test_long_passage_keeps_all_sentences_clauses_and_source_occurrences():
    sentence = '🧪 The pump moves water, and the valve controls pressure.'
    text = '\n'.join([sentence] * 30)
    result = extract_passage(text)
    assert len(result['sentences']) == 30
    assert len(result['segments']) == 60
    assert len(result['concepts']) > 100
    assert ''.join(''.join(s['text'].split()) for s in result['segments']) == ''.join(text.split())
    assert [s['index'] for s in result['sentences']] == list(range(30))
    assert result['sentences'][-1]['segment_ids'] == ['s59', 's60']
    for item in result['sentences'] + result['segments'] + result['concepts']:
        assert js_slice(text, item['start'], item['end']) == item.get('text', item.get('label'))


def test_near_character_limit_preserves_the_end_of_the_passage():
    unit = 'The pump moves water, and the valve controls pressure. '
    text = unit * (5950 // len(unit)) + 'Finally, close the valve.'
    assert 5900 < len(text) <= 6000
    result = extract_passage(text)
    assert result['sentences'][-1]['text'] == 'Finally, close the valve.'
    assert result['segments'][-1]['end'] == len(text)
    assert ''.join(''.join(s['text'].split()) for s in result['segments']) == ''.join(text.split())


def test_non_latin_and_symbol_content_warn_about_coverage():
    for text in ('水进入细胞。细胞通过渗透作用吸收水分。', 'Compute x = y ** 2 + z / 3; then return x.'):
        result = extract_passage(text)
        assert any('coverage' in w.lower() or 'notation' in w.lower() or 'english' in w.lower() for w in result['warnings'])


def test_sentence_group_contains_multiple_original_clauses():
    first = 'The pump moves water, and the valve controls pressure.'
    text = first + ' Salt and sugar dissolve in water.'
    result = extract_passage(text)
    assert len(result['sentences']) == 2
    assert result['sentences'][0] == {
        'id': 'sentence-1', 'index': 0, 'text': first, 'start': 0, 'end': len(first),
        'segment_ids': ['s1', 's2'],
    }
    assert result['sentences'][1]['segment_ids'] == ['s3']
    assert [segment['sentence_id'] for segment in result['segments']] == ['sentence-1', 'sentence-1', 'sentence-2']


def test_unicode_repeated_sentences_have_exact_distinct_bidirectional_links():
    sentence = '🧪 The pump moves water, and the valve controls pressure.'
    text = '\n  ' + sentence + '\n\n' + sentence + '  '
    result = extract_passage(text)
    assert len(result['sentences']) == 2
    assert [item['id'] for item in result['sentences']] == ['sentence-1', 'sentence-2']
    assert result['sentences'][0]['start'] != result['sentences'][1]['start']
    segments = {item['id']: item for item in result['segments']}
    all_segment_ids = []
    for item in result['sentences']:
        assert item['text'] == sentence
        assert js_slice(text, item['start'], item['end']) == sentence
        assert len(item['segment_ids']) == 2
        all_segment_ids.extend(item['segment_ids'])
        for segment_id in item['segment_ids']:
            segment = segments[segment_id]
            assert segment['sentence_id'] == item['id']
            assert item['start'] <= segment['start'] < segment['end'] <= item['end']
    assert all_segment_ids == list(segments)


def test_extraction_coverage_notes_exclude_baseline_and_include_substantive_limits():
    ordinary = extract_passage('Water flows downhill.')
    assert ordinary['coverage_notes'] == []
    assert ordinary['warnings']
    unsupported = extract_passage('Compute x = y ** 2 + z / 3.')
    assert any('Mathematical notation' in note for note in unsupported['coverage_notes'])
    assert all(note in unsupported['warnings'] for note in unsupported['coverage_notes'])


def test_fronted_condition_and_outcome_are_distinct_reading_steps():
    result = extract_passage('If pressure is equal on both sides, water moves toward the salt.')
    assert [step['text'] for step in result['segments']] == [
        'If pressure is equal on both sides,', 'water moves toward the salt.']
    assert result['sentences'][0]['segment_ids'] == ['s1', 's2']
    assert not result['coverage_notes']


def test_relative_and_coordinated_actions_have_source_faithful_reading_steps():
    text = '🧪 Water crosses a membrane that lets water through but blocks salt.'
    result = extract_passage(text)
    assert len(result['segments']) >= 2
    assert result['segments'][0]['text'] == '🧪 Water crosses a membrane'
    assert any(step['text'].startswith('that lets') for step in result['segments'])
    assert ''.join(''.join(s['text'].split()) for s in result['segments']) == ''.join(text.split())
    for item in result['segments'] + result['concepts']:
        assert js_slice(text, item['start'], item['end']) == item.get('text', item.get('label'))
    assert not result['coverage_notes']


def test_coordinated_actions_split_without_splitting_coordinated_nouns():
    result = extract_passage('Maya opened her bag and took out a book. Salt and sugar dissolve in water.')
    assert [step['text'] for step in result['segments']] == [
        'Maya opened her bag', 'and took out a book.', 'Salt and sugar dissolve in water.']
    assert not result['coverage_notes']


def test_short_noun_subject_and_relative_description_do_not_drop_candidates():
    text = 'The book that Maya borrowed from Lee fell off the table.'
    result = extract_passage(text)
    assert result['segments'][0]['text'].startswith('The book that Maya')
    assert result['segments'][-1]['text'] == 'fell off the table.'
    assert not result['coverage_notes']
    assert all(any(s['start'] <= c['start'] < c['end'] <= s['end'] for s in result['segments']) for c in result['concepts'])


@pytest.mark.parametrize(('text', 'phrase'), [
    ('Water contains dissolved particles.', 'dissolved particles'),
    ('The dissolved salt is present in water.', 'The dissolved salt'),
    ('🧪 Water moves toward the side with more dissolved particles.', 'more dissolved particles'),
])
def test_attributive_participle_stays_inside_its_complete_noun_phrase(text, phrase):
    result = extract_passage(text)
    nominal = next(c for c in result['concepts'] if c['label'] == phrase)
    assert nominal['kind'] == 'concept'
    assert not any(c['kind'] == 'relation' and c['label'] == 'dissolved' for c in result['concepts'])
    assert not result['coverage_notes']
    for candidate in result['concepts']:
        assert js_slice(text, candidate['start'], candidate['end']) == candidate['label']


@pytest.mark.parametrize('text', [
    'Water dissolved the salt.',
    'The salt that dissolved in water is gone.',
    'The particles dissolved in water move through a membrane.',
])
def test_real_dissolution_predicates_are_not_removed_with_attributive_duplicates(text):
    result = extract_passage(text)
    assert any(c['kind'] == 'relation' and c['label'] == 'dissolved' for c in result['concepts'])
    assert not result['coverage_notes']
def test_standalone_attributes_and_binding_values_remain_available_as_source_evidence():
    passage = 'Match red with left and blue with right. Water is cold.'
    result = extract_passage(passage)
    labels = {item['label'] for item in result['concepts']}
    assert {'red', 'left', 'blue', 'right', 'cold'} <= labels
    for item in result['concepts']:
        assert passage.encode('utf-16-le')[item['start'] * 2:item['end'] * 2].decode('utf-16-le') == item['label']


def test_measurement_values_and_conditional_states_are_not_lost():
    result = extract_passage('The rod is 8 cm long. If the light is on, open the gate.')
    labels = {item['label'] for item in result['concepts']}
    assert {'8 cm', 'long', 'on'} <= labels
    assert '8' not in labels and 'cm' not in labels


def test_attribute_already_in_nominal_phrase_is_not_duplicated():
    result = extract_passage('The red bag holds three small cups.')
    labels = {item['label'] for item in result['concepts']}
    assert 'The red bag' in labels and 'three small cups' in labels
    assert not {'red', 'three', 'small'} & labels


def test_postnominal_numeric_identifiers_stay_with_their_named_entity():
    result = extract_passage('Compare component 0, component 1, component 2.')
    labels = {item['label'] for item in result['concepts']}
    assert {'component 0', 'component 1', 'component 2'} <= labels
    assert not {'component', '0', '1', '2'} & labels


@pytest.mark.parametrize(('text', 'expected'), [
    ('x is 3, y is 5, add them.', {'x', 'y', '3', '5', 'them'}),
    ('Let x be 4 and y be 6.', {'x', 'y', '4', '6'}),
    ('Set a to 3. Then b is 9.', {'a', 'b', '3', '9'}),
])
def test_single_letter_variables_bound_by_a_copula_or_assignment_are_candidates(text, expected):
    result = extract_passage(text)
    labels = {item['label'] for item in result['concepts'] if item['kind'] == 'concept'}
    assert expected <= labels
    for item in result['concepts']:
        assert js_slice(text, item['start'], item['end']) == item['label']


def test_articles_and_ordinary_letters_are_not_variables():
    result = extract_passage('A cup is on a mat. I am ready. Plan B is set.')
    labels = {item['label'] for item in result['concepts']}
    assert {'A cup', 'a mat', 'I', 'Plan B'} <= labels
    assert not {'A', 'a', 'B'} & labels
