"""Pure logic of the hc shim: run parsing, template bodies, registry and
labels io, and the shapes it owes hc's schema."""

import json

import pytest


def test_parse_run_reads_flags_then_words(shim):
    flags, words = shim.parse_run(
        ["--bg", "--name", "w1", "--cwd", "/repo",
         "--label", "herdr.space=s1", "--label", "herdr.tab=tab-w1",
         "--json", "subagent-eca", "sk-0r9", "do the thing"])
    assert words == ["subagent-eca", "sk-0r9", "do the thing"]
    assert flags["--bg"] == [True]
    assert flags["--name"] == ["w1"]
    assert flags["--cwd"] == ["/repo"]
    assert flags["--label"] == ["herdr.space=s1", "herdr.tab=tab-w1"]


def test_parse_run_refuses_unknown_flags(shim):
    # An hc flag this shim does not know (or cannot honor for a chat) is not
    # ours to misparse: --keep/--rm etc. go to the real hc, which answers.
    assert shim.parse_run(["--bg", "--keep", "--name", "w1", "subagent-eca"]) \
        == (None, None)
    assert shim.parse_run(["--frobnicate", "--name", "w1", "subagent-eca"]) \
        == (None, None)


def test_template_body_strips_frontmatter(shim, monkeypatch, tmp_path):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "subagent-eca.md").write_text(
        "---\nname: subagent-eca\ncommand: eca-herdr-worker\n---\n"
        "You are a subagent.\n\nBead:")
    monkeypatch.setattr(shim, "TEMPLATES_DIR", str(templates))
    assert shim.template_body("subagent-eca") == "You are a subagent.\n\nBead:"
    assert shim.template_body("nope") is None


def test_registry_read_defaults_to_empty(shim):
    assert shim.registry_read() == {"terminals": {}}
    assert shim.resolve("w1") is None


def test_resolve_reads_registry_entry(shim, registry_entry):
    assert registry_entry["state"] == "live"
    assert shim.resolve("nope") is None
    assert shim.resolve(None) is None  # bare attach-style calls: real hc's


def test_labels_round_trip_and_namespacing(shim):
    shim.labels_update(lambda labels: labels.update(w1={"hcs.seen": "1"}))
    shim.labels_update(lambda labels: labels.update(
        w1={"hcs.seen": "2"}, w2={"hcs.hold": "1"}))
    assert shim.labels_read() == {"w1": {"hcs.seen": "2"},
                                  "w2": {"hcs.hold": "1"}}


def test_parse_labels_sets_and_removes(shim):
    assert shim.parse_labels(["a=1", "b=2", "c="], {"c": "x", "d": "y"}) \
        == {"a": "1", "b": "2", "d": "y"}


def test_wait_reason_ends_on_idle_and_blocked_not_on_work(shim):
    idle = {"live": True, "loading": False, "attention": False}
    working = dict(idle, loading=True)
    blocked = dict(working, attention=True)
    assert shim.wait_reason(idle, None, None) == "status"
    assert shim.wait_reason(blocked, None, None) == "status"
    assert shim.wait_reason(working, None, None) is None
    # --output: only occurrences beyond those present at the wait's start
    assert shim.wait_reason(working, 1, 1) is None
    assert shim.wait_reason(working, 2, 1) == "output"


def test_registry_entries_carry_their_name(shim, registry_entry):
    assert registry_entry["name"] == "w1"  # elisp writes it only as the key


def test_terminal_shape_carries_the_schema_fields(shim, registry_entry):
    shape = shim.terminal_shape(
        registry_entry,
        {"app": "eca", "kind": None, "msg": "", "progress": None,
         "state": "working", "title": "w1: do the thing"},
        {"hcs.seen": "1"},
        {"sent": True, "reason": None, "started": None, "turn": 1})
    assert shape["name"] == "w1"
    assert shape["address"] == "w1"  # an ECA terminal's address is its name
    assert shape["state"] == "live"
    assert shape["template"] == "subagent-eca"
    assert shape["status"]["state"] == "working"
    assert shape["labels"] == {"hcs.seen": "1"}
    assert shape["first_message"]["sent"] is True
    assert shape["turn"] == 0  # turns-done


def test_status_object_maps_chat_status_to_7501_words(shim):
    assert shim.status_object({"live": True, "loading": True,
                               "attention": False})["state"] == "working"
    assert shim.status_object({"live": True, "loading": False,
                               "attention": True})["state"] == "blocked"
    assert shim.status_object({"live": True, "loading": False,
                               "attention": False})["state"] == "idle"
    assert shim.status_object({"live": False}) is None


def test_ec_error_shape_is_hc_stderr_json(shim, capsys):
    with pytest.raises(SystemExit):
        shim.fail("name_taken", "terminal w1 exists already", True)
    err = json.loads(capsys.readouterr().err)
    assert err == {"error": {"kind": "name_taken",
                             "message": "terminal w1 exists already"}}
