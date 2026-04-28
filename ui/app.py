# Run with: streamlit run ui/app.py

from __future__ import annotations

import datetime
import html
import sys
from pathlib import Path

import streamlit as st

# ── project root on sys.path ──────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import get_all_zones, add_zone
from ingestion.location_resolver import resolve_location
from db.database import (
    init_db, insert_messages, insert_manual_ride,
    get_all_messages, get_recent_messages, clear_messages, message_count,
)
from ingestion.parser import parse_whatsapp_export
from ranking.ranker import rank_rides

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Stanford Rides",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Bootstrap DB ──────────────────────────────────────────────────────────────
init_db()

# ── Session state ─────────────────────────────────────────────────────────────
if "sr_results" not in st.session_state:
    st.session_state.sr_results = None

# ── Fonts + CSS ───────────────────────────────────────────────────────────────
# NOTE: No /* */ block comments inside <style>. Streamlit's Markdown renderer
# processes * characters before passing HTML to the browser, leaking CSS text.
st.markdown(
    '<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display'
    "&family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;"
    '0,9..40,600;1,9..40,300&display=swap" rel="stylesheet">',
    unsafe_allow_html=True,
)
st.markdown(
    """<style>
html, body, .stApp {
    background-color: #F7F3EE !important;
    font-family: 'DM Sans', sans-serif !important;
    color: #1C1917 !important;
}
.main .block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 4rem !important;
    max-width: 1280px !important;
}
#MainMenu, footer { visibility: hidden !important; }
header[data-testid="stHeader"] { background: transparent !important; }
.sr-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 1.25rem;
    border-bottom: 1.5px solid #E3D9D0;
    margin-bottom: 2rem;
}
.sr-logo { display: flex; align-items: center; gap: 0.65rem; }
.sr-logo-mark {
    width: 36px; height: 36px;
    background: #8C1515;
    border-radius: 9px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.05rem; line-height: 1;
}
.sr-title {
    font-family: 'DM Serif Display', serif;
    font-size: 1.65rem;
    color: #8C1515;
    letter-spacing: -0.01em;
    line-height: 1;
}
.sr-avatar {
    width: 38px; height: 38px;
    border-radius: 50%;
    background: #EDE0D8;
    border: 2px solid #D4C4BA;
    display: flex; align-items: center; justify-content: center;
    color: #8C1515;
    cursor: pointer;
}
.sr-desc-card {
    background: white;
    border-radius: 14px;
    padding: 1.25rem 1.5rem;
    border: 1px solid #E3D9D0;
    margin-bottom: 1.75rem;
    font-size: 0.9rem;
    line-height: 1.72;
    color: #3A2E2A;
}
.sr-section-label {
    font-family: 'DM Serif Display', serif;
    font-size: 1.1rem;
    color: #8C1515;
    margin: 0 0 0.65rem 0;
}
.sr-row-label {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: #6B5C54;
    margin: 0.7rem 0 0.25rem 0;
}
.sr-connector {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.25rem 0;
    color: #C0A898;
    font-size: 0.8rem;
}
.sr-connector-line {
    flex: 1;
    height: 1px;
    background: #E3D9D0;
}
[data-testid="stFileUploaderDropzone"] {
    border: 2px dashed #C0A898 !important;
    border-radius: 12px !important;
    background: #FBF8F5 !important;
    transition: border-color 0.2s ease, background 0.2s ease !important;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: #8C1515 !important;
    background: #FFF1EC !important;
}
[data-testid="stFileUploaderDropzone"] p {
    font-family: 'DM Sans', sans-serif !important;
    font-size: 0.87rem !important;
    color: #7A6660 !important;
}
[data-testid="stFileUploaderDropzone"] small {
    color: #A89890 !important;
    font-size: 0.75rem !important;
}
.stButton > button {
    background-color: #8C1515 !important;
    color: #fff !important;
    border: none !important;
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 500 !important;
    letter-spacing: 0.015em !important;
    padding: 0.5rem 1.5rem !important;
    transition: opacity 0.15s ease !important;
}
.stButton > button:hover {
    opacity: 0.84 !important;
    background-color: #8C1515 !important;
    color: #fff !important;
    border: none !important;
}
.stButton > button:active { opacity: 0.72 !important; }
.stSelectbox label, .stTextInput label, .stDateInput label, .stTimeInput label {
    font-size: 0.75rem !important;
    font-weight: 500 !important;
    color: #6B5C54 !important;
    letter-spacing: 0.05em !important;
    text-transform: uppercase !important;
}
[data-testid="stSelectbox"] > div > div {
    border-color: #D4C4BA !important;
    border-radius: 8px !important;
    background: white !important;
}
[data-testid="stTextInput"] input,
[data-testid="stDateInput"] input,
[data-testid="stTimeInput"] input {
    border-color: #D4C4BA !important;
    border-radius: 8px !important;
    background: white !important;
    font-family: 'DM Sans', sans-serif !important;
}
.stRadio > div {
    flex-direction: row !important;
    gap: 1rem !important;
}
.stRadio label {
    font-size: 0.875rem !important;
    font-weight: 500 !important;
    color: #3A2E2A !important;
    text-transform: none !important;
    letter-spacing: normal !important;
}
.sr-divider { height: 1px; background: #E3D9D0; margin: 1.1rem 0 1.5rem 0; }
.sr-results-label {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: #9A8880;
    margin: 1.6rem 0 0.85rem 0;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}
.sr-results-label::after {
    content: '';
    flex: 1;
    height: 1px;
    background: #E3D9D0;
}
.sr-card {
    background: white;
    border-radius: 12px;
    padding: 1rem 1.25rem;
    border: 1px solid #E3D9D0;
    margin-bottom: 0.75rem;
}
.sr-card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.35rem;
}
.sr-card-sender { font-weight: 600; font-size: 0.93rem; color: #1C1917; }
.sr-score-badge {
    background: #8C1515;
    color: white;
    padding: 0.15rem 0.55rem;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    white-space: nowrap;
}
.sr-card-body {
    font-size: 0.875rem;
    color: #4A3E3A;
    line-height: 1.57;
    margin-bottom: 0.6rem;
}
.sr-card-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 1rem;
    font-size: 0.78rem;
    color: #7A6860;
}
.sr-empty {
    text-align: center;
    padding: 2.5rem 1rem;
    color: #9A8880;
    border: 1px dashed #D4C4BA;
    border-radius: 12px;
    background: white;
}
.sr-empty-icon { font-size: 2rem; margin-bottom: 0.45rem; }
.sr-empty-text { font-size: 0.9rem; line-height: 1.5; }
.sr-activity-item {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.55rem 0.8rem;
    background: #FBF8F5;
    border-radius: 8px;
    border: 1px solid #EDE5DC;
    margin-bottom: 0.45rem;
    font-size: 0.82rem;
}
.sr-activity-icon { font-size: 1rem; flex-shrink: 0; line-height: 1; }
.sr-activity-body { flex: 1; min-width: 0; }
.sr-activity-sender { font-weight: 600; color: #1C1917; display: block; }
.sr-activity-route { color: #7A6860; display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sr-activity-time { font-size: 0.74rem; color: #9A8880; white-space: nowrap; flex-shrink: 0; }
.sr-activity-posted { font-size: 0.7rem; color: #B4A89E; display: block; margin-top: 1px; }
.sr-no-activity {
    text-align: center;
    padding: 3rem 1rem;
    color: #B4A89E;
    font-size: 0.85rem;
    line-height: 1.6;
}
@media (max-width: 768px) {
    [data-testid="column"] { min-width: 100% !important; flex: 1 1 100% !important; }
    .sr-title { font-size: 1.35rem; }
}
</style>""",
    unsafe_allow_html=True,
)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="sr-header">
      <div class="sr-logo">
        <div class="sr-logo-mark">🚗</div>
        <span class="sr-title">Stanford Rides</span>
      </div>
      <div class="sr-avatar" title="Profile (coming soon)">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none"
             stroke="currentColor" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
          <circle cx="12" cy="7" r="4"/>
        </svg>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Helpers ───────────────────────────────────────────────────────────────────
def _fmt_departure(ts: str | None) -> str:
    if not ts:
        return "—"
    try:
        dt = datetime.datetime.fromisoformat(ts)
        return dt.strftime("%b %-d, %Y · %-I:%M %p")
    except ValueError:
        return ts


def _direction_icon(r: dict) -> str:
    if r.get("direction") in ("from_sfo", "inbound"):
        return "🏠"
    dest = (r.get("destination") or "").lower().strip()
    if any(kw in dest for kw in ("stanford", "campus", "gsb", "schwab", "evgr")):
        return "🏠"
    return "🚗"


def _resolve_zone(raw: str, all_zones: list[str]) -> tuple[str | None, str | None]:
    """Resolve a free-form zone string. Returns (zone_name, error_msg).
    Typos are silently corrected. error_msg is set only when the input is
    empty or completely unrecognisable."""
    raw = raw.strip()
    if not raw:
        return None, "empty"
    res = resolve_location(raw, all_zones)
    if res["status"] in ("matched", "typo"):
        return res["zone"], None
    if res["status"] == "new":
        add_zone(res["new_name"])
        return res["new_name"], None
    return None, f"**{raw}** doesn't look like a location."


def _build_manual_ride(from_zone: str, to_zone: str, date, time, today: str, now: str) -> dict:
    _SFO = "SFO / Airport"
    if from_zone == _SFO:
        direction, pickup_zone, destination = "from_sfo", _SFO, to_zone
    elif to_zone == _SFO:
        direction, pickup_zone, destination = "to_sfo", from_zone, "SFO"
    else:
        direction, pickup_zone, destination = "outbound", from_zone, to_zone
    return {
        "date_posted":     today,
        "time_posted":     now,
        "sender":          "Me",
        "message":         f"Going from {from_zone} to {to_zone} on {date} at {time}",
        "departure_time":  f"{date} {time}",
        "pickup_zone":     pickup_zone,
        "destination":     destination,
        "direction":       direction,
        "available_seats": None,
        "confidence":      1.0,
    }


def _route_label(r: dict) -> str:
    zone = r.get("pickup_zone") or "?"
    dest = r.get("destination") or "?"
    direction = r.get("direction", "")
    if direction == "to_sfo":
        return f"{html.escape(zone)} → SFO / Airport"
    if direction == "from_sfo":
        campus = (zone if zone != "SFO / Airport" else None) or (dest if dest != "?" else None) or "Campus"
        return f"SFO / Airport → {html.escape(campus)}"
    if direction == "outbound":
        return f"{html.escape(zone)} → {html.escape(dest)}"
    if direction == "inbound":
        return f"{html.escape(dest)} → {html.escape(zone)}"
    return f"{html.escape(zone)} → {html.escape(dest)}"


# ── Top two-column layout ─────────────────────────────────────────────────────
left_col, right_col = st.columns([1, 1.35], gap="large")

# ═════════════════════════════════════════════════════════════════════
# LEFT — description + upload
# ═════════════════════════════════════════════════════════════════════
with left_col:
    st.markdown(
        """
        <div class="sr-desc-card">
          <strong>Welcome to Stanford Rides</strong> — the easiest way for GSB
          students to coordinate airport trips and other travel around the Bay. 🌉<br><br>
          Export your WhatsApp rideshare group chat as a <code>.txt</code> file,
          upload it below, and we'll parse every offer and request. Then use the
          search panel to find rides that match your travel dates and pickup zone.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sr-section-label">WhatsApp Group Data</div>',
        unsafe_allow_html=True,
    )

    uploaded_file = st.file_uploader(
        "WhatsApp export (.txt)",
        type=["txt"],
        help="Export a WhatsApp group via More options → Export Chat → Without Media.",
        label_visibility="collapsed",
    )

# ═════════════════════════════════════════════════════════════════════
# RIGHT — search
# ═════════════════════════════════════════════════════════════════════
with right_col:
    _all_locs = get_all_zones()

    st.markdown(
        '<div class="sr-section-label">🚗&nbsp; Where would you like to go?</div>',
        unsafe_allow_html=True,
    )

    r1, r2 = st.columns(2)
    with r1:
        search_from_raw = st.text_input("From", key="search_from",
                                         placeholder="e.g. Main Campus, SFO…")
    with r2:
        search_to_raw = st.text_input("To", key="search_to",
                                       placeholder="e.g. SFO, Mountain View…")

    r3, r4 = st.columns(2)
    with r3:
        search_date = st.date_input("Date", value=datetime.date.today(), key="search_date")
    with r4:
        search_time = st.time_input("Departure time", value=datetime.time(8, 0), key="search_time")



# ── Shared button row — aligns Submit (left) with Search (right) ──────────────
act_left, act_right = st.columns([1, 1.35], gap="large")

with act_left:
    if st.button("Submit", key="btn_submit", use_container_width=True):
        if uploaded_file is None:
            st.warning("Please choose a .txt file first.")
        else:
            with st.spinner("Parsing rides…"):
                raw = uploaded_file.read().decode("utf-8", errors="ignore")
                parsed = parse_whatsapp_export(raw)
                clear_messages()
                count = insert_messages(parsed)
            for _k in ("sr_results", "sr_from", "sr_to", "sr_date", "sr_time", "sr_zone"):
                st.session_state.pop(_k, None)
            with st.expander(f"✅ {count} ride message{'s' if count != 1 else ''} ingested — click to verify", expanded=True):
                for p in parsed:
                    st.write(f"**{p.get('sender')}** → dep: `{p.get('departure_time')}` (conf: {p.get('confidence')})")

with act_right:
    for e in st.session_state.get("sr_search_errors", []):
        st.error(e)

    if st.button("Search", key="btn_search", use_container_width=True):
        errors = []
        from_raw = search_from_raw.strip()
        to_raw   = search_to_raw.strip()

        if not from_raw:
            errors.append("Please enter a **From** location.")
        if not to_raw:
            errors.append("Please enter a **To** location.")

        from_res = to_res = None
        if not errors:
            with st.spinner("Resolving locations…"):
                all_locs = get_all_zones()
                from_res = resolve_location(from_raw, all_locs)
                to_res   = resolve_location(to_raw,   all_locs)

            if from_res["status"] == "invalid":
                errors.append(f"**{from_raw}** doesn't look like a location.")
            if to_res["status"] == "invalid":
                errors.append(f"**{to_raw}** doesn't look like a location.")

        if errors:
            st.session_state.sr_search_errors = errors
            st.rerun()

        st.session_state.sr_search_errors = []

        if from_res["status"] == "new":
            add_zone(from_res["new_name"])
            search_from = from_res["new_name"]
        else:
            search_from = from_res["zone"]

        if to_res["status"] == "new":
            add_zone(to_res["new_name"])
            search_to = to_res["new_name"]
        else:
            search_to = to_res["zone"]

        if search_from == search_to:
            st.session_state.sr_search_errors = ["**From** and **To** cannot be the same location."]
            st.rerun()

        all_zones = get_all_zones()
        if search_from == "SFO / Airport":
            direction = "from_sfo"
            zone = search_to if search_to in all_zones else all_zones[0]
        elif search_to == "SFO / Airport":
            direction = "to_sfo"
            zone = search_from
        else:
            direction = "outbound"
            zone = search_from

        all_msgs = get_all_messages()
        st.session_state.sr_results = rank_rides(
            all_msgs, zone=zone, date_str=str(search_date), time_str=str(search_time), direction=direction
        )
        st.session_state.sr_from = search_from
        st.session_state.sr_to   = search_to
        st.session_state.sr_date = search_date
        st.session_state.sr_time = search_time
        st.session_state.sr_zone = zone
        st.switch_page("pages/results.py")


# ═════════════════════════════════════════════════════════════════════
# BOTTOM ROW — Recent Activity (left) + Add My Plans (right), bottoms aligned
# ═════════════════════════════════════════════════════════════════════
BOX_HEIGHT = 380

bot_left, bot_right = st.columns([1, 1.35], gap="large")

# ── Recent Activity ───────────────────────────────────────────────────────────
with bot_left:
    st.markdown(
        '<div class="sr-results-label">Recent Activity · Last 3 Days</div>',
        unsafe_allow_html=True,
    )
    with st.container(height=BOX_HEIGHT):
        if message_count() > 0:
            recent = get_recent_messages(days=3)
            for r in recent:
                icon  = _direction_icon(r)
                route = _route_label(r)
                sender  = html.escape(r.get("sender") or "Unknown")
                dep     = html.escape(_fmt_departure(r.get("departure_time")))
                posted  = html.escape(r.get("date_posted") or "")
                st.markdown(
                    f'<div class="sr-activity-item">'
                    f'<span class="sr-activity-icon">{icon}</span>'
                    f'<div class="sr-activity-body">'
                    f'<span class="sr-activity-sender">{sender}</span>'
                    f'<span class="sr-activity-route">{route}</span>'
                    f'<span class="sr-activity-posted">Posted {posted}</span>'
                    f"</div>"
                    f'<span class="sr-activity-time">{dep}</span>'
                    f"</div>",
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                '<div class="sr-no-activity">'
                "No data yet.<br>Upload a WhatsApp export to see recent activity."
                "</div>",
                unsafe_allow_html=True,
            )

# ── Add My Plans ──────────────────────────────────────────────────────────────
with bot_right:
    st.markdown(
        '<div class="sr-results-label">Add My Plans</div>',
        unsafe_allow_html=True,
    )
    with st.container():
        trip_type = st.radio(
            "Trip type",
            ["One Way", "Round Trip"],
            horizontal=True,
            key="plan_trip_type",
            label_visibility="collapsed",
        )

        _ph = "e.g. GSB, SFO, Mountain View…"

        if trip_type == "One Way":
            z1, z2 = st.columns(2)
            with z1:
                ow_from_raw = st.text_input("From", key="plan_ow_from", placeholder=_ph)
            with z2:
                ow_to_raw = st.text_input("To", key="plan_ow_to", placeholder=_ph)
            d1, d2 = st.columns(2)
            with d1:
                ow_date = st.date_input("Date", value=datetime.date.today(), key="plan_ow_date")
            with d2:
                ow_time = st.time_input("Time", value=datetime.time(8, 0), key="plan_ow_time")

        else:  # Round Trip
            st.markdown('<div class="sr-row-label">Outbound</div>', unsafe_allow_html=True)
            oz1, oz2 = st.columns(2)
            with oz1:
                out_from_raw = st.text_input("From", key="plan_out_from", placeholder=_ph)
            with oz2:
                out_to_raw = st.text_input("To", key="plan_out_to", placeholder=_ph)
            od1, od2 = st.columns(2)
            with od1:
                out_date = st.date_input("Date", value=datetime.date.today(), key="plan_out_date")
            with od2:
                out_time = st.time_input("Time", value=datetime.time(8, 0), key="plan_out_time")

            st.markdown(
                '<div class="sr-connector">'
                '<div class="sr-connector-line"></div>'
                '<span>↕</span>'
                '<div class="sr-connector-line"></div>'
                '</div>',
                unsafe_allow_html=True,
            )

            st.markdown('<div class="sr-row-label">Return</div>', unsafe_allow_html=True)
            rz1, rz2 = st.columns(2)
            with rz1:
                ret_from_raw = st.text_input("From", key="plan_ret_from", placeholder=_ph)
            with rz2:
                ret_to_raw = st.text_input("To", key="plan_ret_to", placeholder=_ph)
            rd1, rd2 = st.columns(2)
            with rd1:
                ret_date = st.date_input("Date", value=datetime.date.today(), key="plan_ret_date")
            with rd2:
                ret_time = st.time_input("Time", value=datetime.time(18, 0), key="plan_ret_time")

        st.markdown("<br>", unsafe_allow_html=True)

        if st.button("Submit", key="btn_plan_submit", use_container_width=True):
            today = datetime.date.today().isoformat()
            now   = datetime.datetime.now().strftime("%H:%M:%S")
            all_zones = get_all_zones()
            errors = []

            if trip_type == "One Way":
                raw_pairs = [("From", ow_from_raw), ("To", ow_to_raw)]
            else:
                raw_pairs = [
                    ("Outbound From", out_from_raw), ("Outbound To", out_to_raw),
                    ("Return From",   ret_from_raw), ("Return To",   ret_to_raw),
                ]

            for label, raw in raw_pairs:
                if not raw.strip():
                    errors.append(f"Please enter a **{label}** location.")

            if errors:
                for e in errors: st.error(e)
            else:
                with st.spinner("Resolving locations…"):
                    resolved = {
                        label: _resolve_zone(raw, all_zones)
                        for label, raw in raw_pairs
                    }

                zone_errors = [msg for _, (_, msg) in resolved.items() if msg]
                if zone_errors:
                    for e in zone_errors: st.error(e)
                else:
                    zones = {label: zone for label, (zone, _) in resolved.items()}

                    if trip_type == "One Way":
                        fz, tz = zones["From"], zones["To"]
                        if fz == tz:
                            st.error("**From** and **To** must be different zones.")
                        else:
                            insert_manual_ride(_build_manual_ride(fz, tz, ow_date, ow_time, today, now))
                            st.toast("✅ Plan saved!", icon="✅")
                    else:
                        o_from, o_to = zones["Outbound From"], zones["Outbound To"]
                        r_from, r_to = zones["Return From"],   zones["Return To"]
                        leg_errors = []
                        if o_from == o_to:
                            leg_errors.append("Outbound **From** and **To** must be different.")
                        if r_from == r_to:
                            leg_errors.append("Return **From** and **To** must be different.")
                        if leg_errors:
                            for e in leg_errors: st.error(e)
                        else:
                            insert_manual_ride(_build_manual_ride(o_from, o_to, out_date, out_time, today, now))
                            insert_manual_ride(_build_manual_ride(r_from, r_to, ret_date, ret_time, today, now))
                            st.toast("✅ Plans saved!", icon="✅")
