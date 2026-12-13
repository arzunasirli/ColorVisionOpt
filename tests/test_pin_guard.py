"""The write guard must keep accepted checkpoints intact in the real repository and allow scratch-clone runs."""

import ast
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from math7 import pin_guard  # noqa: E402
from math7.pareto_boxes import Enumerator  # noqa: E402

ACCEPTED = ROOT / "math7/state/darkly-8.followup.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(autouse=True)
def no_override(monkeypatch):
    monkeypatch.delenv(pin_guard.OVERRIDE, raising=False)


def empty_enumerator():
    return Enumerator(lambda box: None)


def test_save_refuses_to_overwrite_accepted_checkpoint():
    if pin_guard.is_scratch_clone():
        pytest.skip("running inside a scratch clone, where rewrites are allowed")
    before = sha(ACCEPTED)
    with pytest.raises(pin_guard.PinnedArtifactError):
        empty_enumerator().save(ACCEPTED)
    assert sha(ACCEPTED) == before
    assert not Path(str(ACCEPTED) + ".tmp").exists()


def test_manifest_entries_are_protected_even_if_untracked():
    pinned = pin_guard.protected_paths()
    assert "research_finalization/r6g/state/darkly-16.r6g.json" in pinned
    assert "requirements-phase1a.lock" in pinned        # listed in MAIN_CLAIMS_ARTIFACTS.sha256


def test_save_outside_repository_and_to_new_files_is_allowed(tmp_path):
    empty_enumerator().save(tmp_path / "state.json")
    assert (tmp_path / "state.json").exists()
    assert not pin_guard.is_protected(ROOT / "math7/state/__never_tracked__.json")


def _fake_repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "state.json").write_text("{}")
    subprocess.run(["git", "-C", str(tmp_path), "add", "state.json"], check=True)
    return tmp_path / "state.json"


def test_scratch_marker_and_override_allow_rewrites(tmp_path, monkeypatch):
    target = _fake_repo(tmp_path)
    with pytest.raises(pin_guard.PinnedArtifactError):
        pin_guard.check_write(target, root=tmp_path)
    with pytest.raises(SystemExit):
        pin_guard.require_scratch("demo", root=tmp_path)
    monkeypatch.setenv(pin_guard.OVERRIDE, "1")
    pin_guard.check_write(target, root=tmp_path)
    monkeypatch.delenv(pin_guard.OVERRIDE)
    (tmp_path / ".git" / pin_guard.MARKER).touch()
    pin_guard.check_write(target, root=tmp_path)
    pin_guard.require_scratch("demo", root=tmp_path)


@pytest.mark.parametrize("module", ["math7/run_part_a.py", "math10/run_math10.py", "math10b/recover.py"])
def test_rewriting_runners_guard_their_entry_point(module):
    tree = ast.parse((ROOT / module).read_text(encoding="utf-8"))
    main = [n for n in tree.body if isinstance(n, ast.If) and "__main__" in ast.unparse(n.test)]
    assert main and "require_scratch(" in ast.unparse(main[0])


def test_scratch_setup_writes_marker():
    script = (ROOT / "research_finalization/setup_scratch_clone.sh").read_text(encoding="utf-8")
    assert f"touch .git/{pin_guard.MARKER}" in script
