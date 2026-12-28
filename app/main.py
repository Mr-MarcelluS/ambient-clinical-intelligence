import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import html
import time
import uuid
import streamlit as st
from dotenv import load_dotenv
from backend.database import Store
from backend.schemas import Note
from backend.exports import export
from ai.speech import transcribe, MAX_BYTES

from app.workspace import sidebar, dashboard, go, HOME, NEW, TRANSCRIPT, SOAP, REVIEW, HISTORY

load_dotenv()
st.set_page_config(
    page_title="ACI | Ambient Clinical Intelligence", page_icon=":material/vital_signs:", layout="wide"
)
page = sidebar()
store = Store()
rows = store.list()


def current():
    if not rows:
        st.info("Start a fictional consultation to open this workspace.")
        go(NEW, "New consultation", type="primary")
        st.stop()
    ids = [r["id"] for r in rows]
    active = st.session_state.get("active", ids[0])
    cid = st.selectbox(
        "Consultation",
        ids,
        index=ids.index(active) if active in ids else 0,
        format_func=lambda cid: next(r["title"] + " · " + cid[:8] for r in rows if r["id"] == cid),
    )
    st.session_state.active = cid
    st.session_state.setdefault("review_start_" + cid, time.monotonic())
    return store.get(cid)


def warnings(record):
    for w in record["analysis"]["warnings"]:
        getattr(
            st, "error" if w["severity"] == "error" else "info" if w["severity"] == "info" else "warning"
        )(w["code"] + " — " + w["reason"])
        if w["evidence"]:
            with st.expander("Inspect supporting evidence", expanded=False):
                for e in w["evidence"]:
                    st.caption(f"{e['speaker']} · characters {e['start']}–{e['end']}")
                    st.code(e["text"], language=None)


st.html('<div class="overline">Clinical documentation</div>')
st.title(page)
if page == HOME:
    dashboard(rows)
elif page == "New Consultation":
    st.caption("Only fictional or simulated consultations. Do not enter real patient information.")
    confirmed = st.checkbox(
        "I confirm this consultation is fictional and contains no real patient information."
    )
    mode = st.radio("Input method", ["Text transcript", "Audio upload", "Microphone"], horizontal=True)
    title = st.text_input("Session title", "Fictional consultation", max_chars=120).strip()
    demo = "Patient: I have a headache for three days, but no fever or vomiting.\nDoctor: On examination, temperature is 37 degrees.\nDoctor: My assessment is a possible migraine.\nDoctor: Plan: rest and return in two days if symptoms persist."
    if mode == "Text transcript":
        text = st.text_area("Speaker-labeled transcript", demo, height=190, max_chars=50000)
        if st.button(
            "Generate documentation", type="primary", disabled=not (confirmed and title and text.strip())
        ):
            try:
                with st.status("Extracting facts and validating SOAP…"):
                    record = store.create(text, title)
                st.session_state.active = record["id"]
                st.success("Draft created. Review the transcript and extracted findings next.")
                go(TRANSCRIPT, "Inspect findings →", record["id"])
            except Exception as exc:
                st.error(str(exc))
    else:
        st.caption("First use downloads the Whisper model. Add speaker labels manually after transcription.")
        audio = (
            st.file_uploader(
                "Upload WAV, MP3, M4A, OGG or FLAC · max 25 MB / 10 minutes",
                type=["wav", "mp3", "m4a", "ogg", "flac"],
            )
            if mode == "Audio upload"
            else st.audio_input("Record a fictional consultation")
        )
        if audio:
            st.audio(audio)
        if st.button("Transcribe and generate", type="primary", disabled=not (confirmed and title and audio)):
            path = None
            try:
                if audio.size > MAX_BYTES:
                    raise ValueError("Audio exceeds 25 MB.")
                path = Path("runtime/audio") / (str(uuid.uuid4()) + Path(audio.name).suffix)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(audio.getvalue())
                with st.status("Decoding audio → local Whisper → evidence extraction…"):
                    result = transcribe(path)
                    record = store.create(result["transcript"], title, audio=result)
                st.session_state.active = record["id"]
                st.success(
                    f"Transcribed in {result['processing_seconds']:.2f}s. Correct the transcript and add speaker labels next."
                )
                st.text(result["transcript"])
                go(TRANSCRIPT, "Inspect transcript →", record["id"])
            except Exception as exc:
                if path:
                    path.unlink(missing_ok=True)
                st.error(f"Audio processing failed ({type(exc).__name__}): {exc}")
elif page == "Transcript and Extraction":
    r = current()
    a = r["analysis"]
    with st.expander("Original transcript and ASR timestamps"):
        st.code(r["original_transcript"], language=None)
        if r["audio"]:
            st.dataframe(r["audio"]["segments"], hide_index=True)
    text = st.text_area(
        "Correct transcript · use Doctor: and Patient: labels",
        a["transcript"],
        height=190,
        max_chars=50000,
        key=f"transcript_{r['id']}_{r['version']}",
    )
    dirty = text != a["transcript"]
    if st.button("Save correction and regenerate", disabled=not dirty or not text.strip()):
        try:
            store.revise(r["id"], r["version"], transcript=text)
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
    with st.expander("Structured clinical information"):
        st.json(a.get("structured", {}), expanded=False)
    st.subheader("Clinical findings")
    st.caption(
        "Unlisted concepts are not mentioned, never assumed negative. This limited rule baseline may miss concepts; review the full transcript."
    )
    facts = a["findings"]
    if dirty:
        st.warning("Save your corrections first. Findings below reflect the last saved transcript.")
    if not facts:
        st.info("No matching terms found. Check the transcript and speaker labels.")
    else:
        st.dataframe(
            [
                {
                    k.title(): f[k]
                    for k in (
                        "entity",
                        "polarity",
                        "subject",
                        "category",
                        "duration",
                        "dosage",
                        "frequency",
                        "temporality",
                        "certainty",
                    )
                }
                for f in facts
            ],
            hide_index=True,
            width="stretch",
        )
    if facts:
        idx = st.selectbox(
            "Inspect a finding",
            range(len(facts)),
            format_func=lambda i: f"{facts[i]['entity']} · {facts[i]['polarity']} · {facts[i]['subject']}",
        )
        e = facts[idx]["mention"]
        t = a["transcript"]
        st.html(
            '<div class="quote">'
            + html.escape(t[: e["start"]])
            + "<mark>"
            + html.escape(t[e["start"] : e["end"]])
            + "</mark>"
            + html.escape(t[e["end"] :])
            + "</div>",
        )
        st.caption(f"Exact evidence: {e['speaker']} · [{e['start']}, {e['end']})")
        if e.get("timestamp") is not None:
            st.caption(f"ASR segment starts at {e['timestamp']:.2f}s (segment-level alignment)")
    go(SOAP, "Open SOAP note →", type="primary", disabled=dirty)
elif page == "SOAP Note":
    r = current()
    st.caption(
        f"Version {r['version']} · {'Approved' if r['approved'] else 'Draft — review required'} · {r['analysis']['provider']}"
    )
    st.info(
        "Strict grounding: preserve exact source sentences and speaker labels. Rephrased or added claims are flagged and block approval; correct the transcript to regenerate when necessary."
    )
    revision = f"{r['id']}_{r['version']}"
    values = {}
    for i, (section, label) in enumerate(
        [("S", "Subjective"), ("O", "Objective"), ("A", "Assessment"), ("P", "Plan")]
    ):
        if i % 2 == 0:
            columns = st.columns(2)
        values[section] = columns[i % 2].text_area(
            f"{section} · {label}", r["analysis"]["note"][section], height=140, key=f"{revision}_{section}"
        )
    dirty = values != r["analysis"]["note"]
    if st.button("Save new version and validate", disabled=not dirty):
        try:
            store.revise(r["id"], r["version"], note=Note(**values))
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
    if dirty:
        st.caption("Save changes before review. Each new version needs fresh approval.")
    go(REVIEW, "Review saved note →", type="primary", disabled=dirty)
elif page == "Validation and Review":
    r = current()
    st.caption(
        f"Version {r['version']} · {r['edit_count']} edits · processing {r['analysis']['processing_seconds']:.4f}s"
    )
    warnings(r)
    with st.expander("Review complete note", expanded=True):
        for s, t in r["analysis"]["note"].items():
            st.markdown("**" + s + "**")
            st.text(t)
    if r["approved"]:
        st.success("This version is approved for prototype export.")
        go(HISTORY, "Export note →", type="primary")
    elif any(w["severity"] == "error" for w in r["analysis"]["warnings"]):
        st.error("Resolve the flagged errors before approval.")
        go(SOAP, "Edit SOAP note")
    else:
        revision = f"{r['id']}_{r['version']}"
        reviewer = st.text_input(
            "Reviewer name (fictional demo identity)", key="name_" + revision, max_chars=100
        )
        ack = st.checkbox(
            "I reviewed all sections and acknowledge the displayed warnings.", key="ack_" + revision
        )
        if st.button("Approve this version", type="primary", disabled=not (reviewer.strip() and ack)):
            try:
                store.approve(
                    r["id"],
                    r["version"],
                    reviewer,
                    ack,
                    time.monotonic() - st.session_state["review_start_" + r["id"]],
                )
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
elif page == HISTORY:
    r = current()
    if r["approved"]:
        st.success(f"Version {r['version']} approved · Choose a download format")
        for column, kind in zip(st.columns(3), ["pdf", "docx", "json"]):
            payload, mime = export(r, kind)
            column.download_button(
                "Download " + kind.upper(),
                payload,
                file_name=f"aci-{r['id'][:8]}-v{r['version']}.{kind}",
                mime=mime,
                icon=":material/download:",
                width="stretch",
            )
    else:
        st.warning("This version needs approval before export.")
        go(REVIEW, "Review note →", type="primary")
    st.subheader("All consultations")
    st.dataframe(
        [
            {
                "Session": row["title"],
                "ID": row["id"][:8],
                "Created (UTC)": row["created_at"],
                "Version": row["version"],
                "Status": "Approved" if row["approved"] else "Pending review",
            }
            for row in rows
        ],
        hide_index=True,
        width="stretch",
    )
    with st.expander("Inspect selected record"):
        st.json(r, expanded=False)
