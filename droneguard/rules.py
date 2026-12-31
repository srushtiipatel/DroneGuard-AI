"""Deterministic alert rules. No LLM is involved in any decision here."""
import json
from dataclasses import dataclass
from datetime import timedelta
from .store import search
from .tracker import sightings, vehicle_entries, when

@dataclass
class Config:
    loiter_minutes: float = 5
    max_gap_minutes: float = 5
    gate_zone: str = "main_gate"
    battery_min_pct: float = 20
    night_start: int = 22
    night_end: int = 5

SCHEMA = """CREATE TABLE IF NOT EXISTS alerts(
  alert_id TEXT PRIMARY KEY, type TEXT NOT NULL, severity TEXT NOT NULL,
  description TEXT NOT NULL, recommendation TEXT NOT NULL,
  timestamp TEXT NOT NULL, frame_ids TEXT NOT NULL, source TEXT NOT NULL)"""

def alert(alert_id, kind, severity, description, action, raised_at, frames):
    source = ",".join(sorted({f["source"] for f in frames}))
    return (alert_id, kind, severity, f"[{source.upper()} DATA] {description}", action,
            raised_at["timestamp"], json.dumps([f["frame_id"] for f in frames]), source)

def loitering(db, cfg):
    for group in sightings(db, cfg.max_gap_minutes):
        frames = group["frames"]
        if group["label"] != "person" or group["zone"] != cfg.gate_zone:
            continue
        limit = when(frames[0]) + timedelta(minutes=cfg.loiter_minutes)
        hit = next((f for f in frames if when(f) >= limit), None)
        if hit:
            hour = when(hit).hour
            night = hour >= cfg.night_start or hour < cfg.night_end
            minutes = (when(frames[-1]) - when(frames[0])).total_seconds() / 60
            yield alert(f"LOITER-F{frames[0]['frame_id']}", "loitering",
                        "HIGH" if night else "MEDIUM",
                        f"Possible person loitering at {group['zone']}: seen in {len(frames)} frames "
                        f"over {minutes:g} min (threshold {cfg.loiter_minutes:g}). "
                        "Identity not confirmed.",
                        "Check the live feed and notify the guard.", hit, frames)

def repeat_visits(db, cfg):
    for (day, label, colour), frames in vehicle_entries(db, cfg.max_gap_minutes).items():
        if len(frames) >= 2:
            models = "Ford F150 " if any("ford f150" in f["description"].lower() for f in frames) else ""
            yield alert(f"REPEAT-{day}-{colour}-{label}", "repeat_vehicle", "MEDIUM",
                        f"Possibly the same {colour} {models}{label} entered {len(frames)} times "
                        f"on {day} (matched by type and colour only).",
                        "Compare the number plate or gate records.", frames[1], frames)

def low_battery(db, cfg):
    episodes, current = [], []
    for frame in search(db):
        level = frame["battery_pct"]
        if level is None:
            continue  # missing telemetry neither raises nor clears an alert
        if level < cfg.battery_min_pct:
            current.append(frame)
        elif current:
            episodes.append(current)
            current = []
    for frames in episodes + ([current] if current else []):
        # Report the worst reading; on a tie, the most recent one
        lowest = min(reversed(frames), key=lambda f: f["battery_pct"])
        latest = frames[-1]
        note = (f" The latest reading {latest['battery_pct']:g}% is also below the threshold."
                if latest["battery_pct"] != lowest["battery_pct"] else "")
        yield alert(f"BATTERY-F{frames[0]['frame_id']}", "low_battery", "HIGH",
                    f"Drone battery {lowest['battery_pct']:g}% is below {cfg.battery_min_pct:g}% "
                    f"(lowest in this low-battery period).{note}",
                    "Return the drone to its dock to charge.", lowest, frames)

def run_alerts(db, cfg=None):
    """Rebuild alerts from the index; return only the ones that are new."""
    cfg = cfg or Config()
    db.execute(SCHEMA)
    old = {r["alert_id"] for r in db.execute("SELECT alert_id FROM alerts")}
    rows = [a for rule in (loitering, repeat_visits, low_battery) for a in rule(db, cfg)]
    with db:
        db.execute("DELETE FROM alerts")
        db.executemany("INSERT INTO alerts VALUES (?,?,?,?,?,?,?,?)", rows)
    return [a for a in get_alerts(db) if a["alert_id"] not in old]

def get_alerts(db):
    db.execute(SCHEMA)
    return [{**dict(r), "frame_ids": json.loads(r["frame_ids"])}
            for r in db.execute("SELECT * FROM alerts ORDER BY timestamp, alert_id")]
