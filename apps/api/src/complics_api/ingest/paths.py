"""Repository paths used by the ingestion pipeline."""

from pathlib import Path


def repo_root() -> Path:
    """Walk up from this file to the directory that holds `data/` and `apps/`."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "apps").is_dir() and (parent / "data").is_dir():
            return parent
    msg = "could not locate repository root (no apps/ and data/ above this file)"
    raise RuntimeError(msg)


ROOT = repo_root()
DATA = ROOT / "data"
RAW = DATA / "raw"
PARSED = DATA / "parsed"
BUILD = DATA / "build"
PROFILES = DATA / "profiles"
MANIFEST = DATA / "manifest.yaml"
FORMS = DATA / "forms.yaml"
BASELINE = DATA / "parse_baseline.json"
EMBEDDINGS = DATA / "embeddings"
