"""Write guard that keeps accepted, hash-pinned artifacts from being overwritten in the real repository.

Several runners resume from, and rewrite in place, accepted checkpoints (`math7.run_part_a enumerate`,
`math10.run_math10`, `math10b.recover`, the research-finalization drivers). A write is refused when the target
lies inside a repository that is not a scratch clone and the target is git-tracked or listed in an accepted hash
manifest. Writes are allowed:

* outside the repository (temporary directories, `--out` targets elsewhere);
* to new, untracked, unpinned files;
* in a scratch clone made by `research_finalization/setup_scratch_clone.sh` (marker `.git/cvo-scratch-clone`);
* with the explicit override `CVO_ALLOW_PINNED_WRITE=1` (for a deliberate, reviewed rewrite).
"""
from functools import lru_cache
import os
from pathlib import Path
import subprocess

REPO = Path(__file__).resolve().parents[1]
MANIFESTS = ("paper/evidence/accepted_inputs.sha256", "paper/evidence/MAIN_CLAIMS_ARTIFACTS.sha256")
MARKER = "cvo-scratch-clone"
OVERRIDE = "CVO_ALLOW_PINNED_WRITE"


class PinnedArtifactError(RuntimeError):
    """Raised instead of overwriting an accepted artifact."""


def is_scratch_clone(root=REPO):
    return (Path(root) / ".git" / MARKER).is_file()


def override_enabled():
    return os.environ.get(OVERRIDE) == "1"


@lru_cache(maxsize=None)
def protected_paths(root=REPO):
    """Repository-relative POSIX paths that must not be overwritten: git-tracked files plus manifest entries."""
    root = Path(root)
    paths = set()
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True).stdout
        paths.update(p for p in out.decode("utf-8", "surrogateescape").split("\0") if p)
    except (OSError, subprocess.CalledProcessError):
        pass  # no git: fall back to the manifests alone
    for manifest in MANIFESTS:
        m = root / manifest
        if m.is_file():
            for line in m.read_text(encoding="utf-8").splitlines():
                parts = line.split(None, 1)
                if len(parts) == 2 and not line.startswith("#"):
                    paths.add(parts[1].strip().lstrip("*"))
    return frozenset(paths)


def is_protected(path, root=REPO):
    root = Path(root).resolve()
    try:
        rel = Path(path).resolve().relative_to(root).as_posix()
    except ValueError:
        return False
    return rel in protected_paths(root)


def check_write(path, root=REPO):
    """Raise PinnedArtifactError if writing `path` would overwrite an accepted artifact of the real repository."""
    if is_scratch_clone(root) or override_enabled():
        return
    if is_protected(path, root):
        raise PinnedArtifactError(
            f"refusing to overwrite accepted artifact {path}: run reproduction commands in a scratch clone "
            f"(research_finalization/setup_scratch_clone.sh) or set {OVERRIDE}=1 for a deliberate, reviewed rewrite")


def require_scratch(command, root=REPO):
    """Command-level guard for runners that rewrite accepted checkpoints and results in place."""
    if is_scratch_clone(root) or override_enabled():
        return
    raise SystemExit(
        f"{command} rewrites accepted, hash-pinned checkpoints and results in place; refusing in the real repository. "
        f"Run it in a scratch clone (research_finalization/setup_scratch_clone.sh) or set {OVERRIDE}=1 deliberately.")
