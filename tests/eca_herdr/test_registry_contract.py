"""The registry is a contract between two programs: eca-herdr.el writes it,
the shim reads it. The other tests feed the shim a hand-written registry;
these write it with the real elisp writer (emacs --batch, eca stubbed out)
so the hand-written shape cannot drift from what Emacs actually produces.
Skipped when emacs, dash or the eca-emacs checkout is missing."""

import glob
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ECA_EMACS = Path(os.environ.get("ECA_EMACS_DIR",
                                Path.home() / "code" / "eca-emacs"))
ELISP = ECA_EMACS / "eca-herdr.el"
DASH = next(iter(sorted(glob.glob(str(Path.home() / ".emacs.d/elpa/dash-*")))),
            None)

pytestmark = pytest.mark.skipif(
    not (shutil.which("emacs") and ELISP.exists() and DASH),
    reason="needs emacs, dash and eca-emacs/eca-herdr.el")


def elisp(registry_file, *forms):
    """Run FORMS against eca-herdr.el with its registry at REGISTRY_FILE."""
    program = (f'(progn (setq eca-herdr--registry-file "{registry_file}") '
               + " ".join(forms) + ")")
    subprocess.run(["emacs", "--batch", "-L", DASH,
                    "--eval", "(progn (provide 'eca) (provide 'eca-chat))",
                    "-l", str(ELISP), "--eval", program],
                   check=True, capture_output=True, text=True)


ATTACH = ('(eca-herdr--registry-write (list (cons "w1" (list'
          ' :chat-id "7" :buffer "*b*" :template "subagent-eca"'
          ' :title "w1: t" :cwd "/repo" :state "live" :turns-expected 1'
          ' :turns-done 0 :created-ms 5 :finished-ms nil))))')


def test_shim_reads_what_elisp_writes(shim):
    elisp(shim.REGISTRY, ATTACH)
    entry = shim.resolve("w1")
    shape = shim.terminal_shape(entry, None, {}, None)
    assert shape["name"] == shape["address"] == "w1"
    assert shape["state"] == "live" and shape["template"] == "subagent-eca"
    assert shape["created_ms"] == 5 and shape["cwd"] == "/repo"


def test_elisp_updates_reach_the_shim(shim):
    # The finished-turn hook and the buffer-kill hook both go through
    # eca-herdr--update-entry on an entry read back from disk.
    elisp(shim.REGISTRY, ATTACH,
          '(eca-herdr--update-entry "w1" (lambda (e)'
          ' (plist-put e :turns-done (1+ (plist-get e :turns-done)))))',
          '(eca-herdr--update-entry "w1" (lambda (e)'
          ' (plist-put e :state "finished")))')
    entry = shim.resolve("w1")
    assert entry["turns-done"] == 1 and entry["state"] == "finished"


def test_an_emptied_registry_reads_as_no_terminals(shim):
    elisp(shim.REGISTRY, ATTACH,
          '(eca-herdr--update-entry "w1" (lambda (_) nil))')
    assert shim.registry_read() == {"terminals": {}}
    assert shim.resolve("w1") is None
