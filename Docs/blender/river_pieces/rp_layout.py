"""Stones and effects that belong to the river pieces as children of their prefabs. Blender axes, z = 0 is the water.
stone: (model, x, y, height of its top, longest side, yaw, pitch, roll)"""
import random
# model -> size at scale 1 (longest side, height), prefab in the grey sandstone the river stones have
STONES = {'Slab': (0.150, 0.031, '{A7ABE1C29E1A8EF4}Prefabs/Rocks/Debris/Rock_Debris_DesertSlab_SandstoneGrey.et', 'Rock_Debris_DesertSlab'), 'Stone': (0.150, 0.060, '{74E69A5D0DD27A65}Prefabs/Rocks/Debris/Rock_Debris_DesertStone_SandstoneGrey.et', 'Rock_Debris_DesertStone'),
          'Chunk': (0.150, 0.093, '{8F2C6EC8CC4169A3}Prefabs/Rocks/Debris/Rock_Debris_WeatheredStoneChunk_SandstoneGrey.et', 'Rock_Debris_WeatheredStoneChunk'), 'Boulder': (0.150, 0.096, '{F3AED0B6C7AC1491}Prefabs/Rocks/Debris/Rock_Debris_WeatheredSandstoneBoulder_SandstoneGrey.et', 'Rock_Debris_WeatheredSandstoneBoulder')}
GENTLE = '{6A4B3789F1C2B831}Prefabs/Particles/Water/GZ_Rapids_Gentle.et'      # its +Z is downstream


def heap(r, n, x, y, top, size, models=('Chunk', 'Boulder', 'Stone')):
    return [(r.choice(models), r.uniform(*x), r.uniform(*y), r.uniform(*top), r.uniform(*size), r.uniform(0, 360), r.uniform(-14, 14), r.uniform(-14, 14)) for _ in range(n)]


def steps(seed, n, bend):
    """stepping stones: a stride of about 0.7 m, tops a hand above the water, never two alike"""
    r = random.Random(seed); o = []; y = -(n - 1) * 0.35
    for i in range(n):
        t = i / (n - 1) * 2 - 1; m = ('Chunk', 'Boulder')[(i + seed) % 2] if r.random() < 0.8 else 'Chunk'; o.append((m, bend * (1 - t * t) + r.uniform(-.07, .07), y, r.uniform(0.07, 0.15), r.uniform(0.72, 0.95), r.uniform(0, 360), r.uniform(-3, 3), r.uniform(-3, 3))); y += r.uniform(0.66, 0.74)
        if r.random() < 0.4: o.append(('Stone', o[-1][1] - 0.62 * r.choice((-1, 1)), o[-1][2] + r.uniform(-.2, .2), r.uniform(-0.12, 0.02), r.uniform(0.3, 0.5), r.uniform(0, 360), r.uniform(-9, 9), r.uniform(-9, 9)))
    return o


def pieces():
    r = random.Random(41); P = {'GZ_PoleBridge_01': dict(), 'GZ_PoleBridge_02': dict(), 'GZ_MillFlume_4m': dict()}
    P['GZ_BrushDam_01'] = dict(stones=heap(r, 9, (-1.7, 1.7), (-1.25, -0.8), (-0.30, 0.02), (0.4, 0.75)) + heap(r, 9, (-1.6, 1.6), (-0.62, -0.32), (0.10, 0.30), (0.28, 0.5)) + heap(r, 9, (-1.7, 1.7), (0.16, 0.42), (-0.25, 0.10), (0.32, 0.6)))      # the middle row weighs the brushwood down
    P['GZ_LogSill_01'] = dict(stones=heap(r, 16, (-3.1, 3.1), (-0.60, -0.34), (-0.12, 0.06), (0.4, 0.75)) + heap(r, 14, (-3.0, 3.0), (0.62, 0.95), (-0.12, 0.13), (0.45, 0.85)) + heap(r, 9, (-3.0, 3.0), (1.0, 1.9), (-0.25, 0.10), (0.35, 0.8)) + heap(r, 6, (-3.6, -2.9), (-0.6, 0.9), (0.15, 0.42), (0.6, 1.1)) + heap(r, 6, (2.9, 3.6), (-0.6, 0.9), (0.15, 0.42), (0.6, 1.1)), effects=[(GENTLE, x, 0.45, 0.0) for x in (-1.9, 0.0, 1.9)])
    P['GZ_SteppingStones_01'] = dict(stones=steps(5, 6, 0.15)); P['GZ_SteppingStones_02'] = dict(stones=steps(8, 11, 0.45)); return P
