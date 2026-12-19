"""CLI tests for the extensionless hcs script (bead sk-gyv.8, findings T5+T6).

Scope: ``main``/argparse dispatch plus the ``launch``, ``deliver``, ``wait``
and ``finish`` branches. The ``hcs`` fixture loads a fresh module per test and
the autouse fixture points HOME at tmp_path. Tests never spawn
the real ``hc`` binary: they monkeypatch module attributes (hcs.hc,
hcs.hc_read, hcs.deliver, hcs.ensure_template, hcs.space, hcs.wait_one) with
recording stubs. hc error JSON always has the shape
``{'error': {'kind': ..., 'message': ...}}``; argparse errors exit with code 2.
"""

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


def run_launch(hcs, monkeypatch, capsys, *, agent, replies, beads=("bd-1",),
               cwd="/tmp/proj", space="s1", deliver_result=None, on=None):
    """Run hcs.launch with every hc touchpoint stubbed.

    Returns (FakeHC, templates, pushed, delivered, out): hc's recorded calls,
    the names passed to ensure_template, the (name, machine) pairs passed to
    push_template, deliver's call args, and what launch printed. space is the
    active Herdr space id; deliver_result defaults to None (delivery always
    succeeded — irrelevant unless agent is opencode); on is launch's machine.
    """
    fake_hc = FakeHC(replies)
    monkeypatch.setattr(hcs, "hc", fake_hc)
    templates, pushed, delivered = [], [], []

    def fake_deliver(bead, terminal, agent_, task):
        delivered.append((terminal, agent_))
        return deliver_result

    monkeypatch.setattr(hcs, "ensure_template", lambda name: templates.append(name))
    monkeypatch.setattr(hcs, "push_template", lambda name, on_: pushed.append((name, on_)))
    monkeypatch.setattr(hcs, "space", lambda: space)
    monkeypatch.setattr(hcs, "deliver", fake_deliver)
    hcs.launch(list(beads), cwd, agent, on)
    return SimpleNamespace(hc=fake_hc, templates=templates, pushed=pushed,
                           delivered=delivered, out=capsys.readouterr().out)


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
    return fake_hc, reads, hcs.deliver(bead, bead, agent, bead)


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
                        lambda beads, cwd, agent, on: got.append((list(beads), cwd, agent, on)))
    assert hcs.main(["hcs", "launch", "--cwd", "/tmp/x", "b2", "b1", "b2"]) == 0
    assert got == [(["b2", "b1"], "/tmp/x", "claude", None)]


def test_main_launch_passes_machine(hcs, monkeypatch):
    """--on reaches launch as its machine."""
    got = []
    monkeypatch.setattr(hcs, "launch",
                        lambda beads, cwd, agent, on: got.append((list(beads), on)))
    assert hcs.main(["hcs", "launch", "--on", "vm", "b1"]) == 0
    assert got == [(["b1"], "vm")]


def test_main_wait_and_done_address_beads_on_machine(hcs, monkeypatch):
    """With --on, wait and done get MACHINE/bead addresses, deduped, in order:
    hc finds a machine's terminals only by that form."""
    waited, finished = [], []
    monkeypatch.setattr(hcs, "wait", lambda beads: waited.append(list(beads)))
    monkeypatch.setattr(hcs, "finish", lambda beads, force=False: finished.append(list(beads)))
    assert hcs.main(["hcs", "wait", "--on", "vm", "b1", "b2", "b1"]) == 0
    assert hcs.main(["hcs", "done", "--on", "vm", "b2"]) == 0
    assert waited == [["vm/b1", "vm/b2"]]
    assert finished == [["vm/b2"]]


def test_address_is_bare_name_without_machine(hcs):
    assert hcs.address("b1", None) == "b1"
    assert hcs.address("b1", "vm") == "vm/b1"


class FakeRun:
    """Stand-in for subprocess.run that records its call and replies with a
    fixed CompletedProcess-like object."""

    def __init__(self, returncode=0, stderr=""):
        self.calls = []
        self._reply = SimpleNamespace(returncode=returncode, stdout="{}", stderr=stderr)

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        return self._reply


def test_push_template_writes_file_on_machine(hcs, monkeypatch):
    """The template's own text goes to the machine's templates folder, by a
    path relative to its home, through hc file write's stdin."""
    run = FakeRun()
    monkeypatch.setattr(hcs.subprocess, "run", run)
    hcs.push_template("subagent", "vm")
    [(args, kwargs)] = run.calls
    assert args == ["hc", "file", "write", "--on", "vm",
                    ".config/herdr-core/templates/subagent.md", "--json"]
    with open(hcs.template_src("subagent")) as f:
        assert kwargs["input"] == f.read()


def test_push_template_crashes_on_failure(hcs, monkeypatch):
    monkeypatch.setattr(hcs.subprocess, "run", FakeRun(returncode=1, stderr="no machine"))
    with pytest.raises(RuntimeError, match="no machine"):
        hcs.push_template("subagent", "vm")


def test_main_wait_calls_waiter_with_deduped_beads(hcs, monkeypatch):
    """wait hands the serial waiter one deduped list, in bead order."""
    got = []
    monkeypatch.setattr(hcs, "wait", lambda beads: got.append(list(beads)))
    assert hcs.main(["hcs", "wait", "b1", "b1", "b2"]) == 0
    assert got == [["b1", "b2"]]


def test_main_done_calls_finish(hcs, monkeypatch):
    """done routes to finish, again with an order-preserving dedupe."""
    got = []
    monkeypatch.setattr(hcs, "finish", lambda beads, force=False: got.append(list(beads)))
    assert hcs.main(["hcs", "done", "x", "x", "y"]) == 0
    assert got == [["x", "y"]]


# ---------------------------------- launch ----------------------------------


RUN_CALL = ("run", "--bg", "--name", "bd-1", "--cwd", "/tmp/proj",
            "--label", "herdr.space=s1", "--label", "herdr.tab=tab-bd-1", "subagent", "bd-1")


def test_launch_hc_error_prints_failed(hcs, monkeypatch, capsys, tmp_path):
    """A hc run error reports 'launch failed'; no files are written anywhere."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"error": {"kind": "unknown", "message": "herdr says no"}}])
    assert run.out == "bd-1: launch failed: herdr says no\n"
    assert run.hc.calls == [RUN_CALL]
    assert run.templates == ["subagent"]
    assert list(tmp_path.iterdir()) == []


def test_launch_claude_sent_prints_started(hcs, monkeypatch, capsys, tmp_path):
    """A sent message means plain 'started', with hc run the only hc call and
    no state kept on disk (the tab's name and template are its state)."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"address": "a1", "first_message": {"sent": True}}])
    assert run.out == "bd-1: started a1\n"
    assert run.delivered == []
    assert len(run.hc.calls) == 1
    assert list(tmp_path.iterdir()) == []


def test_launch_claude_not_sent_prints_reason_without_delivering(hcs, monkeypatch, capsys):
    """claude is never delivered to; the first_message reason is shown as-is."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"address": "a1",
                               "first_message": {"sent": False, "reason": "denied"}}])
    assert run.out == ("bd-1: started a1 but task NOT sent (denied); "
                       "check `hc read bd-1` before resending\n")
    assert run.delivered == []


def test_launch_opencode_delivered_prints_task_sent(hcs, monkeypatch, capsys):
    """opencode delivers once the prompt shows; success prints 'task sent'."""
    run = run_launch(hcs, monkeypatch, capsys, agent="opencode",
                     replies=[{"address": "a2", "first_message": {"sent": False}}])
    assert run.out == "bd-1: started a2 (opencode), task sent\n"
    assert run.delivered == [("bd-1", "opencode")]
    assert run.templates == ["subagent-opencode"]


def test_launch_opencode_undelivered_prints_not_sent(hcs, monkeypatch, capsys):
    """A failed deliver still says 'started ... NOT sent (reason)' (the tab
    exists; only the task went missing)."""
    run = run_launch(hcs, monkeypatch, capsys, agent="opencode",
                     replies=[{"address": "a2", "first_message": {"sent": False}}],
                     deliver_result="its prompt never showed (exited)")
    assert run.out == ("bd-1: started a2 but task NOT sent (its prompt never showed (exited)); "
                       "check `hc read bd-1` before resending\n")


def test_launch_labels_tab_with_space(hcs, monkeypatch, capsys):
    """The Herdr space and tab --label args come before the template."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"address": "a1", "first_message": {"sent": True}}])
    assert run.hc.calls == [RUN_CALL]


def test_launch_on_machine_pushes_template_and_runs_there(hcs, monkeypatch, capsys):
    """--on copies the template to the machine (never links it locally) and
    passes --on to hc run; the terminal is still named after the bead."""
    run = run_launch(hcs, monkeypatch, capsys, agent="claude", on="vm",
                     replies=[{"address": "vm/t3", "first_message": {"sent": True}}])
    assert run.pushed == [("subagent", "vm")]
    assert run.templates == []
    assert run.hc.calls == [("run", "--bg", "--on", "vm", "--name", "bd-1", "--cwd", "/tmp/proj",
                             "--label", "herdr.space=s1", "--label", "herdr.tab=tab-bd-1",
                             "subagent", "bd-1")]
    assert run.out == "bd-1: started vm/t3\n"


def test_launch_without_machine_never_pushes(hcs, monkeypatch, capsys):
    run = run_launch(hcs, monkeypatch, capsys, agent="claude",
                     replies=[{"address": "a1", "first_message": {"sent": True}}])
    assert run.pushed == []


def test_launch_on_machine_addresses_follow_ups_by_machine(hcs, monkeypatch, capsys):
    """deliver and the 'task NOT sent' hint name MACHINE/bead, which is the
    only form hc resolves for a machine's terminals."""
    run = run_launch(hcs, monkeypatch, capsys, agent="opencode", on="vm",
                     replies=[{"address": "vm/t3", "first_message": {"sent": False}}],
                     deliver_result="its prompt never showed (exited)")
    assert run.delivered == [("vm/bd-1", "opencode")]
    assert run.out == ("bd-1: started vm/t3 but task NOT sent (its prompt never showed "
                       "(exited)); check `hc read vm/bd-1` before resending\n")


def test_space_crashes_without_herdr_view(hcs):
    """No Herdr view file (HOME is an empty tmp dir): space() crashes."""
    with pytest.raises(FileNotFoundError):
        hcs.space()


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
                             ("send", "bd-1", "proto(subagent-opencode)\n\nbd-1")]


# ----------------------------------- wait ------------------------------------


def test_wait_processes_beads_serially_in_order(hcs, monkeypatch, capsys):
    """wait is a serial loop over beads: one wait_one call each, in order,
    one printout per bead; only the report branch reads the terminal back."""
    results = {"b1": ("report", "REPORT: done — all good", 2),
               "b2": ("closed", None, None),
               "b3": ("error", "terminal vanished", None)}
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
    assert fake_hc.calls == [("get", "b1"), ("label", "b1", "hcs.seen=2")]


def test_wait_flushes_each_line_before_labelling_it_seen(hcs, monkeypatch, capsys):
    """sk-hsp: a caller's timeout can kill the wait at any moment. Each line is
    out (flushed) before its report is labelled seen, and before the next bead
    is waited on; a report is never marked seen while still in a buffer."""
    events = []

    class Out:
        def write(self, text):
            events.append(("write", text))

        def flush(self):
            events.append(("flush",))

    def fake_wait_one(bead):
        events.append(("wait_one", bead))
        return {"b1": ("report", "REPORT: done — one", 1),
                "b2": ("closed", "REPORT: done — two", 3)}[bead]

    def fake_hc(*args):
        events.append(args)
        return {"status": "idle"} if args[0] == "get" else {}

    monkeypatch.setattr(hcs, "wait_one", fake_wait_one)
    monkeypatch.setattr(hcs, "hc", fake_hc)
    monkeypatch.setattr(hcs.sys, "stdout", Out())
    hcs.wait(["b1", "b2"])
    labels = [e for e in events if e[0] in ("label", "flush", "wait_one")]
    assert labels == [("wait_one", "b1"), ("flush",), ("label", "b1", "hcs.seen=1"),
                      ("wait_one", "b2"), ("flush",), ("label", "b2", "hcs.seen=3")]
    writes = "".join(e[1] for e in events if e[0] == "write")
    assert writes == "b1: idle | REPORT: done — one\nb2: tab closed | REPORT: done — two\n"


def test_main_line_buffers_stdout(hcs, monkeypatch):
    """main switches stdout to line buffering, so every command's lines reach
    a piped caller as they're printed."""
    got = []

    class Out:
        def reconfigure(self, **kwargs):
            got.append(kwargs)

    monkeypatch.setattr(hcs.sys, "stdout", Out())
    monkeypatch.setattr(hcs, "finish", lambda beads, force=False: None)
    assert hcs.main(["hcs", "done", "b1"]) == 0
    assert got == [{"line_buffering": True}]


def test_mark_seen_tolerates_a_gone_tab_and_crashes_otherwise(hcs, monkeypatch):
    """A tab removed meanwhile has nothing to label; any other hc label error
    crashes with hc's raw error (unlabelled, a rerun returns the report again)."""
    monkeypatch.setattr(hcs, "hc", lambda *a: {"error": {"kind": "not_found", "message": "x"}})
    hcs.mark_seen("b1", 1)
    monkeypatch.setattr(hcs, "hc", lambda *a: {"error": {"kind": "runtime", "message": "nope"}})
    with pytest.raises(RuntimeError, match="nope"):
        hcs.mark_seen("b1", 1)


# --------------------------------- finish ------------------------------------


@pytest.mark.parametrize("kill_err,rm_err,expected", [
    (None, None, "bd-1: removed"),
    ("the tab is dead", None, "bd-1: kill: the tab is dead"),
    (None, "no such tab", "bd-1: rm: no such tab"),
    ("the tab is dead", "no such tab", "bd-1: kill: the tab is dead; rm: no such tab"),
], ids=["clean", "kill-error", "rm-error", "both-errors"])
def test_finish_reports_kill_and_rm_errors(hcs, monkeypatch, capsys,
                                           kill_err, rm_err, expected):
    """finish looks the tab up, then runs kill then rm even when kill fails,
    and reports their errors joined with '; '."""
    replies = {}
    if kill_err:
        replies["kill"] = {"error": {"kind": "runtime", "message": kill_err}}
    if rm_err:
        replies["rm"] = {"error": {"kind": "runtime", "message": rm_err}}
    fake_hc = FakeHC(replies)
    monkeypatch.setattr(hcs, "hc", fake_hc)
    hcs.finish(["bd-1"])
    assert capsys.readouterr().out == expected + "\n"
    assert fake_hc.calls == [("get", "bd-1"), ("get", "bd-1"), ("kill", "bd-1"), ("rm", "bd-1")]


def test_finish_handles_each_bead(hcs, monkeypatch, capsys):
    """One get+kill+rm per bead and one line each, in order (after the
    grace loop's one get per tab: none is live, so it ends at once)."""
    fake_hc = FakeHC({"kill": {}, "rm": {}})
    monkeypatch.setattr(hcs, "hc", fake_hc)
    hcs.finish(["bd-2", "bd-3"])
    assert capsys.readouterr().out == "bd-2: removed\nbd-3: removed\n"
    assert fake_hc.calls == [("get", "bd-2"), ("get", "bd-3"),
                             ("get", "bd-2"), ("kill", "bd-2"), ("rm", "bd-2"),
                             ("get", "bd-3"), ("kill", "bd-3"), ("rm", "bd-3")]
