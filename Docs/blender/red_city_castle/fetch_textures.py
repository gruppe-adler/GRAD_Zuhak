"""Downloads the scans write_wb.py bakes its own layers from, into _scratch/tex.

    python -I fetch_textures.py

Poly Haven, CC0. Only the layered sandstone is still needed; every other layer
of the castle is shared with the cliffs and CitadelTower_01.
"""
import json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(HERE, "_scratch", "tex")
SCANS = {"cliff_side_4k": ("cliff_side", "4k")}          # folder: (Poly Haven id, resolution)
MAPS = (("Diffuse", "diff"), ("nor_gl", "nor_gl"), ("Rough", "rough"), ("AO", "ao"))


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "texture-fetch/1.0"})
    return urllib.request.urlopen(request, timeout=180).read()


for folder, (asset, resolution) in SCANS.items():
    files = json.loads(get("https://api.polyhaven.com/files/" + asset))
    os.makedirs(os.path.join(DEST, folder), exist_ok=True)
    for key, name in MAPS:
        entry = files.get(key, {}).get(resolution, {})
        image = entry.get("jpg") or entry.get("png")
        if not image:
            continue
        url = image["url"]
        assert url.startswith("https://dl.polyhaven.org/"), url
        with open(os.path.join(DEST, folder, name + os.path.splitext(url)[1]), "wb") as out:
            out.write(get(url))
        print(folder, name)
