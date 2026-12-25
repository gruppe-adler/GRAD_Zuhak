"""Poplar 6: put new bark sheets and materials into the addon while Workbench is open.

    python p6_barkinstall.py <folder with the tifs> textures|materials

textures: copies the changed tifs (their metas exist) and waits for each .edds; asks Workbench to build one only when it
does not do so by itself. materials: only after that, sheet and tint of p6_barkset.TREES into the bark emats.
"""
import filecmp
import json
import os
import re
import shutil
import socket
import struct
import sys
import time

import p6_barkset

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REL = "Prefabs/Vegetation/Tree/GZ_Poplar"
FOLDER = os.path.join(ADDON, *REL.split("/"))


def rebuild(path):
    def text(t):
        return struct.pack('<i', len(t.encode())) + t.encode()
    call = json.dumps(dict(APIFunc='EMCP_WB_Resources', action='rebuild', path=path, buildRuntime=False))
    with socket.create_connection(('127.0.0.1', 5775), timeout=300) as s:
        s.sendall(struct.pack('<i', 1) + text('EnfusionMCP') + text('JsonRPC') + text(call))
        s.shutdown(socket.SHUT_WR)
        answer = b''
        while part := s.recv(65536):
            answer += part
    print('   rebuild:', answer[4:120])


def settled(path, since, wait):
    """True once the file is newer than since and has stopped growing."""
    end, last = time.time() + wait, -1
    while time.time() < end:
        if os.path.exists(path) and os.path.getmtime(path) >= since:
            size = os.path.getsize(path)
            if size == last and size:
                return True
            last = size
        time.sleep(1)
    return False


def textures(source):
    for name in sorted(f for f in os.listdir(source) if f.endswith('.tif')):
        target, built = os.path.join(FOLDER, name), os.path.join(FOLDER, name[:-4] + '.edds')
        assert os.path.exists(built + '.meta'), built
        same = os.path.exists(target) and filecmp.cmp(os.path.join(source, name), target, shallow=False)
        if same and os.path.exists(built) and os.path.getmtime(built) >= os.path.getmtime(target):
            print('unchanged', name)
            continue
        since = time.time() - 1
        # moved in whole: a file still being written when Workbench looks fails with 'Unable to save' and loses its .edds
        shutil.copyfile(os.path.join(source, name), os.path.join(source, name + '.new'))
        os.replace(os.path.join(source, name + '.new'), target)
        ok = settled(built, since, 30)
        for _ in range(3):
            if ok:
                break
            rebuild(REL + '/' + name)
            ok = settled(built, since, 60)
        print('ok' if ok else 'NO OUTPUT', name, flush=True)
        if not ok:
            sys.exit(1)


def materials():
    refs = {}
    for v in p6_barkset.VARIANTS.values():
        for kind in ('BCR', 'NMO'):
            rel = '%s/GZ_Poplar_%s_%s.edds' % (REL, v['file'], kind)
            assert os.path.exists(os.path.join(ADDON, rel)), rel
            refs[v['file'], kind] = re.search(r'Name "(\{\w+\}[^"]+)"', open(os.path.join(ADDON, rel + '.meta')).read()).group(1)
    for tree, (sheet, tint) in p6_barkset.TREES.items():
        path = '%s/Data/%s_Bark.emat' % (FOLDER, tree)
        old = open(path, encoding='utf-8', newline='').read()
        new = re.sub(r'(?m)^ Color .*\n', '', old.replace('\r\n', '\n'))
        for key, kind in (('BCRMap', 'BCR'), ('NTCMap', 'NMO')):
            new, n = re.subn(r'%s "[^"]*"' % key, '%s "%s"' % (key, refs[p6_barkset.VARIANTS[sheet]['file'], kind]), new)
            assert n == 1, path
        colour = ' '.join(('%.3f' % c).rstrip('0').rstrip('.') for c in tint)
        new = new.replace('trunk_base.emat" {\n', 'trunk_base.emat" {\n Color %s 1\n' % colour, 1)
        assert ' Color ' in new
        if new != old:
            open(path, 'w', encoding='utf-8', newline='').write(new)
            print('written', tree, sheet)


if sys.argv[2] == 'textures':
    textures(sys.argv[1])
else:
    materials()
