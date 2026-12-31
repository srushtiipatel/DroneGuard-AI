from pathlib import Path
import pytest
from droneguard.analyser import analyse
from droneguard.store import add_frame, connect, load_file, search

DATA = Path(__file__).parent.parent / "data" / "frames.json"

@pytest.fixture
def db():
    conn = connect()
    load_file(conn, DATA)
    return conn

def ids(rows):
    return [r["frame_id"] for r in rows]

def test_object_and_colour():
    assert analyse("Blue Ford F150 parked.") == ([("truck", "blue")], ["parked"])

def test_negation():
    assert analyse("No vehicles or people. No truck visible.") == ([], [])

def test_search_by_object(db):
    assert ids(search(db, label="truck", colour="blue")) == [1, 2, 3]

def test_search_by_time_across_midnight(db):
    assert ids(search(db, start="2026-01-15T23:58:00", end="2026-01-16T00:01:00")) == [4, 5]

def test_combined_and_empty(db):
    assert ids(search(db, label="person", zone="main_gate", start="2026-01-16T00:00:00")) == [5, 6]
    assert search(db, label="car") == []

def test_reload_does_not_duplicate(db):
    load_file(db, DATA)
    assert len(search(db)) == 6
    assert db.execute("SELECT COUNT(*) FROM objects").fetchone()[0] == 6

def test_every_row_marked_simulated(db):
    assert {r["source"] for r in search(db)} == {"simulated"}

def test_bad_timestamp_rejected(db):
    with pytest.raises(ValueError):
        add_frame(db, {"frame_id": 9, "timestamp": "midnight"})
