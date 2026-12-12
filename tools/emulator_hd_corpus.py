"""Contract shared by the model runners for native HD emulator screenshots."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

HD_ROOT = "/recvol/emulator-hd-v1"
HD_MARKER = {"source": "bper-emulator-native-hd", "version": 1}
HD_SIZES = {"wide": (1912, 1012), "scheda": (1920, 945)}
ROLES = frozenset({"addestramento", "controllo", "test"})


@dataclass(frozen=True)
class HDScreen:
    id: str
    practice: str
    role: str
    file: str
    kind: str
    size: tuple[int, int]
    sha256: str = ""


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=";"))


def validate_geometry(geometry: str, size: tuple[int, int]) -> None:
    if HD_SIZES.get(geometry) != size:
        raise ValueError(f"Expected a native HD emulator screenshot, got {geometry} {size}")


def read_hd_corpus(root: Path) -> list[HDScreen]:
    marker = root / "corpus.json"
    if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8")) != HD_MARKER:
        raise ValueError(f"Missing native HD emulator provenance: {marker}")
    roles: dict[str, str] = {}
    for row in _read_csv(root / "pratiche.csv"):
        practice, role = row["Pratica"], row["Ruolo"]
        if practice in roles or role not in ROLES:
            raise ValueError(f"Invalid or duplicate practice role: {practice} ({role})")
        roles[practice] = role
    meta = json.loads((root / "screen_meta.json").read_text(encoding="utf-8"))
    screens = []
    seen = set()
    for row in _read_csv(root / "schermate.csv"):
        screen, practice = row["Schermata"], row["Pratica"]
        if screen in seen or screen.split("/", 1)[0] != practice or row["File"] != f"pratiche/{screen}.png":
            raise ValueError(f"Invalid or duplicate screen: {screen}")
        seen.add(screen)
        size = int(row["Larghezza"]), int(row["Altezza"])
        entry = meta[screen.replace("/", "__")]
        validate_geometry(entry["geometry"], size)
        screens.append(HDScreen(screen, practice, roles[practice], row["File"], entry["kind"], size,
                                row.get("SHA256", "")))
    if set(roles) != {shot.practice for shot in screens}:
        raise ValueError("Some emulator practices have no captured screens")
    return screens
