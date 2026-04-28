"""
LLM extraction layer — sends raw WhatsApp messages to Claude API and
returns structured ride fields.

Ambiguous messages are kept with low confidence rather than dropped,
preserving recall while signaling uncertainty.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).parent.parent / ".env")

_client: OpenAI | None = None

def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


_PROMPT_PATH = Path(__file__).parent / "system_prompt.txt"

_BATCH_SIZE = 20


def _apply_relative_date(msg: dict, departure_time: str | None) -> str | None:
    """
    Deterministically correct the departure date when the message contains a
    relative day word (tomorrow, day after tomorrow, tonight, today).
    The LLM handles the time component reliably; the date shift is enforced here.
    """
    if not departure_time or not msg.get("date_posted"):
        return departure_time
    try:
        post_date = datetime.fromisoformat(msg["date_posted"]).date()
        dep_dt    = datetime.strptime(departure_time, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return departure_time

    text = msg.get("message", "").lower()

    if "day after tomorrow" in text or "in 2 days" in text:
        offset = 2
    elif "tomorrow" in text:
        offset = 1
    elif "tonight" in text or "today" in text:
        offset = 0
    else:
        return departure_time  # no relative word — trust the LLM

    expected = post_date + timedelta(days=offset)
    if dep_dt.date() != expected:
        dep_dt = dep_dt.replace(year=expected.year, month=expected.month, day=expected.day)

    return dep_dt.strftime("%Y-%m-%d %H:%M:%S")


def _build_system_prompt() -> str:
    from config import get_all_zones
    zones = get_all_zones()
    zone_list = "\n".join(f"  - {z}" for z in zones)
    template = _PROMPT_PATH.read_text()
    return template.replace("{zone_list}", zone_list)


def extract_rides(raw_messages: list[dict]) -> list[dict]:
    """
    raw_messages: list of dicts with keys: date_posted, time_posted, sender, message
    Returns the same list enriched with: direction, departure_time, pickup_zone,
    destination, available_seats, confidence, source='whatsapp'
    """
    results: list[dict] = []
    for start in range(0, len(raw_messages), _BATCH_SIZE):
        batch = raw_messages[start : start + _BATCH_SIZE]
        enriched = _extract_batch(batch)
        results.extend(enriched)
    return results


def _extract_batch(batch: list[dict]) -> list[dict]:
    from config import get_all_zones, add_zone
    from ingestion.location_resolver import resolve_location

    lines = []
    for i, msg in enumerate(batch):
        lines.append(
            f"MSG_{i}: [{msg['date_posted']} {msg['time_posted']}] {msg['message']}"
        )
    prompt = "\n\n".join(lines)

    try:
        response = _get_client().chat.completions.create(
            model="gpt-4o-mini",
            max_tokens=4096,
            messages=[
                {"role": "system", "content": _build_system_prompt()},
                {"role": "user",   "content": prompt},
            ],
        )
        raw = response.choices[0].message.content.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        extractions: list[dict[str, Any]] = json.loads(raw)
        extraction_map = {int(e["msg_id"]): e for e in extractions}
    except Exception:
        extraction_map = {}

    known_zones = get_all_zones()

    enriched = []
    for i, msg in enumerate(batch):
        ext = extraction_map.get(i, {})
        pickup_zone = ext.get("pickup_zone")

        if pickup_zone and pickup_zone not in known_zones:
            resolved = resolve_location(pickup_zone, known_zones)
            if resolved["status"] in ("matched", "typo"):
                pickup_zone = resolved["zone"]
            elif resolved["status"] == "new":
                add_zone(resolved["new_name"])
                known_zones.append(resolved["new_name"])
                pickup_zone = resolved["new_name"]
            else:
                pickup_zone = None

        departure_time = _apply_relative_date(msg, ext.get("departure_time"))

        enriched.append({
            **msg,
            "direction":       ext.get("direction"),
            "departure_time":  departure_time,
            "pickup_zone":     pickup_zone,
            "destination":     ext.get("destination"),
            "available_seats": ext.get("available_seats"),
            "confidence":      float(ext.get("confidence", 0.0)),
            "source":          "whatsapp",
        })
    return enriched
