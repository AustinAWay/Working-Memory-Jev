"""Expose source-grounded reading checkpoints without inventing word timing.

One trace describes the complete current reading step, not millisecond occupancy
or a new slot for every word. Transitions compare the same source occurrence IDs;
neither matching labels nor a missing bounded-pool decision implies retention or
release. The frontend may render a different educator-edited grouping.
"""

VERSION = 'reading-trace-v1'


def attach_reading_traces(segments, concepts):
    lookup = {item['id']: item for item in concepts}
    previous = None
    for segment in segments:
        memory = segment['memory']
        relational = segment.get('relational_memory', {})
        assessable = memory['assessable'] and relational.get('assessable', True)
        decisions = {item['concept_id']: item for item in memory['decisions']}
        units = segment['suggested_units']
        membership = {cid: unit['id'] for unit in units for cid in unit['concept_ids']}
        previous_ids = [cid for unit in previous['suggested_units'] for cid in unit['concept_ids']] if previous else []
        assessable_transition = bool(previous and previous['reading_trace']['assessable'] and assessable)
        groups = [
            {'unit_id': unit['id'], 'concept_ids': list(unit['concept_ids']),
             'current_source_ids': [cid for cid in unit['concept_ids'] if lookup[cid]['segment_id'] == segment['id']],
             'prior_source_ids': [cid for cid in unit['concept_ids'] if lookup[cid]['segment_id'] != segment['id']]}
            for unit in units
        ]
        # Grouping choices and matching labels never establish word relations.
        connections = [{**edge, 'kind': 'prior' if any(lookup[edge[key]]['segment_id'] != segment['id']
            for key in ('from_concept_id', 'to_concept_id')) else 'grouping'}
            for edge in segment.get('semantic_connections', {}).get('connections', [])]
        unavailable = [cid for cid in decisions if segment['judgments'].get(f'memory_{cid}', {}).get('type') == 'unavailable']
        released = [cid for cid in previous_ids if assessable_transition
                    and cid in decisions and decisions[cid]['role'] == 'background'
                    and segment['judgments'].get(f'memory_{cid}', {}).get('type') == 'choice']
        segment['reading_trace'] = {
            'version': VERSION, 'timing': 'estimated-step',
            'start': segment['start'], 'end': segment['end'],
            'assessable': assessable, 'uncertain': memory['uncertain'] or relational.get('uncertain', False),
            'groups': groups, 'connections': connections,
            'previous_segment_id': previous['id'] if previous else None,
            'carried_concept_ids': [cid for cid in previous_ids if assessable_transition and cid in membership],
            'released_concept_ids': released,
            'no_longer_assessed_concept_ids': [cid for cid in previous_ids if cid not in decisions],
            'unavailable_concept_ids': unavailable,
        }
        if 'relational_memory' in segment:
            segment['reading_trace']['relational_groups'] = [
                {'unit_id': unit['id'], 'evidence_concept_ids': list(unit['evidence_concept_ids']),
                 'proposal_ids': list(unit['proposal_ids']), 'connection_keys': list(unit['connection_keys'])}
                for unit in relational['units']
            ]
        previous = segment
