STANFORD_ZONES = [
    "Stanford Main Campus",
    "GSB / Schwab",
    "EVGR / East Campus",
    "Palo Alto",
    "Menlo Park",
    "Mountain View",
    "Redwood City",
    "SFO / Airport",
]

# Geographic adjacency graph — zones connected by one hop are within ~10 min of each other
# Adjacency = reachable within ~10 min drive / ~5 miles without highway
# Distances verified against Google Maps driving times:
#   Main Campus <-> GSB/Schwab       ~0.3 mi  (same campus)
#   Main Campus <-> EVGR             ~0.7 mi  (same campus)
#   GSB/Schwab  <-> EVGR             ~0.8 mi  (same campus, added direct link)
#   Main Campus <-> PA Downtown      ~1.5 mi
#   GSB/Schwab  <-> PA Downtown      ~1.2 mi
#   PA Downtown <-> Menlo Park       ~1.5 mi
#   PA Downtown <-> Mountain View    ~6.0 mi  (same 101/El Camino corridor)
#   Menlo Park  <-> Redwood City     ~7.0 mi  (direct 101 connection)
#   Menlo Park  <-> Mountain View    ~7.0 mi  (added direct link)
import json
from pathlib import Path

_CUSTOM_ZONES_PATH = Path(__file__).parent / "custom_zones.json"


def get_all_zones() -> list[str]:
    zones = STANFORD_ZONES[:]
    if _CUSTOM_ZONES_PATH.exists():
        try:
            zones.extend(json.loads(_CUSTOM_ZONES_PATH.read_text()))
        except Exception:
            pass
    return zones


def add_zone(name: str) -> None:
    existing: list[str] = []
    if _CUSTOM_ZONES_PATH.exists():
        try:
            existing = json.loads(_CUSTOM_ZONES_PATH.read_text())
        except Exception:
            pass
    if name not in existing and name not in STANFORD_ZONES:
        existing.append(name)
        _CUSTOM_ZONES_PATH.write_text(json.dumps(existing, indent=2))


ZONE_ADJACENCY: dict[str, list[str]] = {
    "Stanford Main Campus": [
        "GSB / Schwab",
        "EVGR / East Campus",
        "Palo Alto",
    ],
    "GSB / Schwab": [
        "Stanford Main Campus",
        "EVGR / East Campus",
        "Palo Alto",
    ],
    "EVGR / East Campus": [
        "Stanford Main Campus",
        "GSB / Schwab",
        "Palo Alto",
    ],
    "Palo Alto": [
        "Stanford Main Campus",
        "GSB / Schwab",
        "Menlo Park",
        "Mountain View",
    ],
    "Menlo Park": [
        "Palo Alto",
        "Mountain View",
        "Redwood City",
    ],
    "Mountain View": [
        "Palo Alto",
        "Menlo Park",
    ],
    "Redwood City": [
        "Menlo Park",
    ],
}
