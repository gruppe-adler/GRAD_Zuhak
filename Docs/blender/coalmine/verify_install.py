"""Independent integrity verifier for the 9-piece Bauform-A Coal Mine Expansion MVP Pack."""
import glob
import json
import os
import re
import struct

ADDON = r"C:\Users\nomisum\Documents\My Games\ArmaReforgerWorkbench\addons\Shashpul"
PAK_DIR = r"C:\SteamLibrary\steamapps\common\Arma Reforger\addons\data"
ASSETS_DIR = os.path.join(ADDON, "Assets", "Structures", "Industrial", "CoalMineShaft_01")
DATA_DIR = os.path.join(ASSETS_DIR, "Data")
MANIFEST = os.path.join(ADDON, "Docs", "blender", "coalmine", "staging", "coalmine_manifest.json")

VANILLA_FILES_REQUIRED = set()


def list_pak_files():
    paths = set()
    for pak in sorted(glob.glob(os.path.join(PAK_DIR, "data*.pak"))):
        with open(pak, "rb") as f:
            f.seek(12)
            file_off = None
            while True:
                hh = f.read(8)
                if len(hh) < 8:
                    break
                tag, sz = hh[:4], struct.unpack(">I", hh[4:8])[0]
                if tag == b"FILE":
                    file_off = f.tell()
                    break
                f.seek(sz, 1)
            if file_off is None:
                continue
            f.seek(file_off)

            def walk(pre):
                t = f.read(1)[0]
                nlen = f.read(1)[0]
                name = f.read(nlen).decode("ascii", "ignore") if nlen else ""
                full = f"{pre}/{name}" if pre else name
                if t == 0:
                    for _ in range(struct.unpack("<I", f.read(4))[0]):
                        walk(full)
                else:
                    f.read(24)
                    paths.add(full)

            walk("")
    return paths


def main():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    assert len(manifest) == 9, f"Expected 9 pieces in manifest, got {len(manifest)}"

    # 1. Zero stale v1 files
    stale = [
        os.path.join(ASSETS_DIR, "CoalMine_ShaftStation_01.fbx"),
        os.path.join(ASSETS_DIR, "CoalMine_ShaftStation_01.txo"),
        os.path.join(ASSETS_DIR, "CoalMine_ShaftStation_01.xob"),
        os.path.join(ASSETS_DIR, "CoalMine_ShaftStation_01.xob.meta"),
        os.path.join(DATA_DIR, "TT_Earth.emat"),
        os.path.join(DATA_DIR, "TT_Earth.emat.meta"),
        os.path.join(ADDON, "Prefabs", "Tunnels", "Entries", "Entry_CoalMine_ShaftStation.et"),
        os.path.join(ADDON, "Prefabs", "Tunnels", "Entries", "Entry_CoalMine_ShaftStation.et.meta"),
    ]
    for s in stale:
        assert not os.path.exists(s), f"Stale v1 file exists: {s}"
    for fn in os.listdir(DATA_DIR):
        if fn.startswith("CM_") and not fn.startswith("CM_SumpWater."):
            raise AssertionError(f"Stale v1 single-layer material file exists: {fn}")

    # 2. Shashpul local meta map
    local_res = {}
    for root_rel in [
        "Assets/Structures/Industrial/CoalMineShaft_01",
        "Assets/Tunnels/TT",
        "Prefabs/Tunnels/Entries",
        "Prefabs/Structures/Industrial/CoalMineShaft_01",
    ]:
        full = os.path.join(ADDON, *root_rel.split("/"))
        for dirpath, _, fns in os.walk(full):
            for fn in fns:
                if fn.endswith(".meta"):
                    txt = open(os.path.join(dirpath, fn), encoding="utf-8", errors="ignore").read()
                    m = re.search(r'Name "(\{[0-9A-F]{16}\}([^"]+))"', txt)
                    if m:
                        local_res[m.group(1)] = os.path.join(dirpath, fn)

    checked_files = []
    # 3. 9 FBX + .xob.meta + 18 TIF + .edds.meta
    for item in manifest:
        name = item["name"]
        for p in (
            os.path.join(ASSETS_DIR, f"{name}.fbx"),
            os.path.join(ASSETS_DIR, f"{name}.xob.meta"),
            os.path.join(DATA_DIR, f"{name}_MCR.tif"),
            os.path.join(DATA_DIR, f"{name}_MCR.edds.meta"),
            os.path.join(DATA_DIR, f"{name}_GLOBAL_MASK.tif"),
            os.path.join(DATA_DIR, f"{name}_GLOBAL_MASK.edds.meta"),
        ):
            assert os.path.isfile(p) and os.path.getsize(p) > 0, f"Missing/empty: {p}"
        checked_files.extend([
            os.path.join(ASSETS_DIR, f"{name}.xob.meta"),
            os.path.join(DATA_DIR, f"{name}_MCR.edds.meta"),
            os.path.join(DATA_DIR, f"{name}_GLOBAL_MASK.edds.meta"),
        ])

    # 4. All .emat + .emat.meta
    expected_emats = 1 + sum(len([m for m in it["materials"] if m not in ("TT_Earth", "CM_SumpWater")]) for it in manifest)
    emats = [os.path.join(DATA_DIR, fn) for fn in os.listdir(DATA_DIR) if fn.endswith(".emat")]
    assert len(emats) == expected_emats, f"Expected {expected_emats} .emat files, got {len(emats)}"
    mine_cage_item = next(it for it in manifest if it["name"] == "Mine_Cage_01")
    assert mine_cage_item["materials"] == ["CM_MetalRust", "CM_MetalRail"], f"Unexpected Mine_Cage_01 mats: {mine_cage_item['materials']}"
    for ep in emats:
        assert os.path.isfile(ep + ".meta"), f"Missing emat meta: {ep}.meta"
        txt = open(ep, encoding="utf-8").read()
        if os.path.basename(ep) != "CM_SumpWater.emat":
            assert "MatPBRMulti {" in txt, f"Not MatPBRMulti: {ep}"
            assert 'UVSrcGlobalMaps "UV set 2"' in txt, f"Missing UV2 in {ep}"
            assert "GlobalMCRMap " in txt and "MaskMap " in txt, f"Missing MCR/Mask in {ep}"
            assert "Enabled_2 1" in txt, f"Missing Enabled_2 1 in {ep}"
            assert "DisableInteriorProbes" not in txt, f"DisableInteriorProbes in {ep}"
        checked_files.append(ep)

    # 5. All 9 prefabs + .et.meta
    prefabs = [
        (os.path.join(ADDON, "Prefabs", "Tunnels", "Entries", f), True)
        for f in (
            "Entry_CoalMine_ShaftBottom.et",
            "Entry_CoalMine_ShaftMidLanding.et",
            "Entry_CoalMine_Adapter.et",
        )
    ] + [
        (os.path.join(ADDON, "Prefabs", "Structures", "Industrial", "CoalMineShaft_01", f), False)
        for f in (
            "CoalMineShaft_USSR_01_BlindShaftTop.et",
            "CoalMineShaft_USSR_01_ShaftTube_4m.et",
            "Mine_Cage_01.et",
            "CoalMineShaft_USSR_01_curve30.et",
            "CoalMineShaft_USSR_01_switch.et",
            "CoalMineShaft_USSR_01_airlock.et",
        )
    ]
    for pf, is_ent in prefabs:
        assert os.path.isfile(pf) and os.path.isfile(pf + ".meta"), f"Missing prefab/meta: {pf}"
        txt = open(pf, encoding="utf-8").read()
        if is_ent:
            assert "UndergroundStructure 1" in txt, f"Missing UndergroundStructure in {pf}"
            assert "GZ_TunnelExposureComponent" in txt, f"Missing Exposure in {pf}"
            assert "m_bEntrance 1" in txt, f"Missing m_bEntrance in {pf}"
            assert "LVReflectionBrightness -16" in txt and "LVDiffuseBrightness -16" in txt, f"Missing -16 probe in {pf}"
        checked_files.append(pf)

    # 6. Resolve every {GUID}Path reference against Shashpul .meta OR real vanilla data*.pak paths
    pak_paths = list_pak_files()
    unresolved = []
    ref_count = 0
    for fp in checked_files:
        txt = open(fp, encoding="utf-8").read()
        for m in re.finditer(r"(\{[0-9A-F]{16}\})([A-Za-z0-9_./-]+)", txt):
            guid_part, path_part = m.group(1), m.group(2)
            full = guid_part + path_part
            if not path_part.startswith(("Assets/", "Prefabs/", "Common/", "Sounds/", "Configs/", "Terrains/")):
                continue
            ref_count += 1
            if full in local_res:
                continue
            # Config resource types, Core probes, .gamemat, .acp, vanilla .edds, vanilla ladder .et
            if path_part.startswith("Configs/"):
                continue
            if path_part in pak_paths:
                continue
            unresolved.append((fp, full))

    assert not unresolved, f"Unresolved refs: {unresolved}"
    print(
        f"VERIFIED OK: 9 FBX/.xob.meta, 18 TIF/.edds.meta, {len(emats)} .emat/.emat.meta, "
        f"{len(prefabs)} .et/.et.meta, {ref_count} GUID+path refs checked against Shashpul & vanilla data*.pak."
    )


if __name__ == "__main__":
    main()
