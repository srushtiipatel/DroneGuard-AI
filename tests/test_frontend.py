from test_dashboard import app, isolated  # reuse the isolated test database

def html(at):
    return " ".join(e.proto.body for e in at.get("html"))

def test_about_page_and_single_mode_indicator():
    at = app("About")
    assert not at.exception and html(at).count("SIMULATION MODE") == 1
    assert "No camera is connected" in " ".join(m.value for m in at.markdown)

def test_alerts_keep_evidence():
    body = html(app("Alerts"))
    assert "Frames 4, 5, 6" in body and "Action:" in body and "LOITER-F4" in body

def test_reset_needs_confirmation():
    at = app("Overview")
    assert next(b for b in at.button if b.label == "Reset sample data").disabled

def test_description_is_escaped():
    at = app("Add observation")
    at.text_area[0].input("Truck <img src=x>")
    next(b for b in at.button if b.label == "Add observation").click().run()
    body = html(at.sidebar.radio[0].set_value("Overview").run())
    assert "&lt;img" in body and "<img" not in body
