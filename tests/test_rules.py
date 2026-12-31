import pytest
from droneguard.rules import Config, get_alerts, run_alerts
from droneguard.store import add_frame, connect

PERSON = "Person at the main gate."
ENTER = "Blue truck entering."

def build(*rows):
    """rows: (timestamp, description, battery)"""
    db = connect()
    for i, (ts, text, battery) in enumerate(rows, 1):
        add_frame(db, {"frame_id": i, "timestamp": ts, "zone": "main_gate",
                       "description": text, "battery_pct": battery})
    run_alerts(db)
    return db

def types(db):
    return [a["type"] for a in get_alerts(db)]

@pytest.mark.parametrize("end,expected", [("00:02:59", []), ("00:03:00", ["loitering"])])
def test_loiter_boundary_across_midnight(end, expected):
    db = build(("2026-01-15T23:58:00", PERSON, 90), (f"2026-01-16T{end}", PERSON, 90))
    assert types(db) == expected

@pytest.mark.parametrize("middle", [[], [("2026-01-15T12:03:00", "Empty gate.", 90)]])
def test_gap_or_absence_breaks_sighting(middle):
    end = "12:06:00" if not middle else "12:05:00"
    db = build(("2026-01-15T12:00:00", PERSON, 90), *middle, (f"2026-01-15T{end}", PERSON, 90))
    assert types(db) == []

@pytest.mark.parametrize("battery,expected", [(20, []), (19.9, ["low_battery"]), (None, [])])
def test_battery_boundary_and_missing(battery, expected):
    assert types(build(("2026-01-15T12:00:00", "Empty.", battery))) == expected

def test_missing_reading_does_not_duplicate_then_recharge_rearms():
    db = build(*[(f"2026-01-15T12:0{i}:00", "Empty.", b) for i, b in enumerate([15, None, 14, 80, 10])])
    assert [a["frame_ids"] for a in get_alerts(db)] == [[1, 3], [5]]

def test_repeat_visit_same_day():
    db = build(("2026-01-15T09:00:00", ENTER, 90), ("2026-01-15T15:00:00", ENTER, 90))
    [a] = get_alerts(db)
    assert a["frame_ids"] == [1, 2] and "Possibly" in a["description"]

@pytest.mark.parametrize("second", [("2026-01-16T00:01:00", ENTER), ("2026-01-15T23:59:00", ENTER),
                                    ("2026-01-15T23:59:30", "Red truck entering.")])
def test_not_a_repeat(second):
    # next day, same ongoing entry, different colour
    db = build(("2026-01-15T23:58:00", ENTER, 90), (*second, 90))
    assert types(db) == []

def test_no_duplicates_and_required_fields():
    db = build(*[(f"2026-01-15T23:{m}:00", PERSON, 90) for m in (40, 45, 50)])
    assert run_alerts(db) == []
    [a] = get_alerts(db)
    assert a["frame_ids"] == [1, 2, 3] and a["severity"] == "HIGH" and a["source"] == "simulated"
    assert all(a[k] for k in ("alert_id", "type", "description", "recommendation", "timestamp"))

def test_absent_telemetry_keys_are_accepted():
    db = connect()
    add_frame(db, {"frame_id": 1, "timestamp": "2026-01-15T12:00:00", "zone": "main_gate",
                   "description": PERSON})
    assert run_alerts(db, Config()) == []

def test_low_battery_group_reports_lowest_reading_and_its_time():
    db = connect()
    for frame_id, ts, level in [(6, "2026-01-16T00:05:00", 18), (9, "2026-01-16T00:20:00", 15)]:
        add_frame(db, {"frame_id": frame_id, "timestamp": ts, "zone": "main_gate",
                       "description": "Empty.", "battery_pct": level})
        run_alerts(db)  # one frame at a time, as the dashboard does
    [a] = get_alerts(db)
    assert a["alert_id"] == "BATTERY-F6" and a["severity"] == "HIGH" and a["frame_ids"] == [6, 9]
    assert a["timestamp"] == "2026-01-16T00:20:00"
    assert "15%" in a["description"] and "18%" not in a["description"]

def test_low_battery_lowest_is_not_latest():
    db = build(("2026-01-15T12:00:00", "Empty.", 15), ("2026-01-15T12:01:00", "Empty.", 17))
    [a] = get_alerts(db)
    assert a["timestamp"] == "2026-01-15T12:00:00"
    assert "15%" in a["description"] and "latest reading 17%" in a["description"]
