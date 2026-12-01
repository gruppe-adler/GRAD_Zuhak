"""Fetch CC0 2K photo-scanned brick and fine wood PBR textures from Poly Haven into _scratch/tex."""
import json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(HERE, "_scratch", "tex")
os.makedirs(DEST, exist_ok=True)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "shashpul-asset-fetch/1.0"})
    return urllib.request.urlopen(req, timeout=120).read()


# Check Poly Haven brick & wood assets and download clean running-bond brick + fine wood grain
CANDIDATES = {
    "brick": ["brick_wall_001", "red_brick", "brick_wall_003", "castle_brick_02_red"],
    "wood": ["fine_grained_wood", "wood_cabinet_worn_long", "painted_planks"],
}
MAPS = (("Diffuse", "diff"), ("nor_dx", "nor_dx"), ("nor_gl", "nor_gl"), ("Rough", "rough"), ("AO", "ao"))

all_assets = json.loads(get("https://api.polyhaven.com/assets?t=textures"))
print("Poly Haven total textures:", len(all_assets))
brick_hits = [k for k in all_assets if "brick" in k and "plaster" not in k and "broken" not in k and "damaged" not in k and "moss" not in k]
print("Clean brick scans on Poly Haven:", sorted(brick_hits)[:25])

chosen = []
for kind, prefs in CANDIDATES.items():
    picked = next((p for p in prefs if p in all_assets), None)
    if not picked and kind == "brick" and brick_hits:
        picked = sorted(brick_hits)[0]
    if picked:
        chosen.append(picked)

# Also grab a second complementary clean brick scan if available for course/kiln variation!
for extra in ["red_brick", "brick_wall_001", "brick_wall_002", "yellow_bricks"]:
    if extra in all_assets and extra not in chosen:
        chosen.append(extra)
        if len(chosen) >= 3:
            break

for asset in chosen:
    files = json.loads(get("https://api.polyhaven.com/files/" + asset))
    folder = os.path.join(DEST, asset)
    os.makedirs(folder, exist_ok=True)
    for key, name in MAPS:
        if key not in files or "2k" not in files[key]:
            continue
        # skip nor_gl if nor_dx already downloaded
        if key == "nor_gl" and os.path.exists(os.path.join(folder, "nor_dx.jpg")) or os.path.exists(os.path.join(folder, "nor_dx.png")):
            continue
        entry = files[key]["2k"]
        fmt = "png" if "png" in entry else ("jpg" if "jpg" in entry else None)
        if not fmt:
            continue
        url = entry[fmt]["url"]
        assert url.startswith("https://dl.polyhaven.org/"), url
        out_path = os.path.join(folder, f"{name}.{fmt}")
        if not os.path.exists(out_path):
            with open(out_path, "wb") as f:
                f.write(get(url))
        print("Downloaded", asset, name, fmt)
