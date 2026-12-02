#!/usr/bin/env bash
# Bring the finished gate (staging folders) into Workbench in the order that avoids white materials and file collisions:
#   texture metas -> new textures -> wait for .edds -> materials/model settings/prefab -> model -> wait for .xob.
cd "$(dirname "$0")" || exit 1
PREFAB="../../../Prefabs/Structures/FarewellGate_01"
CASTLE="../red_city_castle"
export REL="Prefabs/Structures/FarewellGate_01"
for f in _scratch/tex_out/FarewellGate_01_Plaques_BCR.tif _scratch/tex_out/FarewellGate_01_Brick_MASK.tif _scratch/export/FarewellGate_01.fbx _scratch/export/Windows/Win_FarewellGate_01.fbx; do
    [ -f "$f" ] || { echo "MISSING staged file $f"; exit 1; }
done
echo "1/6 texture meta files"; python write_wb.py textures || exit 1
echo "2/6 copying the textures that changed (the 8K plaque sheet only when it differs)"; for f in _scratch/tex_out/*.tif; do cmp -s "$f" "$PREFAB/$(basename "$f")" || cp "$f" "$PREFAB/" || exit 1; done
echo "3/6 waiting for the textures to be built"; (cd "$CASTLE" && STAGES=tif python rebuild_missing.py) || exit 1
echo "4/6 materials, model settings, prefab"; python write_wb.py materials || exit 1
echo "5/6 copying the model and the window models"; mkdir -p "$PREFAB/Windows" && cp _scratch/export/Windows/*.fbx "$PREFAB/Windows/" && cp _scratch/export/FarewellGate_01.fbx "$PREFAB/" || exit 1
echo "6/6 waiting for the model to be built"; (cd "$CASTLE" && STAGES=fbx python rebuild_missing.py) || exit 1
echo "done $(date +%H:%M:%S)"
