"""Fetch pinned runtime assets with curl and verify SHA-256 (fallback when Python's urllib cannot verify TLS)."""
import hashlib, json, subprocess, sys
from pathlib import Path
inv = Path(sys.argv[1]); dest = Path(sys.argv[2]); dest.mkdir(exist_ok=True)
for url, rec in json.loads((inv).read_text())["runtime_local_only"].items():
    p = dest / rec["file"]
    if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == rec["sha256"]:
        print("ok (cached)", rec["file"]); continue
    b = subprocess.run(["curl", "-fsSL", "--max-time", "60", url], capture_output=True, check=True).stdout
    assert hashlib.sha256(b).hexdigest() == rec["sha256"], rec["file"]
    p.write_bytes(b); print("ok (fetched)", rec["file"])
