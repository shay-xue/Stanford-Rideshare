"""Search results page for StanfordRides."""
from __future__ import annotations

import datetime
import html
import json
import sys
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ranking.ranker import _zone_hops


# ── Helpers ───────────────────────────────────────────────────────────────────

def _miles_to_max_hops(miles: int) -> int:
    if miles <= 5:
        return 0
    if miles <= 15:
        return 1
    if miles <= 25:
        return 2
    if miles <= 35:
        return 3
    return 99


def _fmt_dep_time(ts: str | None) -> str:
    if not ts:
        return "—"
    try:
        dt = datetime.datetime.fromisoformat(ts)
        return dt.strftime("%-I:%M %p")
    except ValueError:
        return ts


def _fmt_date_header(d) -> str:
    if isinstance(d, str):
        try:
            d = datetime.date.fromisoformat(d)
        except ValueError:
            return str(d)
    n = d.day
    sfx = "th" if 11 <= n % 100 <= 13 else ["th", "st", "nd", "rd", "th"][min(n % 10, 4)]
    return d.strftime("%B ") + f"{n}{sfx}"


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


# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="Stanford Rides — Results",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Fonts ─────────────────────────────────────────────────────────────────────
st.markdown(
    '<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display'
    "&family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;"
    '0,9..40,600;1,9..40,300&display=swap" rel="stylesheet">',
    unsafe_allow_html=True,
)

# ── CSS ───────────────────────────────────────────────────────────────────────
# NOTE: No block comments inside <style>. Streamlit Markdown processes * before browser.
st.markdown("""<style>
[data-testid="stSidebarNav"],
[data-testid="collapsedControl"] { display: none !important; }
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
    gap: 0.65rem;
    padding-bottom: 1.25rem;
    border-bottom: 1.5px solid #E3D9D0;
    margin-bottom: 2rem;
}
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
.sr-section-label {
    font-family: 'DM Serif Display', serif;
    font-size: 1.1rem;
    color: #8C1515;
    margin: 0 0 0.75rem 0;
}
.sr-panel {
    background: #EEEBE7;
    border-radius: 14px;
    padding: 1.25rem 1.5rem;
    border: 1px solid #DED5CC;
    margin-bottom: 1.25rem;
}
.sr-search-grid {
    display: grid;
    grid-template-columns: auto 1fr auto 1fr;
    gap: 0.3rem 0.55rem;
    align-items: center;
    margin-bottom: 1rem;
}
.sr-grid-label {
    font-weight: 600;
    color: #6B5C54;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    font-size: 0.7rem;
}
.sr-grid-value {
    background: white;
    border: 1px solid #D4C4BA;
    border-radius: 6px;
    padding: 0.2rem 0.5rem;
    color: #1C1917;
    font-size: 0.79rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.sr-results-label {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.07em;
    text-transform: uppercase;
    color: #9A8880;
    margin: 1.4rem 0 0.5rem 0;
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
.sr-date-sub {
    font-family: 'DM Serif Display', serif;
    font-size: 1.2rem;
    color: #3A2E2A;
    margin: 0 0 0.9rem 0;
}
.sr-card-sender { font-weight: 600; font-size: 0.95rem; color: #1C1917; }
.sr-card-time   { font-size: 0.92rem; color: #8C1515; font-weight: 600; }
.sr-card-route  { font-size: 0.82rem; color: #7A6860; margin-top: 0.15rem; }
.sr-card-seats  { font-size: 0.74rem; color: #9A8880; margin-top: 0.1rem; }
.sr-empty {
    text-align: center;
    padding: 1.75rem 1rem;
    color: #9A8880;
    border: 1px dashed #D4C4BA;
    border-radius: 12px;
    background: white;
    font-size: 0.88rem;
    line-height: 1.65;
    margin-bottom: 1rem;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    background: white !important;
    border: 1px solid #E3D9D0 !important;
    border-radius: 12px !important;
    margin-bottom: 0.65rem !important;
    transition: box-shadow 0.15s ease, transform 0.15s ease !important;
    overflow: hidden !important;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover {
    box-shadow: 0 4px 16px rgba(28,25,23,0.09) !important;
    transform: translateY(-1px) !important;
}
.stButton > button {
    background-color: #8C1515 !important;
    color: #fff !important;
    border: none !important;
    border-radius: 8px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 500 !important;
    padding: 0.45rem 1.25rem !important;
    transition: opacity 0.15s ease !important;
}
.stButton > button:hover {
    opacity: 0.84 !important;
    background-color: #8C1515 !important;
    color: #fff !important;
}
button[kind="secondary"] {
    background: transparent !important;
    color: #8C1515 !important;
    border: 1.5px solid #8C1515 !important;
}
button[kind="secondary"]:hover {
    background: #FFF1EC !important;
    opacity: 1 !important;
}
.stSlider label {
    font-size: 0.82rem !important;
    color: #4A3E3A !important;
    font-weight: 500 !important;
}
</style>""", unsafe_allow_html=True)


# ── Guard: redirect if no search state ───────────────────────────────────────
_REQUIRED = {"sr_results", "sr_from", "sr_to", "sr_date", "sr_time", "sr_zone"}
if not _REQUIRED.issubset(st.session_state):
    st.warning("Please start a search from the home page.")
    if st.button("← Back to Home", key="guard_back"):
        st.switch_page("app.py")
    st.stop()

results     = st.session_state.sr_results or []
sr_from     = st.session_state.sr_from
sr_to       = st.session_state.sr_to
sr_date     = st.session_state.sr_date
sr_time     = st.session_state.sr_time
sr_zone     = st.session_state.sr_zone

if "open_chats" not in st.session_state:
    st.session_state.open_chats = []


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="sr-header">
  <div class="sr-logo-mark">🚗</div>
  <span class="sr-title">Stanford Rides</span>
</div>
""", unsafe_allow_html=True)


# ── Two-column layout ─────────────────────────────────────────────────────────
left_col, right_col = st.columns([1, 1.6], gap="large")

with left_col:
    if st.button("← Back", key="btn_back"):
        st.switch_page("app.py")

    # ── Your Search ───────────────────────────────────────────────────────────
    _date_s = sr_date.strftime("%b %-d") if hasattr(sr_date, "strftime") else str(sr_date)
    _time_s = sr_time.strftime("%-I:%M %p") if hasattr(sr_time, "strftime") else str(sr_time)

    st.markdown(
        f'<div class="sr-panel">'
        f'<p class="sr-section-label">Your Search</p>'
        f'<div class="sr-search-grid">'
        f'<span class="sr-grid-label">From</span>'
        f'<span class="sr-grid-value">{html.escape(sr_from)}</span>'
        f'<span class="sr-grid-label">To</span>'
        f'<span class="sr-grid-value">{html.escape(sr_to)}</span>'
        f'<span class="sr-grid-label">Date</span>'
        f'<span class="sr-grid-value">{_date_s}</span>'
        f'<span class="sr-grid-label">Time</span>'
        f'<span class="sr-grid-value">{_time_s}</span>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if st.button("Modify Search", key="btn_modify", use_container_width=True):
        st.switch_page("app.py")

    # ── Flexibility ───────────────────────────────────────────────────────────
    st.markdown('<div class="sr-panel"><p class="sr-section-label">Flexibility</p></div>', unsafe_allow_html=True)

    dep_miles = st.slider(
        "Within how many miles from departure location?",
        min_value=0, max_value=50, value=0, step=5,
        key="dep_slider",
    )
    st.markdown("<br>", unsafe_allow_html=True)
    arr_miles = st.slider(
        "Within how many miles from arrival location?",
        min_value=0, max_value=50, value=0, step=5,
        key="arr_slider",
    )


# ── Apply flexibility filter and sort by departure time ───────────────────────
dep_max_hops = _miles_to_max_hops(dep_miles)


def _filter_sort(rides: list[dict], ref_zone: str, max_hops: int) -> list[dict]:
    out = []
    for r in rides:
        pz = r.get("pickup_zone") or ""
        if not pz:
            out.append(r)
        else:
            hops = _zone_hops(ref_zone, pz)
            if hops == 99 or hops <= max_hops:
                out.append(r)
    return sorted(out, key=lambda r: r.get("departure_time") or "")


filtered = _filter_sort(results, sr_zone, dep_max_hops)


# ── Results panel ─────────────────────────────────────────────────────────────
with right_col:
    st.markdown('<p class="sr-section-label">Results</p>', unsafe_allow_html=True)
    st.markdown(
        f'<p class="sr-date-sub">For {_fmt_date_header(sr_date)}</p>',
        unsafe_allow_html=True,
    )

    if not filtered:
        st.markdown(
            '<div class="sr-empty">'
            "No rides found for this search.<br>"
            "Try adjusting your flexibility sliders or check back after the next WhatsApp export."
            "</div>",
            unsafe_allow_html=True,
        )
    else:
        for i, r in enumerate(filtered[:5]):
            raw_sender = r.get("sender") or "Unknown"
            sender   = html.escape(raw_sender)
            dep_t    = _fmt_dep_time(r.get("departure_time"))
            route    = _route_label(r)
            seats    = r.get("available_seats")
            seat_str = (
                f"💺 {seats} seat{'s' if seats != 1 else ''}"
                if isinstance(seats, int) else ""
            )

            with st.container(border=True):
                info_col, btn_col = st.columns([5, 1])
                with info_col:
                    st.markdown(
                        f'<div style="display:flex;justify-content:space-between;align-items:baseline;">'
                        f'<span class="sr-card-sender">{sender}</span>'
                        f'<span class="sr-card-time">{dep_t}</span>'
                        f'</div>'
                        f'<div class="sr-card-route">{route}</div>'
                        f'<div class="sr-card-seats">{seat_str}</div>',
                        unsafe_allow_html=True,
                    )
                with btn_col:
                    if st.button("Message", key=f"res_msg_{i}", type="secondary"):
                        if raw_sender not in st.session_state.open_chats:
                            st.session_state.open_chats.append(raw_sender)


# ── Floating chat windows ─────────────────────────────────────────────────────
def _render_chat_windows(chats: list[str]) -> None:
    chats_json = json.dumps(chats)
    components.html(
        f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head>
<body style="margin:0;overflow:hidden;background:transparent;">
<script>
(function(){{
    var chats = {chats_json};
    var doc   = window.parent.document;

    var root = doc.getElementById('sr-chat-root');
    if (!root) {{
        root = doc.createElement('div');
        root.id = 'sr-chat-root';
        root.style.cssText = [
            'position:fixed','bottom:0','right:16px',
            'display:flex','gap:10px','align-items:flex-end',
            'z-index:99999','font-family:"DM Sans",sans-serif'
        ].join(';');
        doc.body.appendChild(root);
    }}

    var closedSet = new Set(JSON.parse(root.getAttribute('data-closed') || '[]'));
    var renderedSet = new Set(
        Array.from(root.querySelectorAll('[data-chat-id]'))
             .map(function(el){{ return el.getAttribute('data-chat-id'); }})
    );

    function esc(s) {{
        return String(s)
            .replace(/&/g,'&amp;').replace(/</g,'&lt;')
            .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }}

    chats.forEach(function(name) {{
        var id = 'sc-' + name.replace(/[^a-zA-Z0-9]/g, '_');
        if (renderedSet.has(id) || closedSet.has(id)) return;

        var win = doc.createElement('div');
        win.setAttribute('data-chat-id', id);
        win.style.cssText = [
            'width:280px','background:white',
            'border-radius:12px 12px 0 0',
            'border:1px solid #E3D9D0','border-bottom:none',
            'box-shadow:0 -4px 20px rgba(28,25,23,0.12)',
            'display:flex','flex-direction:column','overflow:hidden'
        ].join(';');

        win.innerHTML =
            '<div style="background:#8C1515;color:white;padding:10px 14px;' +
                'display:flex;justify-content:space-between;align-items:center;flex-shrink:0;">' +
                '<span style="font-weight:600;font-size:0.88rem;">' + esc(name) + '</span>' +
                '<button data-close style="background:none;border:none;color:white;' +
                    'cursor:pointer;font-size:1.35rem;line-height:1;padding:0 2px;opacity:0.85;">' +
                    '&#xD7;</button>' +
            '</div>' +
            '<div style="height:220px;padding:14px;font-size:0.82rem;color:#9A8880;' +
                'display:flex;align-items:center;justify-content:center;text-align:center;' +
                'border-bottom:1px solid #F0E8E0;line-height:1.6;">' +
                'No messages yet.<br>Say hello! &#x1F44B;' +
            '</div>' +
            '<div style="padding:8px 10px;display:flex;gap:6px;align-items:center;">' +
                '<input type="text" placeholder="Message ' + esc(name) + '…" ' +
                    'style="flex:1;border:1px solid #D4C4BA;border-radius:8px;' +
                    'padding:6px 10px;font-size:0.8rem;outline:none;font-family:inherit;color:#1C1917;" />' +
                '<button style="background:#8C1515;color:white;border:none;border-radius:8px;' +
                    'padding:6px 10px;font-size:0.8rem;cursor:pointer;font-family:inherit;">Send</button>' +
            '</div>';

        win.querySelector('[data-close]').addEventListener('click', function() {{
            var closed = JSON.parse(root.getAttribute('data-closed') || '[]');
            closed.push(id);
            root.setAttribute('data-closed', JSON.stringify(closed));
            win.remove();
        }});

        root.appendChild(win);
    }});
}})();
</script>
</body></html>""",
        height=0,
        scrolling=False,
    )


if st.session_state.open_chats:
    _render_chat_windows(st.session_state.open_chats)
