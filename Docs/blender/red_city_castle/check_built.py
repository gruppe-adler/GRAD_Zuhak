"""Do the built .xob files really contain the planned probe volumes?

    python check_built.py        (exit code 1 if not)

Timestamps are not enough: Workbench may build a model before its xob.meta is
written and then keep the old volume settings.
"""
import collections, json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Prefabs", "Structures", "ZohakCastle_01"))
plan = json.load(open(os.path.join(HERE, "volumes.json")))["sections"]
bad = 0
for letter in "ABCD":
    path = os.path.join(FOLDER, "ZohakCastle_01_%s.xob" % letter)
    data = open(path, "rb").read() if os.path.exists(path) else b""
    built = []
    i = data.find(b"PRB2")
    if i >= 0:
        chunk = data[i + 8:i + 8 + struct.unpack(">I", data[i + 4:i + 8])[0]]
        k = 4
        while True:
            k = chunk.find(b"PRBD", k)
            if k < 0:
                break
            size = struct.unpack(">I", chunk[k + 4:k + 8])[0]
            record = chunk[k + 8:k + 8 + size]
            half = struct.unpack("<3f", record[12:24])
            built.append((struct.unpack("<2H", record[36:40])[1], round(struct.unpack("<f", record[40:44])[0], 1),
                          tuple(sorted(round(h * 2, 1) for h in half))))
            k += 8 + size
    want = collections.Counter((v["lerp"], float(v["ev"]), tuple(sorted(round(s, 1) for s in v["size"])))
                               for v in plan[letter]["boxes"])
    ok = collections.Counter(built) == want
    bad += not ok
    print(letter, "ok" if ok else "NOT up to date", "- %d volumes built, %d planned" % (len(built), sum(want.values())))
missing = [n for n in os.listdir(FOLDER) if n.endswith(".tif") and not os.path.exists(os.path.join(FOLDER, n[:-4] + ".edds"))]
print("textures without a build:", missing or "none")
sys.exit(1 if bad or missing else 0)
