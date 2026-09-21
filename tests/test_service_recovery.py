"""The real HTTP route and analysis pipeline survive a contradictory provider choice."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import analysis, server
from backend.jev import JevClient, MODEL


@pytest.mark.parametrize(('family', 'persistent'), [('memory', True), ('memory', False), ('coordination', True)])
def test_http_analysis_keeps_valid_results_when_one_provider_decision_conflicts(monkeypatch, family, persistent):
    attempts = 0
    damaged_key = None

    def provider(request):
        nonlocal attempts, damaged_key
        body = json.loads(request.content)
        answers = {}
        for key, question in body['questions'].items():
            options = question['criteria']
            choice = ('separate' if key.startswith(('memory_', 'relational_')) else 'ordinary' if key.startswith('coordination_')
                      else 'known' if key.startswith('familiarity_') else 'confirmed' if 'confirmed' in options else 'none')
            answers[key] = {'type': 'choice', 'choice': choice, 'confidence': 1.0,
                            'probabilities': {option: float(option == choice) for option in options}}
        if body['state']['current_clause'] == 'Fold the paper.':
            if damaged_key is None:
                damaged_key = next((key for key in answers if key.startswith(family + '_')), None)
            if damaged_key in answers:
                attempts += 1
                if persistent or attempts == 1:
                    # The selected answer contradicts its otherwise valid distribution.
                    answers[damaged_key]['choice'] = 'background'
        return httpx.Response(200, json={'model': MODEL, 'answers': answers,
                                        'usage': {'input_tokens': 100, 'output_tokens': 10}})

    monkeypatch.setattr(server, 'get_api_key', lambda: 'unit-test-key')
    # One sample per batch keeps the two-attempt accounting this test describes.
    monkeypatch.setattr(analysis, 'JevClient', lambda key: JevClient(key, transport=httpx.MockTransport(provider), samples=1))
    with TestClient(server.app, base_url='http://127.0.0.1') as client:
        response = client.post('/api/analyze', json={
            'passage': 'Fold the paper. Close the door.', 'goal': 'Follow the instructions.',
            'known_concepts': 'paper, doors, folding and closing', 'reading_grade': 6,
            'presentation': 'visible', 'capacity': 4,
        })
    assert response.status_code == 200, response.json()
    result = response.json()
    first, second = result['segments']
    assert first['text'] == 'Fold the paper.'
    assert second['text'] == 'Close the door.'
    assert attempts == 2
    assert result['usage']['invalid_response_retries'] == 1
    assert result['meta']['unavailable_decision_count'] == int(persistent)
    assert first['judgments'][damaged_key]['type'] == ('unavailable' if persistent else 'choice')
    assert first['memory']['assessable'] is (not persistent or family != 'memory')
    assert second['memory']['assessable'] is True
    assert result['usage']['input_tokens'] == 100 * result['usage']['request_count']
    assert result['usage']['estimated_cost_usd'] is not None
