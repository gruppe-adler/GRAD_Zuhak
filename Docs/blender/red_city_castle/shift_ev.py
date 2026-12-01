"""Change the exposure of the volumes in volumes.json without re-running lighting.py.

    python shift_ev.py              # -1 -> -1.5 and -2 -> -2.5 (half a stop darker in the deep tunnels)
    python shift_ev.py back         # undo

Then run write_wb.py (writes the xob.meta files; Workbench rebuilds the models by itself).
Keep EV_BY_DEPTH in lighting.py in step, so a full rebuild gives the same result.
"""
import json, os, sys

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "volumes.json")
data = json.load(open(path))
mapping = {-1.5: -1.0, -2.5: -2.0} if "back" in sys.argv else {-1.0: -1.5, -2.0: -2.5}
changed = 0
for section in data["sections"].values():
    for box in section["boxes"]:
        new = mapping.get(float(box["ev"]))
        if new is not None:
            box["ev"] = new
            changed += 1
json.dump(data, open(path, "w"), indent=1)
print("changed", changed, "volumes")
