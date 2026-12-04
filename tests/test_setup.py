"""Exercise the macOS setup script with dependency commands replaced locally."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest


@pytest.mark.skipif(shutil.which('zsh') is None, reason='macOS launcher requires zsh')
@pytest.mark.parametrize('built', [False, True], ids=['fresh-install', 'existing-build'])
def test_setup_builds_the_current_checkout(tmp_path, built):
    script = tmp_path / 'Setup.command'
    shutil.copyfile(Path(__file__).resolve().parents[1] / 'Setup.command', script)
    python = tmp_path / '.venv' / 'bin' / 'python'
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\nexit 0\n')
    python.chmod(0o755)
    web = tmp_path / 'web'
    web.mkdir()
    if built:
        (web / 'dist').mkdir()
        (web / 'dist' / 'index.html').write_text('old build')
    log = tmp_path / 'commands.txt'
    subprocess.run([
        shutil.which('zsh'), '-c',
        'uv() { print -r -- "uv $*" >> "$PASSAGE_TEST_LOG"; }; '
        'npm() { print -r -- "npm $*" >> "$PASSAGE_TEST_LOG"; }; source "$0"',
        str(script),
    ], env={**os.environ, 'PASSAGE_TEST_LOG': str(log)}, check=True, capture_output=True, text=True)
    commands = log.read_text().splitlines()
    assert commands[-2:] == ['npm ci', 'npm run build']
