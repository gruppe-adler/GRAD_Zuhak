"""What stands in which tunnel room: the data behind the room decorator (Scripts/WorkbenchGame/GZ/GZ_RoomDeco*.c).
room_deco.py turns it into GZ_RoomDecoAssets.c and tries the placement on the real room models.

Room space = prefab space on the floor plan: x = X, z = Y of rw_recipes.py, metres, floor at about 0.
A rule: (how, assets, least, most, zone, extra)
  how    WALL   back against a wall, on the floor (the asset's -Z side is its back)
         FLOOR  anywhere on the floor within 1.1 m of a wall, any turn
         FLAT   lies on the floor, may lie on the walking line (carpets, litter)
         MID    like FLOOR, but anywhere in the zone, not only near walls
         LEDGE  on a raised place: ledge, niche, bench, plinth (0.25 to 1.5 m up)
         NICHE  in the wall niches (room_deco_niches.py finds them): least/most = how many niches get something, one or two things each
         ON     on top of something placed before (tables, crates, carpets: 'extra' = its asset names)
         ROUND  round something placed before, facing it ('extra' = its asset names)
         HANG   flat on a wall at eye height
  zone   (x0, z0, x1, z1) or None = whole room
"""
V = 'Prefabs/Props/'
B = 'Prefabs/Props/Bamiyan/'
G = V + 'Garbage/Generic/LitterInterior_01/Single/LitterInterior_USSR_01_'
C = B + 'Bamiyan_Chaikhana_'
P = B + 'Bamiyan_CookingPot_'
F = B + 'Food/Bamiyan_Food_'
# name: (prefab, scale)
ASSETS = {
    'Basket': (V + 'Civilian/BasketWicker_01', .8), 'Bucket1': (V + 'Civilian/Bucket_01', .8), 'Bucket2': (V + 'Civilian/Bucket_02', .8),
    'Jerrycan': (V + 'Civilian/Jerrycan_01', 1), 'LampBlue': (V + 'Civilian/LampKerosene_01/LampKerosene_01_blue', .85),
    'LampS1': (V + 'Civilian/LampKerosene_01/LampKerosene_01_blue', .62), 'LampS2': (V + 'Civilian/LampKerosene_01/LampKerosene_01_green', .62),
    'LampGreen': (V + 'Civilian/LampKerosene_01/LampKerosene_01_green', .85), 'BookOpen': (V + 'Civilian/Notebook_01_Open', .8),
    'BookStack': (V + 'Civilian/Notebook_01_Stack', .8), 'Radio1': (V + 'Civilian/RadioSmall_USSR_01_black', .8),
    'Radio2': (V + 'Civilian/RadioSmall_USSR_01_red', .8), 'Sack': (V + 'Civilian/SackUniversal_01', .62),
    'SackPile': (V + 'Civilian/SackUniversal_01_Pile', .62), 'Map': (V + 'Civilian/WallMap_01', .75),
    'WoodPile': (V + 'Civilian/WoodKindling_01', 1), 'Box': (V + 'Crates/BoxWooden_01', 1),
    'Crate': (V + 'Crates/CrateWooden_01_plain', .72), 'CrateCube': (V + 'Crates/CrateWooden_02/CrateWooden_02_1x1x1', .62),
    'Bench': (V + 'Furniture/BenchWooden_01', .85), 'Stool1': (V + 'Furniture/Stool_01', .85), 'Stool2': (V + 'Furniture/Stool_02', .85),
    'Table': (V + 'Furniture/TableOld_01/TableOld_01_brown', .8), 'Carpet1': (V + 'Furniture/Carpet_01', 1),
    'Carpet2': (V + 'Furniture/Carpet_02', 1), 'Carpet3': (V + 'Furniture/Carpet_03_red', .85),
    'Cardboard': (V + 'Garbage/Cardboard/Cardboard_01', 1), 'Mat': (V + 'Garbage/Cardboard/Cardboard_01', .72), 'Mug': (G + 'mug', 1), 'Bowl': (G + 'bowl', 1), 'Tin': (G + 'tincan_V1', 1),
    'Paper': (G + 'document_V1', 1), 'Bandages': (V + 'Garbage/Medical/GarbageMedicalUSSR_01', 1),
    'Casings1': (V + 'Garbage/Military/Ammo/GarbageAmmunition_USSR_01', .8), 'Casings2': (V + 'Garbage/Military/Ammo/GarbageAmmunition_USSR_02', .8),
    'Dish': (V + 'Medical/ToolsSurgical_01_kidneydish_V1', 1),
    'StackLow': (V + 'Military/AmmoBoxes/EquipmentBoxStack/FIA/EquipmentBoxStack_FIA_01_V1', .85),
    'StackHigh': (V + 'Military/AmmoBoxes/EquipmentBoxStack/FIA/EquipmentBoxStack_FIA_01_V3', .85),
    'Rack': (V + 'Military/Camps/WeaponRackStand_01', .8),
    'BolsterR': (C + 'Bolster_Crimson', 1), 'BolsterG': (C + 'Bolster_Green', 1), 'Lantern': (C + 'Lantern', 1), 'LowTable': (C + 'LowTable', 1.1),
    'Brick1': (C + 'Mudbrick_01', 1), 'Brick2': (C + 'Mudbrick_02', 1), 'PillowR': (C + 'Pillow_Crimson', 1), 'PillowG': (C + 'Pillow_Green', 1),
    'PillowK': (C + 'Pillow_Rug', 1), 'Bed': (C + 'Tushak', .82),
    'BlanketRed': (B + 'Bamiyan_Cloth_Rug_Red_Fallen', 1), 'BlanketBrown': (B + 'Bamiyan_Cloth_Shawl_Brown_Fallen', 1),
    'Shawl': (B + 'Bamiyan_Cloth_Shawl_Striped_Fallen', 1),
    'Basin': (P + 'Basin', 1), 'Pot': (P + 'Deg', 1), 'Dung': (P + 'DungCake', 1), 'Kettle': (P + 'Kettle', .8), 'Kindling': (P + 'Kindling', 1),
    'Spoon': (P + 'Spoon', 1),
    'Nuts': (F + 'DriedFruit_Nuts_Bowls', 1), 'Naan': (F + 'Naan_Stack', 1), 'Churn': (F + 'Prop_ButterChurn', 1), 'ClayCup': (F + 'Prop_ClayCup', 1),
    'TeaCup': (F + 'Prop_TeaCup', 1), 'Teapot': (F + 'Prop_Teapot', 1), 'TeaTray': (F + 'Tea_And_Sweets_Tray', 1),
    'Jars': (F + 'Yogurt_And_Lassi_Jars', 1), 'Board': (F + 'Prop_ServingBoard', 1),
}
LAMP = 'LampBlue LampGreen Lantern'
SEAT = 'PillowR PillowG PillowK'
STOOL = 'Stool1 Stool2'
TEA = 'TeaTray Teapot Kettle Nuts'
CUP = 'TeaCup ClayCup Mug'
COVER = 'BlanketRed BlanketBrown Shawl'
BOLSTER = 'BolsterR BolsterG'
BUCKET = 'Bucket1 Bucket2'
STORE = 'Crate CrateCube Box'
ROOMS = {
    'TT_Room': [
        ('WALL', 'Bench', 1, 1, None, ''), ('WALL', STORE, 1, 2, None, ''), ('ON', LAMP, 1, 1, None, STORE), ('FLOOR', 'Sack SackPile', 1, 2, None, ''),
        ('FLOOR', 'Jerrycan ' + BUCKET, 1, 2, None, ''), ('ON', CUP + ' Tin', 0, 1, None, 'Bench ' + STORE), ('FLAT', 'Cardboard Carpet1', 0, 1, None, '')],
    'TT_Room_Aid': [
        ('NICHE', 'Dish Bowl Mug BookStack LampS1', 1, 3, None, ''),
        ('LEDGE', 'Bed', 1, 1, None, ''), ('LEDGE', 'BlanketRed BlanketBrown', 1, 1, None, ''), ('ON', SEAT, 1, 1, None, 'Bed'), ('ON', COVER, 0, 1, None, 'Bed'),
        ('WALL', 'Box', 1, 1, None, ''), ('ON', 'Dish', 1, 1, None, 'Box'), ('LEDGE', 'Basin Dish', 0, 1, (-4, -1.4, -2.4, .4), ''),
        ('FLOOR', STOOL, 1, 1, None, ''), ('FLOOR', BUCKET, 1, 2, None, ''), ('FLAT', 'Bandages', 1, 2, None, ''), ('FLOOR', LAMP, 1, 1, None, '')],
    'TT_Room_Ambush': [
        ('NICHE', 'Tin Mug Box LampS2', 1, 3, None, ''),
        ('WALL', 'StackLow ' + STORE, 1, 1, (-3.5, .2, 3.5, 3.5), ''), ('WALL', STORE, 1, 1, (-3.5, .2, 3.5, 3.5), ''), ('FLOOR', 'Sack SackPile', 1, 2, None, ''),
        ('FLAT', 'Casings1 Casings2', 2, 3, (-2.4, .2, 1.8, 1.4), ''), ('FLOOR', 'Brick1 Brick2', 2, 4, None, ''), ('ON', LAMP, 1, 1, None, STORE),
        ('ON', CUP + ' Tin', 0, 2, None, STORE), ('FLOOR', 'Jerrycan', 0, 1, None, '')],
    'TT_Room_Armory': [
        ('WALL', 'Rack', 1, 2, None, ''), ('WALL', 'StackHigh StackLow', 1, 2, None, ''), ('WALL', STORE, 1, 2, None, ''), ('FLOOR', STORE + ' Sack', 1, 3, (-2.8, 2.35, 2.8, 5), ''), ('FLOOR', STORE + ' Sack', 1, 2, (-5, -2, -2.7, 1.8), ''),
        ('LEDGE', LAMP, 1, 1, (1.2, -2, 3, 2), ''), ('LEDGE', 'BookStack BookOpen Tin', 1, 2, (1.2, -2, 3, 2), ''), ('FLOOR', STOOL, 1, 1, (0, -2, 3, 2), ''),
        ('ON', 'Box', 0, 1, None, 'Crate CrateCube'), ('FLOOR', 'Sack', 0, 1, None, '')],
    'TT_Room_Barracks': [
        ('NICHE', 'LampS1 LampS2 Mug BookStack Radio2', 2, 4, None, ''),
        ('WALL', 'Bed', 1, 2, None, ''), ('LEDGE', 'BlanketRed BlanketBrown', 2, 3, None, ''), ('LEDGE', SEAT, 2, 3, None, ''), ('ON', SEAT, 1, 2, None, 'Bed'), ('ON', COVER, 1, 2, None, 'Bed'),
        ('LEDGE', LAMP, 1, 2, None, ''), ('WALL', 'Box', 1, 2, None, ''), ('ON', CUP, 1, 1, None, 'Box'), ('FLOOR', 'Sack', 1, 2, None, ''),
        ('FLOOR', STOOL, 0, 1, None, ''), ('FLOOR', BUCKET, 0, 1, None, '')],
    'TT_Room_Cache': [
        ('WALL', 'StackHigh StackLow', 1, 2, None, ''), ('WALL', STORE, 3, 4, None, ''), ('ON', 'Box', 1, 2, None, 'Crate CrateCube'),
        ('FLOOR', 'SackPile', 1, 1, None, ''), ('FLOOR', 'Jerrycan', 1, 3, None, ''), ('LEDGE', 'Box Tin', 1, 2, None, ''),
        ('ON', LAMP, 1, 1, None, STORE), ('FLAT', 'Cardboard', 0, 1, None, '')],
    'TT_Room_Cells': [
        ('FLAT', 'Mat', 1, 1, (-3.2, 2.3, -1.5, 3.7), ''), ('FLAT', 'Mat Carpet1', 1, 1, (-.9, 2.3, .9, 3.7), ''), ('FLAT', 'Mat', 1, 1, (1.5, 2.3, 3.2, 3.7), ''),
        ('ON', COVER, 1, 2, None, 'Mat Carpet1'), ('FLOOR', BUCKET, 1, 1, (-.9, 1.7, .9, 3.7), ''), ('FLOOR', BUCKET, 1, 1, (1.5, 1.7, 3.2, 3.7), ''),
        ('FLOOR', 'Bowl Mug', 1, 2, (-3.2, 1.7, 3.2, 3.7), ''), ('FLOOR', STOOL, 1, 1, (-3.7, -1.4, 3.7, 1.4), ''), ('FLOOR', LAMP, 1, 1, (-3.7, -1.4, 3.7, 1.4), '')],
    'TT_Room_Commander': [
        ('NICHE', 'BookStack BookOpen LampS2 Teapot Radio1', 1, 3, None, ''),
        ('LEDGE', 'Bed', 1, 1, None, ''), ('ON', SEAT, 1, 1, None, 'Bed'), ('ON', COVER, 1, 1, None, 'Bed'), ('WALL', 'Table', 1, 1, None, ''),
        ('ON', 'Radio1 Radio2', 1, 1, None, 'Table'), ('ON', 'BookOpen BookStack Paper', 1, 2, None, 'Table'), ('ON', LAMP, 1, 1, None, 'Table'),
        ('ROUND', STOOL, 1, 1, None, 'Table'), ('HANG', 'Map', 1, 1, None, ''), ('FLAT', 'Carpet1 Carpet2', 1, 1, None, ''),
        ('MID', 'LowTable', 1, 1, None, ''), ('ON', TEA, 1, 1, None, 'LowTable'), ('ROUND', SEAT, 1, 3, None, 'LowTable'), ('WALL', 'Box', 0, 1, None, '')],
    'TT_Room_Crossroads': [
        ('NICHE', 'LampS1 LampS2 Tin Mug', 1, 3, None, ''),
        ('WALL', STORE, 1, 2, None, ''), ('ON', LAMP, 1, 1, None, STORE), ('FLOOR', 'Sack SackPile', 1, 1, None, ''), ('FLOOR', 'Jerrycan ' + BUCKET, 1, 1, None, '')],
    'TT_Room_Guardpost': [
        ('NICHE', 'Box Tin Mug LampS2', 1, 3, None, ''),
        ('WALL', STORE, 1, 1, (-.5, .2, 3, 3), ''), ('ON', 'Radio1 Radio2', 1, 1, None, STORE), ('ON', CUP, 0, 1, None, STORE), ('FLOOR', STOOL, 1, 2, (-.5, .2, 3, 3), ''),
        ('FLOOR', LAMP, 1, 1, (-.5, .2, 3, 3), ''), ('FLOOR', 'Sack SackPile', 1, 1, None, ''), ('FLAT', 'Casings1 Cardboard', 0, 1, None, ''), ('FLOOR', 'Jerrycan', 0, 1, None, '')],
    'TT_Room_Kitchen': [
        ('LEDGE', 'Pot', 1, 2, (-1.9, 1, .5, 2.1), ''), ('LEDGE', 'Kettle Naan Board', 1, 2, (-1.9, .9, 2.3, 2.1), ''), ('FLOOR', 'Kindling WoodPile', 1, 2, (-2.3, .2, 2.3, 2.1), ''),
        ('FLOOR', 'Dung', 1, 3, None, ''), ('WALL', 'Sack SackPile', 1, 2, None, ''), ('WALL', 'LowTable Box', 1, 1, None, ''), ('ON', 'Naan Board Nuts Jars', 1, 1, None, 'LowTable Box'),
        ('FLOOR', 'Basket', 1, 1, None, ''), ('FLOOR', BUCKET, 1, 2, None, ''), ('FLOOR', 'Churn Basin', 1, 2, None, ''), ('FLOOR', LAMP, 1, 1, None, '')],
    'TT_Room_Prayer': [
        ('NICHE', 'BookStack BookOpen', 2, 2, None, ''),
        ('FLAT', 'Carpet3 Carpet2', 1, 1, (-2.4, -.6, 2.4, 1.6), ''), ('FLAT', 'Carpet1 Carpet2', 1, 2, (-2.9, -.6, 2.9, 1.9), ''), 
        ('FLOOR', 'Lantern LampBlue', 1, 2, (-3, -.8, 3, 2.2), ''), ('FLOOR', 'Basin Bucket1', 0, 1, (-3, -2.2, 3, -1), '')],
    'TT_Room_Shura': [
        ('NICHE', 'LampS1 Teapot Jars BookStack ClayCup', 2, 5, None, ''),
        ('FLAT', 'Carpet3', 1, 1, (-2.6, .2, 2.6, 2.8), ''), ('FLAT', 'Carpet2 Carpet1', 1, 2, None, ''), ('WALL', 'Bed', 1, 3, (-3.2, .1, 3.2, 3), ''), ('ON', BOLSTER, 2, 3, None, 'Bed'),
        ('MID', 'LowTable', 1, 1, (-2.4, .5, 2.4, 2.4), ''), ('ON', TEA, 1, 1, None, 'LowTable'), ('ON', 'TeaCup ClayCup', 1, 2, None, 'LowTable'), ('ROUND', SEAT, 2, 4, None, 'LowTable'),
        ('LEDGE', 'Radio1 Radio2', 1, 1, (1.8, -2.5, 4.5, 3), ''), ('LEDGE', LAMP, 1, 2, None, ''), ('WALL', 'Bench', 0, 1, (-3.2, -3, 3.2, 0), '')],
    'TT_Room_Sleeping': [
        ('NICHE', 'LampS1 LampS2 Mug BookStack ClayCup', 3, 5, None, ''),
        ('LEDGE', 'Bed', 3, 5, None, ''), ('ON', SEAT, 3, 5, None, 'Bed'), ('ON', COVER, 2, 4, None, 'Bed'), ('LEDGE', LAMP, 1, 2, None, ''),
        ('FLOOR', 'Sack Box', 1, 2, None, ''), ('FLOOR', 'Kettle ' + BUCKET, 1, 1, None, ''), ('LEDGE', CUP + ' Tin', 0, 2, None, '')],
}
PATH_FREE = 0.42    # m either side of a walking line
DOOR_FREE = 1.15    # m round a door's socket
# walking lines the recipes do not draw
MORE_PATHS = {'TT_Room_Crossroads': [[(0.4, -1.8), (1.75, -1.1), (1.8, 0.6), (0.6, 1.8), (-1.5, 1.3), (-1.3, -1.3), (0.4, -1.8)]],
              'TT_Room_Cells': [[(-2.35, 0.0), (-2.35, 2.2)]]}
