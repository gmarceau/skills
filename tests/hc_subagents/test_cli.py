"""CLI tests for the extensionless hcs script (bead sk-gyv.8, findings T5+T6).

Scope: ``main``/argparse dispatch plus the ``launch``, ``deliver``, ``wait``
and ``finish`` branches. The ``hcs`` fixture loads a fresh module per test and
the autouse fixture points STATE_DIR and HOME at tmp_path. Tests never spawn
the real ``hc`` binary: they monkeypatch module attributes (hcs.hc,
hcs.hc_read, hcs.deliver, hcs.ensure_template, hcs.space, hcs.wait_one) with
recording stubs. hc error JSON always has the shape
``{'error': {'kind': ..., 'message': ...}}``; argparse errors exit with code 2.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest


class FakeHC:
    """Stand-in for the module's ``hc``: the real binary is never run.

    Build with either a sequence of JSON replies, popped once per call in
    order, or a mapping from the first arg (hc's command, e.g. ``'kill'``) to
    that command's JSON reply; commands absent from a mapping reply ``{}``.
    Every call is recorded as the ``(*args)`` tuple it received.
    """

    def __init__(self, replies=()):
        self.calls = []
        self._fifo = None if isinstance(replies, dict) else list(replies)
        self._by_cmd = replies if isinstance(replies, dict) else None

    def __call__(self, *args):
        self.calls.append(args)
        if self._fifo is not None:
            return self._fifo.pop(0)
        return self._by_cmd.get(args[0], {})


def state_file(hcs, tmp_path, bead, agent="claude"):
    """Create hcs's on-disk state file for bead and return its path."""
    path = Path(hcs.state_path(bead))
    path.write_text(json.dumps({"address": "a0", "count": 1, "agent": agent}))
    return path


def run_launch(hcs, monkeypatch, capsys, *, agent, replies, beads=("bd-1",),
               cwd="/tmp/proj", space=None, deliver_result=None):
    """Run hcs.launch with every hc touchpoint stubbed.

    Returns (FakeHC, templates, delivered, out): hc's recorded calls, the
    names passed to ensure_template, deliver's call args, and what launch
    printed. space defaults to None (no Herdr space active) and deliver_result
    to None (delivery always succeeded — irrelevant unless agent is opencode).
    """
    fake_hc = FakeHC(replies)
    monkeypatch.setattr(hcs, "hc", fake_hc)
    templates, delivered = [], []

    def fake_deliver(b, agent_):
        delivered.append((b, agent_))
        return deliver_result

    monkeypatch.setattr(hcs, "ensure_template", lambda name: templates.append(name))
    monkeypatch.setattr(hcs, "space", lambda: space)
    monkeypatch.setattr(hcs, "deliver", fake_deliver)
    hcs.launch(list(beads), cwd, agent)
    return SimpleNamespace(hc=fake_hc, templates=templates, delivered=delivered,
                           out=capsys.readouterr().out)


def run_deliver(hcs, monkeypatch, *, replies, screen, bead="bd-1", agent="opencode"):
    """Call hcs.deliver with hc/hc_read/template_body stubbed.

    Returns (FakeHC, reads, got): hc's recorded calls, the (bead, lines) pairs
    hc_read was called with, and deliver's return value. The template body is
    stubbed to ``proto(<template>)`` so the sent text stays deterministic.
    """
    fake_hc = FakeHC(replies)
    monkeypatch.setattr(hcs, "hc", fake_hc)
    reads = []

    def fake_hc_read(b, lines):
        reads.append((b, lines))
        return screen

    monkeypatch.setattr(hcs, "hc_read", fake_hc_read)
    monkeypatch.setattr(hcs, "template_body", lambda name: f"proto({name})")
    return fake_hc, reads, hcs.deliver(bead, agent)


# ------------------------------ main / argparse ------------------------------


def test_help_exits_zero(hcs, capsys):
    """``-h`` prints help built from the docstring and exits 0."""
    with pytest.raises(SystemExit) as exc:
        hcs.main(["hcs", "-h"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.startswith("usage: hcs")


BAD_ARGV = [
    [],  # no subcommand
    ["frobnicate", "b1"],  # unknown command
    ["launch"],  # missing beads
    ["launch", "--cwd", "/x"],  # --cwd but no bead
    ["launch", "--agent", "bogus", "b1"],  # unknown agent
    ["wait"],  # missing beads (there is no --any to misuse instead)
    ["wait", "--any", "b1"],  # wait takes beads only
    ["done"],  # missing beads
]


@pytest.mark.parametrize("argv", BAD_ARGV, ids=lambda argv: " ".join(argv) or "<empty>")
def test_bad_argv_exits_two(hcs, argv, capsys):
    """Parser errors raise SystemExit(2) with usage text on stderr."""
    with pytest.raises(SystemExit) as exc:
        hcs.main(["hcs", *argv])
    assert exc.value.code == 2
    assert "usage: hcs" in capsys.readouterr().err


def test_main_launch_routes_deduped_beads(hcs, monkeypatch):
    """main dedupes beads (first occurrence kept) before calling launch."""
    got = []
    monkeypatch.setattr(hcs, "launch",
                        lambda beads, cwd, agent: got.append((list(beads), cwd, agent)))
    assert hcs.main(["hcs", "launch", "--cwd", "/tmp/x", "b2", "b1", "b2"]) == 0
    assert got == [(["b2", "b1"], "/tmp/x", "claude")]


def test_main_wait_calls_waiter_with_deduped_beads(hcs, monkeypatch):
    """wait hands the serial waiter one deduped list, in bead order."""
    got = []
    monkeypatch.setattr(hcs, "wait", lambda beads: got.append(list(beads)))
    assert hcs.main(["hcs", "wait", "b1", "b1", "b2"]) == 0
    assert got == [["b1", "b2"]]


def test_main_done_calls_finish(hcs, monkeypatch):
    """done routes to finish, again with an order-preserving dedupe."""
    got = []
    monkeypatch.setattr(hcs, "finish", lambda beads: got.append(list(beads)))
    assert hcs.main(["hcs", "done", "x", "x", "y"]) == 0
    assert got == [["x", "y"]]


# ---------------------------------- launch ----------------------------------


def test_launch_hc_error_prints_failed_and_keeps_no_state(hcs, monkeypatch, capsys, tmp_path):
    """A hc run error reports 'launch failed' and leaves no state behind."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"error": {"kind": "unknown", "message": "herdr says no"}}])
    assert run.out == "bd-1: launch failed: herdr says no\n"
    assert run.hc.calls == [("run", "--bg", "--name", "bd-1", "--cwd", "/tmp/proj",
                             "subagent", "bd-1")]
    assert run.templates == ["subagent"]
    assert not (tmp_path / "bd-1.json").exists()


def test_launch_claude_sent_prints_started_and_saves_state(hcs, monkeypatch, capsys, tmp_path):
    """A sent message means plain 'started'; the agent is stored in state."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"address": "a1", "first_message": {"sent": True}}])
    assert run.out == "bd-1: started a1\n"
    assert run.delivered == []
    assert json.loads(Path(hcs.state_path("bd-1")).read_text()) == \
        {"address": "a1", "count": 0, "agent": "claude"}


def test_launch_claude_not_sent_prints_reason_without_delivering(hcs, monkeypatch, capsys, tmp_path):
    """claude is never delivered to; the first_message reason is shown as-is."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"address": "a1",
                               "first_message": {"sent": False, "reason": "denied"}}])
    assert run.out == ("bd-1: started a1 but task NOT sent (denied); "
                       "check `hc read bd-1` before resending\n")
    assert run.delivered == []
    assert json.loads(Path(hcs.state_path("bd-1")).read_text()) == \
        {"address": "a1", "count": 0, "agent": "claude"}


def test_launch_opencode_delivered_prints_task_sent(hcs, monkeypatch, capsys, tmp_path):
    """opencode delivers once the prompt shows; success prints 'task sent'."""
    run = run_launch(hcs, monkeypatch, capsys, agent="opencode",
                     replies=[{"address": "a2", "first_message": {"sent": False}}])
    assert run.out == "bd-1: started a2 (opencode), task sent\n"
    assert run.delivered == [("bd-1", "opencode")]
    assert run.templates == ["subagent-opencode"]
    assert json.loads(Path(hcs.state_path("bd-1")).read_text()) == \
        {"address": "a2", "count": 0, "agent": "opencode"}


def test_launch_opencode_undelivered_prints_not_sent(hcs, monkeypatch, capsys, tmp_path):
    """A failed deliver still says 'started ... NOT sent (reason)' and saves
    that agent's state (the tab exists; only the task went missing)."""
    run = run_launch(hcs, monkeypatch, capsys, agent="opencode",
                     replies=[{"address": "a2", "first_message": {"sent": False}}],
                     deliver_result="its prompt never showed (exited)")
    assert run.out == ("bd-1: started a2 but task NOT sent (its prompt never showed (exited)); "
                       "check `hc read bd-1` before resending\n")
    assert json.loads(Path(hcs.state_path("bd-1")).read_text()) == \
        {"address": "a2", "count": 0, "agent": "opencode"}


def test_launch_space_args_toggle_labels(hcs, monkeypatch, capsys):
    """--label args appear (in place, before the template) only with a space."""
    with_space = run_launch(hcs, monkeypatch, capsys, agent="claude",
                            replies=[{"address": "a1", "first_message": {"sent": True}}],
                            space="s1")
    assert with_space.hc.calls == [("run", "--bg", "--name", "bd-1", "--cwd", "/tmp/proj",
                                    "--label", "herdr.space=s1", "--label", "herdr.tab=tab-bd-1",
                                    "subagent", "bd-1")]
    without = run_launch(hcs, monkeypatch, capsys, agent="claude",
                         replies=[{"address": "a1", "first_message": {"sent": True}}],
                         space=None)
    assert without.hc.calls == [("run", "--bg", "--name", "bd-1", "--cwd", "/tmp/proj",
                                 "subagent", "bd-1")]


# --------------------------------- deliver -----------------------------------


def test_deliver_wait_error_reports_missing_prompt(hcs, monkeypatch):
    """A hc wait error means the prompt never showed; no screen read happens."""
    fake_hc, reads, got = run_deliver(hcs, monkeypatch,
                                      replies=[{"error": {"kind": "runtime", "message": "boom"}}],
                                      screen="")
    assert got == "its prompt never showed (boom)"
    assert fake_hc.calls == [("wait", "bd-1", "--output", "Ask anything", "--timeout", "60")]
    assert reads == []


def test_deliver_wait_exit_reports_missing_prompt(hcs, monkeypatch):
    """hc reporting the tab's exit is not an error but still 'never showed'."""
    fake_hc, reads, got = run_deliver(hcs, monkeypatch, replies=[{"reason": "exit"}], screen="")
    assert got == "its prompt never showed (exited)"
    assert reads == []


def test_deliver_ready_text_missing_reports_missing_prompt(hcs, monkeypatch):
    """Without the ready text on screen, deliver bails before sending."""
    fake_hc, reads, got = run_deliver(hcs, monkeypatch, replies=[{}], screen="hello world")
    assert got == "'Ask anything' never showed"
    assert reads == [("bd-1", 200)]
    assert fake_hc.calls == [("wait", "bd-1", "--output", "Ask anything", "--timeout", "60")]


def test_deliver_send_error_reports_message(hcs, monkeypatch):
    """A hc send error surfaces as deliver's return value."""
    fake_hc, reads, got = run_deliver(
        hcs, monkeypatch,
        replies=[{}, {"error": {"kind": "invalid", "message": "send failed"}}],
        screen="Ask anything")
    assert got == "send failed"
    assert reads == [("bd-1", 200)]


def test_deliver_success_sends_protocol_plus_bead(hcs, monkeypatch):
    """Success returns None and sends the protocol text plus the bead id."""
    fake_hc, reads, got = run_deliver(hcs, monkeypatch, replies=[{}, {}],
                                      screen="Ask anything or type /help")
    assert got is None
    assert reads == [("bd-1", 200)]
    assert fake_hc.calls == [("wait", "bd-1", "--output", "Ask anything", "--timeout", "60"),
                             ("send", "bd-1", "proto(subagent-opencode) bd-1")]


# ----------------------------------- wait ------------------------------------


def test_wait_processes_beads_serially_in_order(hcs, monkeypatch, capsys):
    """wait is a serial loop over beads: one wait_one call each, in order,
    one printout per bead; only the report branch reads the terminal back."""
    results = {"b1": ("report", "REPORT: done — all good"),
               "b2": ("closed", None),
               "b3": ("error", "terminal vanished")}
    got = []

    def fake_wait_one(b):
        got.append(b)
        return results[b]

    monkeypatch.setattr(hcs, "wait_one", fake_wait_one)
    fake_hc = FakeHC({"get": {"status": "live"}})
    monkeypatch.setattr(hcs, "hc", fake_hc)
    hcs.wait(["b1", "b2", "b3"])
    assert got == ["b1", "b2", "b3"]
    assert capsys.readouterr().out == ("b1: live | REPORT: done — all good\n"
                                       "b2: tab closed\n"
                                       "b3: hc error: terminal vanished\n")
    assert fake_hc.calls == [("get", "b1")]


# --------------------------------- finish ------------------------------------


@pytest.mark.parametrize("kill_err,rm_err,expected", [
    (None, None, "bd-1: removed"),
    ("the tab is dead", None, "bd-1: kill: the tab is dead"),
    (None, "no such tab", "bd-1: rm: no such tab"),
    ("the tab is dead", "no such tab", "bd-1: kill: the tab is dead; rm: no such tab"),
], ids=["clean", "kill-error", "rm-error", "both-errors"])
def test_finish_reports_kill_and_rm_errors(hcs, monkeypatch, capsys, tmp_path,
                                           kill_err, rm_err, expected):
    """finish reports kill/rm errors, joined with '; ', and drops the state
    file even when commands fail."""
    sf = state_file(hcs, tmp_path, "bd-1")
    replies = {}
    if kill_err:
        replies["kill"] = {"error": {"kind": "runtime", "message": kill_err}}
    if rm_err:
        replies["rm"] = {"error": {"kind": "runtime", "message": rm_err}}
    fake_hc = FakeHC(replies)
    monkeypatch.setattr(hcs, "hc", fake_hc)
    hcs.finish(["bd-1"])
    assert capsys.readouterr().out == expected + "\n"
    assert fake_hc.calls == [("kill", "bd-1"), ("rm", "bd-1")]
    assert not sf.exists()


def test_finish_without_state_file_still_removes(hcs, monkeypatch, capsys):
    """A missing state file is swallowed (OSError) and finish still succeeds."""
    fake_hc = FakeHC({"kill": {}, "rm": {}})
    monkeypatch.setattr(hcs, "hc", fake_hc)
    hcs.finish(["bd-2", "bd-3"])
    assert capsys.readouterr().out == "bd-2: removed\nbd-3: removed\n"
