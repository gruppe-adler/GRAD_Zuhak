"""Triangles per LOD, read from built .xob files.  tris(path) -> [(switch factor, triangles, vertices, exact), ...]

Layout (XOB9, worked out 2026-11-30 / 2026-12-23): HEAD holds one LZO4 record per LOD (sections, 0, float switch factor, 0,
offset from the start of the file, packed, raw); a LOD's data is LZ4 in chunks of [u32 length][block]. A one-section LOD is two u16 index lists, then 32 bytes
per vertex, so the triangle count is the one for which the highest index fits the vertex count. With more sections: an estimate
(30.5 bytes per triangle, measured on the one-section cliffs).
"""
import re, struct, sys
import numpy as np


def _lz4(src, out):
    """One LZ4 block, appended to out (matches may reach into the blocks before it)."""
    i, n = 0, len(src)
    while i < n:
        t = src[i]; i += 1
        lit = t >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1; lit += b
                if b != 255: break
        out += src[i:i + lit]; i += lit
        if i >= n: break
        off = src[i] | src[i + 1] << 8; i += 2
        ml = (t & 15) + 4
        if ml == 19:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255: break
        s = len(out) - off
        if off >= ml:
            out += out[s:s + ml]
        else:
            p = bytes(out[s:]); out += (p * (ml // off + 1))[:ml]


def tris(path):
    d = open(path, "rb").read(); o, head = 12, None
    while o < len(d) - 8:
        tag, n = d[o:o + 4], struct.unpack(">I", d[o + 4:o + 8])[0]
        if tag == b"HEAD": head = d[o + 8:o + 8 + n]
        o += 8 + n
    res = []
    for m in re.finditer(b"LZO4", head):
        sec, _, _, _, off, packed, raw = struct.unpack("<7I", head[m.end():m.end() + 28]); factor = struct.unpack("<f", head[m.end() + 8:m.end() + 12])[0]
        src, p, out = d[off:off + packed], 0, bytearray()
        while p + 4 <= len(src) and len(out) < raw:
            ln = struct.unpack("<I", src[p:p + 4])[0] & 0x7fffffff; _lz4(src[p + 4:p + 4 + ln], out); p += 4 + ln
        found = None
        if len(out) == raw and sec == 1:
            a = np.frombuffer(bytes(out[:raw // 2 * 2]), "<u2"); top = np.maximum.accumulate(a[:raw // 12 * 3 + 3])
            for pad in range(0, 16, 2):
                T = np.arange(1, raw // 12); V = (raw - pad - 12 * T); ok = (V > 0) & (V % 32 == 0); T, V = T[ok], V[ok] // 32
                T, V = T[V <= 65536], V[V <= 65536]; hit = np.nonzero((top[3 * T - 1] == V - 1) & (a[0] < V))[0]
                if len(hit): found = (int(T[hit[-1]]), int(V[hit[-1]])); break
        res.append((round(factor, 4), *(found or (int(raw / 30.5), 0)), bool(found and sec == 1)))
    return res


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(f.split("/")[-1], tris(f))
