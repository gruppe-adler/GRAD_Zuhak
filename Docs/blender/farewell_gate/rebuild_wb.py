"""Rebuild FarewellGate_01 resources in running Arma Reforger Workbench (port 5775).

    blender_python -I rebuild_wb.py .tif .edds
    blender_python -I rebuild_wb.py .fbx .xob
"""
import json, os, socket, struct, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REL = "Prefabs/Structures/FarewellGate_01"


def pascal(text):
    data = text.encode("utf-8")
    return struct.pack("<i", len(data)) + data


def call_wb(func, **params):
    req = (struct.pack("<i", 1) + pascal("EnfusionMCP") + pascal("JsonRPC")
           + pascal(json.dumps({**params, "APIFunc": func})))
    with socket.create_connection(("127.0.0.1", 5775), timeout=4) as s:
        s.settimeout(180)
        s.sendall(req)
        s.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            c = s.recv(65536)
            if not c:
                break
            chunks.append(c)
    reply = b"".join(chunks)
    n = struct.unpack_from("<i", reply)[0]
    status = reply[4:4 + n].decode("utf-8", "ignore")
    if status != "Ok":
        raise RuntimeError(status)


def find_files(ext):
    out = []
    for root, _, names in os.walk(os.path.join(ADDON, *REL.split("/"))):
        for n in names:
            if n.endswith(ext):
                out.append(os.path.relpath(os.path.join(root, n), ADDON).replace("\\", "/"))
    return sorted(out)


def is_stale(rel_src, built_ext):
    src = os.path.join(ADDON, *rel_src.split("/"))
    built = os.path.splitext(src)[0] + built_ext
    return (not os.path.exists(built)) or (os.path.getmtime(built) < os.path.getmtime(src) - 1)


ext, built_ext = sys.argv[1], sys.argv[2]
todo = find_files(ext)
print(f"Rebuilding {len(todo)} {ext} -> {built_ext} in Workbench...", flush=True)
for p in todo:
    call_wb("EMCP_WB_Resources", action="rebuild", path=p)

deadline = time.time() + 180
while time.time() < deadline:
    left = [p for p in todo if is_stale(p, built_ext)]
    if not left:
        break
    time.sleep(1.5)
print("Stale remaining:", left if left else "NONE (all built!)", flush=True)
