"""Fixtures for testing the extensionless ``hc`` shim (skills/eca-herdr/hc).

Same pattern as hc_subagents: the script has no ``.py`` suffix, so a
``SourceFileLoader`` executes it as a fresh module per test. The autouse
``isolated_home`` fixture points ``$HOME`` at a temporary directory and the
``shim`` fixture depends on it, because the script expands ``~`` paths into
module constants at import time; they must resolve under the tmp home, never
the real one.
"""

import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SHIM_PATH = REPO / "skills" / "eca-herdr" / "hc"


@pytest.fixture
def shim(isolated_home):
    """A freshly executed shim module per test, named 'hc'."""
    loader = SourceFileLoader("hc", str(SHIM_PATH))
    spec = importlib.util.spec_from_loader("hc", loader)
    module = importlib.util.module_from_spec(spec)
    cached = sys.dont_write_bytecode  # don't drop __pycache__/ beside the script
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = cached
    return module


@pytest.fixture(autouse=True)
def isolated_home(monkeypatch, tmp_path):
    """Isolate the shim from the real home: $HOME is tmp_path."""
    monkeypatch.setenv("HOME", str(tmp_path))


@pytest.fixture
def no_exec(monkeypatch):
    """Any passthrough attempt must be loud, never a real os.execv: that
    would replace the pytest process with the real hc."""
    def forbidden(path, argv):
        raise AssertionError(f"passthrough exec attempted: {argv}")
    monkeypatch.setattr("os.execv", forbidden)


class StrictEca:
    """Stands in for the shim's eca_call (the emacsclient boundary): answers
    only the eca-herdr functions it was given results for, records every
    call, and fails on any other, so a test can't pass while the shim calls
    the wrong elisp entry point."""

    def __init__(self, **results):  # eca_herdr_status=... for eca-herdr-status
        self.results = {fn.replace("_", "-"): result
                        for fn, result in results.items()}
        self.calls = []

    def __call__(self, fn, args, as_json):
        self.calls.append((fn, args))
        if fn not in self.results:
            raise AssertionError(f"unexpected elisp call {fn}{args}")
        result = self.results[fn]
        return result(args) if callable(result) else result


@pytest.fixture
def fake_eca(shim, monkeypatch):
    """install(**results) puts a StrictEca in place of eca_call."""
    def install(**results):
        fake = StrictEca(**results)
        monkeypatch.setattr(shim, "eca_call", fake)
        return fake
    return install


@pytest.fixture
def registry_entry(shim):
    """A live terminal 'w1' in the registry, in the shape eca-herdr.el's
    json-encode writes (test_registry_contract checks it against the real
    elisp): hyphenated keys, and no name — the terminals key is the name."""
    entry = {
        "chat-id": "7",
        "buffer": "*eca-chat[sk]:1:7*",
        "template": "subagent-eca",
        "title": "w1: do the thing",
        "cwd": "/tmp/repo",
        "state": "live",
        "turns-expected": 1,
        "turns-done": 0,
        "created-ms": 1,
        "finished-ms": None,
    }
    shim.os.makedirs(shim.CACHE_DIR, exist_ok=True)
    with open(shim.REGISTRY, "w") as f:
        json.dump({"version": 1, "terminals": {"w1": entry}}, f)
    return shim.resolve("w1")
