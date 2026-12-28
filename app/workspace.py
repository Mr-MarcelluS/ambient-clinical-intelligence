"""Presentation and navigation for the Streamlit consultation workspace."""

import math
from pathlib import Path

import streamlit as st

PAGES = {
    "Dashboard": "grid_view",
    "New Consultation": "add_circle",
    "Transcript and Extraction": "graphic_eq",
    "SOAP Note": "description",
    "Validation and Review": "fact_check",
    "History and Export": "history",
}
HOME, NEW, TRANSCRIPT, SOAP, REVIEW, HISTORY = PAGES


def navigate(page, cid=None):
    st.session_state.page = page
    if cid:
        st.session_state.active = cid


def go(page, label, cid=None, **kwargs):
    st.button(label, on_click=navigate, args=(page, cid), **kwargs)


def artwork(content):
    # Static markup only. Session text is rendered separately with native widgets.
    st.markdown(content, unsafe_allow_html=True)


def sidebar():
    st.html(Path(__file__).with_name("workspace.css"))
    with st.sidebar:
        artwork("""<div class="brand"><svg viewBox="0 0 44 44" aria-hidden="true">
        <path d="M7 22h8l4-12 6 24 4-12h8" stroke="#103b49" fill="none"
        stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></svg>ACI</div>
        <div class="subtitle">Ambient Clinical Intelligence</div>
        <div class="overline">Workspace</div>""")
        page = st.radio(
            "Workspace",
            list(PAGES),
            key="page",
            label_visibility="collapsed",
            format_func=lambda p: f":material/{PAGES[p]}: {p}",
        )
        artwork("""<div class="notice"><b>Fictional data only</b>Academic prototype for documentation research.
        Never enter patient information or use for diagnosis or care.</div>""")
    return page


def dashboard(rows):
    # A decorative speech waveform, independent of consultation data.
    bars = []
    for i in range(75):
        x = i * 5
        amplitude = sum(
            h * math.exp(-(((x - center) / spread) ** 2))
            for center, h, spread in [(58, 24, 24), (162, 86, 43), (265, 46, 30), (342, 23, 22)]
        )
        y = 2 + amplitude * (0.35 + 0.65 * abs(math.sin(i * 2.25)))
        bars.append(f'<path d="M{x} {100 - y}V{100 + y}" opacity="{min(1, i / 20):.2f}"/>')
    with st.container(key="hero"):
        artwork(f"""<div class="hero-copy"><strong>From conversation to SOAP note</strong>
        <p>Start with a fictional transcript or recording. Trace findings to their source before approving the note.</p></div>
        <svg class="wave" viewBox="0 0 375 200" stroke="#83edd3" stroke-width="3"
        stroke-linecap="round" aria-hidden="true">{"".join(bars)}</svg>""")
        go(NEW, "New consultation", icon=":material/add:", type="primary")
    approved = sum(bool(r["approved"]) for r in rows)
    stats = [
        ("Consultations", len(rows), "#e9efff", "#4966b5", "M5 3h10l4 4v14H5Z M9 11h6 M9 15h6"),
        (
            "Pending review",
            len(rows) - approved,
            "#fff3db",
            "#a96611",
            "M12 7v5l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
        ),
        ("Approved", approved, "#def7ef", "#08786d", "M8 12l3 3 5-6 M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0"),
    ]
    artwork(
        '<div class="stats">'
        + "".join(
            f'<div class="stat"><svg viewBox="0 0 24 24" style="background:{bg}" aria-hidden="true">'
            f'<path d="{path}" stroke="{color}" stroke-width="1.8" fill="none" stroke-linejoin="round"/>'
            f"</svg><div>{label}<b>{value}</b></div></div>"
            for label, value, bg, color, path in stats
        )
        + "</div>"
    )
    st.subheader("Recent consultations")
    if not rows:
        with st.container(border=True):
            st.markdown("**Create your first note**")
            st.write(
                "Open New consultation and confirm the prefilled example is fictional. Generate a draft to see it here."
            )
        return
    for row in rows[:5]:
        with st.container(border=True):
            title, status, action = st.columns([3, 2, 1.4], vertical_alignment="center")
            title.text(row["title"])
            title.caption(f"{row['id'][:8]} · Version {row['version']} · {row['created_at']} UTC")
            done = row["approved"]
            status.badge("Approved" if done else "Pending review", color="green" if done else "orange")
            with action:
                go(
                    HISTORY if done else REVIEW,
                    "Export" if done else "Review",
                    row["id"],
                    key=row["id"],
                    icon=":material/arrow_forward:",
                    width="stretch",
                )
    go(HISTORY, "View all consultations")
