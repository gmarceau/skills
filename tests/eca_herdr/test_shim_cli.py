"""CLI dispatch: which commands the shim serves against ECA chats, which it
passes to the real hc, and the JSON shapes each way."""

import json
import os

import pytest


class PassThrough(Exception):
    """Stands in for os.execv, which never returns."""

    def __init__(self, argv):
        self.argv = argv


@pytest.fixture
def no_passthrough(shim, monkeypatch):
    monkeypatch.setattr(shim, "real_hc_path", lambda: "/bin/echo")

    def fake_execv(path, argv):
        raise PassThrough(argv[1:])

    monkeypatch.setattr("os.execv", fake_execv)



def test_get_serves_a_registry_terminal(shim, registry_entry, fake_eca,
                                        capsys):
    eca = fake_eca(eca_herdr_status={"live": True, "loading": True,
                                     "attention": False,
                                     "title": "w1: do the thing"})
    shim.main(["get", "w1", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert eca.calls == [("eca-herdr-status", ["w1"])]
    assert out["name"] == "w1" and out["state"] == "live"
    assert out["status"]["state"] == "working"
    assert out["template"] == "subagent-eca" and out["cwd"] == "/tmp/repo"


def test_get_on_an_unknown_name_is_the_real_hc_s_business(shim, no_passthrough):
    with pytest.raises(PassThrough) as exc:
        shim.main(["get", "t7", "--json"])
    assert exc.value.argv == ["get", "t7", "--json"]


def test_send_writes_the_text_to_a_temp_file_for_elisp(shim, registry_entry,
                                                       monkeypatch, capsys):
    seen = {}

    def fake_call(fn, args, as_json, timeout=120):
        seen[fn] = args
        with open(args[1]) as f:
            seen["text"] = f.read()
        return {"ok": True, "queued": False}

    monkeypatch.setattr(shim, "eca_call", fake_call)
    shim.main(["send", "w1", "Follow-up:", "do", "more"])
    out = json.loads(capsys.readouterr().out)
    assert seen["eca-herdr-submit"][0] == "w1"
    assert seen["text"] == "Follow-up: do more"
    assert out["started"] is True


def test_read_prints_the_transcript(shim, registry_entry, fake_eca, capsys):
    eca = fake_eca(eca_herdr_read={"ok": True,
                                   "text": "REPORT: done — all good\n"})
    shim.main(["read", "--lines", "5", "w1", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert eca.calls == [("eca-herdr-read", ["w1", "5"])]
    assert out["text"] == "REPORT: done — all good\n"
    assert out["complete"] is True and out["how"] == "history"


def test_read_prints_raw_text_when_piped(shim, registry_entry, fake_eca,
                                         capsys):
    # hc: --json is the default when piped, except for run and read. hcs
    # pipes `hc read` and matches REPORT lines in the raw text.
    fake_eca(eca_herdr_read={"ok": True, "text": "REPORT: done — ok\n"})
    shim.main(["read", "--lines", "2000", "w1"])
    assert capsys.readouterr().out == "REPORT: done — ok\n"


def test_read_of_a_finished_terminal_is_empty_not_an_error(
        shim, registry_entry, fake_eca, monkeypatch, capsys):
    # Its chat buffer is gone; hcs reads right after get says finished.
    fake_eca()  # no elisp call expected
    finished = dict(registry_entry, state="finished")
    monkeypatch.setattr(shim, "resolve", lambda name: finished)
    shim.main(["read", "w1", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["text"] == "" and out["complete"] is False


def test_label_lands_in_the_shim_owned_labels_file(shim, registry_entry,
                                                   capsys):
    shim.main(["label", "w1", "hcs.hold=1", "hcs.seen=2", "--json"])
    assert json.loads(capsys.readouterr().out) == {}
    assert shim.labels_read()["w1"] == {"hcs.hold": "1", "hcs.seen": "2"}
    shim.main(["label", "w1", "hcs.hold=", "--json"])  # `key=` removes
    assert shim.labels_read()["w1"] == {"hcs.seen": "2"}


def test_flags_the_shim_does_not_serve_go_to_the_real_hc(
        shim, registry_entry, no_passthrough):
    with pytest.raises(PassThrough) as exc:
        shim.main(["wait", "w1", "--children", "any"])
    assert exc.value.argv == ["wait", "w1", "--children", "any"]
    with pytest.raises(PassThrough):
        shim.main(["send", "--wait", "w1", "hi"])


def test_verbs_the_shim_does_not_serve_go_to_the_real_hc(
        shim, registry_entry, no_passthrough):
    # even when their argument is an ECA terminal's name
    with pytest.raises(PassThrough) as exc:
        shim.main(["interrupt", "w1"])
    assert exc.value.argv == ["interrupt", "w1"]


def test_kill_then_rm_lifecycle(shim, registry_entry, monkeypatch, capsys):
    calls = []

    def fake_call(fn, args, as_json, timeout=120):
        calls.append(fn)
        if fn == "eca-herdr-rm":  # elisp drops the registry row
            with open(shim.REGISTRY, "w") as f:
                json.dump({"version": 1, "terminals": {}}, f)
        return {"ok": True}

    monkeypatch.setattr(shim, "eca_call", fake_call)
    shim.main(["kill", "w1", "--json"])
    assert calls == ["eca-herdr-close"]

    # still finished-but-present: kill refuses, rm forgets
    with open(shim.REGISTRY) as f:
        entry = json.load(f)["terminals"]["w1"]
    entry["state"] = "finished"
    with open(shim.REGISTRY, "w") as f:
        json.dump({"version": 1, "terminals": {"w1": entry}}, f)

    with pytest.raises(SystemExit):
        shim.main(["kill", "w1", "--json"])
    capsys.readouterr()
    shim.main(["rm", "w1", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out == {"removed": "w1"}
    assert shim.resolve("w1") is None


def test_run_of_an_eca_template_spawns_and_reports_first_message_sent(
        shim, registry_entry, fake_eca, monkeypatch, capsys, tmp_path):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "subagent-eca.md").write_text(
        "---\ncommand: eca-herdr-worker\n---\nYou are a subagent.\n\nBead:")
    monkeypatch.setattr(shim, "TEMPLATES_DIR", str(templates))

    seen = {}

    def spawn(args):
        with open(args[1]) as f:
            seen["message"] = f.read()
        with open(shim.REGISTRY) as f:  # elisp registers before returning
            w1 = json.load(f)["terminals"]["w1"]
        with open(shim.REGISTRY, "w") as f:
            json.dump({"version": 1, "terminals": {"w9": w1}}, f)
        return {"ok": True, "chat-id": "7", "buffer": "*b*", "title": "w9: t"}

    eca = fake_eca(eca_herdr_spawn=spawn)
    # a previous w9's labels must not leak into the new one
    shim.labels_update(lambda labels: labels.update(w9={"hcs.seen": "3"}))
    monkeypatch.chdir(tmp_path)
    shim.main(["run", "--bg", "--name", "w9", "--cwd", "repo",
               "--label", "herdr.space=s1", "subagent-eca", "sk-0r9: title",
               "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["state"] == "live" and out["name"] == "w9"
    assert out["first_message"] == {"sent": True, "reason": None,
                                    "started": None, "turn": 1}
    name, _task_file, cwd, template = eca.calls[0][1][:4]
    assert (name, template) == ("w9", "subagent-eca")
    assert cwd == str(tmp_path / "repo")  # absolute: Emacs has its own cwd
    assert seen["message"] == "You are a subagent.\n\nBead:\n\nsk-0r9: title"
    assert out["labels"] == {"herdr.space": "s1"}
    assert shim.labels_read()["w9"] == {"herdr.space": "s1"}


def test_run_of_a_real_program_passes_through(shim, no_passthrough):
    with pytest.raises(PassThrough) as exc:
        shim.main(["run", "--bg", "--name", "t1", "claude", "--resume", "x"])
    assert exc.value.argv[:2] == ["run", "--bg"]


def test_run_without_a_known_template_flag_passes_through(shim,
                                                          no_passthrough):
    with pytest.raises(PassThrough):
        shim.main(["run", "--keep", "--name", "w1", "subagent-eca", "task"])


def test_run_needs_a_name(shim, registry_entry, monkeypatch, capsys,
                          tmp_path):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "subagent-eca.md").write_text("---\n---\nbody")
    monkeypatch.setattr(shim, "TEMPLATES_DIR", str(templates))
    with pytest.raises(SystemExit):
        shim.main(["run", "--json", "--bg", "subagent-eca", "task"])
    err = json.loads(capsys.readouterr().err)
    assert err["error"]["kind"] == "error"


def test_run_refuses_machines(shim, registry_entry, monkeypatch, capsys,
                              tmp_path):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "subagent-eca.md").write_text("---\n---\nbody")
    monkeypatch.setattr(shim, "TEMPLATES_DIR", str(templates))
    with pytest.raises(SystemExit):
        shim.main(["run", "--json", "--bg", "--on", "vm", "--name", "w1",
                   "subagent-eca", "task"])
    assert json.loads(capsys.readouterr().err)["error"]["kind"] == "error"


def test_ls_merges_real_terminals_with_eca_ones(shim, registry_entry,
                                                monkeypatch, capsys):
    real = {"hidden_finished": 2,
            "machines": [{"name": "vm"}],
            "terminals": [{"name": None, "address": "t3", "state": "live"}]}
    monkeypatch.setattr(shim, "real_hc_path", lambda: "/bin/echo")

    def fake_run(argv, **kw):
        class Done:
            returncode = 0
            stdout = json.dumps(real)
        return Done()

    monkeypatch.setattr(shim.subprocess, "run", fake_run)
    shim.main(["ls", "--json"])
    out = json.loads(capsys.readouterr().out)
    ids = {t.get("name") or t.get("address") for t in out["terminals"]}
    assert {"w1", "t3"} <= ids
    assert out["machines"] == [{"name": "vm"}]

    # --all also lists finished ECA terminals
    shim.os.makedirs(shim.CACHE_DIR, exist_ok=True)
    with open(shim.REGISTRY, "w") as f:
        json.dump({"version": 1, "terminals": {
            "w1": registry_entry,
            "old": dict(registry_entry, name="old", state="finished")}}, f)
    shim.main(["ls", "--all", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert {"w1", "old"} <= {t["name"] for t in out["terminals"]}


def test_install_wires_the_three_links(shim, monkeypatch, capsys):
    fake_real = "/opt/fake/bin/hc-real"
    monkeypatch.setattr(shim, "real_hc_path", lambda: fake_real)
    shim.main(["install"])
    bin_link = os.path.expanduser("~/.local/bin/hc")
    template_link = os.path.expanduser(
        "~/.config/herdr-core/templates/subagent-eca.md")
    assert os.path.islink(bin_link)
    assert os.path.realpath(bin_link) == shim.self_path()
    with open(os.path.expanduser("~/.config/eca-herdr/real-hc")) as f:
        assert f.read().strip() == fake_real
    assert os.path.islink(template_link)

    shim.main(["uninstall"])
    assert not os.path.lexists(bin_link)
    assert not os.path.lexists(template_link)
    assert not os.path.exists(
        os.path.expanduser("~/.config/eca-herdr/real-hc"))


def test_install_over_a_symlinked_hc_records_its_target_and_restores_it(
        shim, monkeypatch, tmp_path, capsys):
    # herdr-core installs ~/.local/bin/hc as a symlink to its binary: the
    # very link install replaces. Recording the link (not its target) made
    # every passthrough exec the shim itself, forever.
    real = tmp_path / "herdr-core" / "current" / "herdr-core"
    real.parent.mkdir(parents=True)
    real.write_text("#!/bin/sh\n")
    real.chmod(0o755)
    bin_link = tmp_path / ".local" / "bin" / "hc"
    bin_link.parent.mkdir(parents=True)
    bin_link.symlink_to(real)
    monkeypatch.setenv("PATH", f"{bin_link.parent}:/usr/bin:/bin")
    monkeypatch.delenv("HC_REAL_HC", raising=False)

    shim.main(["install"])
    assert os.path.realpath(bin_link) == shim.self_path()
    assert shim.real_hc_path() == str(real)

    shim.main(["uninstall"])
    assert os.readlink(bin_link) == str(real)  # herdr-core's link is back


def test_real_hc_path_never_returns_the_shim(shim, monkeypatch, tmp_path):
    # a stale record pointing at the shim, and the shim first on PATH
    os.makedirs(os.path.dirname(shim.REAL_HC_FILE), exist_ok=True)
    with open(shim.REAL_HC_FILE, "w") as f:
        f.write(shim.self_path())
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "hc").symlink_to(shim.self_path())
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HC_REAL_HC", raising=False)
    path = shim.real_hc_path()
    assert path is None or os.path.realpath(path) != shim.self_path()
