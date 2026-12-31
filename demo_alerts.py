import json
from droneguard.rules import run_alerts
from droneguard.store import add_frame, connect

db = connect()
with open("data/frames.json") as f:
    frames = json.load(f)
# Extra SIMULATED frame so the repeat-visit rule can be demonstrated
frames.append({"frame_id": 7, "timestamp": "2026-01-15T15:00:00", "zone": "main_gate",
               "description": "Blue Ford F150 pickup entering through the main gate."})
for frame in sorted(frames, key=lambda f: f["timestamp"]):
    add_frame(db, frame)
    for a in run_alerts(db):  # replay one frame at a time
        print(f"{a['timestamp']} {a['severity']:6} {a['alert_id']}: {a['description']}")
        print(f"    Action: {a['recommendation']} (frames so far: {a['frame_ids']})")
