import io
import json

import pytest

import run


@pytest.mark.parametrize('body, expected', [
    ({'app': 'passage'}, True),
    ({'app': 'another service'}, False),
    ([], False),
    (None, False),
])
def test_launcher_recognizes_only_a_passage_health_response(monkeypatch, body, expected):
    def health_response(*args, **kwargs):
        return io.BytesIO(json.dumps(body).encode('utf-8'))

    monkeypatch.setattr(run.urllib.request, 'urlopen', health_response)
    assert run.already_running() is expected


@pytest.mark.parametrize('body', [b'not JSON', b'\xff', b'[' * 10000 + b'0' + b']' * 10000],
                         ids=['invalid-json', 'invalid-encoding', 'excessive-nesting'])
def test_unreadable_health_response_does_not_crash_launcher(monkeypatch, body):
    monkeypatch.setattr(run.urllib.request, 'urlopen', lambda *args, **kwargs: io.BytesIO(body))
    assert run.already_running() is False
