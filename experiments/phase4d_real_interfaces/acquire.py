"""Fetch the official runtime assets with known checksums, without replacing local data."""

from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

SOURCES = Path(__file__).resolve().parent / "sources"


def verify(data, digest, label):
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 did not match: {label}")


def inventory():
    return json.loads((SOURCES / "inventory.json").read_text())


def main():
    runtime = SOURCES / "runtime"
    runtime.mkdir(exist_ok=True)
    for url, record in inventory()["runtime_local_only"].items():
        path = runtime / record["file"]
        if path.exists():
            verify(path.read_bytes(), record["sha256"], path.name)
            continue
        with urlopen(url, timeout=30) as request:
            data = request.read()
        verify(data, record["sha256"], path.name)
        path.write_bytes(data)


if __name__ == "__main__":
    main()
