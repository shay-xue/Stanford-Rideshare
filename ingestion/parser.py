"""
WhatsApp export parser for Stanford rideshare messages.

Line format:  [M/D/YY, H:MM:SS AM/PM] ~ Name: message text

Responsibility: split the export into raw {timestamp, sender, message} records
and filter out WhatsApp system events.  All field extraction (departure time,
pickup zone, destination, etc.) is delegated to the LLM extraction layer.
"""

from __future__ import annotations

import re
from datetime import datetime

from ingestion.llm_extractor import extract_rides

# WhatsApp export line regex — seconds are optional (some versions omit them)
_LINE_RE = re.compile(
    r"\[(\d{1,2}/\d{1,2}/\d{2,4}),\s*(\d{1,2}:\d{2}(?::\d{2})?\s*[AP]M)\]\s*~?\s*([^:]+):\s*(.+)",
    re.IGNORECASE,
)

# System / housekeeping messages — drop before sending to LLM
_IGNORE_RE = re.compile(
    r"joined using a group link"
    r"|left the group"
    r"|\badded\b"
    r"|changed the (?:subject|icon|description|group name)"
    r"|messages and calls are end-to-end encrypted"
    r"|(?:image|video|audio|document|sticker|contact card|GIF) omitted"
    r"|deleted this message"
    r"|this message was deleted"
    r"|missed (?:voice|video) call"
    r"|created\b.{0,10}group"
    r"|security code changed"
    r"|changed their phone number"
    r"|\bpoll\b.*created",
    re.IGNORECASE,
)

_TIMESTAMP_FMTS = [
    "%m/%d/%y %I:%M:%S %p",
    "%m/%d/%Y %I:%M:%S %p",
    "%m/%d/%y %I:%M %p",
    "%m/%d/%Y %I:%M %p",
]

# Fallback stub data — returned when the file yields no parseable messages
_STUB: list[dict] = [
    {
        "date_posted": "2025-10-14",
        "time_posted": "07:45:00",
        "sender": "Alex Chen",
        "message": "Heading to SFO Sunday morning, departing from GSB around 6 AM. "
                   "Have 2 seats — happy to split the cost. DM me!",
        "departure_time": "2025-10-19 06:00:00",
        "pickup_zone": "GSB / Schwab",
        "destination": "SFO",
        "available_seats": 2,
        "direction": "to_sfo",
        "confidence": 0.95,
        "source": "whatsapp",
    },
    {
        "date_posted": "2025-10-15",
        "time_posted": "09:30:00",
        "sender": "Maria Rodriguez",
        "message": "Landing at SFO Monday evening ~6:30 PM. Anyone need a ride back "
                   "to Palo Alto? Can take 3 people.",
        "departure_time": "2025-10-20 19:00:00",
        "pickup_zone": "Palo Alto Downtown / CalTrain",
        "destination": "Palo Alto Downtown / CalTrain",
        "available_seats": 3,
        "direction": "from_sfo",
        "confidence": 0.95,
        "source": "whatsapp",
    },
    {
        "date_posted": "2025-10-16",
        "time_posted": "08:15:00",
        "sender": "James Park",
        "message": "Anyone want to share an Uber to SFO next Friday? I'm in Menlo Park, "
                   "9 AM flight, leaving ~7 AM. One spot open!",
        "departure_time": "2025-10-24 07:00:00",
        "pickup_zone": "Menlo Park",
        "destination": "SFO",
        "available_seats": 1,
        "direction": "to_sfo",
        "confidence": 0.95,
        "source": "whatsapp",
    },
]


# ── Public API ────────────────────────────────────────────────────────────────

def parse_whatsapp_export(text: str, days: int = 3) -> list[dict]:
    """
    Split the WhatsApp export into raw messages, keep only the most recent
    `days` days, then batch-send to the LLM for structured field extraction.
    Returns stub data if no messages can be parsed.
    """
    raw = _collect_raw_messages(text)
    if not raw:
        return _STUB
    recent = _filter_recent(raw, days)
    if not recent:
        return _STUB
    enriched = extract_rides(recent)
    return enriched if enriched else _STUB


def _filter_recent(messages: list[dict], days: int) -> list[dict]:
    """Keep only messages within `days` of the most recent date in the list."""
    from datetime import timedelta
    latest = max(datetime.fromisoformat(m["date_posted"]) for m in messages)
    cutoff = (latest - timedelta(days=days)).date()
    return [m for m in messages if datetime.fromisoformat(m["date_posted"]).date() >= cutoff]


# ── Internal helpers ──────────────────────────────────────────────────────────

def _collect_raw_messages(text: str) -> list[dict]:
    """Extract {date_posted, time_posted, sender, message} from each valid line."""
    messages = []
    for line in text.splitlines():
        line = line.strip().lstrip("‎‏﻿")
        if not line:
            continue
        m = _LINE_RE.match(line)
        if not m:
            continue
        raw_date = m.group(1)
        raw_time = m.group(2).strip()
        sender   = m.group(3).strip().lstrip("~ ")
        message  = m.group(4).strip().lstrip("‎‏")

        if _IGNORE_RE.search(message):
            continue

        posted_dt = _parse_timestamp(raw_date, raw_time)
        if posted_dt is None:
            continue

        messages.append({
            "date_posted": posted_dt.strftime("%Y-%m-%d"),
            "time_posted": posted_dt.strftime("%H:%M:%S"),
            "sender":      sender,
            "message":     message,
        })
    return messages


def _parse_timestamp(raw_date: str, raw_time: str) -> datetime | None:
    combined = f"{raw_date} {raw_time}"
    for fmt in _TIMESTAMP_FMTS:
        try:
            return datetime.strptime(combined, fmt)
        except ValueError:
            continue
    return None
