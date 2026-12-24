"""Asks the running Workbench to rebuild the compounds: python ch_rebuild.py .emat .fbx .et   (one kind after the other, in the order given)"""
import json, os, socket, struct, sys, time
ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')); REL = 'Prefabs/Structures/ClayCompounds'
s_ = lambda t: struct.pack('<i', len(t.encode())) + t.encode()


def call(**p):
    with socket.create_connection(('127.0.0.1', 5775), timeout=180) as s:
        s.sendall(struct.pack('<i', 1) + s_('EnfusionMCP') + s_('JsonRPC') + s_(json.dumps(p))); s.shutdown(socket.SHUT_WR); b = b''
        while c := s.recv(65536): b += c
    n = struct.unpack_from('<i', b)[0]; st = b[4:4 + n].decode()
    if st != 'Ok': raise RuntimeError(st)


for ext in sys.argv[1:]:
    fs = sorted(os.path.relpath(os.path.join(a, f), ADDON).replace('\\', '/') for a, _, c in os.walk(os.path.join(ADDON, REL)) for f in c if f.endswith(ext))
    for f in fs:
        t = time.time(); call(APIFunc='EMCP_WB_Resources', action='rebuild', path=f, buildRuntime=False); print(f, round(time.time() - t, 1), 's', flush=True)
