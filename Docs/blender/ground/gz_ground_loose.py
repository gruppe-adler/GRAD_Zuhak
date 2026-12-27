"""GZ_LooseEarth_01, the loose crumbly earth that takes the place of Dirt_01: small clods (dry_mud_field_001) and dry soil with a few pebbles (dry_ground_rocks). A plain dirt that sits between hill soil and packed earth in tone. It shares the 40 m middle map of the gravel. Same method and tools as gz_ground_hilldirt.py.
  python gz_ground_loose.py detail | view          scans in 4K as <staging>/scans/<name>_4k"""
import sys, gz_ground_hilldirt as h
h.MID = h.W + '/gravel/Terrains/Common/Surfaces/Data/GZ_GravelDirt_'; h.O = h.W + '/loose/Terrains/Common/Surfaces/Data/GZ_LooseEarth_'; h.os.makedirs(h.os.path.dirname(h.O), exist_ok=True); h.WANT = h.np.float32((0.262, 0.180, 0.115)); h.SCALE = 0.76; h.PIC = 'loose'


def detail():
    R = 4096; A = h.dusty(h.scan('dry_mud_field_001_4k', R, .1, 330, .3), 40, .8, .6); A, _ = h.mix(A, h.turn(A, (1210, 2650)), h.noise(R, 3, 405), 3)
    B = h.dusty(h.scan('dry_ground_rocks_4k', R, .1, 330, .25), 24, .97, .95); B = h.turn(B, (3000, 900)); A, w = h.mix(A, B, h.noise(R, 5, 421, 3) - .2, 1.8); print('pebbly %.0f%%' % (w.mean() * 100)); h.even(A); h.save(A, R, '', h.SCALE, h.WANT, 1.15, .5, .94)


{'detail': detail, 'view': h.view}[sys.argv[1]]()
