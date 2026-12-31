from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from droneguard.agent import answer
from droneguard.rules import run_alerts
from droneguard.store import connect, load_file

ROOT = Path(__file__).parent.parent

@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("DRONEGUARD_DB", str(tmp_path / "test.db"))

def app(page):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    return at.sidebar.radio[0].set_value(page).run()

@pytest.mark.parametrize("page", ["Overview", "Observations", "Add observation",
                                  "Alerts", "Summary and questions"])
def test_pages_load(page):
    assert not app(page).exception

def test_form_adds_frame_and_raises_alert():
    at = app("Add observation")
    next(b for b in at.button if b.label == "Add observation").click().run()
    assert not at.exception
    assert at.success[0].value == "Added frame 7. New alerts: 1."

def test_answers_use_records():
    db = connect()
    load_file(db, ROOT / "data" / "frames.json")
    run_alerts(db)
    assert "Frame 1," in answer(db, "What vehicles were observed?")[0]
    assert "battery" in answer(db, "Were there any security alerts?")[0].lower()
    assert "No matching record" in answer(db, "Any cars?")[0]
    assert "I can answer" in answer(db, "What is the weather?")[0]
