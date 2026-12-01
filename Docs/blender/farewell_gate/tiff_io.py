"""Minimal, zero-distortion 8-bit RGB/RGBA Deflate TIFF writer + Blender raw pixel loader.

Bypasses Blender's view-transform render pipeline so sRGB BaseColor, linear Roughness,
DirectX Normal (R=X, G=1-Y), Metalness, and Ambient Occlusion are written bit-exact.
"""
import os, struct, zlib
import numpy as np
import bpy


def load_image_rgba(path, non_color=False):
    """Load an image via bpy into a top-to-bottom (H, W, 4) float32 array in [0, 1].
    Note: bpy.data.images stores pixels in linear space if colorspace is 'sRGB'!
    Setting colorspace to 'Non-Color' BEFORE reading pixels reads the exact raw 0..1 encoded file values!
    """
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    buf = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    # Flip vertically from Blender bottom-to-top to standard top-to-bottom image rows
    return buf.reshape(h, w, 4)[::-1].copy()


def save_tiff(path, arr_float01):
    """Write (H, W, 3) or (H, W, 4) float32 [0..1] top-to-bottom array as 8-bit Deflate TIFF."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = (np.clip(arr_float01, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    h, w, c = data.shape
    assert c in (3, 4), c

    # Compress in strips of 64 rows for fast Enfusion streaming & compatibility
    rows_per_strip = 64
    strips = []
    for r0 in range(0, h, rows_per_strip):
        chunk = data[r0:min(h, r0 + rows_per_strip)].tobytes()
        strips.append(zlib.compress(chunk, level=6))

    # Build classic little-endian TIFF:
    # [8-byte header] [strip data ...] [extra arrays ...] [IFD]
    out = bytearray(b"II\x2a\x00\x00\x00\x00\x00")
    strip_offsets = []
    strip_counts = []
    for s in strips:
        if len(out) & 1:
            out.append(0)
        strip_offsets.append(len(out))
        strip_counts.append(len(s))
        out.extend(s)

    def add_bytes(raw_bytes):
        if len(out) & 1:
            out.append(0)
        off = len(out)
        out.extend(raw_bytes)
        return off

    bps_off = add_bytes(struct.pack("<" + "H" * c, *([8] * c)))
    xres_off = add_bytes(struct.pack("<II", 72, 1))
    yres_off = add_bytes(struct.pack("<II", 72, 1))

    n_strips = len(strips)
    if n_strips == 1:
        so_type, so_cnt, so_val = 4, 1, strip_offsets[0]
        sc_type, sc_cnt, sc_val = 4, 1, strip_counts[0]
    else:
        so_type, so_cnt = 4, n_strips
        so_val = add_bytes(struct.pack("<" + "I" * n_strips, *strip_offsets))
        sc_type, sc_cnt = 4, n_strips
        sc_val = add_bytes(struct.pack("<" + "I" * n_strips, *strip_counts))

    # IFD entries sorted strictly by tag ascending (TIFF 6.0 spec requirement)
    entries = [
        (256, 4, 1, w),                  # ImageWidth
        (257, 4, 1, h),                  # ImageLength
        (258, 3, c, bps_off),            # BitsPerSample
        (259, 3, 1, 8),                  # Compression = 8 (Adobe Deflate)
        (262, 3, 1, 2),                  # PhotometricInterpretation = RGB
        (273, so_type, so_cnt, so_val),  # StripOffsets
        (277, 3, 1, c),                  # SamplesPerPixel
        (278, 4, 1, rows_per_strip),     # RowsPerStrip
        (279, sc_type, sc_cnt, sc_val),  # StripByteCounts
        (282, 5, 1, xres_off),           # XResolution
        (283, 5, 1, yres_off),           # YResolution
        (284, 3, 1, 1),                  # PlanarConfiguration = Chunky
        (296, 3, 1, 2),                  # ResolutionUnit = Inch
    ]
    if c == 4:
        entries.append((338, 3, 1, 2))   # ExtraSamples = 2 (Unassociated Alpha, required for Roughness/AO in alpha!)

    entries.sort(key=lambda t: t[0])
    if len(out) & 1:
        out.append(0)
    ifd_off = len(out)
    struct.pack_into("<I", out, 4, ifd_off)
    out.extend(struct.pack("<H", len(entries)))
    for tag, typ, cnt, val in entries:
        out.extend(struct.pack("<HHII", tag, typ, cnt, val))
    out.extend(struct.pack("<I", 0))

    with open(path, "wb") as f:
        f.write(out)
    print(f"Saved TIFF {os.path.basename(path)} ({w}x{h}x{c}, {len(out)//1024} KB)")
