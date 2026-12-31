"""Manual check that makes REAL Groq calls using the sample data."""
from droneguard.agent import answer, summary
from droneguard.rules import run_alerts
from droneguard.store import connect, load_file

db = connect()
load_file(db, "data/frames.json")
run_alerts(db)
for text, mode in (summary(db), answer(db, "What vehicles were observed?")):
    print(f"\n[{mode}]\n{text}")
