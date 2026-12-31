"""SQLite frame index: one row per frame, one row per object in a frame."""
import json
import sqlite3
from datetime import datetime
from .analyser import analyse

SCHEMA = """
CREATE TABLE IF NOT EXISTS frames(
  frame_id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, zone TEXT NOT NULL,
  altitude_m REAL, battery_pct REAL, description TEXT NOT NULL,
  activities TEXT NOT NULL, source TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS objects(
  frame_id INTEGER NOT NULL REFERENCES frames(frame_id),
  label TEXT NOT NULL, colour TEXT, UNIQUE(frame_id, label));
CREATE INDEX IF NOT EXISTS idx_time ON frames(timestamp);
CREATE INDEX IF NOT EXISTS idx_label ON objects(label);
"""

def connect(path=":memory:"):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

def add_frame(db, frame, source="simulated"):
    datetime.fromisoformat(frame["timestamp"])  # reject bad times
    objects, activities = analyse(frame["description"])
    fid = frame["frame_id"]
    with db:  # all or nothing
        db.execute("DELETE FROM objects WHERE frame_id=?", (fid,))
        db.execute("INSERT OR REPLACE INTO frames VALUES (?,?,?,?,?,?,?,?)",
                   (fid, frame["timestamp"], frame["zone"], frame.get("altitude_m"),
                    frame.get("battery_pct"), frame["description"],
                    ",".join(activities), source))
        db.executemany("INSERT INTO objects VALUES (?,?,?)",
                       [(fid, label, colour) for label, colour in objects])

def load_file(db, path):
    with open(path, encoding="utf-8") as f:
        for frame in json.load(f):
            add_frame(db, frame)

def search(db, label=None, colour=None, start=None, end=None, zone=None):
    """Filters combine with AND. Times are ISO strings and inclusive."""
    where, args = [], []
    if label or colour:
        inner = ["o.frame_id = f.frame_id"]
        for column, value in (("label", label), ("colour", colour)):
            if value:
                inner.append(f"o.{column} = ?")
                args.append(value.lower())
        where.append(f"EXISTS (SELECT 1 FROM objects o WHERE {' AND '.join(inner)})")
    for clause, value in (("f.timestamp >= ?", start), ("f.timestamp <= ?", end),
                          ("f.zone = ?", zone)):
        if value:
            where.append(clause)
            args.append(value)
    sql = "SELECT f.* FROM frames f"
    if where:
        sql += " WHERE " + " AND ".join(where)
    return [dict(r) for r in db.execute(sql + " ORDER BY f.timestamp", args)]
