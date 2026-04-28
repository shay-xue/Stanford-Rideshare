"""
Ride ranking — scores DB messages against a user query.

Scoring components:
  - Direction match (40 %): exact match = 1.0; same axis (outbound/to_sfo) = 0.7; mismatch = 0.2
  - Zone overlap    (35 %): same zone = 1.0; adjacent = 0.7; 2 hops = 0.4; 3+ = 0.1
  - Time proximity  (25 %): delta <= 90 min barely penalised; soft decay beyond 90 min
Final score multiplied by LLM extraction confidence so low-confidence posts
surface at the bottom rather than being dropped.
"""

from __future__ import annotations

import math
from collections import deque
from datetime import datetime

from config import ZONE_ADJACENCY


# ── Zone adjacency scoring ────────────────────────────────────────────────────

def _zone_hops(a: str, b: str) -> int:
    """BFS hop count between two zones; returns 99 if no path."""
    if a == b:
        return 0
    visited = {a}
    queue: deque[tuple[str, int]] = deque([(a, 0)])
    while queue:
        node, depth = queue.popleft()
        for neighbour in ZONE_ADJACENCY.get(node, []):
            if neighbour == b:
                return depth + 1
            if neighbour not in visited:
                visited.add(neighbour)
                queue.append((neighbour, depth + 1))
    return 99


_HOP_SCORES = {0: 1.0, 1: 0.7, 2: 0.4}


def zone_score(query_zone: str | None, ride_zone: str | None) -> float:
    if not query_zone or not ride_zone:
        return 0.5
    return _HOP_SCORES.get(_zone_hops(query_zone, ride_zone), 0.1)


# ── Time proximity scoring ────────────────────────────────────────────────────

def time_score(query_dt: datetime | None, ride_dt: datetime | None) -> float:
    if query_dt is None or ride_dt is None:
        return 0.25  # unknown departure times score poorly, not neutrally
    delta = abs((ride_dt - query_dt).total_seconds()) / 60.0
    if delta <= 90:
        return 1.0 - (delta / 90) * 0.1   # 1.0 → 0.9 within the window
    return 0.9 * math.exp(-(delta - 90) / 120)  # steeper decay past 90 min


# ── Direction matching ────────────────────────────────────────────────────────

def direction_score(query_direction: str, ride_direction: str | None) -> float:
    if not ride_direction:
        return 0.4
    if ride_direction == query_direction:
        return 1.0
    outbound = {"to_sfo", "outbound"}
    inbound  = {"from_sfo", "inbound"}
    if query_direction in outbound and ride_direction in outbound:
        return 0.7
    if query_direction in inbound and ride_direction in inbound:
        return 0.7
    return 0.2


# ── Main ranking function ─────────────────────────────────────────────────────

def rank_rides(
    messages: list[dict],
    zone: str,
    date_str: str,
    time_str: str,
    direction: str,
    top_n: int = 5,
) -> list[dict]:
    """
    Score and rank ride posts against the user's query.

    Args:
        messages:  All messages from the DB (whatsapp + manual).
        zone:      User's pickup/dropoff zone (one of STANFORD_ZONES).
        date_str:  Desired date 'YYYY-MM-DD'.
        time_str:  Desired time 'HH:MM'.
        direction: 'to_sfo', 'from_sfo', 'outbound', or 'inbound'.
        top_n:     Max results to return.

    Returns message dicts each augmented with a float 'score' in [0, 1].
    """
    if not messages:
        return []

    query_dt = None
    for _fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            query_dt = datetime.strptime(f"{date_str} {time_str}", _fmt)
            break
        except ValueError:
            continue

    _MAX_DELTA_MIN = 90  # hard cutoff: exclude rides more than 90 min from query time

    scored = []
    for msg in messages:
        ride_dt = None
        if msg.get("departure_time"):
            try:
                ride_dt = datetime.strptime(msg["departure_time"], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass

        # Hard cutoff: skip rides outside the 4-hour window when both times are known
        if query_dt and ride_dt:
            if abs((ride_dt - query_dt).total_seconds()) / 60.0 > _MAX_DELTA_MIN:
                continue

        d = direction_score(direction, msg.get("direction"))
        z = zone_score(zone, msg.get("pickup_zone"))
        t = time_score(query_dt, ride_dt)
        conf = float(msg.get("confidence") or 0.5)

        raw   = 0.35 * d + 0.25 * z + 0.40 * t
        final = round(raw * conf, 4)

        scored.append({**msg, "score": final})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_n]
