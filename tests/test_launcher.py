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
