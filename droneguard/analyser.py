"""Rule-based reading of SIMULATED frame descriptions (not computer vision)."""
import re

OBJECTS = {"truck": r"pickup( truck)?|truck|f150", "car": r"car|sedan",
           "person": r"person|people|man|woman"}
ACTIVITIES = {"entering": r"entering", "leaving": r"leaving", "parked": r"parked",
              "standing": r"standing", "walking": r"walking"}
COLOURS = ("blue", "red", "white", "black")
NEGATION = r"\b(no|without)\b"

def analyse(description):
    """Return (objects, activities). objects is a list of (label, colour or None)."""
    objects, activities = {}, set()
    for clause in re.split(r"[.;,]", description.lower()):
        if re.search(NEGATION, clause):
            continue  # "no vehicles visible" must not create a vehicle
        for label, pattern in OBJECTS.items():
            if re.search(rf"\b({pattern})\b", clause):
                colour = None
                if label != "person":
                    colour = next((c for c in COLOURS if re.search(rf"\b{c}\b", clause)), None)
                objects[label] = colour
        activities |= {a for a, p in ACTIVITIES.items() if re.search(rf"\b{p}\b", clause)}
    return sorted(objects.items()), sorted(activities)
