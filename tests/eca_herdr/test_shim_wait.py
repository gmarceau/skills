"""The wait loop: turn ends, --output, timeouts and closures, with the
emacsclient calls faked. The loop returns its result; `main' prints it, so
these go through `main'."""

import json
import time

import pytest

IDLE = {"live": True, "loading": False, "attention": False, "title": "w1: t"}
WORKING = dict(IDLE, loading=True)


def reads(*texts):
    """An eca-herdr-read answer returning TEXTS one poll at a time, then the
    last one for good."""
    remaining = list(texts)

    def answer(args):
        text = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        return {"ok": True, "text": text}
    return answer


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    """Wait loops must not really sleep: the polls are already instant."""
    monkeypatch.setattr(time, "sleep", lambda seconds: None)


def wait_main(shim, capsys, timeout=5, output=None):
    argv = ["wait", "w1", "--timeout", str(timeout)]
    if output:
        argv += ["--output", output]
    shim.main([*argv, "--json"])
    return json.loads(capsys.readouterr().out)


def test_wait_returns_at_once_when_the_turn_is_over(shim, registry_entry,
                                                    fake_eca, capsys):
    fake_eca(eca_herdr_status=IDLE)
    out = wait_main(shim, capsys)
    # hc schema: reason 'status' with the word; ended is false only on timeout
    assert out["ended"] is True and out["reason"] == "status"
    assert out["status"] == "idle" and out["terminal"] == "w1"


def test_wait_ignores_unfinished_turn_counts(shim, registry_entry, fake_eca,
                                             monkeypatch, capsys):
    # A stop that times out never runs eca-chat-finished-hook, so turns-done
    # can stay behind forever; a chat that is not loading is done anyway.
    behind = dict(registry_entry, **{"turns-expected": 3, "turns-done": 1})
    monkeypatch.setattr(shim, "resolve", lambda name: behind)
    fake_eca(eca_herdr_status=IDLE)
    assert wait_main(shim, capsys)["reason"] == "status"


def test_wait_blocks_while_the_chat_works(shim, registry_entry, fake_eca,
                                          capsys):
    fake_eca(eca_herdr_status=WORKING)
    out = wait_main(shim, capsys, timeout=0.05)
    assert out["ended"] is False and out["reason"] == "timeout"
    assert out["status"] == "working"


def test_wait_ends_on_a_blocked_dialog(shim, registry_entry, fake_eca,
                                       capsys):
    # hc: blocked ends a wait too, so the caller can tell the user
    fake_eca(eca_herdr_status=dict(WORKING, attention=True))
    out = wait_main(shim, capsys)
    assert out["reason"] == "status" and out["status"] == "blocked"


def test_wait_reports_a_closed_chat_as_exit(shim, registry_entry,
                                            monkeypatch, no_exec):
    # A name that vanishes mid-wait (rm'd) ends the wait like an exit; a name
    # unknown at the start belongs to the real core, which main passes to.
    monkeypatch.setattr(shim, "resolve", lambda name: None)
    result = shim.eca_wait_loop("w1", True, None, 5)
    assert result["ended"] is True and result["reason"] == "exit"
    assert result["exit_code"] == 0


def test_wait_on_a_finished_terminal_is_exit(shim, registry_entry, fake_eca,
                                             monkeypatch, no_exec, capsys):
    fake_eca()  # a finished terminal needs no elisp call
    entry = dict(registry_entry, state="finished")
    monkeypatch.setattr(shim, "resolve", lambda name: entry)
    out = wait_main(shim, capsys)
    assert out["ended"] is True and out["reason"] == "exit"


def test_wait_output_returns_when_the_text_newly_shows(shim, registry_entry,
                                                       fake_eca, capsys):
    fake_eca(eca_herdr_status=WORKING,
             eca_herdr_read=reads("REPORT: done — old\n",
                                  "REPORT: done — old\n",
                                  "REPORT: done — old\nREPORT: done — new\n"))
    out = wait_main(shim, capsys, output="REPORT: done")
    assert out["reason"] == "output" and out["ended"] is True


def test_wait_output_ignores_text_already_there(shim, registry_entry,
                                                fake_eca, capsys):
    # hc: --output is output printed after the wait started
    fake_eca(eca_herdr_status=WORKING,
             eca_herdr_read=reads("Ask anything\n"))
    out = wait_main(shim, capsys, timeout=0.05, output="Ask anything")
    assert out["reason"] == "timeout"
