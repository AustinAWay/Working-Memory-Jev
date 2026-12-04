"""Keep the macOS launcher tied to the environment installed for its checkout."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest


def executable(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('#!/bin/sh\n' + content)
    path.chmod(0o755)


@pytest.mark.skipif(shutil.which('zsh') is None, reason='macOS launcher requires zsh')
@pytest.mark.parametrize('installed', [False, True], ids=['needs-setup', 'already-installed'])
def test_start_uses_its_own_environment(tmp_path, installed):
    app = tmp_path / 'apps' / 'passage'
    app.mkdir(parents=True)
    script = app / 'Start.command'
    shutil.copyfile(Path(__file__).resolve().parents[1] / 'Start.command', script)
    python_script = 'echo "local $*" >> "$PASSAGE_TEST_LOG"\n'
    if installed:
        executable(app / '.venv' / 'bin' / 'python', python_script)
    executable(tmp_path / 'work' / 'passage-venv' / 'bin' / 'python',
               'echo "external $*" >> "$PASSAGE_TEST_LOG"\n')
    executable(app / 'Setup.command',
               'echo setup >> "$PASSAGE_TEST_LOG"\nmkdir -p .venv/bin\n'
               "cat > .venv/bin/python <<'PYTHON'\n#!/bin/sh\n" + python_script +
               'PYTHON\nchmod +x .venv/bin/python\n')
    log = tmp_path / 'commands.txt'
    subprocess.run([shutil.which('zsh'), str(script)], check=True, capture_output=True,
                   env={**os.environ, 'PASSAGE_TEST_LOG': str(log)})
    assert log.read_text().splitlines() == (['local run.py'] if installed else ['setup', 'local run.py'])
