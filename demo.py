from droneguard.store import connect, load_file, search

db = connect()
load_file(db, "data/frames.json")
for title, filters in [("Trucks", {"label": "truck"}),
                       ("People from midnight", {"label": "person", "start": "2026-01-16T00:00:00"})]:
    print(f"\n{title} [SIMULATED DATA]")
    for r in search(db, **filters):
        print(f"  #{r['frame_id']} {r['timestamp']} {r['zone']}: {r['description']}")
