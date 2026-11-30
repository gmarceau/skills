"""Smoke tests: hcs executes as a module and exposes its core globals."""

import os
import re


def test_module_loads_as_hcs(hcs):
    """The script executes as a module named 'hcs' (its __main__ guard stays inert)."""
    assert hcs.__name__ == "hcs"


def test_report_re_exists(hcs):
    """REPORT_RE is the compiled pattern that recognizes 'REPORT: done — ...' lines."""
    assert isinstance(hcs.REPORT_RE, re.Pattern)


def test_state_is_isolated(hcs, tmp_path):
    """STATE_DIR is patched to the test's tmp dir and HOME to a tmp home."""
    assert hcs.STATE_DIR == tmp_path
    assert os.environ["HOME"] == str(tmp_path)
