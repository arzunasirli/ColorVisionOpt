#!/usr/bin/env bash
# Create a clean SCRATCH clone for reproduction runs, so accepted checkpoints and results can never be overwritten.
#
#   research_finalization/setup_scratch_clone.sh DEST [--include-working-tree] [--skip-install] [--with-browser]
#
# DEST must be outside this repository and empty or absent. Steps: portable CPython 3.13 discovery (no hard-coded
# Homebrew path); `git clone --local` of the current HEAD (add --include-working-tree to also copy uncommitted tracked
# and untracked files); project env (hash-locked); isolated CP-SAT env; optional pinned Chromium; the Sharma CIEDE2000
# reference file (SHA-256 from data/phase1b-sources.json); both accepted hash manifests.
# Run reproduction commands INSIDE DEST. Never run `enumerate`, `run_math10` or `math10b.recover` in the real repository:
# they resume from, and rewrite, the accepted checkpoints in math7/state, math10/state and math10b/state.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${1:-}"; shift || true
OVERLAY=0; INSTALL=1; BROWSER=0
for a in "$@"; do case "$a" in
  --include-working-tree) OVERLAY=1;; --skip-install) INSTALL=0;; --with-browser) BROWSER=1;;
  *) echo "unknown option $a" >&2; exit 2;; esac; done
[ -n "$DEST" ] || { echo "usage: $0 DEST [--include-working-tree] [--skip-install] [--with-browser]" >&2; exit 2; }
PARENT="$(cd "$(dirname "$DEST")" 2>/dev/null && pwd)" || { echo "parent directory of DEST must exist" >&2; exit 2; }
DEST="$PARENT/$(basename "$DEST")"
case "$DEST/" in "$REPO"/*) echo "refusing: DEST is inside the repository" >&2; exit 2;; esac
if [ -e "$DEST" ] && [ -n "$(ls -A "$DEST")" ]; then echo "refusing: DEST is not empty" >&2; exit 2; fi
mkdir -p "$DEST"

PY=""
for c in python3.13 python3 python; do
  p="$(command -v "$c" 2>/dev/null || true)"; [ -n "$p" ] || continue
  if [ "$("$p" -c 'import sys; print("%d.%d" % sys.version_info[:2])')" = "3.13" ]; then PY="$p"; break; fi
done
[ -n "$PY" ] || { echo "CPython 3.13 not found on PATH (reference: 3.13.11)" >&2; exit 3; }
echo "python: $PY ($("$PY" -c 'import platform; print(platform.python_version())'))"

git clone -q --local --no-hardlinks "$REPO" "$DEST"
echo "cloned $(git -C "$DEST" rev-parse --short HEAD) from $(git -C "$REPO" branch --show-current)"
if [ "$OVERLAY" = 1 ]; then
  (cd "$REPO" && { git ls-files -m; git ls-files -o --exclude-standard; } | sort -u | grep -v '^$' | \
     while IFS= read -r f; do [ -f "$f" ] && mkdir -p "$DEST/$(dirname "$f")" && cp -p "$f" "$DEST/$f"; done)
  echo "overlaid uncommitted files from the working tree"
fi
cd "$DEST"
# Mark this clone as scratch: math7/pin_guard.py then allows runners to rewrite its (copied) accepted checkpoints.
# The marker lives inside .git, so it is never tracked and never copied back by --include-working-tree.
touch .git/cvo-scratch-clone

if [ "$INSTALL" = 1 ]; then
  "$PY" -m venv .venv
  .venv/bin/python -m pip --disable-pip-version-check install -q --require-hashes --only-binary=:all: -r requirements-phase1a.lock
  .venv/bin/python -m pip --disable-pip-version-check check
  "$PY" -m venv math13/.venv
  math13/.venv/bin/python -m pip --disable-pip-version-check install -q -r math13/requirements-math13.lock
  if [ "$BROWSER" = 1 ]; then
    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -m playwright install --only-shell chromium
  fi
fi

# Sharma CIEDE2000 reference data (git-ignored; required by tests/test_color_metrics.py)
mkdir -p data/raw/references
"$PY" - <<'PYEOF'
import hashlib, json, subprocess
from pathlib import Path
s = json.loads(Path("data/phase1b-sources.json").read_text())["sharma_2005"]
dest = Path(s["local_path"])
if not dest.exists():
    dest.write_bytes(subprocess.run(["curl", "-fsSL", "--max-time", "120", s["data_url"]], capture_output=True, check=True).stdout)
assert hashlib.sha256(dest.read_bytes()).hexdigest() == s["sha256"], "Sharma reference file hash mismatch"
print("sharma reference file: sha256 ok")
PYEOF

verify() {  # $1 label, stdin: lines for shasum -c
  local bad; bad="$(LC_ALL=C shasum -a 256 -c 2>&1 | grep -v ': OK$' || true)"
  if [ -n "$bad" ]; then echo "$1: FAILED"; echo "$bad"; exit 4; fi
  echo "$1: all OK"
}
verify accepted_inputs.sha256 < paper/evidence/accepted_inputs.sha256
grep -v '^#' paper/evidence/MAIN_CLAIMS_ARTIFACTS.sha256 | verify MAIN_CLAIMS_ARTIFACTS.sha256
echo "ready: cd $DEST"
