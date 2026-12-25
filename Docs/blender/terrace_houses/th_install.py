"""Copies staged files (th_write.py) into the addon and has the running Workbench build them: textures, materials, models, prefabs, each kind only after the one before is there.
  python th_install.py <part of a file name> [...]      e.g. House_A_ House_A.      files that have not changed are skipped"""
import filecmp, json, os, shutil, socket, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); EN = os.path.join(os.path.expanduser('~'), 'Documents', os.environ.get('TH_STAGE', 'Shashpul_terrace_houses'), 'engine')      # TH_STAGE=Shashpul_clay_houses: the clay compounds
s_ = lambda t: struct.pack('<i', len(t.encode())) + t.encode()


def rebuild(p):
    with socket.create_connection(('127.0.0.1', 5775), timeout=300) as s:
        s.sendall(struct.pack('<i', 1) + s_('EnfusionMCP') + s_('JsonRPC') + s_(json.dumps(dict(APIFunc='EMCP_WB_Resources', action='rebuild', path=p, buildRuntime=False)))); s.shutdown(socket.SHUT_WR); b = b''
        while c := s.recv(65536): b += c
    n = struct.unpack_from('<i', b)[0]; assert b[4:4 + n] == b'Ok', b[:200]


def copy(a, b):                                                # Workbench holds a file for a moment while it imports it
    for i in range(20):
        try: return shutil.copyfile(a, b)
        except OSError:
            if i == 19: raise
            time.sleep(0.5)


fs = [os.path.relpath(os.path.join(a, f), EN).replace('\\', '/') for a, _, c in os.walk(EN) for f in c]; fs = sorted(f for f in fs if any(w in os.path.basename(f) for w in sys.argv[1:]))
for src, metas, out in (('.tif', '.edds.meta', '.edds'), ('.emat', '.emat.meta', None), ('.fbx', '.xob.meta', '.xob'), ('.et', '.et.meta', None)):
    new = lambda f: not os.path.exists(os.path.join(ADDON, f)) or not filecmp.cmp(os.path.join(EN, f), os.path.join(ADDON, f), shallow=False)
    todo = [f for f in fs if f.endswith(src) and (new(f) or new(f[:-len(src)] + metas) or (out and not os.path.exists(os.path.join(ADDON, f[:-len(src)] + out))))]
    t0 = time.time()                                           # Workbench may import by itself before it is asked, and does not touch an output that stays the same
    for f in [f[:-len(src)] + metas for f in todo] + todo: t = os.path.join(ADDON, f); os.makedirs(os.path.dirname(t), exist_ok=True); copy(os.path.join(EN, f), t)
    for f in todo:
        t = time.time(); rebuild(f); o = os.path.join(ADDON, f[:-len(src)] + out) if out else None
        while o and not (os.path.exists(o) and os.path.getmtime(o) >= t0 - 1) and time.time() - t < 300: time.sleep(0.3)
        ok = not o or (os.path.exists(o) and os.path.getmtime(o) >= t0 - 1); print('ok ' if ok else 'NO OUTPUT', os.path.basename(f), round(time.time() - t, 1), 's', '%d KB' % (os.path.getsize(o) >> 10) if o and ok else '', flush=True)
        if not ok: sys.exit(1)
