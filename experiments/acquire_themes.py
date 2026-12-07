"""Acquire the exact Bootswatch inputs listed in the tracked manifest."""

import argparse
import base64
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import tarfile
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data" / "bootswatch-5.3.8.json"


def load_manifest():
    return json.loads(MANIFEST_PATH.read_text())


def assets_directory(manifest):
    return ROOT / "data" / "raw" / f"bootswatch-{manifest['version']}"


def verify_asset(content, asset):
    if sha256(content).hexdigest() != asset["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {asset['archive_path']}")


def acquire(manifest, archive):
    integrity = "sha512-" + base64.b64encode(sha512(archive).digest()).decode("ascii")
    if integrity != manifest["archive_integrity"] or sha256(archive).hexdigest() != manifest["archive_sha256"]:
        raise ValueError("The Bootswatch archive failed the registry integrity check")

    verified = {}
    with tarfile.open(fileobj=BytesIO(archive), mode="r:gz") as package:
        for asset in [manifest["license_file"], *manifest["themes"].values()]:
            member = package.getmember(asset["archive_path"])
            if not member.isfile():
                raise ValueError(f"Expected a regular file: {member.name}")
            with package.extractfile(member) as stream:
                content = stream.read()
            verify_asset(content, asset)
            verified[asset["local_path"]] = content

    destination = assets_directory(manifest)
    for name, content in verified.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(destination.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use a previously downloaded npm archive")
    args = parser.parse_args()
    manifest = load_manifest()
    if args.archive:
        archive = args.archive.read_bytes()
    else:
        with urlopen(manifest["archive_url"], timeout=60) as response:
            archive = response.read()
    acquire(manifest, archive)


if __name__ == "__main__":
    main()
