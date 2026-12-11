"""Download the predeclared external pages (SELECTION.md) and the same-repository files they reference, at pinned commits.

    python3 experiments/phase5a7_final_release/fetch_sources.py

Files go to `external_sources/` (git-ignored). The manifest `external/SOURCES.json` (committed) records the repository,
commit SHA, licence, every file URL and its SHA-256, and references that were not fetched (other hosts or missing files).
"""
import hashlib
import json
import re
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
OUT = HERE / "external_sources"
UA = {"User-Agent": "cvo-research-client"}
PAGES = {"spectre_labels": ("picturepan2/spectre", "master", "docs/elements/labels.html"),
         "spectre_pagination": ("picturepan2/spectre", "master", "docs/components/pagination.html"),
         "semanticui_bootstrap": ("Semantic-Org/Semantic-UI", "master", "examples/bootstrap.html")}
REJECTED = {"materialize_pagination": {"repository": "https://github.com/Dogfalo/materialize", "branch": "v1-dev", "commit": "824e78248b",
                                       "page": "pagination.html", "reason": "fails C2: HTTP 404 at the pinned commit (Jade sources need a build)"}}
SELECTION_COUNTS = {"semanticui_bootstrap": "8 class-token occurrences of {positive, negative, warning, error, success, active}; "
                                            "next: components/menu.html 6, components/table.html 6"}
REF = re.compile(r"""(?:href|src)\s*=\s*["']([^"'#?]+)""", re.I)
CSSREF = re.compile(r"""url\(\s*["']?([^"')#?]+)""", re.I)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def main():
    manifest = {"note": "MIT-licensed upstream sources, pinned. Downloaded files are kept local (not committed).", "pages": {}}
    shas = {}
    for key, (repo, branch, page) in PAGES.items():
        if repo not in shas:
            meta = json.loads(get(f"https://api.github.com/repos/{repo}/commits/{branch}"))
            lic = json.loads(get(f"https://api.github.com/repos/{repo}/license"))
            shas[repo] = {"sha": meta["sha"], "license": lic["license"]["spdx_id"], "license_path": lic["path"]}
        sha = shas[repo]["sha"]
        root = OUT / repo.replace("/", "__") / sha
        files, skipped, queue, done = [], [], [page, shas[repo]["license_path"]], set()
        while queue:
            rel = queue.pop(0)
            if rel in done:
                continue
            done.add(rel)
            url = f"https://raw.githubusercontent.com/{repo}/{sha}/{rel}"
            try:
                data = get(url)
            except urllib.error.HTTPError as e:
                skipped.append({"path": rel, "reason": f"HTTP {e.code}"})
                continue
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            files.append({"path": rel, "url": url, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
            if rel == page or rel.endswith(".css"):
                pattern = REF if rel.endswith(".html") else CSSREF
                for ref in pattern.findall(data.decode("utf-8", "replace")):
                    if re.match(r"^[a-z]+:|^//|^data:|^mailto:", ref, re.I):
                        skipped.append({"path": ref, "reason": "other host or scheme (blocked at load)"})
                        continue
                    target = str(PurePosixPath(rel).parent / ref)
                    parts = []
                    for p in target.split("/"):
                        if p == "..":
                            parts = parts[:-1]
                        elif p not in (".", ""):
                            parts.append(p)
                    target = "/".join(parts)
                    if rel.endswith(".html") and not re.search(r"\.(css|js|png|jpe?g|svg|gif|woff2?|ttf|ico)$", target):
                        continue                               # page links to other pages are not needed to render
                    queue.append(target)
        manifest["pages"][key] = {"repository": f"https://github.com/{repo}", "branch": branch, "commit": sha,
                                  "license": shas[repo]["license"], "page": page, "files": files, "not_fetched": skipped}
    manifest["rejected"], manifest["selection_counts"] = REJECTED, SELECTION_COUNTS
    (HERE / "external").mkdir(exist_ok=True)
    (HERE / "external" / "SOURCES.json").write_text(json.dumps(manifest, indent=1) + "\n")
    for k, v in manifest["pages"].items():
        print(k, v["commit"][:10], v["license"], len(v["files"]), "files,", len(v["not_fetched"]), "not fetched:",
              [s["path"] for s in v["not_fetched"]][:6])


if __name__ == "__main__":
    main()
