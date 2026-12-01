"""Rebuild the castle's textures, then its models, in the running Workbench.

    python rebuild_wb.py

Talks to Workbench's local NET API (port 5775) the way the EnfusionMCP handler
scripts expect it. Textures go first so no model loads a material before its
textures exist.
"""
import json, os, socket, struct, time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REL = os.environ.get("REL", "Prefabs/Structures/ZohakCastle_01")   # env REL: another asset folder (e.g. the gate)


def pascal(text):
    data = text.encode("utf-8")
    return struct.pack("<i", len(data)) + data


def call(func, **params):
    request = (struct.pack("<i", 1) + pascal("EnfusionMCP") + pascal("JsonRPC")
               + pascal(json.dumps({**params, "APIFunc": func})))
    with socket.create_connection(("127.0.0.1", 5775), timeout=180) as s:
        s.sendall(request)
        s.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    reply = b"".join(chunks)
    length = struct.unpack_from("<i", reply)[0]
    status = reply[4:4 + length].decode()
    if status != "Ok":
        raise RuntimeError(status)


def files(extension):
    out = []
    for folder, _, names in os.walk(os.path.join(ADDON, *REL.split("/"))):
        for name in names:
            if name.endswith(extension):
                out.append(os.path.relpath(os.path.join(folder, name), ADDON).replace("\\", "/"))
    return sorted(out)


def stale(source, built_ext):
    source = os.path.join(ADDON, *source.split("/"))
    built = os.path.splitext(source)[0] + built_ext
    if not os.path.exists(built):
        return True
    # Workbench rewrites a model's .xob.meta after every build, so file times cannot tell whether the model
    # saw its latest settings: check_built.py reads them out of the .xob instead
    return os.path.getmtime(built) < os.path.getmtime(source) - 1


for extension, built_ext in ((".tif", ".edds"), (".fbx", ".xob")):
    todo = files(extension)
    print("rebuilding", len(todo), extension, flush=True)
    for path in todo:
        call("EMCP_WB_Resources", action="rebuild", path=path)
    deadline = time.time() + 240
    while time.time() < deadline:
        left = [p for p in todo if stale(p, built_ext)]
        if not left:
            break
        time.sleep(2)
    print("  still stale:", left if left else "none", flush=True)
