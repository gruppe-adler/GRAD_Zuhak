"""Fetch arm (AO/Roughness/Metalness) maps from Poly Haven for red_brick and fine_grained_wood."""
import json, os, urllib.request

DEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_scratch", "tex")

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "shashpul-asset-fetch/1.0"}), timeout=120).read()

for asset in ("red_brick", "fine_grained_wood", "brick_wall_001"):
    files = json.loads(get("https://api.polyhaven.com/files/" + asset))
    folder = os.path.join(DEST, asset)
    for key in ("arm", "Rough", "AO"):
        if key in files and "2k" in files[key]:
            entry = files[key]["2k"]
            fmt = "png" if "png" in entry else ("jpg" if "jpg" in entry else None)
            if fmt:
                out = os.path.join(folder, f"{key.lower()}.{fmt}")
                if not os.path.exists(out):
                    open(out, "wb").write(get(entry[fmt]["url"]))
                print("Downloaded", asset, key, fmt)
