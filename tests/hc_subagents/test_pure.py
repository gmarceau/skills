"""Tests for hcs's pure core plus its wait_one loop.

Pure functions (REPORT_RE, parse_reports, unseen_reports, status, classify) get
table tests. wait_one runs against a scripted fake hc: every call pops one
(subcommand, response) pair, and popping from an empty script raises — so a
runaway loop fails the test instead of hanging it. Screen content comes from a
fake hcs.reports, and hcs.time is frozen (sleeps are recorded, never slept).
Fixtures (fresh hcs module per test, isolated STATE_DIR/$HOME) are in conftest.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

REPORT_LINE = "REPORT: done — shipped the parser fix"


# -- fakes ----------------------------------------------------------------

class FakeHc:
    """Stands in for hcs.hc: replays (subcommand, response) pairs in order.

    An unexpected subcommand, or a call once the script is exhausted, raises —
    so a wrong call sequence or a runaway wait_one loop is a test failure, not
    a hang.
    """

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        if not self.script:
            raise AssertionError(f"fake hc out of script, unexpected call {args!r}")
        want, response = self.script.pop(0)
        assert args[0] == want, f"expected a {want} call, got {args!r}"
        return response


class FakeReports:
    """Stands in for hcs.reports (REPORT: lines parsed off one screen read):
    replays a list of screens in order; a read past the end raises."""

    def __init__(self, screens):
        self.screens = list(screens)
        self.calls = []

    def __call__(self, bead):
        self.calls.append(bead)
        if not self.screens:
            raise AssertionError(f"fake reports out of screens for {bead!r}")
        return self.screens.pop(0)


def wait_get(r, t):
    """One scripted hc wait + hc get exchange."""
    return [("wait", r), ("get", t)]


def clock(sleeps):
    """hcs.time with monotonic frozen at 0 (every idle pass would sleep again)
    and a sleep that only records the interval: nothing really sleeps."""
    return SimpleNamespace(monotonic=lambda: 0.0, sleep=sleeps.append)


def stub_loop(monkeypatch, hcs, fake, reader, sleeps):
    """Point wait_one's I/O (hc, reports, time) at the test doubles."""
    monkeypatch.setattr(hcs, "hc", fake)
    monkeypatch.setattr(hcs, "reports", reader)
    monkeypatch.setattr(hcs, "time", clock(sleeps))


# -- REPORT_RE ------------------------------------------------------------

@pytest.mark.parametrize("line,expected", [
    pytest.param(REPORT_LINE, REPORT_LINE, id="plain"),
    pytest.param("⏺ " + REPORT_LINE, REPORT_LINE, id="claude-bullet"),
    pytest.param("┃ " + REPORT_LINE, REPORT_LINE, id="opencode-bar"),
    pytest.param("● " + REPORT_LINE, REPORT_LINE, id="dot"),
    pytest.param("> " + REPORT_LINE, REPORT_LINE, id="quote"),
    pytest.param("  - " + REPORT_LINE, REPORT_LINE, id="md-bullet"),
    pytest.param("  " + REPORT_LINE, REPORT_LINE, id="indented"),
    pytest.param("REPORT: done – x", "REPORT: done – x", id="en-dash"),
    pytest.param("REPORT: done - x", "REPORT: done - x", id="hyphen"),
    pytest.param("REPORT: done -- x", "REPORT: done -- x", id="double-hyphen"),
])
def test_report_re_matches_report_lines(hcs, line, expected):
    """Matches REPORT: done lines behind the screen prefixes, with any dash,
    capturing the whole report line without its prefix."""
    m = hcs.REPORT_RE.match(line)
    assert m is not None
    assert m.group(1) == expected


@pytest.mark.parametrize("line", [
    pytest.param("REPORT: done — <one-line summary>", id="template-placeholder"),
    pytest.param("foo REPORT: done — x", id="not-at-line-start"),
    pytest.param("REPORT: done —x", id="dash-glued-to-summary"),
    pytest.param("REPORT: started — x", id="not-done"),
    pytest.param("REPORT: done — ", id="empty-summary"),
])
def test_report_re_rejects_non_reports(hcs, line):
    """The placeholder, non-line-start REPORT:, missing space/summary, and a
    non-'done' verb never match."""
    assert hcs.REPORT_RE.match(line) is None


@pytest.mark.parametrize("name", ["subagent", "subagent-opencode"])
def test_report_re_matches_no_template_line(hcs, name):
    """Guard: no line in the protocol templates would be consumed as a report."""
    text = Path(hcs.template_src(name)).read_text()
    offending = [ln for ln in text.splitlines() if hcs.REPORT_RE.match(ln)]
    assert offending == []
    assert hcs.parse_reports(text) == []


# -- parse_reports / unseen_reports ----------------------------------------

def test_parse_reports_oldest_first_around_noise(hcs):
    """Reports keep screen order (oldest first), noise lines are dropped, and
    prefixes are stripped."""
    screen = ("thinking out loud\n"
              "⏺ REPORT: done — first thing\n"
              "unrelated chatter\n"
              "┃ REPORT: done — second thing\n")
    assert hcs.parse_reports(screen) == ["REPORT: done — first thing",
                                         "REPORT: done — second thing"]


def test_parse_reports_repeats_identical_text(hcs):
    """Dedup is by seen count, not text: identical reports are all kept."""
    assert hcs.parse_reports(f"{REPORT_LINE}\n{REPORT_LINE}") == [REPORT_LINE, REPORT_LINE]


def test_parse_reports_ignores_placeholder_and_noise(hcs):
    """Empty or placeholder-only screens yield nothing."""
    assert hcs.parse_reports("") == []
    assert hcs.parse_reports("REPORT: done — <one-line summary>\nnothing yet") == []


def test_pure_functions_never_touch_state(hcs, monkeypatch, tmp_path):
    """parse_reports/unseen_reports are pure: no state access, no files left."""
    def boom(bead):
        raise AssertionError(f"state touched for {bead!r}")
    monkeypatch.setattr(hcs, "state_path", boom)
    reps = hcs.parse_reports(f"{REPORT_LINE}\nnoise\nREPORT: done — second")
    assert hcs.unseen_reports(reps, 1) == ["REPORT: done — second"]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("reps,seen,expected", [
    pytest.param([], 0, [], id="empty"),
    pytest.param(["a"], 0, ["a"], id="all-unseen"),
    pytest.param(["a", "b", "c"], 1, ["b", "c"], id="part-seen"),
    pytest.param(["a", "b", "c"], 2, ["c"], id="one-left"),
    pytest.param(["a", "b"], 2, [], id="all-seen"),
    pytest.param(["a"], 3, [], id="seen-past-end"),
])
def test_unseen_reports_slices_after_seen_count(hcs, reps, seen, expected):
    """unseen_reports is reps[seen:]: everything from the seen count on is new."""
    assert hcs.unseen_reports(reps, seen) == expected


def test_unseen_reports_counts_identical_texts_individually(hcs):
    """The count is positional, so a second identical report is still unseen."""
    assert hcs.unseen_reports(["x", "x"], 0) == ["x", "x"]
    assert hcs.unseen_reports(["x", "x"], 1) == ["x"]


# -- status ----------------------------------------------------------------

@pytest.mark.parametrize("get_result,expected", [
    pytest.param({"status": "idle"}, "idle", id="string-status"),
    pytest.param({"status": {"app": "herdr", "state": "busy"}}, "busy", id="nested-status"),
    pytest.param({"status": None}, None, id="none-status"),
    pytest.param({}, None, id="no-status"),
])
def test_status_unwraps_hc_status(hcs, get_result, expected):
    """hc's status is a string for some agents, {'app','state'} for others."""
    assert hcs.status(get_result) == expected


# -- classify ----------------------------------------------------------------

CLASSIFY_CASES = [
    ("not_found-in-wait",
     {"error": {"kind": "not_found", "message": "no such tab"}}, {"state": "live"},
     None, ("closed", None)),
    ("not_found-in-get", {},
     {"error": {"kind": "not_found", "message": "gone"}},
     "REPORT: done — x", ("closed", None)),  # a gone tab's report is discarded
    ("other-error-in-wait",
     {"error": {"kind": "wait-failed", "message": "hc hung up"}}, {"state": "live"},
     None, ("error", "hc hung up")),
    ("other-error-in-get", {},
     {"error": {"kind": "crashed", "message": "terminal vanished"}},
     None, ("error", "terminal vanished")),
    ("error-in-wait-beats-error-in-get",
     {"error": {"kind": "a", "message": "r first"}},
     {"error": {"kind": "not_found", "message": "t second"}},
     None, ("error", "r first")),
    ("live-with-report", {}, {"state": "live"},
     "REPORT: done — shipped it", ("report", "REPORT: done — shipped it")),
    ("live-exit-with-report", {"reason": "exit"}, {"state": "live"},
     "REPORT: done — late report", ("report", "REPORT: done — late report")),
    ("live-exit-no-report", {"reason": "exit"}, {"state": "live"},
     None, ("closed", None)),
    ("live-idle", {}, {"state": "live"}, None, None),
    ("blocked-in-wait-status", {"status": "blocked"}, {"state": "live"}, None, None),
    ("blocked-in-get-status", {}, {"state": "live", "status": {"app": "h", "state": "blocked"}},
     None, None),  # blocked is wait_one's concern, not classify's
    ("finished-with-report", {}, {"state": "finished"},
     "REPORT: done — all green", ("closed", "REPORT: done — all green")),
    ("finished-no-report", {}, {"state": "finished"}, None, ("closed", None)),
    ("missing-state", {}, {}, None, ("error", "unknown terminal state: None")),
    ("unknown-state", {}, {"state": "zombie"}, None,
     ("error", "unknown terminal state: 'zombie'")),
]


@pytest.mark.parametrize("label,r,t,rep,expected", CLASSIFY_CASES)
def test_classify_decides(hcs, label, r, t, rep, expected):
    assert hcs.classify(r, t, rep) == expected


# -- wait_one ---------------------------------------------------------------

@pytest.mark.parametrize("agent", ["claude", "opencode"])
def test_wait_one_returns_newest_report_and_saves_state(hcs, monkeypatch, agent):
    """A new report on a live tab: the newest unseen one is returned, the state
    count moves to len(screen), and the wait timeout follows the agent."""
    hcs.save_state("sk-w.1", "A1", 0, agent)
    fake = FakeHc(wait_get({}, {"address": "A1", "state": "live"}))
    reader = FakeReports([["REPORT: done — fixed the flake"]])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.1") == ("report", "REPORT: done — fixed the flake")
    timeout = hcs.CHECK_IN_BLIND if agent in hcs.READY else hcs.CHECK_IN
    assert fake.calls == [("wait", "sk-w.1", "--timeout", str(timeout)), ("get", "sk-w.1")]
    assert reader.calls == ["sk-w.1"]
    assert hcs.load_state("sk-w.1") == {"address": "A1", "count": 1, "agent": agent}


def test_wait_one_closed_path_saves_state(hcs, monkeypatch):
    """A finished tab with reports on screen: newest unseen report comes back
    attached to 'closed', and the state count is saved (closed path saves too)."""
    hcs.save_state("sk-w.2", "A1", 0, "claude")
    screen = ["REPORT: done — one", "REPORT: done — two", "REPORT: done — three"]
    fake = FakeHc(wait_get({"reason": "exit"}, {"address": "A1", "state": "finished"}))
    reader = FakeReports([screen])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.2") == ("closed", "REPORT: done — three")
    assert hcs.load_state("sk-w.2") == {"address": "A1", "count": 3, "agent": "claude"}
    assert sleeps == []  # decided on the first poll, no idle pass


def test_wait_one_closed_without_report_leaves_state_alone(hcs, monkeypatch):
    """A finished tab with nothing unseen: 'closed' with no detail, and the
    saved count is untouched (nothing was returned)."""
    hcs.save_state("sk-w.3", "A1", 2, "claude")
    fake = FakeHc(wait_get({"reason": "exit"}, {"address": "A1", "state": "finished"}))
    reader = FakeReports([[]])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.3") == ("closed", None)
    assert hcs.load_state("sk-w.3") == {"address": "A1", "count": 2, "agent": "claude"}


def test_wait_one_blocked_notice_printed_once(hcs, monkeypatch, capsys):
    """While a dialog sits in the tab, one stderr notice — detected from either
    status source but never repeated — then the report still gets returned."""
    hcs.save_state("sk-w.4", "A1", 0, "claude")
    blocked = {"address": "A1", "state": "live",
               "status": {"app": "herdr", "state": "blocked"}}
    fake = FakeHc(wait_get({}, blocked)  # blocked in hc get's status
                  + wait_get({"status": "blocked"}, blocked)  # and in hc wait's
                  + wait_get({}, {"address": "A1", "state": "live"}))
    reader = FakeReports([[], [], ["REPORT: done — unstuck"]])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.4") == ("report", "REPORT: done — unstuck")
    err = capsys.readouterr().err
    assert err.count("blocked (a dialog in its tab awaits the user)") == 1
    assert sleeps == [hcs.POLL, hcs.POLL]  # two idle waits recorded, none real


def test_wait_one_does_not_re_return_returned_reports(hcs, monkeypatch):
    """Two unseen reports: the newest is returned once and the state count
    becomes len(screen); a following wait over the same screen keeps waiting
    instead of returning them again (until the tab closes it)."""
    hcs.save_state("sk-w.5", "A1", 0, "claude")
    screen = ["REPORT: done — one", "REPORT: done — two"]
    stub_loop(monkeypatch, hcs,
              FakeHc(wait_get({}, {"address": "A1", "state": "live"})),
              FakeReports([screen]), [])
    assert hcs.wait_one("sk-w.5") == ("report", "REPORT: done — two")
    assert hcs.load_state("sk-w.5")["count"] == 2  # len(reports on screen)

    fake = FakeHc(wait_get({}, {"address": "A1", "state": "live"})
                  + wait_get({"reason": "exit"}, {"address": "A1", "state": "live"}))
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, FakeReports([screen, screen]), sleeps)
    assert hcs.wait_one("sk-w.5") == ("closed", None)
    st = hcs.load_state("sk-w.5")
    assert st["count"] == 2  # still len(screen): nothing re-returned, nothing re-saved
    assert sleeps == [hcs.POLL]  # the second wait really idled once first


def test_wait_one_resets_seen_count_on_address_change(hcs, monkeypatch):
    """A moved/reattached terminal restarts from zero: reports already returned
    at the old address are unseen again. Exactly one wait+get is scripted, so a
    missing reset would keep polling and exhaust the fake."""
    hcs.save_state("sk-w.6", "OLD", 2, "claude")
    fake = FakeHc(wait_get({}, {"address": "NEW", "state": "live"}))
    reader = FakeReports([["REPORT: done — one", "REPORT: done — two"]])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.6") == ("report", "REPORT: done — two")
    assert hcs.load_state("sk-w.6") == {"address": "NEW", "count": 2, "agent": "claude"}


@pytest.mark.parametrize("script,expected", [
    pytest.param(wait_get({"error": {"kind": "not_found", "message": "no such tab"}},
                         {"state": "live"}),
                 ("closed", None), id="wait-not_found"),
    pytest.param(wait_get({}, {"error": {"kind": "crashed", "message": "terminal vanished"}}),
                 ("error", "terminal vanished"), id="get-other-error"),
])
def test_wait_one_short_circuits_before_reading_the_screen(hcs, monkeypatch, script, expected):
    """An hc error on wait/get decides at once; the screen is never read, and
    the saved state is left alone."""
    hcs.save_state("sk-w.7", "A1", 0, "claude")
    reader = FakeReports([])  # any screen read here would exhaust it and explode
    sleeps = []
    stub_loop(monkeypatch, hcs, FakeHc(script), reader, sleeps)
    assert hcs.wait_one("sk-w.7") == expected
    assert reader.calls == []
    assert hcs.load_state("sk-w.7") == {"address": "A1", "count": 0, "agent": "claude"}


def test_wait_one_warns_about_state_without_agent(hcs, monkeypatch, capsys):
    """State without a known agent (old or foreign hcs): one stderr warning and
    default timing, then it still waits normally."""
    hcs.save_state("sk-w.8", "A1", 0)
    fake = FakeHc(wait_get({}, {"address": "A1", "state": "live"}))
    reader = FakeReports([["REPORT: done — latecomer"]])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.8") == ("report", "REPORT: done — latecomer")
    assert "no known agent in its state" in capsys.readouterr().err
    assert fake.calls[0] == ("wait", "sk-w.8", "--timeout", str(hcs.CHECK_IN))
    assert hcs.load_state("sk-w.8") == {"address": "A1", "count": 1, "agent": None}
