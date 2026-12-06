"""Decode Arma Reforger vanilla .edds textures (COPY and LZ4 mips) into standard single-mip DDS DX10 files.

Outputs into a scratch directory outside the addon so Shashpul never gets polluted with extra textures.
Can be imported from coalmine_preview.py or run standalone with Blender Python:
  "C:/Program Files/Blender Foundation/Blender 4.5/4.5/python/bin/python.exe" vanilla_edds.py
"""
import glob
import os
import struct
import zlib

PAK_DIR = r"C:\SteamLibrary\steamapps\common\Arma Reforger\addons\data"
DEFAULT_CACHE = r"C:\Users\nomisum\.gemini\antigravity\brain\fb4bdd65-9276-4b03-9ddd-11414453bf29\scratch\vanilla_pbr"

REQUIRED_EDDS = {
    "ST_Concrete_Wood_01_BCR": "Assets/_SharedData/Concrete/ST_Concrete_Wood_01_BCR.edds",
    "ST_Concrete_Wood_01_NMO": "Assets/_SharedData/Concrete/ST_Concrete_Wood_01_NMO.edds",
    "ST_Concrete_Blocks_02_BCR": "Assets/_SharedData/Concrete/ST_Concrete_Blocks_02_BCR.edds",
    "ST_concrete_blocks_bare_NMO": "Assets/_SharedData/Concrete/ST_concrete_blocks_bare_NMO.edds",
    "ST_Concrete_Wall_01_BCR": "Assets/_SharedData/Concrete/ST_Concrete_Wall_01_BCR.edds",
    "ST_Concrete_Bare_01_BCR": "Assets/_SharedData/Concrete/ST_Concrete_Bare_01_BCR.edds",
    "ST_Metal_Rust_Coarse01_1m_BCR": "Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_BCR.edds",
    "ST_Metal_Rust_Coarse01_1m_NMO": "Assets/_SharedData/Metal/ST_Metal_Rust_Coarse01_1m_NMO.edds",
    "ST_Metal_Rust_Rough01_1m_BCR": "Assets/_SharedData/Metal/ST_Metal_Rust_Rough01_1m_BCR.edds",
    "ST_Metal_Rust_Rough01_1m_NMO": "Assets/_SharedData/Metal/ST_Metal_Rust_Rough01_1m_NMO.edds",
    "ST_Metal_Worn_01_BCR": "Assets/_SharedData/Metal/ST_Metal_Worn_01_BCR.edds",
    "ST_MetalBare_01_NMO": "Assets/_SharedData/Metal/ST_MetalBare_01_NMO.edds",
    "ST_Metal_Peel_01_BCR": "Assets/_SharedData/Metal/ST_Metal_Peel_01_BCR.edds",
    "ST_Metal_Peel_01_NMO": "Assets/_SharedData/Metal/ST_Metal_Peel_01_NMO.edds",
    "ST_WoodPlain_Rough_01_BCR": "Assets/_SharedData/Wood/ST_WoodPlain_Rough_01_BCR.edds",
    "ST_WoodPlain_Rough_01_NMO": "Assets/_SharedData/Wood/ST_WoodPlain_Rough_01_NMO.edds",
    "Debris_Coal_02_BCR": "Terrains/Common/Surfaces/Data/Debris_Coal_02_BCR.edds",
    "Debris_Coal_02_NHO": "Terrains/Common/Surfaces/Data/Debris_Coal_02_NHO.edds",
    "Debris_Rock_01_BCR": "Terrains/Common/Surfaces/Data/Debris_Rock_01_BCR.edds",
    "Debris_Rock_01_NHO": "Terrains/Common/Surfaces/Data/Debris_Rock_01_NHO.edds",
    "Dirt_01_BCR": "Terrains/Common/Surfaces/Data/Dirt_01_BCR.edds",
    "Dirt_01_NHO": "Terrains/Common/Surfaces/Data/Dirt_01_NHO.edds",
    "ST_Mud_01_BCR": "Assets/_SharedData/Dirt/ST_Mud_01_BCR.edds",
    "ST_Mud_01_NMO": "Assets/_SharedData/Dirt/ST_Mud_01_NMO.edds",
    "ST_Dirt_Sand_BCR": "Assets/_SharedData/Dirt/ST_Dirt_Sand_BCR.edds",
    "ST_Dirt_Sand_NMO": "Assets/_SharedData/Dirt/ST_Dirt_Sand_NMO.edds",
    "ST_Soil_01_1m_BCR": "Assets/_SharedData/Soil/ST_Soil_01_1m_BCR.edds",
    "ST_Soil_01_1m_NMO": "Assets/_SharedData/Soil/ST_Soil_01_1m_NMO.edds",
    "Granite_08_BCR": "Assets/Rocks/Granite/Data/Granite_08_BCR.edds",
    "Granite_08_NMO": "Assets/Rocks/Granite/Data/Granite_08_NMO.edds",
    "ST_Dirt_09_Mask1": "Assets/_SharedData/DetailMask/ST_Dirt_09_Mask1.edds",
    "ST_Leaks_02_Mask1": "Assets/_SharedData/DetailMask/ST_Leaks_02_Mask1.edds",
    "ST_Paint_peeling_03_Mask1": "Assets/_SharedData/DetailMask/ST_Paint_peeling_03_Mask1.edds",
    "ST_Scratches_02_MASK1": "Assets/_SharedData/DetailMask/ST_Scratches_02_MASK1.edds",
    "ST_Noise_01_Mask1": "Assets/_SharedData/DetailMask/ST_Noise_01_Mask1.edds",
    "ST_Concrete_03_Mask1": "Assets/_SharedData/DetailMask/ST_Concrete_03_Mask1.edds",
}


def lz4_decompress_block(src, expected_size=None, out=None):
    """Pure-Python LZ4 raw block decompressor (handles Enfusion EDDS LZ4 mip payloads)."""
    if out is None:
        out = bytearray()
    start_len = len(out)
    i = 0
    n = len(src)
    while i < n:
        token = src[i]
        i += 1
        lit_len = token >> 4
        if lit_len == 15:
            while i < n:
                b = src[i]
                i += 1
                lit_len += b
                if b != 255:
                    break
        out.extend(src[i : i + lit_len])
        i += lit_len
        if i >= n:
            break
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset == 0:
            raise ValueError("Invalid LZ4 zero offset")
        match_len = (token & 0x0F) + 4
        if (token & 0x0F) == 15:
            while i < n:
                b = src[i]
                i += 1
                match_len += b
                if b != 255:
                    break
        for _ in range(match_len):
            out.append(out[-offset])
    if expected_size is not None and (len(out) - start_len) != expected_size:
        raise ValueError(f"LZ4 decoded size {len(out) - start_len} != expected {expected_size}")
    return out


def decode_edds_top_mip(edds_bytes):
    """Extract top mip from Enfusion EDDS (DDS DX10 + COPY/LZ4 mip table) into standard 1-mip DDS."""
    if edds_bytes[:4] != b"DDS ":
        raise ValueError("Not a DDS/EDDS stream")
    has_dx10 = edds_bytes[84:88] == b"DX10"
    hdr_len = 148 if has_dx10 else 128
    hdr = bytearray(edds_bytes[:hdr_len])
    h, w = struct.unpack("<II", hdr[12:20])
    mips = max(1, struct.unpack("<I", hdr[28:32])[0])
    dxgi = struct.unpack("<I", hdr[128:132])[0] if has_dx10 else 0

    pos = hdr_len
    table = []
    for _ in range(mips):
        tag = edds_bytes[pos : pos + 4]
        sz = struct.unpack("<I", edds_bytes[pos + 4 : pos + 8])[0]
        table.append((tag, sz))
        pos += 8

    # Enfusion stores mips from smallest -> largest; grab the last (largest) mip
    for idx, (tag, sz) in enumerate(table):
        chunk = edds_bytes[pos : pos + sz]
        pos += sz
        if idx == len(table) - 1:
            if tag == b"COPY":
                top_bytes = chunk
            elif tag == b"LZ4 ":
                bpp = 16 if dxgi in (98, 99, 97) else 8  # BC7=98/99 (16B/4x4), BC4=80/81 (8B/4x4)
                expected = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * bpp
                # Enfusion LZ4 mip starts with uint32 uncompressed_size followed by (uint32 comp_blk_sz, blk_bytes)...
                if len(chunk) >= 8 and struct.unpack("<I", chunk[:4])[0] == expected:
                    out_buf = bytearray()
                    p2 = 4
                    while p2 + 4 <= len(chunk) and len(out_buf) < expected:
                        raw_hdr = struct.unpack("<I", chunk[p2 : p2 + 4])[0]
                        is_last = bool(raw_hdr & 0x80000000)
                        blk_sz = raw_hdr & 0x7FFFFFFF
                        p2 += 4
                        if blk_sz == 0 or p2 + blk_sz > len(chunk):
                            break
                        lz4_decompress_block(chunk[p2 : p2 + blk_sz], out=out_buf)
                        p2 += blk_sz
                        if is_last:
                            break
                    if len(out_buf) == expected:
                        top_bytes = bytes(out_buf)
                    else:
                        top_bytes = bytes(lz4_decompress_block(chunk[4:], expected))
                else:
                    top_bytes = bytes(lz4_decompress_block(chunk, expected))
            else:
                raise RuntimeError(f"Unsupported EDDS mip tag: {tag!r}")

    hdr[28:32] = struct.pack("<I", 1)  # single mip
    return bytes(hdr) + top_bytes, w, h


def ensure_vanilla_cache(cache_dir=DEFAULT_CACHE):
    """Extract all REQUIRED_EDDS into cache_dir as .dds files (cached on disk)."""
    os.makedirs(cache_dir, exist_ok=True)
    out_paths = {k: os.path.join(cache_dir, f"{k}.dds") for k in REQUIRED_EDDS}
    missing = {path: key for key, path in REQUIRED_EDDS.items() if not os.path.exists(out_paths[key])}
    if not missing:
        return out_paths

    for pak in sorted(glob.glob(os.path.join(PAK_DIR, "data*.pak"))):
        if not missing:
            break
        with open(pak, "rb") as f:
            f.seek(12)
            file_off = None
            while True:
                hh = f.read(8)
                if len(hh) < 8:
                    break
                tag = hh[:4]
                sz = struct.unpack(">I", hh[4:8])[0]
                if tag == b"FILE":
                    file_off = f.tell()
                    break
                f.seek(sz, 1)
            if file_off is None:
                continue
            f.seek(file_off)
            hits = []

            def walk(pre):
                t = f.read(1)[0]
                nlen = f.read(1)[0]
                name = f.read(nlen).decode("ascii", "ignore") if nlen else ""
                full = f"{pre}/{name}" if pre else name
                if t == 0:
                    for _ in range(struct.unpack("<I", f.read(4))[0]):
                        walk(full)
                else:
                    off, clen, dlen = struct.unpack("<III", f.read(12))
                    f.read(12)
                    if full in missing:
                        hits.append((missing[full], full, off, clen, dlen))

            walk("")
            for key, full, off, clen, dlen in hits:
                f.seek(off)
                raw = f.read(clen)
                ed = zlib.decompress(raw) if clen != dlen else raw
                dds_bytes, w, h = decode_edds_top_mip(ed)
                with open(out_paths[key], "wb") as out_f:
                    out_f.write(dds_bytes)
                missing.pop(full, None)
                print(f"DECODED {key}: {w}x{h} -> {out_paths[key]}", flush=True)

    if missing:
        raise RuntimeError(f"Failed to locate vanilla EDDS textures: {missing}")
    return out_paths


if __name__ == "__main__":
    paths = ensure_vanilla_cache()
    print(f"ALL {len(paths)} vanilla DDS textures ready in {DEFAULT_CACHE}")
