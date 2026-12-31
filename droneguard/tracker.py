"""Context across frames. Groups are POSSIBLE repeats, never confirmed identity."""
import re
from datetime import datetime, timedelta
from .analyser import analyse
from .store import search

VEHICLES = ("truck", "car")

def when(frame):
    return datetime.fromisoformat(frame["timestamp"])

def sightings(db, max_gap_minutes=5):
    """Group frames by (object, colour, zone). A group ends after a long gap, or
    when a frame of the same zone does not show that object."""
    finished, active = [], {}
    for frame in search(db):
        seen = set(analyse(frame["description"])[0])
        for key in [k for k in active if k[2] == frame["zone"] and k[:2] not in seen]:
            finished.append(active.pop(key))
        for label, colour in seen:
            key = (label, colour, frame["zone"])
            group = active.get(key)
            if group and when(frame) - when(group["frames"][-1]) > timedelta(minutes=max_gap_minutes):
                finished.append(active.pop(key))
                group = None
            if not group:
                group = active[key] = {"label": label, "colour": colour,
                                       "zone": frame["zone"], "frames": []}
            group["frames"].append(frame)
    return finished + list(active.values())

def vehicle_entries(db, max_gap_minutes=5):
    """{(date, label, colour): [entry frames]}. Unknown colours are not matched."""
    entries, last = {}, {}
    for frame in search(db):
        for clause in re.split(r"[.;,]", frame["description"]):
            objects, activities = analyse(clause)
            if any(label == "person" for label, _ in objects):
                continue  # cannot tell who is entering
            for label, colour in objects:
                if label not in VEHICLES or not colour:
                    continue
                key = (label, colour)
                if "leaving" in activities:
                    last.pop(key, None)
                elif "entering" in activities:
                    if key not in last or when(frame) - last[key] > timedelta(minutes=max_gap_minutes):
                        day = frame["timestamp"][:10]
                        entries.setdefault((day, *key), []).append(frame)
                    last[key] = when(frame)
    return entries
