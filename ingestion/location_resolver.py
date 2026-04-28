"""
Resolves a free-text location string against the known zone list.
Shared by the ingestion pipeline (pickup zones from WhatsApp messages)
and the search UI (user-typed From/To fields).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).parent.parent / ".env")

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


_SYSTEM = """You are a location resolver for Stanford University ridesharing.

Given a user-provided location string and a list of known pickup zones, determine the best match.

Return ONLY valid JSON:
{
  "status": "matched" | "typo" | "new" | "invalid",
  "zone": "<exact known zone name, or null>",
  "new_name": "<canonical place name if status is 'new', else null>"
}

Status meanings:
- matched: input clearly refers to a known zone (exact name, abbreviation, or alias — e.g. "sfo" = "SFO / Airport", "main campus" = "Stanford Main Campus", "gsb" = "GSB / Schwab")
- typo: input is a misspelling of a known zone (e.g. "stanfrd campus" → "Stanford Main Campus")
- new: input is a real geographic place not in the known list (e.g. "SJC", "Oakland Airport", "Downtown SF", "Berkeley", "San Jose")
- invalid: input is not a location at all (random text, person names, etc.)

For "matched" and "typo" set zone to the exact known zone name. For "new" set new_name to a clean canonical place name. Set unused fields to null."""


def resolve_location(raw: str, known_zones: list[str]) -> dict:
    """
    Returns: {"status": matched|typo|new|invalid, "zone": str|None, "new_name": str|None}
    """
    raw_stripped = raw.strip()
    if not raw_stripped:
        return {"status": "invalid", "zone": None, "new_name": None}

    # Fast path: exact case-insensitive match
    for zone in known_zones:
        if raw_stripped.lower() == zone.lower():
            return {"status": "matched", "zone": zone, "new_name": None}

    # Fast path: unique substring match (min 3 chars to avoid ambiguous short strings)
    if len(raw_stripped) >= 3:
        matches = [z for z in known_zones if raw_stripped.lower() in z.lower()]
        if len(matches) == 1:
            return {"status": "matched", "zone": matches[0], "new_name": None}

    zone_list = "\n".join(f"  - {z}" for z in known_zones)
    prompt = f"Known zones:\n{zone_list}\n\nUser input: \"{raw_stripped}\""

    try:
        response = _get_client().chat.completions.create(
            model="gpt-4o-mini",
            max_tokens=150,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": prompt},
            ],
        )
        text = response.choices[0].message.content.strip()
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        return json.loads(text)
    except Exception:
        return {"status": "invalid", "zone": None, "new_name": None}
