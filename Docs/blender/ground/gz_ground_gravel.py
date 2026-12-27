"""GZ_GravelDirt_01, the pale gravelly ground that takes the place of DirtTakistan_Dark: fine grit (gravel_ground_01) with stonier patches (rocks_ground_09), and its own 57 m middle map from the two aerial scans, pieced together differently from the hill soil. Same method and tools as gz_ground_hilldirt.py.
  python gz_ground_gravel.py detail | middle | view"""
import sys, numpy as np, gz_ground_hilldirt as h
h.O = h.W + '/gravel/Terrains/Common/Surfaces/Data/GZ_GravelDirt_'; h.os.makedirs(h.os.path.dirname(h.O), exist_ok=True); h.WANT = np.float32((0.262, 0.196, 0.140)); h.SCALE = 0.76; h.PIC = 'graveldirt'


def detail():
    R = 4096; A = h.dusty(h.scan('gravel_ground_01', R, .1, 330, .3), 30, .7, .35); A, _ = h.mix(A, h.turn(A, (930, 2011)), h.noise(R, 3, 105), 3)
    B = h.dusty(h.scan('rocks_ground_09', R, .1, 330, .4), 40, .85, .75); B = h.turn(B, (2222, 1444)); A, w = h.mix(A, B, h.noise(R, 11, 121, 3) - .5, 1.6); print('stony share %.0f%%' % (w.mean() * 100)); h.even(A); h.save(A, R, '', h.SCALE, h.WANT, 1.2, .5, .94)


def middle():
    h.middle(77)


{'detail': detail, 'middle': middle, 'view': h.view}[sys.argv[1]]()
