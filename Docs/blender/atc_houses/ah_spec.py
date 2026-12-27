"""What each terrain-core house is made of. Colours are the wanted mean colour of a layer in sRGB 0..255 (ah_write.py works out the factor), sizes are metres for one repeat of the scan."""
import numpy as np
S, SH = 'Prefabs/Structures/', 'Assets/_SharedData/'
# layer: files without ending (a third entry = the files its normal map comes from), or '{guid}path' for one of the game's scans, and its measured linear mean
LAYER = dict(
    CLAY=(S + 'AfghanHouses/_Layers/HouseLayer_ClayEven', (0.450, 0.345, 0.245)), CRACK=(S + 'AfghanHouses/_Layers/HouseLayer_ClayEven', (0.450, 0.345, 0.245), S + 'AfghanHouses/_Layers/HouseLayer_ClayCracked'),          # ah_even.py: 4 m without a repeat one can see; CRACK = the same clay with drying cracks in patches, as relief
    MUDBRICK=(S + 'AfghanHouses/_Layers/HouseLayer_MudCourses', (0.400, 0.285, 0.180)), FIRED=(S + 'AfghanHouses/_Layers/HouseLayer_FiredBrickPale', (0.440, 0.300, 0.185)),          # sun-dried brick with worn mud joints, courses 11 cm; pale fired brick, 23 cm long, in earthy mortar
    BROKEN=(S + 'DirtWall_01/_Layers/DirtWallLayer_Broken', (0.352, 0.247, 0.151)), RUBBLE=(S + 'AfghanHouses/_Layers/HouseLayer_RubbleStone', (0.235, 0.192, 0.148)), DSTONE=(S + 'DirtWall_01/_Layers/DirtWallLayer_Stone', (0.280, 0.237, 0.186)),
    OLD=(S + 'AfghanHouses/_Layers/HouseLayer_PlasterPale', (0.520, 0.440, 0.350), S + 'AfghanHouses/_Layers/HouseLayer_PlasterWorn'), CONW=(S + 'AfghanHouses/_Layers/HouseLayer_ConcreteWorn', (0.390, 0.385, 0.376)), LIME=(S + 'AfghanHouses/_Layers/HouseLayer_PlasterPale', (0.520, 0.440, 0.350), S + 'AfghanHouses/_Layers/HouseLayer_PlasterWorn'), LIMER=(S + 'Mosque_01/_Layers/MosqueV5Layer_Plaster', (0.481, 0.383, 0.249)), TRIM=(S + 'Mosque_01/_Layers/MosqueV5Layer_Trim', (0.423, 0.360, 0.284)), LTRIM=(S + 'Mosque_01/_Layers/MosqueV5Layer_Joint', (0.616, 0.575, 0.505), S + 'Mosque_01/_Layers/MosqueV5Layer_Trim'), PALE=(S + 'Mosque_01/_Layers/MosqueV5Layer_Joint', (0.616, 0.575, 0.505)),
    CONC=(S + 'Mosque_01/_Layers/MosqueV5Layer_Concrete', (0.339, 0.298, 0.243)), CONCD=(S + 'Mosque_01/_Layers/MosqueV5Layer_ConcreteDark', (0.199, 0.170, 0.131), S + 'Mosque_01/_Layers/MosqueV5Layer_Concrete'), SAND=('Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandCream', (0.932, 0.826, 0.691), 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand'))
GROW = dict(LIME=2.2, OLD=2.2, CONW=2.2, CLAY=2.2, CRACK=2.2)          # layers whose file covers more than the usual 1.8 m (this one 4 m): sizes below stay as if it were an ordinary one
GPIC = dict(                                                   # the game's photo scans: BCR, NMO, linear mean
    BRICK=('7F64F91EB998BF3B', '47BC428C60EFEDA5', 'Brick/ST_Bricks_03', (0.410, 0.322, 0.243)), BLOCKS=('79974F1B5ED11436', '414FF48987A646A8', 'Brick/ST_Bricks_Large_01', (0.413, 0.279, 0.213)), WALLST=('D73CA0CEAFFD646B', 'EFE41B5C768A36F5', 'Stone/ST_Stonewall_04', (0.361, 0.326, 0.275)),
    WROUGH=('12F7DB7333E60620', '6E8CE1807D694599', 'Wood/ST_WoodPlain_Rough_01', (0.528, 0.528, 0.528)), WMID=('1AA12E733F4CD6D9', '227995E1E63B8447', 'Wood/ST_WoodPlain_Mid_01', (0.685, 0.685, 0.685)), WPLANK=('42D93EA9992BB127', '7A01853B405CE3B9', 'Wood/ST_WoodPlanks_02', (0.363, 0.304, 0.244)), WFLOOR=('1DADF5196CDE6B12', '25754E8BB5A9398C', 'Wood/ST_WoodPlanks_Floor_01', (0.404, 0.404, 0.404)),
    ROOFC=('310F476EC7BA790E', '543B8FCED4B5AB77', 'Roof/ST_Roof_Clean_01', (0.171, 0.170, 0.165)), ROOFR=('2C131579BBDE7BAE', '543B8FCED4B5AB77', 'Roof/ST_Roof_Rust_01', (0.188, 0.142, 0.113)), RUST=('C5EEAF752073C75C', 'FD3614E7F90495C2', 'Metal/ST_Metal_Rust_Coarse01_1m', (0.223, 0.156, 0.124)),
    CBARE=('1624A684A875CD76', None, 'Concrete/ST_Concrete_Bare_01', (0.400, 0.396, 0.390)), CWOOD=('A2A79511EE59A8AD', '9A7F2E83372EFA33', 'Concrete/ST_Concrete_Wood_01', (0.469, 0.460, 0.450)),      # neutral grey; CBARE always with nmo='ROUGH'
    GALV=('6E3195AD6C06CB70', '56E92E3FB57199EE', 'Metal/ST_Metal_Galv_01', (0.424, 0.424, 0.424)), PAINT=('BB440784A103CB06', '839CBC1678749998', 'Metal/ST_MetalPaint_Coated_1m', (0.786, 0.786, 0.786)), PSTEEL=('881354997C629FF8', 'B0CBEF0BA515CD66', 'Metal/ST_metal_painted_rusted_02', (0.348, 0.348, 0.347)))
OWNPIC = {n: ('Assets/ME_Data/mosque/%s_co.edds' % f, 'Assets/ME_Data/mosque/%s_nohq.edds' % f.replace('tile4x4_mosque01', 'tile_mosque01').replace('tile4x4_mosque02', 'tile_mosque01'), c) for n, f, c in (('T1', 'tile_mosque01', (0.244, 0.260, 0.303)), ('T2', 'tile_mosque02', (0.239, 0.236, 0.236)), ('T4', 'tile_mosque04', (0.273, 0.272, 0.316)), ('B1', 'tile4x4_mosque01', (0.235, 0.283, 0.343)), ('B2', 'tile4x4_mosque02', (0.097, 0.146, 0.256)))}                                                    # pictures of the dependency that stay in use: BCR, NMO, linear mean
D = SH + 'DetailMask/ST_'
GAME = {k: (a, b) for k, a, b in (('DET9', '490DFFF4475F7EC7', D + 'Dirt_09_Mask1.edds'), ('DET2', '8A50472D717443E4', D + 'Dirt_02_Mask1.edds'), ('PEEL', 'A3B4218CCE57A275', D + 'Paint_peeling_03_Mask1.edds'), ('PEEL2', '37524A19D6A23FC6', D + 'Paint_peeling_02_Mask1.edds'), ('SPECK', '2563D86FF583B1EF', D + 'Metal_Rust_01_Mask1.edds'), ('CON3', 'CBD042945A4747A5', D + 'Concrete_03_Mask1.edds'), ('LEAK', '68CF530039E6EFAD', D + 'Leaks_02_Mask1.edds'), ('GRAIN', '40C5F6C5EAB5C60E', D + 'Wood_01_Mask1.edds'), ('FLATVFX', '411024D9B6B874ED', S + 'AfghanHouses/textures/AfghanHouse_Flat_VFX.edds'))}
GAME_NMO = dict(ROOF01=('5F13F5432D84B427', SH + 'Roof/ST_Roof_01_NMO.edds'), BRIZ=('0353BAA5380E9B7B', SH + 'Plaster/ST_Plaster_Brizolit_01_NMO.edds'), ROUGH=('1C5B574FA1CE7490', SH + 'Concrete/ST_Concrete_Rough_01_NMO.edds'), HAMMER=('A708CB5A248048F3', SH + 'Metal/ST_Metal_Hammer_01_NMO.edds'), SHEETS=('83F94806D6CC9477', 'Assets/Props/Military/Camps/ConstructionMaterialPacked_01/Data/ConstructionMaterialPacked_MetalSheets_01_NMO.edds')); GAME.update(GAME_NMO)
GM = dict(dirt='{C3691F2D8FE0234F}Common/Materials/Game/dirt.gamemat', stone='{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat', concrete='{1A05231C3FD1627A}Common/Materials/Game/concrete.gamemat', wood='{EA270CE454C419FD}Common/Materials/Game/wood.gamemat', metal='{BF7032579F3C450F}Common/Materials/Game/Metal/metal_1mm.gamemat')
TPL = dict(NMO=S + 'TerraceHouses/Data/TerraceHouse_A_Outside_NMO.edds.meta', VFX=S + 'AfghanHouses/textures/AfghanHouse_01_Wall_MASK.edds.meta', MCR='Docs/blender/coalmine/staging/textures/CoalMine_Airlock_01_MCR.edds.meta')
M, H, HL, HC, HK, Q, W_ = 'Assets/ME_Material/', 'Assets/ME_Data/House/', 'Assets/ME_Bulding/HouseL/Data/', 'Assets/ME_Bulding/HouseC/Data/', 'Assets/ME_Bulding/HouseK/Data/', 'Assets/ME_Data/mosque/', 'Assets/ME_Wall/data/'
dust = lambda op=0.75, c=(152, 122, 90): ('SAND', c, 1.9, 'SPECK', op, 1.0)
k = lambda c, f: tuple(min(255, x * f) for x in c)


# the houses' own masks say where: on most mud houses red = the main plaster, green = the seam where it cracks, blue = the stone foot, nothing = older mud
GREY = lambda c, g=(146, 141, 131): tuple((x + y) / 2 for x, y in zip(c, g))      # field stones: earth on them, but stone
STONES = lambda c, f=0.86: ('WALLST', tuple(0.85 * a + 0.15 * b for a, b in zip(k(c, f), (134, 128, 117))), 1.5, 'CON3', 2.2, -0.08, 0.9, dict(ao=1.2))
ROUGH_FOOT = lambda c: ('BROKEN', k(c, 0.90), 1.5, 'CON3', 1.8, -0.05, 0.9)          # instead of the stones where the first UV set is pulled out of shape: earth has no direction
EARTH, ADOBE, FIELD = lambda c: ('BROKEN', k(c, 0.98), 1.5, 'CON3', 0.9, 1.0), lambda c: ('MUDBRICK', (c[0] * 0.93, c[1] * 0.92, c[2] * 0.90), 1.8, 'CON3', 0.9, 1.25), lambda c: ('WALLST', GREY(k(c, 0.90)), 1.9, 'CON3', 0.9, 1.4)          # what shows where the plaster is gone


def clay(maps, d, c, mask, main='', under=ADOBE, foot=STONES, **x):
    """mud house: hand-laid clay plaster with sand and straw in it, finely cracked mud, field stones at the foot. main = the mask's channel with the main plaster"""
    # cracks are relief on smooth clay, no dark lines (user, 2026-12-26); the photo of the cracked plates shows only in patches
    q = dict(ao=1.2, nrm=0.8); fine, plates, mud = ('CLAY', c, 1.6), ('CRACK', k(c, 0.98), 1.5), ('CLAY', k(c, 0.93), 1.5); n, h = dict(nrm=1.1), dict(nmo='CRACK', nrm=0.7, ao=1.2)
    if main == 'r': L = [mud + (h,), fine + ('CON3', 1.2, 0.35, 0.7, n), plates + ('SPECK', 1.8, -0.22, 0.45, q), foot(c)]
    elif main == 'g': L = [mud + (h,), ('CLAY', k(c, 0.97), 1.5, 'PEEL', 1.2, 0.05, 0.6, dict(h, at=(0.5, 0.1))), fine + ('CON3', 1.2, 0.05, 0.7, n), plates + ('SPECK', 1.8, -0.22, 0.45, q)]
    else: L = [fine + (n,), plates + ('SPECK', 1.8, -0.22, 0.45, q), mud + ('PEEL', 1.2, 0.0, 0.6, h), foot(c)]
    scale = {'r': (1, 0.55, 1), 'g': (1, 1, 1)}.get(main, (0.7, 1, 1))
    return {**dict(maps=maps, d=d, mask=mask, scale=scale, layers=L, mud=under(c), dirt=dust()), **x}


FB = lambda c=(156, 131, 102): ('FIRED', c)               # Afghan fired brick: sandy buff to dull orange, even, in earth mortar


def town(maps, d, mask, layers, under=FB(), **x):
    """plastered house in the bazaar: painted lime plaster, bricks where it has come off"""
    return {**dict(maps=maps, d=d, mask=mask, layers=layers, mud=under + (0.66, 'CON3', 0.9, 1.2) if under else None, dirt=dust(0.70), gm='concrete'), **x}


P = lambda key, c, size=1.9, *m, **o: (key, c, size) + (m or ()) + ((o,) if o else ())
soft, worn, spots = ('SPECK', 1.0, 0.0, 0.7), ('PEEL', 2.0, 0.0, 0.6), ('DET9', 3.0, 0.05, 0.6)
B_ = dict(nmo='BRIZ', nrm=0.5)                                 # the game's fine float plaster as relief for our plain plasters


def plain(d, layers, gm, op=0.55, c=(152, 122, 90), **x):
    """wood and metal without a map of their own: a flat half-grey map lets the detail masks decide"""
    return {**dict(maps=None, d=d, flat=True, layers=layers, dirt=('SAND', c, 1.5, 'DET9', op, 1.0), gm=gm), **x}


wood = lambda d, c, old, size=1.6, key='WROUGH': plain(d, [(key, c, size, dict(nrm=1.2)), ('WMID', old, size * 0.8, 'GRAIN', 3.0, 0.12, 1.0, dict(nmo='WROUGH', nrm=1.3))], 'wood', 0.22)
METALDUST = lambda op: dict(op=op, c=(148, 122, 92))
def bare(c, t, rot=0, rust=0.0, metal=0.85, **x):
    """galvanised corrugated sheet gone dull: even grey and metallic, darker run marks along the ridges, rust from the photo of the same sheet (it follows ridges and overlaps), small rust spots.
    Not the galvanising scan: at the size of these models its crystals turn into scales and drops"""
    o = dict(nmo='ROOF01', rot=rot, at=(0, 0))
    return plain(0.3, [('PAINT', c, t, dict(o, metal=metal, rough=1.25)), ('ROOFC', (112, 113, 112), t, 'LEAK', 1.2, -0.12, 0.5, dict(o, metal=metal * 0.8, rough=1.1)), ('ROOFR', (119, 103, 92), t, 'SPECK', 2.5, rust - 0.10, 0.4, dict(o, metal=0.2)),
                       ('RUST', (99, 68, 51), (1.1, 0.8), 'SPECK', 7.0, rust * 0.5 - 0.18, 0.7, dict(rot=rot))], 'metal', **{**METALDUST(0.14), **x})


def painted(c, t, nmo='ROOF01', rot=0, rust=0.0, chips=0.0, key='PAINT', **x):
    """old paint, chalky from the sun: not metallic; bare grey metal where it has chipped off, rust in the middle of that"""
    return plain(0.3, [(key, c, t, dict(nmo=nmo, rot=rot, rough=1.35)), ('GALV', (128, 131, 133), t, 'PEEL', 5.0, chips - 0.34, 0.8, dict(nmo=nmo, rot=rot, metal=0.8, rough=1.2)), ('RUST', (101, 68, 51), (1.1, 0.8), 'SPECK', 6.0, rust - 0.10, 0.8, dict(rot=rot))], 'metal', **{**METALDUST(0.14), **x})


MAPS = {}                                                      # maps drawn per house: parts = (house, material slot), worn = (mask picture of the house, channel, strength)
def mp(n, *parts, paint=(), **opt): MAPS[n] = dict(parts=parts, paint=list(paint), opt=opt)


for n, h, slot in (('L1', 'House_L_1_EP1', 0), ('L3', 'House_L_3_EP1', 0), ('L4', 'House_L_4_EP1', 1), ('L6', 'House_L_6_EP1', 1), ('L7', 'House_L_7_EP1', 0), ('L8', 'House_L_8_EP1', 1), ('L9', 'House_L_9_EP1', 0), ('L3R', 'House_L_3_ruins_EP1', 0), ('K1', 'House_K_1_EP1', 0), ('K3A', 'House_K_3_EP1', 0),
                   ('K3B', 'House_K_3_EP1', 1), ('K5', 'House_K_5_EP1', 0), ('K6', 'House_K_6_EP1', 1), ('K7', 'House_K_7_EP1', 0), ('K8', 'House_K_8_dam_EP1', 0), ('Terrace', 'Terrace_K_1_EP1', 0), ('M1', 'A_Mosque_small_1_EP1', 0), ('M2', 'A_Mosque_small_1_EP2', 0), ('C1', 'House_C_1_EP1', 0), ('C2', 'House_C_2_EP1', 10), ('C3', 'House_C_3_EP1', 0),
                   ('C4', 'House_C_4_EP3', 1), ('C5', 'House_C_5_EP1', 1), ('C9', 'House_C_9_EP1', 0), ('C9b', 'House_C_9_EP1', 1), ('C11Yard', 'House_C_11_EP1', 0), ('C11', 'House_C_11_EP1', 1), ('C12', 'House_C_12_EP1', 0), ('Minaret', 'A_Minaret_EP1', 0), ('BigMinaret', 'A_Mosque_big_minaret_2_EP1', 0), ('Pillar', 'Wall_L3_pillar_EP1', 0)): mp(n, (h, slot))
for n in ('L1', 'L3', 'L4', 'L6', 'L7', 'L8', 'L9', 'L3R', 'K1', 'K3A', 'K3B', 'K5', 'K6', 'K7', 'K8', 'Terrace'): MAPS[n]['opt'].update(off=0.08, soot=0.6)
MAPS['BigMinaret']['parts'] += (('A_Mosque_big_minaret_2_EP1', 1),); MAPS['Minaret']['opt'].update(off=0.04, repair=0.5, thick=0.03, soot=0); MAPS['BigMinaret']['opt'].update(off=0.03, repair=0.4, thick=0.02, soot=0)
MAPS['C4'].update(paint=[(H + 'house_c_4_01_mask.edds', 0, (0.62, 0.98, 1.0))]); MAPS['C12']['opt'].update(streak=1.3, off=0.05, damp=1.0, rise=1.2); MAPS['L3']['opt'].update(streak=1.1)
for n in ('C1', 'C2', 'C3', 'C4', 'C5', 'C9', 'C9b', 'C11', 'C11Yard'): MAPS[n]['opt'].update(off=0.05)
mp('Shed2', ('Shed_Ind02', 1), thick=0.0, off=0.13, repair=0, streak=2.2, stain=1, brown=True, soot=0, damp=0.7); mp('Door', ('Door_01_uv', 0), thick=0.0, off=0.0, repair=0, streak=1.0, stain=1, soot=0, damp=1.0, rise=0.4, size=1024)      # sheet iron: rust where plaster would come off, rust running down
mp('Istan2', ('dum_istan2_uv', 0), off=0.04, streak=1.1, rise=1.1, damp=1.0); mp('Istan3', ('dum_istan3_hromada_uv', 1), off=0.04, streak=1.2, rise=1.2, damp=1.0)          # *_uv: decoded models whose first UV set is the one without overlaps
mp('Shed2W', ('Shed_Ind02', 0), stain=1, brown=True); mp('TWall', ('cncblock_T_uv', 0), thick=0.012, off=0.035, streak=2.0, stain=0.8, repair=0, soot=0, size=1024)
mp('DirtWall', ('Wall_L_5m5_EP1', 0), ('Wall_L_2m5_EP1', 0), ('Wall_L_2m5_corner_EP1', 0), ('Wall_L_2m5_Door', 0), foot=0.8)
MAT = {
    # mud houses
    M + 'House_L1_A.emat': clay('L1', 0.22, (158, 130, 94), HL + 'housel_1_mask.edds', under=ADOBE),
    M + 'House_L3_A.emat': clay('L3', 0.23, (150, 131, 107), HL + 'house_l3_mask.edds'),
    M + 'house_l_04.emat': clay('L4', 0.28, (154, 122, 92), HL + 'house_l_04_mask.edds', under=ADOBE),
    M + 'housel_06_1.emat': clay('L6', 0.34, (160, 137, 103), HL + 'house_l_6_mask.edds', under=EARTH, scale=(0.4, 0.6, 1)),
    M + 'house_l_07_01.emat': clay('L7', 0.15, (158, 124, 88), HL + 'house_l_07_mask.edds', 'r'),
    M + 'House_L8_A.emat': clay('L8', 0.24, (148, 127, 101), HL + 'house_l_8_mask.edds', under=ADOBE, scale=(0.45, 0.9, 1)),
    M + 'House_L9_A.emat': clay('L9', 0.26, (149, 119, 91), HL + 'house_l9_mask.edds', 'r'),
    M + 'House_K1_Aa.emat': clay('K1', 0.28, (160, 137, 100), H + 'house_k_1_01_mask.edds', 'r', under=ADOBE),
    M + 'House_K3_A.emat': clay('K3A', 0.32, (160, 131, 93), H + 'house_k_3_01_mask.edds', 'r', under=ADOBE),
    M + 'House_K3_B.emat': clay('K3B', 0.15, (156, 128, 92), H + 'house_k_3_02_mask.edds', 'r', under=ADOBE),
    M + 'House_K5_A.emat': clay('K5', 0.45, (152, 124, 95), H + 'house_k_5_mask.edds', 'r', under=EARTH),
    M + 'House_K6_A.emat': clay('K6', 0.22, (149, 132, 108), H + 'house_k_6_01_mask.edds', 'g', under=ADOBE),
    M + 'House_K7_A.emat': clay('K7', 0.34, (150, 126, 97), H + 'house_k_7_01_mask.edds', 'r', foot=ROUGH_FOOT),
    M + 'House_K8_A.emat': clay('K8', 0.38, (155, 127, 92), H + 'house_k_8_01_mask.edds', 'r', under=ADOBE),
}
# the painted ones: thin old limewash over the clay, worn through at the edges
for n, c in (('House_K7_B', (184, 170, 144)), ('House_K7_A_Red', (166, 121, 97)), ('House_K7_A_Green', (142, 150, 124)), ('House_K7_A_Blue', (134, 150, 152))): m = clay('K7', 0.34, (150, 126, 97), H + 'house_k_7_01_mask.edds', 'r', foot=ROUGH_FOOT); m['layers'][1] = P('PALE', c, 1.9, 'PEEL2', 1.6, 0.18, 0.31, **B_); MAT[M + n + '.emat'] = m

# courtyard walls and the terraces: our own wall kit's mud and cracked plates
WALL = lambda maps, d, c=(152, 127, 96), **x: clay(maps, d, c, None, **{**dict(layers=[('CLAY', c, 1.6, dict(nrm=1.1)), ('CLAY', k(c, 0.94), 1.6, 'CON3', 1.8, 0.05, 0.45, dict(nmo='CRACK', nrm=0.7, ao=1.2)), ('CRACK', k(c, 0.98), 1.4, 'PEEL', 1.6, -0.25, 0.4, dict(ao=1.2, nrm=0.8))], mud=EARTH(c)), **x})
MAT.update({
    W_ + 'DirtWall.emat': WALL('DirtWall', 0.34), W_ + 'walls_l3.emat': clay('Pillar', 0.29, (156, 130, 99), W_ + 'walls_l3_mask.edds', 'r'),
    M + 'Terrace_K1_A.emat': WALL('Terrace', 0.21, (147, 121, 91)),
    M + 'House_L3_A_Ruins.emat': clay('L3R', 0.26, (148, 128, 103), HL + 'house_l_3_ruins_mask.edds', under=ADOBE),
})
# houses in the bazaar: lime plaster in the owner's colour, faded by the sun
LIMEW = lambda c: P('PALE', c, 1.15, nmo='BRIZ', nrm=0.55) if c[2] > 140 else P('LIME', c)
C1 = lambda c, i: town('C1', 0.25, H + 'house_c_1_mask.edds', [P('LIME', c, 1.15 / 2.2, nmo='BRIZ', nrm=0.55), P('PALE', i, 2.1, *soft, **B_), P('OLD', k(c, 0.90), 1.7, *spots), P('WROUGH', (128, 106, 82), 1.6, *soft)])
CON = (149, 144, 135)                                          # concrete is grey, with the dust of the place in it
GLAZE = dict(rough=0.38)                                       # the tile pictures say 1.0 = quite matt
PLASTER = (170, 154, 128)                                      # what a painted wall shows where the paint has gone
C4 = lambda c, band, room: town('C4', 0.30, H + 'house_c_4_01_mask.edds', [P('PALE', c, 1.15, nmo='BRIZ', nrm=0.55), P('PALE', band, 2.0, 'PEEL2', 2.0, 0.0, 0.5, nmo='LTRIM'), P('OLD', PLASTER, 1.7, *spots), P('PALE', room, 2.2, *worn, **B_)])
C11 = lambda c, base, paint: town('C11', 0.29, 'Assets/ME_Data/house_c11_mask.edds', [LIMEW(c), P('OLD', base, 1.7, *worn), P('PALE', paint, 1.9, 'PEEL2', 2.0, -0.10, 0.5, nmo='LIMER'), P('PALE', k(paint, 0.96), 2.1, 'PEEL', 2.0, -0.08, 0.5, nmo='LTRIM')])
C12 = lambda c, base: town('C12', 0.25, H + 'house_c_12ext_mask.edds', [P('PALE', c, 1.15, nmo='BRIZ', nrm=0.55), P('OLD', base, 1.8, *worn), P('OLD', PLASTER, 1.7, *spots), P('CONW', CON, 2.1, *soft)])
ROOM = lambda d, mask, a, b, c, e, maps=None, **x: town(maps, d, mask, [P('PALE', a, 2.0, **B_), P('LTRIM', b, 2.0, *soft), P('PALE', c, 2.2, *worn, **B_), P('PALE', e, 1.7, *soft, nmo='LIMER')], None, **{**dict(dirt=dust(0.35)), **x})
MAT.update({
    M + 'House_C1_A.emat': C1((180, 156, 122), (184, 173, 150)), M + 'House_C1_B.emat': C1((168, 140, 108), (178, 166, 142)),
    M + 'House_C4_A.emat': C4((158, 163, 154), (98, 146, 143), (120, 151, 147)), M + 'House_C4_P.emat': C4((150, 157, 157), (100, 126, 142), (176, 171, 157)),
    M + 'House_C_5_EP1.emat': town('C5', 0.22, HC + 'house_c5_01_mask.edds', [P('OLD', (180, 163, 134)), P('LTRIM', (186, 173, 150), 2.0, *soft), P('CLAY', (173, 150, 121), 1.7, *spots), P('OLD', (170, 146, 113), 1.8, *worn)]),
    M + 'house_C_3_EP1.emat': town('C3', 0.24, H + 'house_c_3_mask.edds', [P('OLD', (158, 134, 104)), P('LTRIM', (186, 172, 146), 2.0, *worn), P('LIME', (181, 162, 132), 1.9, *worn), P('CONW', CON, 2.1, *soft)]),
    M + 'house_C_3_INT_EP1.emat': ROOM(0.37, H + 'house_c_3_i_mask.edds', (166, 172, 150), (150, 134, 112), (178, 168, 146), (168, 152, 126)),
    M + 'house_C_2_EP2.emat': town('C2', 0.25, H + 'house_c_2_ext_mask.edds', [P('LIME', (178, 162, 134), 1.15 / 2.2, nmo='BRIZ', nrm=0.5), P('PALE', (166, 144, 114), 1.8, *worn, nmo='LIMER'), P('CLAY', (172, 150, 122), 1.7, *spots), P('PALE', (166, 154, 132), 2.0, *soft, **B_)]),
    M + 'House_C2_Int.emat': ROOM(0.25, H + 'house_c_2_int_mask.edds', (178, 170, 150), (160, 148, 128), (122, 140, 152), (164, 168, 142)),
    M + 'house_c_9_01.emat': town('C9', 0.18, H + 'house_c_9_01_mask.edds', [P('PALE', (166, 148, 121), 1.15, nmo='BRIZ', nrm=0.6), P('LIME', (182, 168, 142), 1.9, *soft), P('CLAY', (168, 145, 117), 1.7, *spots), P('CONW', CON, 2.1, *soft)]),
    M + 'house_c_9_02.emat': town('C9b', 0.18, H + 'house_c_9_02_mask.edds', [P('LIME', (180, 160, 126)), P('LTRIM', (178, 160, 122), 2.0, *worn), P('OLD', (162, 140, 110), 1.8, *spots), P('CONW', (110, 109, 104), 2.1, *soft)]),
    M + 'house_brick_wall_c11.emat': C11((165, 146, 118), (148, 126, 98), (136, 146, 143)), M + 'house_brick_wall_c11_V1.emat': C11((184, 172, 149), (160, 142, 115), (136, 151, 150)), M + 'house_brick_wall_c11_V2.emat': C11((160, 137, 112), (142, 121, 97), (138, 146, 136)),
    M + 'house_dam_wall_c11_V2.emat': town('C11Yard', 0.23, H + 'house_c11_dam_mask.edds', [P('CLAY', (167, 143, 113), 1.7), P('OLD', (174, 152, 122), 1.8, *soft), P('CLAY', (165, 142, 114), 1.7, *spots), P('CONW', CON, 2.1, *soft)]),
    M + 'house_brick_wall_c12.emat': C12((194, 184, 163), (150, 126, 98)), M + 'house_brick_wall_c12_1.emat': C12((186, 180, 166), (146, 124, 98)),
    M + 'house_brick_wall_c12_int.emat': ROOM(0.20, H + 'house_c_12in_mask.edds', (182, 173, 155), (184, 174, 154), (152, 166, 152), (170, 154, 130)), M + 'house_brick_wall_c12_int_1.emat': ROOM(0.20, H + 'house_c_12in_mask.edds', (180, 170, 150), (176, 164, 142), (140, 158, 142), (170, 154, 130)),
    'Assets/ME_Data/dum/dum_istan2_b.emat': town('Istan2', 0.02, 'Assets/ME_Data/dum/dum_istan2_mask.edds', [P('CONC', (152, 137, 114)), P('LIME', (182, 165, 134), 1.9, *soft), P('PALE', (134, 150, 141), 2.2, *worn, **B_)], FB(), uv0=True, scale=(5, 0.66, 0.66)),
    'Assets/ME_Data/dum/dum_istan3_hromada.emat': town('Istan3', 0.02, 'Assets/ME_Data/dum/dum_istan3_hromada_bulding_Base_color.edds', [P('OLD', (164, 144, 116)), P('PALE', (132, 152, 146), 2.2, *soft, **B_), P('CONW', CON, 2.1, *soft), P('LIME', (184, 169, 140), 1.9, *soft)], FB(), uv0=True, scale=(1, 1.267, 3.7)),
    # mosques and minarets: pale lime over clay, the tiles stay
    M + 'Mosque1.emat': town('M1', 0.35, Q + 'a_mosque_small_1_mask.edds', [P('OLD', (176, 153, 121)), P('OLD', (168, 144, 113), 1.8, *soft), P('CLAY', (166, 141, 111), 1.7, *worn), P('WALLST', (152, 144, 130), 2.0, *soft)], FB((154, 126, 96)), gm='dirt'),
    M + 'Mosque2.emat': town('M2', 0.24, Q + 'a_mosque_small_2_mask.edds', [P('OLD', (172, 147, 116)), P('PALE', (187, 172, 146), 2.0, *worn, **B_), P('LTRIM', (184, 167, 139), 2.0, *soft), P('OLD', (164, 138, 106), 1.8, *worn)], FB((154, 126, 96)), gm='dirt'),
    Q + 'Minaret_blue.emat': town('Minaret', 0.30, 'Assets/ME_Data/a_minaret_mask.edds', [('T2', (127, 133, 135), (1, 1), GLAZE), P('OLD', (158, 142, 118), 1.9, 'PEEL', 3.0, -0.35, 0.6), P('OLD', (150, 134, 112), 1.8, 'PEEL', 3.0, -0.30, 0.6), ('T4', (143, 143, 153), (1, 1), None, 1.0, 0.0, 1, GLAZE)], FB((150, 127, 100)), gm='stone', dirt=dust(0.25)),
})
for n, a, b in (('A', 'T1', 'T4'), ('B', 'B2', 'B2')): MAT[Q + 'Big_Minaret02_%s.emat' % n] = town('BigMinaret', 0.53 if n == 'A' else 0.27, Q + 'mosque_big_minaret_2_mask.edds', [P('PALE', (186, 175, 152), 2.0, **B_), (a, (255, 255, 255), (1, 1), 'SPECK', 1.0, 0.2, 1.0, GLAZE), (b, (255, 255, 255), (1, 1), 'SPECK', 1.0, 0.2, 1.0, GLAZE), ('B1', (255, 255, 255), (1, 1), None, 1.0, 0.0, 1, GLAZE)], FB((150, 127, 100)), gm='stone', dirt=dust(0.22))

# wood: bleached grey-brown by the sun; metal: old paint that has gone chalky, rust, sand
MAT.update({
    M + 'Wooden_A.emat': wood(0.60, (134, 120, 103), (90, 75, 60)), M + 'me_wooden.emat': wood(0.45, (124, 108, 90), (84, 69, 54)), M + 'Wooden2.emat': wood(0.55, (129, 114, 95), (87, 73, 58), 1.4), M + 'wood_1.emat': wood(0.34, (127, 113, 96), (88, 74, 60), 1.5),
    M + 'wooden_panel_dark.emat': wood(0.37, (112, 91, 70), (76, 60, 45), 1.5), M + 'Wooden_Green.emat': wood(0.60, (108, 134, 112), (112, 96, 78), 1.6),
    'Assets/ME_Bulding/Shed/Data/shed_ind02_multi2.emat': ROOM(0.27, 'Assets/ME_Bulding/Shed/Data/shed_ind02_mask.edds', (160, 160, 155), (148, 147, 142), (138, 137, 132), (142, 142, 138), maps='Shed2W', gm='concrete', dirt=dust(0.25), mud=('CBARE', (124, 123, 118), 1.6, 'CON3', 0.9, 0.6, 'ROUGH')),
    M + 'Concrete_house.emat': plain(0.30, [('CWOOD', (149, 145, 137), 2.1), P('CBARE', (117, 113, 106), 1.9, *spots, nmo='ROUGH')], 'concrete', 0.2), M + 'Bridge_stone_01.emat': town(None, 0.02, 'Assets/ME_Data/bridge_stone_asf2_mask.edds', [('WALLST', (148, 143, 133), 2.0), P('CBARE', CON, 2.1, *soft, nmo='ROUGH'), P('LTRIM', (154, 152, 145), 2.0, *soft), P('SAND', (152, 122, 90), 1.9, *soft)], None, relief=None, gm='stone'),
})
# four of the "metal" materials are planks: the originals are covered with their fourth layer, ST_WoodPlanks_02. What it looks like counts, not what it is called
planks = lambda c, t, old=(82, 69, 56): plain(0.3, [('WPLANK', c, t, dict(nrm=1.2)), ('WPLANK', old, t, 'GRAIN', 2.5, 0.0, 1.0, dict(at=(0, 0), nrm=1.2))], 'wood', 0.18)
# metal keeps its own colour: galvanised grey, or the paint the original had. No clay colour anywhere on it
rusty = lambda m, d: {**d, 'maps': m, 'mud': ('RUST', (98, 69, 53), (1, 1), 'SPECK', 0.86, 1.0)}          # with maps of its own: rust at edges and feet, run-off below, dust only on ledges and tops
MAT.update({
    M + 'Metal_Door.emat': {**planks((122, 107, 90), (2, 1.8)), 'maps': 'Door', 'uv0': True}, M + 'Metal_Door_2.emat': planks((114, 101, 86), (2, 2)), M + 'Metal_A.emat': planks((126, 112, 94), (1.5, 1.5)), 'Prefabs/Structures/BuildingParts/Doors/metal_blue.emat': planks((116, 102, 85), (1, 1)),
    M + 'kepenk.emat': plain(0.3, [('GALV', (145, 149, 152), (5, 5), dict(nmo='HAMMER', metal=2.6, rough=1.25)), ('RUST', (104, 75, 58), (1.5, 1.2), 'SPECK', 6.0, -0.10, 1.0)], 'metal', **METALDUST(0.14)), M + 'Metal_Bulding_old.emat': bare((131, 134, 136), (1.7, 3.3), rust=0.05), M + 'metal_favella_gray.emat': bare((137, 140, 141), (2.6, 2.6), rot=90, rust=0.12),
    M + 'metal_favella_green.emat': painted((108, 136, 114), (2.6, 2.6), rot=90, rust=0.04, chips=0.03), M + 'metal_green_c2.emat': painted((166, 142, 96), (5, 5), 'PSTEEL', key='PSTEEL', chips=-0.14),          # ochre yellow paint in the original, not green
    M + 'metal_red.emat': painted((122, 60, 50), (1.7, 3.3), rust=0.16), M + 'metal.emat': painted((96, 121, 146), (1.7, 3.3), rust=0.05),          # red: mostly rust with rests of the paint, as in the original
    M + 'Statue.emat': plain(0.63, [('PSTEEL', (94, 87, 79), 1.2, dict(metal=0.6)), ('RUST', (92, 66, 51), 1.0, 'SPECK', 4.0, 0.08, 1.0)], 'metal', 0.15),          # in spite of its name on the steel beams of C_1: old brown steel
    'Assets/Structures/Infrastructure/Naval/Sheds/PierShed_01/Data/PierShed_01_roof_ATC.emat': bare((137, 141, 143), (1.9, 1), rust=0.22),          # the rusty one of the two. Its second UV set stacks walls and roof on each other: no map of its own possible
    'Assets/ME_Bulding/Shed/Data/shed_ind02_multi1.emat': rusty('Shed2', bare((150, 154, 156), (2.8, 1), op=0.3)),
    M + 'cncblockT.emat': {**plain(0.10, [P('CBARE', (148, 148, 145), 2.1, nmo='BRIZ', nrm=0.5), P('CBARE', (120, 120, 117), 1.7, *soft, nmo='BRIZ', nrm=0.5)], 'concrete', 0.2), 'maps': 'TWall', 'uv0': True, 'mud': ('CBARE', (112, 112, 108), 1.2, 'DET9', 0.9, 1.2, 'ROUGH')},
})
# the houses' far models: the dependency's picture of the house only says where wall and where opening is, the colour is that of the new walls. m = mean of the picture's red over the model
def far(p, m, d, c, a=''): MAT[p + '.emat'] = dict(maps=None, d=d, mask=(HL + a if a else p.replace(M, 'Assets/ME_Data/')) + '_co.edds', uv0=True, scale=(1.2 / m, 1, 1), layers=[('WMID', (52, 43, 35), 1.5), ('LIME', (c[0] * 1.01, c[1] * 1.03, c[2] * 1.08), 2.4, None, 0, 0, 1)], mud=None, dirt=dust(0.25), relief=None, gm='dirt')


for a in ((HL + 'housel_01_mlod', 0.199, 0.07, (129, 101, 66), 'housel_1_mlod'), (HL + 'housel_03_mlod', 0.318, 0.05, (120, 104, 81), 'housel_3_mlod'), (HL + 'housel_04_mlod', 0.160, 0.04, (122, 93, 66), 'house_l_4_mlod'), (HL + 'housel_07_mlod', 0.250, 0.04, (126, 95, 63), 'house_l_7_mlod'), (HL + 'housel_08_mlod', 0.194, 0.03, (138, 115, 88), 'house_l_8_mlod'),
                   (M + 'house_k_1_mlod', 0.171, 0.03, (134, 111, 76)), (HK + 'house_k_3_mlod', 0.090, 0.02, (109, 86, 57)), (HK + 'house_k_5_mlod', 0.132, 0.03, (144, 116, 83)), (HK + 'house_k_6_mlod', 0.046, 0.03, (117, 102, 78)), (HK + 'house_k_8_mlod', 0.215, 0.03, (115, 91, 63))): far(*a)
# ---- the colours of the place (2026-12-27): the soils outside were redone, L 44..53, chroma 12..17, hue 60..75. A mud house is made of that soil, dried paler; so all clay and plaster is
# brought to their hue, whatever stands above. Lightness stays, houses keep a part of their differences. Paint (blue, green, red), tiles, wood, metal, concrete and field stones are left alone
_M = np.array(((0.4124, 0.3576, 0.1805), (0.2126, 0.7152, 0.0722), (0.0193, 0.1192, 0.9505))); _W = np.array((0.9505, 1.0, 1.089))
def lch(c): a = np.asarray(c, float) / 255; f = np.cbrt(_M @ np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4) / _W); a, b = 500 * (f[0] - f[1]), 200 * (f[1] - f[2]); return 116 * f[1] - 16, np.hypot(a, b), np.degrees(np.arctan2(b, a))
def unlch(L, C, h): y = (L + 16) / 116; a = np.linalg.solve(_M, np.array((y + C * np.cos(np.radians(h)) / 500, y, y - C * np.sin(np.radians(h)) / 200)) ** 3 * _W); return tuple(float(x) for x in np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 1e-6, None) ** (1 / 2.4) - .055) * 255)
def soil(key, c):
    L, C, h = lch(c)
    if not 60 < h < 100 or C < 7: return c
    if key in ('CLAY', 'CRACK', 'BROKEN', 'MUDBRICK', 'SAND', 'FIRED', 'WALLST'): return unlch(L, 16.5 + 0.45 * (C - 21) + (2.5 if key == 'FIRED' else 0), 75 + 0.4 * (h - 77))
    return unlch(L, 0.80 * C, 78 + 0.4 * (h - 83)) if key in ('LIME', 'PALE', 'OLD', 'LTRIM', 'TRIM', 'CONC') else c
for _s in MAT.values():
    if 'layers' not in _s: continue
    _s['layers'] = [l and (l[0], soil(l[0], l[1])) + tuple(l[2:]) for l in _s['layers']]
    for _k in ('mud', 'dirt'):
        if _s.get(_k): _s[_k] = (_s[_k][0], soil(_s[_k][0], _s[_k][1])) + tuple(_s[_k][2:])
# models with a picture of their own: only the brightness is put right
PIC = lambda a, n, c, **x: dict(atlas=a, nmo=n, color=c, **x); E = 'Assets/ME_Data/'
MAT.update({
    M + 'cncblock.emat': PIC(E + 'cncblock_stripes_co.edds', E + 'cncblock_nohq.edds', (0.95, 1, 1), gm='concrete'), M + 'cncblock2.emat': PIC(E + 'cncblock_co.edds', E + 'cncblock_nohq.edds', (1, 1, 0.95), gm='concrete'), M + 'toilet.emat': PIC(E + 'usmctoilet_co.edds', E + 'usmctoilet_nohq.edds', (1, 1, 1), gm='wood'),
    'Assets/ME_Bulding/Ind/Data/misc_tram_ep1.emat': PIC('Assets/ME_Bulding/Ind/Data/misc_tram_co.edds', 'Assets/ME_Bulding/Ind/Data/misc_tram_nohq.edds', (0.9, 1, 1), gm='metal', rough=1.3), M + 'a_fuelstation_sign_ep1.emat': PIC(E + 'a_fuelstation_sign_ep1_co.edds', E + 'a_fuelstation_sign_ep1_nohq.edds', (0.9, 0.9, 0.95), gm='metal'),
    Q + 'mosque_adds01.emat': PIC(Q + 'mosque_adds01_co.edds', Q + 'mosque_adds01_nohq.edds', (1, 1, 1), gm='stone'), Q + 'Big_Minaret02_MLOD.emat': PIC(Q + 'mosque_minaret_2_mlod_co.edds', Q + 'mosque_minaret_2_mlod_nohq.edds', (0.93, 0.97, 1), gm='stone'),
})
# parts the dependency forgot to give a material: prefab -> (part of the model, material). The prefab is taken over whole and only gets this one entry
PREFABS = {}          # never copy the dependency's prefabs (user, 2026-12-26: likely against its terms). Only our own materials and textures

# the same for three parts that show up white; written to <staging>/engine_ask only, never installed by this script
B_C = 'Prefabs/Structures/Bulding/HouseC/House_C_'
ASK = {}
