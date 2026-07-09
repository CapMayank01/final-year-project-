from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path

from aura_model_prep.config import ASSETS, ANDROID_ASSETS
from aura_model_prep.io import read_json, sha256_file, write_json


@dataclass(frozen=True)
class ManifestEntry:
    name: str
    path: str
    sha256: str
    bytes: int
    description: str


def update_manifest(entry: ManifestEntry) -> None:
    manifest_path = ANDROID_ASSETS / ASSETS.manifest
    if manifest_path.exists():
        payload = read_json(manifest_path)
    else:
        payload = {"version": 1, "assets": []}

    entries = [item for item in payload["assets"] if item["name"] != entry.name]
    entries.append(asdict(entry))
    payload["assets"] = sorted(entries, key=lambda item: item["name"])
    write_json(manifest_path, payload)


def manifest_entry(name: str, path: Path, description: str) -> ManifestEntry:
    relative = path.relative_to(ANDROID_ASSETS).as_posix()
    return ManifestEntry(
        name=name,
        path=relative,
        sha256=sha256_file(path),
        bytes=path.stat().st_size,
        description=description,
    )
