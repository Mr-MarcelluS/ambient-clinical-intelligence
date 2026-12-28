from streamlit.testing.v1 import AppTest
from pathlib import Path


def test_dashboard_and_text_workflow(tmp_path, monkeypatch):
    monkeypatch.setenv("ACI_DB", str(tmp_path / "ui.db"))
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app/main.py", default_timeout=10).run()
    assert not app.exception
    app.sidebar.radio[0].set_value("New Consultation").run()
    app.checkbox[0].check().run()
    app.button[0].click().run()
    assert not app.exception
    assert any("Draft created" in s.value for s in app.success)
    app.sidebar.radio[0].set_value("Transcript and Extraction").run()
    assert not app.exception
    assert app.dataframe
    app.sidebar.radio[0].set_value("SOAP Note").run()
    assert len(app.text_area) == 4
    app.sidebar.radio[0].set_value("Validation and Review").run()
    app.text_input[0].set_value("Demo QA").run()
    app.checkbox[0].check().run()
    app.button[0].click().run()
    assert any("approved" in s.value for s in app.success)
    app.sidebar.radio[0].set_value("History and Export").run()
    assert not app.exception


def test_review_consent_is_scoped_to_selected_record(tmp_path, monkeypatch):
    from backend.database import Store

    monkeypatch.setenv("ACI_DB", str(tmp_path / "reviews.db"))
    store = Store()
    first = store.create("Patient: I have a cough.", "First")
    second = store.create("Patient: I have a fever.", "Second")
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app/main.py").run()
    app.sidebar.radio[0].set_value("Validation and Review").run()
    app.text_input[0].set_value("Demo reviewer").run()
    app.checkbox[0].check().run()
    assert not app.button[0].disabled
    other = first if app.selectbox[0].value == second["id"] else second
    app.selectbox[0].select(other["id"]).run()
    assert not app.exception
    assert not app.checkbox[0].value
    assert not app.text_input[0].value
    assert app.button[0].disabled


def test_guided_flow_and_edit_guard(tmp_path, monkeypatch):
    monkeypatch.setenv("ACI_DB", str(tmp_path / "guided.db"))
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app/main.py").run()
    app.button[0].click().run()
    assert app.button[0].disabled
    app.checkbox[0].check().run()
    app.button[0].click().run()
    app.button[-1].click().run()
    assert app.sidebar.radio[0].value == "Transcript and Extraction"
    app.button[-1].click().run()
    assert app.sidebar.radio[0].value == "SOAP Note"
    assert app.button[0].disabled
    app.text_area[0].set_value("Patient: unsupported claim").run()
    assert app.button[-1].disabled
    app.button[0].click().run()
    app.button[-1].click().run()
    assert not app.exception
    assert app.error
    assert not app.checkbox
