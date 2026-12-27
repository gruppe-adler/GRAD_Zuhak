"""GZ_PackedEarth_01, the trodden earth that takes the place of Dirt_03: smooth beaten soil (baseball_playground), crumbly spots (rocks_ground_08), faint drying cracks in patches (dry_ground_01). It shares the 40 m middle map of the hill soil. Same method and tools as gz_ground_hilldirt.py.
  python gz_ground_packed.py detail | view"""
import sys, gz_ground_hilldirt as h
h.MID = h.O; h.O = h.W + '/packed/Terrains/Common/Surfaces/Data/GZ_PackedEarth_'; h.os.makedirs(h.os.path.dirname(h.O), exist_ok=True); h.WANT = h.np.float32((0.262, 0.183, 0.119)); h.SCALE = 0.76; h.PIC = 'packed'


def detail():
    R = 4096; A = h.dusty(h.scan('baseball_playground', R, .3, 330, .4), 60, .3, .2); A[..., 3:5] *= 1.9; A, _ = h.mix(A, h.turn(A, (1500, 777)), h.noise(R, 3, 305), 3)
    B = h.dusty(h.scan('rocks_ground_08', R, .1, 330, .35), 40, .85, .9); B = h.turn(B, (400, 1900)); B[..., 3:5] *= .8; A, w = h.mix(A, B, h.noise(R, 7, 321, 3) - 1.0, 1.7); print('crumbly %.0f%%' % (w.mean() * 100))
    C = h.dusty(h.scan('dry_ground_01', R, .1, 330, .3), 36, .95, .6); C[..., :3] = 1 + (C[..., :3] - 1) * .5; C[..., 3:5] *= .55; C[..., 7] = 1 - .5 * (1 - C[..., 7]); C[..., 5] *= .5; C = h.turn(C, (2700, 350))
    A, w = h.mix(A, C, h.noise(R, 5, 344, 3) - .85, 2.2); print('cracked %.0f%%' % (w.mean() * 100)); h.even(A); h.save(A, R, '', h.SCALE, h.WANT, 1.15, .5, .94)


{'detail': detail, 'view': h.view}[sys.argv[1]]()
