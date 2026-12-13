# External data: acquisition, hashes and redistribution

`external_validation/phase4a/analyze.py` reads four third-party archives from `external_validation/raw/`, which is git-ignored
(`external_validation/.gitignore`). **Raw files are never redistributed by this repository.** Fetch and verify them with:

```sh
python3 external_validation/fetch_raw.py                 # download missing files, check SHA-256 (about 350 MB)
python3 external_validation/fetch_raw.py --verify-only   # check files already present
PYTHONPATH=src:. MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B external_validation/phase4a/analyze.py
```

The URLs, sizes and hashes below are copied from `dataset_inventory.json` (review date 2026-12-08). The procedure was
executed in a clean clone on 2026-12-12: all four SHA-256 values matched, the Zenodo MD5 matched, and `analyze.py` then rewrote
every output byte for byte identically to the committed files. The script tries `curl` first because Python's `urllib` could not
verify TLS behind the sandbox proxy used for that run.

| File in `raw/` | Source | Size (bytes) | SHA-256 | Licence and redistribution |
| --- | --- | ---: | --- | --- |
| `osf-data.zip` | Kawakita et al., OSF project 9xwr2, `https://osf.io/download/7ndtz/` | 4,579,767 | `96679e694a7affcf8f75fdac3df9f047f3165defe06f94af87760bfe1015efd6` | **No licence declared** by the OSF project. Public access only; keep local, do not redistribute. |
| `osf-code.zip` | same project, `https://osf.io/download/vj475/` | 152,773,612 | `08db6558c67e7adc5902a4f9802a8a5fee09833dc11fc1cb4e7d0dad032e1cbb` | Same as above (contains raw behavioural session exports). |
| `regan.zip` | Secondary transcription of Regan, Reffin and Mollon (1994) Tables 1–2, `https://grkmyldz148.github.io/color-perception-datasets/downloads/regan_1994_cvd_ellipses.zip` | 3,395 | `c2069c14f97fb682a9c19368e14364fbbca2ecef08e527a77c585d788ca8ff23` | **No explicit redistribution grant verified.** The transcription asks for citation and describes factual results. Keep local. |
| `open_data.zip` | AndroWatts, Zenodo record 14314943, `https://zenodo.org/api/records/14314943/files/open_data.zip/content` | 192,671,263 | `cb7344162bc49a668739d8e739f2f9650562024790d1f4572b3da2f32fe86a3e` (publisher MD5 `4f27acd5e9c10d805ac2a375fc69fe97`) | CC BY 4.0. Cite the dataset; redistribution is permitted with attribution, but this repository still keeps it local. |

**Limits of what these data support.** Kawakita ratings come from online observers on personal screens, with nominal RGB decoded as sRGB.
Regan gives discrimination-ellipse orientations for 26 people (one acquired tritanope). AndroWatts is one Pixel 8 with screenshot mean RGB.
They support rank and direction agreement only. They do not validate absolute power, a physical battery effect or human usability, and
no such measurement was performed in this project. Other candidate datasets in `dataset_inventory.json` (Togashi, Hathibelagal,
DisplayPower2k, OLED-EQ) are not read by `analyze.py` and are not part of the reproduction.
