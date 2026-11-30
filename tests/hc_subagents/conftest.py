"""Fixtures for testing the extensionless ``hcs`` script (skills/hc-subagents/hcs).

The script has no ``.py`` suffix, so it can't be imported the normal way;
``SourceFileLoader`` executes it as a fresh module per test instead. An
autouse fixture then points the module's ``STATE_DIR`` and ``$HOME`` at
temporary directories, so tests never read or write the real ``~/.cache/hcs``.
"""

import importlib.util
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HCS_PATH = REPO / "skills" / "hc-subagents" / "hcs"


@pytest.fixture
def hcs():
    """A freshly executed hcs module per test, named 'hcs' so main() doesn't run."""
    loader = SourceFileLoader("hcs", str(HCS_PATH))
    spec = importlib.util.spec_from_loader("hcs", loader)
    module = importlib.util.module_from_spec(spec)
    cached = sys.dont_write_bytecode  # don't drop __pycache__/ beside the script
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = cached
    return module


@pytest.fixture(autouse=True)
def isolated_state(hcs, monkeypatch, tmp_path):
    """Isolate hcs from real state: STATE_DIR and $HOME both live under tmp_path."""
    monkeypatch.setattr(hcs, "STATE_DIR", tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
