"""Tests for hcs's pure core plus its wait_one loop.

Pure functions (REPORT_RE, parse_reports, unseen_reports, status, classify) get
table tests. wait_one runs against a scripted fake hc: every call pops one
(subcommand, response) pair, and popping from an empty script raises — so a
runaway loop fails the test instead of hanging it. Screen content comes from a
fake hcs.reports, and hcs.time is frozen (sleeps are recorded, never slept).
Fixtures (fresh hcs module per test, isolated $HOME) are in conftest.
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


def test_pure_functions_never_call_hc(hcs, monkeypatch, tmp_path):
    """parse_reports/unseen_reports are pure: no hc calls, no files left."""
    def boom(*args):
        raise AssertionError(f"hc called with {args!r}")
    monkeypatch.setattr(hcs, "hc", boom)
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
    # sk-05d: hc wait can say 'exit' right after launch while the tab is live
    ("live-exit-no-report-keeps-waiting", {"reason": "exit"}, {"state": "live"},
     None, None),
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


# -- blind / seen ------------------------------------------------------------

@pytest.mark.parametrize("t,expected", [
    pytest.param({"template": "subagent-opencode"}, True, id="opencode"),
    pytest.param({"template": "subagent"}, False, id="claude"),
    pytest.param({"template": None}, False, id="no-template"),
    pytest.param({}, False, id="error-or-missing"),
])
def test_blind_follows_template(hcs, t, expected):
    """Only tabs from a READY agent's template get the faster check-in."""
    assert hcs.blind(t) is expected


@pytest.mark.parametrize("t,expected", [
    pytest.param({"labels": {"hcs.seen": "3"}}, 3, id="label"),
    pytest.param({"labels": {"herdr.tab": "x"}}, 0, id="other-labels"),
    pytest.param({"labels": None}, 0, id="null-labels"),
    pytest.param({}, 0, id="no-labels"),
])
def test_seen_reads_label(hcs, t, expected):
    """hc returns label values as strings; no label means nothing seen."""
    assert hcs.seen(t) == expected


# -- wait_one ---------------------------------------------------------------

def tab(state="live", seen=None, template="subagent", **extra):
    """hc get's JSON for a hcs tab: its state, template and hcs.seen label."""
    labels = {} if seen is None else {"hcs.seen": str(seen)}
    return {"state": state, "template": template, "labels": labels, **extra}


def first_get(t=None):
    """wait_one's opening hc get (for the check-in timing)."""
    return [("get", tab() if t is None else t)]


@pytest.mark.parametrize("template", ["subagent", "subagent-opencode"])
def test_wait_one_returns_newest_report_and_its_seen_count(hcs, monkeypatch, template):
    """A new report on a live tab: the newest unseen one is returned, the tab's
    seen count to label is len(screen), and the timeout follows the template."""
    fake = FakeHc(first_get(tab(template=template))
                  + wait_get({}, tab(template=template)))
    reader = FakeReports([["REPORT: done — fixed the flake"]])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.1") == ("report", "REPORT: done — fixed the flake", 1)
    timeout = hcs.CHECK_IN_BLIND if template == "subagent-opencode" else hcs.CHECK_IN
    assert fake.calls == [("get", "sk-w.1"), ("wait", "sk-w.1", "--timeout", str(timeout)),
                          ("get", "sk-w.1")]  # never labels: wait does, once the line is out
    assert reader.calls == ["sk-w.1"]


def test_wait_one_closed_path_counts_seen(hcs, monkeypatch):
    """A finished tab with reports on screen: the newest unseen report comes
    back attached to 'closed', with all of them to label seen."""
    screen = ["REPORT: done — one", "REPORT: done — two", "REPORT: done — three"]
    fake = FakeHc(first_get() + wait_get({"reason": "exit"}, tab("finished")))
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, FakeReports([screen]), sleeps)
    assert hcs.wait_one("sk-w.2") == ("closed", "REPORT: done — three", 3)
    assert sleeps == []  # decided on the first poll, no idle pass


def test_wait_one_closed_without_report_leaves_label_alone(hcs, monkeypatch):
    """A finished tab with nothing unseen: 'closed' with no detail and
    nothing to label."""
    fake = FakeHc(first_get() + wait_get({"reason": "exit"}, tab("finished", seen=2)))
    stub_loop(monkeypatch, hcs, fake,
              FakeReports([["REPORT: done — a", "REPORT: done — b"]]), [])
    assert hcs.wait_one("sk-w.3") == ("closed", None, None)


def test_wait_one_blocked_notice_printed_once(hcs, monkeypatch, capsys):
    """While a dialog sits in the tab, one stderr notice — detected from either
    status source but never repeated — then the report still gets returned."""
    blocked = tab(status={"app": "herdr", "state": "blocked"})
    fake = FakeHc(first_get()
                  + wait_get({}, blocked)  # blocked in hc get's status
                  + wait_get({"status": "blocked"}, blocked)  # and in hc wait's
                  + wait_get({}, tab()))
    reader = FakeReports([[], [], ["REPORT: done — unstuck"]])
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, reader, sleeps)
    assert hcs.wait_one("sk-w.4") == ("report", "REPORT: done — unstuck", 1)
    err = capsys.readouterr().err
    assert err.count("blocked (a dialog in its tab awaits the user)") == 1
    assert sleeps == [hcs.POLL, hcs.POLL]  # two idle waits recorded, none real


def test_wait_one_skips_reports_labelled_seen(hcs, monkeypatch):
    """With hcs.seen=2 and the same two reports on screen, wait_one keeps
    waiting instead of returning them again, then returns the third."""
    two = ["REPORT: done — one", "REPORT: done — two"]
    fake = FakeHc(first_get() + wait_get({}, tab(seen=2)) + wait_get({}, tab(seen=2)))
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, FakeReports([two, two + ["REPORT: done — three"]]),
              sleeps)
    assert hcs.wait_one("sk-w.5") == ("report", "REPORT: done — three", 3)
    assert sleeps == [hcs.POLL]  # it really idled once first


def test_wait_one_live_exit_keeps_waiting(hcs, monkeypatch):
    """sk-05d: hc wait saying 'exit' while hc get says live is not a closed
    tab; wait_one idles and returns the child's later report."""
    fake = FakeHc(first_get() + wait_get({"reason": "exit"}, tab())
                  + wait_get({}, tab()))
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, FakeReports([[], ["REPORT: done — still here"]]),
              sleeps)
    assert hcs.wait_one("sk-w.9") == ("report", "REPORT: done — still here", 1)
    assert sleeps == [hcs.POLL]


@pytest.mark.parametrize("script,screens,expected", [
    pytest.param(wait_get({}, tab())
                 + wait_get({"error": {"kind": "not_found", "message": "no such tab"}},
                            {"state": "live"}),
                 [[]], ("closed", None, None), id="seen-tab-then-wait-not_found"),
    pytest.param(wait_get({}, {"error": {"kind": "crashed", "message": "terminal vanished"}}),
                 [], ("error", "terminal vanished", None), id="get-other-error"),
])
def test_wait_one_short_circuits_before_reading_the_screen(hcs, monkeypatch, script, screens,
                                                           expected):
    """An hc error on wait/get decides at once — any kind but not_found, or
    not_found once the tab has been seen; that pass reads no screen."""
    reader = FakeReports(screens)  # one read too many would exhaust it and explode
    stub_loop(monkeypatch, hcs, FakeHc(first_get() + script), reader, [])
    assert hcs.wait_one("sk-w.7") == expected
    assert reader.screens == []


def test_wait_one_never_seen_tab_closes_after_grace(hcs, monkeypatch, capsys):
    """A tab hc never found gets GRACE seconds, re-checked every GRACE_RETRY,
    with one stderr note, before it counts as closed; default timing."""
    gone = {"error": {"kind": "not_found", "message": "no terminal"}}
    fake = FakeHc(first_get(gone) + wait_get(gone, gone) * 3)
    sleeps = []
    stub_loop(monkeypatch, hcs, fake, FakeReports([]), sleeps)
    ticks = iter([0.0, 0.0, 1.0, 2.0, 2.0, hcs.GRACE + 2.0])  # pass starts + grace checks
    hcs.time.monotonic = lambda: next(ticks)
    assert hcs.wait_one("sk-w.8") == ("closed", None, None)
    assert fake.calls[1] == ("wait", "sk-w.8", "--timeout", str(hcs.CHECK_IN))
    assert sleeps == [hcs.GRACE_RETRY, hcs.GRACE_RETRY]
    assert capsys.readouterr().err.count("no tab yet") == 1


# -- parse_reports: hard-wrapped summaries (sk-hsp) -------------------------

@pytest.mark.parametrize("screen,expected", [
    pytest.param("  REPORT: done — fixed the\n  parser flake\n\n❯ ",
                 ["REPORT: done — fixed the parser flake"], id="indented"),
    pytest.param("⏺ REPORT: done — fixed the\n  parser flake\n", 
                 ["REPORT: done — fixed the parser flake"], id="claude-bullet"),
    pytest.param("┃ REPORT: done — fixed the\n┃ parser flake\n┃\n",
                 ["REPORT: done — fixed the parser flake"], id="opencode-bar"),
    pytest.param("  REPORT: done — one\n\n  later text\n",
                 ["REPORT: done — one"], id="blank-line-ends-it"),
    pytest.param("⏺ REPORT: done — one\n⏺ next message\n  ⎿  tool output\n",
                 ["REPORT: done — one"], id="next-block-ends-it"),
    pytest.param("  REPORT: done — one\n  REPORT: done — two\n",
                 ["REPORT: done — one", "REPORT: done — two"], id="report-never-continues"),
    pytest.param("  REPORT: done — one\n    code block\n",
                 ["REPORT: done — one"], id="deeper-indent-ends-it"),
    pytest.param("REPORT: done — bare\nnext line\n",
                 ["REPORT: done — bare"], id="bare-never-joins"),
])
def test_parse_reports_joins_wrapped_summary(hcs, screen, expected):
    assert hcs.parse_reports(screen) == expected
