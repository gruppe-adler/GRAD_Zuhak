# Triangle counts of our models

Measured 2026-12-23 from the compiled `.xob` headers of all 827 models in `Assets/` and `Prefabs/`. Counts are per LOD, LOD0 first.

The byte size of every LOD was checked against its counts. One exception: `cliff_v6_holefilled_baked` comes from its FBX (header agrees within 114 triangles).

The verdicts are estimates from count, size and use. They were not checked by looking at the models. Target numbers are suggestions.

- **OK**: count fits the size and use.
- **CHECK**: probably reducible, look at it first.
- **IMPROVE**: LOD0 is clearly heavier than its size or use needs.
- **NO LODS**: LOD0 is fine, but there is only one LOD.
- **DONE**: rebuilt lighter on 2026-12-23/24.
- **UNUSED**: no prefab in the addon refers to it.

| Verdict | Models | LOD0 triangles |
|---|---|---|
| OK | 530 | 13,845,916 |
| CHECK | 104 | 4,633,704 |
| IMPROVE | 2 | 134,698 |
| NO LODS | 123 | 1,107,528 |
| UNUSED | 23 | 4,631,884 |
| DONE | 41 | 1,024,391 |

## Assets/Clutter/Rocks

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| c_stones_sharp_small_01_red | 2.6 x 0.27 x 2.4 | 696 | 504 / 192 / 48 | OK |  |
| c_stones_sharp_small_02_red | 2.6 x 0.27 x 2.4 | 696 | 504 / 192 / 48 | OK |  |

## Assets/Props/Bamiyan

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Bamiyan_Chaikhana_Canopy | 4.0 x 2.5 x 3.9 | 43,550 | 17,693 / 5,321 | CHECK | 25k may do |
| TT_Bamiyan_Karez_Wellhead_Entrance | 3.6 x 9.0 x 6.2 | 24,276 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Ziyarat | 2.8 x 3.5 x 2.7 | 18,372 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Kiln_Pottery_Beehive | 4.4 x 2.6 x 3.5 | 16,545 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Kiln_Lime_Dome | 4.3 x 2.4 x 3.7 | 15,130 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Food_DriedFruit_Nuts_Bowls | 0.47 x 0.12 x 0.45 | 6,499 | 2,600 / 1,000 | DONE | was 14,175, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Tandoor_Oven | 2.7 x 1.2 x 2.0 | 13,999 | 5,599 / 1,819 | OK |  |
| Bamiyan_Cairn_Marker | 0.93 x 0.85 x 0.98 | 5,000 | 2,200 / 900 / 350 | DONE | was 12,480, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Chaikhana_Bolster_Crimson | 0.82 x 0.24 x 0.28 | 3,072 | 768 / 192 | DONE | was 12,288, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Chaikhana_Bolster_Green | 0.82 x 0.24 x 0.28 | 3,072 | 768 / 192 | DONE | was 12,288, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Chaikhana_Pillow_Crimson | 0.47 x 0.14 x 0.41 | 3,072 | 768 / 192 | DONE | was 12,288, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Chaikhana_Pillow_Green | 0.47 x 0.14 x 0.41 | 3,072 | 768 / 192 | DONE | was 12,288, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Chaikhana_Pillow_Rug | 0.46 x 0.14 x 0.42 | 3,072 | 768 / 192 | DONE | was 12,288, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Chaikhana_Tushak | 2.1 x 0.14 x 1.2 | 3,072 | 768 / 192 | DONE | was 12,288, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Food_Kabuli_Pulao_Platter | 0.66 x 0.13 x 0.54 | 4,500 | 1,900 / 700 | DONE | was 10,000, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Field_WaterTrough_Stone | 2.3 x 0.81 x 0.8 | 9,152 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Food_Melons_And_Pomegranates | 0.66 x 0.27 x 0.65 | 8,900 | 3,560 / 1,156 | OK |  |
| Bamiyan_Food_Kebab_Skewers_Grill | 0.79 x 0.45 x 0.4 | 8,800 | 3,520 / 1,564 | OK |  |
| Bamiyan_Food_Mantu_Steamer | 0.43 x 0.16 x 0.4 | 4,499 | 1,899 / 750 | DONE | was 7,800, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Food_Naan_Stack | 0.49 x 0.08 x 0.3 | 4,500 | 1,900 / 700 | DONE | was 7,600, installed 2026-12-23, not yet seen in the engine |
| Bamiyan_Field_WovenBaskets | 1.2 x 0.36 x 1.0 | 7,128 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Food_Bolani_Platter | 0.56 x 0.06 x 0.56 | 6,100 | 2,440 / 792 | OK |  |
| Bamiyan_Food_Ashak_Bowl | 0.33 x 0.1 x 0.33 | 5,900 | 2,360 / 766 | OK |  |
| Bamiyan_Food_Prop_ButterChurn | 0.2 x 0.51 x 0.2 | 5,200 | 2,080 / 676 | OK |  |
| Bamiyan_Food_Prop_Teapot | 0.16 x 0.16 x 0.27 | 5,200 | 2,080 / 676 | OK |  |
| Bamiyan_CookingPot_Deg | 0.48 x 0.23 x 0.46 | 4,128 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Food_Yogurt_And_Lassi_Jars | 0.28 x 0.26 x 0.28 | 3,898 | 1,558 / 506 | OK |  |
| Bamiyan_Food_Prop_SweetsDish | 0.15 x 0.04 x 0.15 | 3,499 | 1,398 / 454 | OK |  |
| Bamiyan_Chaikhana_Takht | 2.3 x 0.76 x 1.4 | 2,660 | 1,330 / 664 | OK |  |
| Bamiyan_CookingPot_Kettle | 0.31 x 0.29 x 0.24 | 2,656 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Food_Prop_KebabSkewer_01 | 0.47 x 0.04 x 0.04 | 2,600 | 1,040 / 338 | OK |  |
| Bamiyan_Food_Prop_KebabSkewer_02 | 0.47 x 0.04 x 0.04 | 2,600 | 1,040 / 338 | OK |  |
| Bamiyan_CookingPot_Kindling | 0.42 x 0.29 x 0.42 | 2,254 | none | NO LODS | LOD0 fine, add a LOD chain |
| Bamiyan_Food_Prop_TeaCup | 0.09 x 0.06 x 0.09 | 2,080 | 832 / 270 | OK |  |
| Bamiyan_Food_Tea_And_Sweets_Tray | 0.54 x 0.03 x 0.54 | 1,800 | 720 / 232 | OK |  |
| Bamiyan_Food_Prop_Dastarkhan | 0.64 x 0.02 x 0.52 | 1,700 | 680 / 220 | OK |  |
| Bamiyan_Food_Prop_ChutneyBowl | 0.12 x 0.04 x 0.12 | 1,600 | 640 / 208 | OK |  |
| Bamiyan_Food_Prop_ClayCup | 0.09 x 0.1 x 0.09 | 1,600 | 640 / 208 | OK |  |
| Bamiyan_Food_Prop_Pomegranate | 0.09 x 0.09 x 0.09 | 1,500 | 600 / 194 | OK |  |
| Bamiyan_Food_Prop_ServingBoard | 0.61 x 0.04 x 0.44 | 1,500 | 600 / 194 | OK |  |
| Bamiyan_Chaikhana_LowTable | 0.72 x 0.23 x 0.49 | 1,472 | 736 / 368 | OK |  |
| Bamiyan_CookingPot_Basin | 0.45 x 0.08 x 0.45 | 864 | none | OK |  |
| Bamiyan_CookingPot_DungCake | 0.2 x 0.04 x 0.2 | 840 | none | OK |  |
| Bamiyan_Chaikhana_Mudbrick_01 | 0.28 x 0.09 x 0.15 | 768 | 306 / 138 | OK |  |
| Bamiyan_Chaikhana_Mudbrick_02 | 0.17 x 0.08 x 0.14 | 768 | 306 / 138 | OK |  |
| Bamiyan_Chaikhana_Lantern | 0.19 x 0.42 x 0.19 | 532 | 266 / 133 | OK |  |
| Bamiyan_CookingPot_Spoon | 0.4 x 0.03 x 0.05 | 404 | none | OK |  |

## Assets/Structures/Castle3

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| zuhak_portals_blender45_3 | 38.5 x 21.6 x 109.2 | 130,578 | 65,288 / 32,643 / 16,321 | OK |  |

## Assets/Structures/Gate

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| gate_collider_manual | 22.7 x 10.1 x 3.4 | 150,000 | 75,000 / 37,500 / 6,000 | UNUSED | test or helper model |

## Assets/Structures/Irrigation/Canal

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| GZ_Canal_L_CarBridge | 2.4 x 0.28 x 3.0 | 10,938 | 3,618 / 1,521 | OK |  |
| GZ_Canal_M_CarBridge | 2.2 x 0.27 x 3.0 | 10,784 | 3,688 / 1,521 | OK |  |
| GZ_Canal_S_CarBridge | 2.1 x 0.25 x 3.0 | 10,314 | 3,344 / 1,316 | OK |  |
| GZ_Canal_L_Bridge_1 | 1.1 x 0.29 x 1.0 | 5,404 | 2,126 / 1,021 | OK |  |
| GZ_Canal_M_Bridge_1 | 1.1 x 0.28 x 1.0 | 5,222 | 2,050 / 981 | OK |  |
| GZ_Canal_S_Bridge_1 | 0.95 x 0.26 x 1.0 | 4,761 | 1,918 / 970 | OK |  |
| GZ_Canal_S_T | 1.4 x 0.22 x 2.0 | 3,714 | 1,282 / 322 | OK |  |
| GZ_Canal_M_T | 1.5 x 0.22 x 2.0 | 3,586 | 1,282 / 322 | OK |  |
| GZ_Canal_L_T | 1.6 x 0.22 x 2.0 | 3,458 | 1,282 / 322 | OK |  |
| GZ_Canal_L_Start | 1.1 x 0.27 x 1.2 | 2,414 | 1,014 / 519 | OK |  |
| GZ_Canal_M_Start | 1.0 x 0.25 x 1.2 | 2,414 | 1,014 / 519 | OK |  |
| GZ_Canal_S_Start | 0.93 x 0.24 x 1.2 | 2,414 | 1,014 / 519 | OK |  |
| GZ_Canal_L_Outlet_L | 1.1 x 0.22 x 1.0 | 2,064 | 576 / 176 | OK |  |
| GZ_Canal_L_Outlet_R | 1.1 x 0.22 x 1.0 | 2,064 | 576 / 176 | OK |  |
| GZ_Canal_M_Outlet_L | 1.1 x 0.22 x 1.0 | 2,064 | 576 / 176 | OK |  |
| GZ_Canal_M_Outlet_R | 1.1 x 0.22 x 1.0 | 2,064 | 576 / 176 | OK |  |
| GZ_Canal_S_Outlet_L | 0.95 x 0.22 x 1.0 | 2,064 | 576 / 176 | OK |  |
| GZ_Canal_S_Outlet_R | 0.95 x 0.22 x 1.0 | 2,064 | 576 / 176 | OK |  |
| GZ_Canal_L_End | 1.1 x 0.22 x 1.2 | 1,264 | 356 / 107 | OK |  |
| GZ_Canal_M_End | 1.0 x 0.22 x 1.2 | 1,264 | 356 / 107 | OK |  |
| GZ_Canal_S_End | 0.93 x 0.22 x 1.2 | 1,264 | 356 / 107 | OK |  |
| GZ_Canal_L_Curve_10_L | 1.2 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Curve_10_R | 1.2 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Curve_15_L | 1.2 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Curve_15_R | 1.2 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Curve_30_L | 1.3 x 0.22 x 1.2 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Curve_30_R | 1.3 x 0.22 x 1.2 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Curve_5_L | 1.2 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Curve_5_R | 1.2 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Narrow | 1.1 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_10_L | 1.1 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_10_R | 1.1 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_15_L | 1.1 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_15_R | 1.1 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_30_L | 1.2 x 0.22 x 1.2 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_30_R | 1.2 x 0.22 x 1.2 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_5_L | 1.1 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Curve_5_R | 1.1 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Narrow | 1.0 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_M_Widen | 1.1 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_10_L | 1.0 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_10_R | 1.0 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_15_L | 1.1 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_15_R | 1.1 x 0.22 x 1.1 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_30_L | 1.1 x 0.22 x 1.2 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_30_R | 1.1 x 0.22 x 1.2 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_5_L | 0.97 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Curve_5_R | 0.97 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_S_Widen | 1.0 x 0.22 x 1.0 | 1,164 | 324 / 100 | OK |  |
| GZ_Canal_L_Straight_1 | 1.1 x 0.22 x 1.0 | 1,150 | 318 / 98 | OK |  |
| GZ_Canal_M_Straight_1 | 1.0 x 0.22 x 1.0 | 1,150 | 318 / 98 | OK |  |
| GZ_Canal_S_Straight_1 | 0.94 x 0.22 x 1.0 | 1,150 | 318 / 98 | OK |  |

## Assets/Structures/Irrigation/Graben

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Graben_BERM_L | 0.5 x 0.38 x 1.9 | 1,024 | 320 / 80 | OK |  |
| Graben_BERM_R | 0.5 x 0.38 x 1.9 | 1,024 | 320 / 80 | OK |  |

## Assets/Tunnels/Cave

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_Statue_GruppeAdler | 0.82 x 0.95 x 0.45 | 12,000 | 4,999 / 1,999 / 945 | DONE | was 31,630, installed 2026-12-23, not yet seen in the engine |
| TT_Cave_WaterPlane | 1.0 x 0.01 x 1.0 | 4 | none | OK |  |
| TT_Cave_WaterPlane_Rect | 1.0 x 0.01 x 6.0 | 4 | none | OK |  |

## Assets/Tunnels/Cave/Deco

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_Deco_Curtain_XXL | 5.7 x 4.1 x 2.2 | 14,396 | 2,108 / 436 | OK |  |
| TT_Deco_Curtain_XL | 3.6 x 2.6 x 1.6 | 9,596 | 1,596 / 356 | OK |  |
| TT_Deco_ColumnB_XXL | 2.9 x 8.8 x 2.6 | 9,500 | 4,274 / 1,710 | OK |  |
| TT_Deco_ColumnC_XXL | 7.5 x 8.8 x 5.2 | 9,500 | 4,274 / 1,710 | OK |  |
| TT_Deco_Column_XXL | 5.0 x 8.8 x 3.8 | 9,500 | 4,274 / 1,710 | OK |  |
| TT_Deco_Flowstone_XL | 4.4 x 5.7 x 1.2 | 9,000 | 4,050 / 1,620 | OK |  |
| TT_Deco_StalactiteB_XXL | 6.5 x 4.9 x 1.8 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_StalactiteC_XXL | 5.6 x 6.2 x 4.0 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_StalactiteD_XXL | 4.3 x 3.7 x 3.6 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_Stalactite_XXL | 3.8 x 4.9 x 3.5 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_StalagmiteB_XXL | 7.4 x 3.5 x 6.3 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_StalagmiteC_XXL | 2.5 x 6.8 x 1.6 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_StalagmiteD_XXL | 7.7 x 4.5 x 2.3 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_StalagmiteE_XXL | 5.1 x 5.0 x 5.1 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_Stalagmite_XXL | 4.2 x 4.6 x 4.0 | 8,500 | 3,824 / 1,530 | OK |  |
| TT_Deco_Gour_XL | 4.9 x 0.68 x 7.9 | 8,000 | 3,600 / 1,440 | OK |  |
| TT_Deco_ColumnB_XL | 2.6 x 6.3 x 2.1 | 7,000 | 3,150 / 1,260 | OK |  |
| TT_Deco_ColumnC_XL | 5.4 x 6.3 x 4.3 | 7,000 | 3,150 / 1,260 | OK |  |
| TT_Deco_Column_XL | 3.6 x 6.3 x 2.5 | 7,000 | 3,150 / 1,260 | OK |  |
| TT_Deco_Curtain_L | 2.2 x 1.4 x 1.1 | 6,396 | 1,292 / 356 | OK |  |
| TT_Deco_Boulders_XXL | 8.4 x 3.2 x 9.3 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_StalactiteC_XL | 2.8 x 3.9 x 2.3 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_StalactiteD_XL | 2.7 x 2.4 x 2.6 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_Stalactite_XL | 2.4 x 2.9 x 2.6 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_StalagmiteB_XL | 5.5 x 2.2 x 4.0 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_StalagmiteC_XL | 1.9 x 4.3 x 1.2 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_StalagmiteD_XL | 5.2 x 2.9 x 1.5 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_StalagmiteE_XL | 4.0 x 3.2 x 3.4 | 6,000 | 2,700 / 1,080 | OK |  |
| TT_Deco_StalactiteB_XL | 4.7 x 2.8 x 1.1 | 5,998 | 2,700 / 1,080 | OK |  |
| TT_Deco_Stalagmite_XL | 2.7 x 2.9 x 2.3 | 5,998 | 2,700 / 1,080 | OK |  |
| TT_Deco_Flowstone_L | 3.0 x 3.8 x 1.0 | 5,600 | 2,520 / 1,008 | OK |  |
| TT_Deco_Gour_L | 4.0 x 0.5 x 2.5 | 5,600 | 2,520 / 1,008 | OK |  |
| TT_Deco_ColumnB_L | 1.8 x 4.5 x 1.2 | 5,200 | 2,340 / 936 | OK |  |
| TT_Deco_ColumnC_L | 3.2 x 4.5 x 2.5 | 5,200 | 2,340 / 936 | OK |  |
| TT_Deco_Column_L | 1.9 x 4.5 x 1.8 | 5,200 | 2,340 / 936 | OK |  |
| TT_Deco_Boulders_XL | 5.8 x 2.2 x 5.1 | 4,500 | 2,024 / 810 | OK |  |
| TT_Deco_StalactiteB_L | 2.8 x 1.6 x 0.69 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_StalactiteC_L | 1.6 x 2.2 x 1.4 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_StalactiteD_L | 1.9 x 1.1 x 1.7 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_Stalactite_L | 1.2 x 1.8 x 1.2 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_StalagmiteB_L | 2.8 x 1.3 x 2.5 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_StalagmiteC_L | 1.1 x 2.4 x 0.75 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_StalagmiteD_L | 3.2 x 1.6 x 0.82 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_StalagmiteE_L | 2.1 x 1.8 x 1.8 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_Stalagmite_L | 1.6 x 1.6 x 1.7 | 4,200 | 1,890 / 756 | OK |  |
| TT_Deco_CandlesB_L | 1.6 x 0.51 x 1.4 | 3,800 | 1,710 / 684 | OK |  |
| TT_Deco_Candles_L | 1.4 x 0.57 x 1.5 | 3,800 | 1,710 / 684 | OK |  |
| TT_Deco_ColumnB_M | 1.1 x 3.4 x 0.82 | 3,800 | 1,710 / 684 | OK |  |
| TT_Deco_ColumnC_M | 2.2 x 3.4 x 1.7 | 3,800 | 1,710 / 684 | OK |  |
| TT_Deco_Column_M | 1.5 x 3.4 x 1.2 | 3,800 | 1,710 / 684 | OK |  |
| TT_Deco_Gour_M | 2.0 x 0.41 x 2.1 | 3,600 | 1,620 / 648 | OK |  |
| TT_Deco_Curtain_M | 1.4 x 1.0 x 0.64 | 3,356 | 828 / 204 | OK |  |
| TT_Deco_Straws_XL | 1.7 x 2.0 x 1.7 | 3,240 | 780 / 189 | OK |  |
| TT_Deco_BouldersB_L | 2.8 x 1.3 x 3.3 | 3,200 | 1,440 / 576 | OK |  |
| TT_Deco_Boulders_L | 2.9 x 1.4 x 3.2 | 3,200 | 1,440 / 576 | OK |  |
| TT_Deco_Flowstone_M | 2.1 x 2.5 x 0.97 | 3,200 | 1,440 / 576 | OK |  |
| TT_Deco_CandlesB_M | 1.0 x 0.38 x 0.91 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_Candles_M | 1.1 x 0.39 x 0.83 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_ColumnB_S | 0.68 x 2.5 x 0.56 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_ColumnC_S | 1.6 x 2.5 x 1.1 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_Column_S | 0.79 x 2.5 x 0.71 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_StalactiteB_M | 1.5 x 1.0 x 0.39 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_StalactiteC_M | 1.2 x 1.2 x 0.86 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_StalactiteD_M | 1.2 x 0.76 x 1.1 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_StalagmiteB_M | 1.6 x 0.85 x 1.3 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_StalagmiteC_M | 0.75 x 1.4 x 0.47 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_StalagmiteD_M | 1.7 x 0.97 x 0.51 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_StalagmiteE_M | 1.5 x 1.1 x 1.3 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_Stalagmite_M | 0.85 x 0.99 x 0.89 | 2,600 | 1,170 / 468 | OK |  |
| TT_Deco_Stalactite_M | 0.88 x 1.0 x 1.0 | 2,598 | 1,170 / 468 | OK |  |
| TT_Deco_Gour_S | 1.1 x 0.32 x 0.93 | 2,200 | 990 / 396 | OK |  |
| TT_Deco_Straws_L | 0.98 x 1.2 x 1.0 | 2,160 | 520 / 126 | OK |  |
| TT_Deco_BouldersB_M | 1.8 x 0.64 x 1.5 | 1,800 | 810 / 324 | OK |  |
| TT_Deco_Boulders_M | 1.9 x 0.7 x 2.0 | 1,800 | 810 / 324 | OK |  |
| TT_Deco_CandlesB_S | 0.5 x 0.34 x 0.56 | 1,600 | 720 / 288 | OK |  |
| TT_Deco_Candles_S | 0.8 x 0.35 x 0.53 | 1,600 | 720 / 288 | OK |  |
| TT_Deco_Flowstone_S | 1.2 x 1.4 x 0.84 | 1,600 | 720 / 288 | OK |  |
| TT_Deco_Curtain_S | 0.76 x 0.59 x 0.34 | 1,580 | 428 / 156 | OK |  |
| TT_Deco_Straws_M | 0.58 x 0.75 x 0.63 | 1,404 | 320 / 81 | OK |  |
| TT_Deco_StalactiteB_S | 0.91 x 0.51 x 0.27 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_StalactiteC_S | 0.69 x 0.69 x 0.53 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_StalactiteD_S | 0.65 x 0.43 x 0.55 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_Stalactite_S | 0.64 x 0.59 x 0.53 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_StalagmiteC_S | 0.44 x 0.76 x 0.26 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_StalagmiteD_S | 0.85 x 0.55 x 0.32 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_StalagmiteE_S | 0.85 x 0.61 x 0.68 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_Stalagmite_S | 0.63 x 0.55 x 0.67 | 1,400 | 630 / 260 | OK |  |
| TT_Deco_StalagmiteB_S | 1.0 x 0.5 x 0.74 | 1,398 | 630 / 260 | OK |  |
| TT_Deco_BouldersB_S | 0.64 x 0.49 x 0.82 | 900 | 600 / 260 | OK |  |
| TT_Deco_Boulders_S | 1.1 x 0.4 x 0.68 | 900 | 600 / 260 | OK |  |
| TT_Deco_Straws_S | 0.33 x 0.36 x 0.37 | 756 | 180 / 36 | OK |  |

## Assets/Tunnels/Cave/Islands

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_IslandTest_Slab | 9.4 x 1.9 x 9.2 | 31,500 | none | UNUSED | test or helper model |
| TT_Island_I1 | 3.5 x 2.1 x 3.3 | 16,796 | 6,108 / 1,832 | OK |  |
| TT_Island_I2 | 3.1 x 2.4 x 3.1 | 15,450 | 5,617 / 1,685 | OK |  |
| TT_Island_I3 | 3.0 x 1.9 x 3.0 | 13,921 | 5,061 / 1,517 | OK |  |

## Assets/Tunnels/Cave/Modular

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_Cave_Shell_Collapse | 28.2 x 12.9 x 31.8 | 60,347 | 34,197 / 17,093 | DONE | was 201,240, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Switchback | 22.6 x 17.6 x 31.5 | 60,030 | 33,993 / 16,994 | DONE | was 200,126, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Hall_Lake | 36.5 x 14.7 x 28.5 | 59,925 | 33,907 / 16,951 | DONE | was 200,105, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Lake | 37.3 x 14.5 x 29.2 | 59,880 | 33,875 / 16,936 | DONE | was 199,912, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_NuttyPutty | 32.3 x 26.6 x 41.1 | 52,550 | 27,798 / 13,868 | DONE | was 186,418, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Travertine | 14.2 x 8.7 x 29.6 | 52,108 | 29,110 / 14,594 | DONE | was 178,297, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Cascade | 21.4 x 13.7 x 21.2 | 49,401 | 27,969 / 13,967 | DONE | was 164,849, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Cleft | 13.0 x 12.9 x 20.2 | 38,941 | 22,015 / 11,000 | DONE | was 130,102, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Tri | 19.0 x 8.8 x 18.3 | 37,507 | 21,225 / 10,589 | DONE | was 125,291, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Shell_Sump | 16.5 x 8.7 x 15.0 | 29,315 | 16,567 / 8,247 | DONE | was 97,889, relief baked to its own NMO, installed 2026-12-24, not yet seen in the engine |
| TT_Cave_Link_04_Terraces_Right | 10.6 x 9.0 x 25.4 | 95,270 | 28,580 / 16,194 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_03_TwinLobe_Right | 11.1 x 9.2 x 25.5 | 94,420 | 28,326 / 16,050 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_04_Terraces_Left | 11.1 x 9.1 x 25.4 | 94,328 | 28,298 / 16,034 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_05_Blister_Right | 11.2 x 9.2 x 25.9 | 93,632 | 28,088 / 15,916 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_02_Teardrop_Right | 11.0 x 9.1 x 25.1 | 93,360 | 28,008 / 15,870 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_01_Fissure_Left | 11.1 x 9.2 x 25.3 | 93,322 | 27,996 / 15,864 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_01_Fissure_Right | 10.9 x 9.3 x 24.9 | 93,108 | 27,932 / 15,828 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_08_DipLens_Left | 11.0 x 9.2 x 24.2 | 92,974 | 27,892 / 15,804 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_03_TwinLobe_Left | 10.9 x 9.3 x 25.3 | 92,868 | 27,860 / 15,786 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_05_Blister_Left | 11.1 x 9.1 x 25.9 | 92,514 | 27,754 / 15,726 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_09_Skylight_Right | 11.0 x 9.3 x 26.6 | 92,378 | 27,712 / 15,704 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_02_Teardrop_Left | 10.9 x 9.1 x 24.2 | 92,376 | 27,712 / 15,702 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_06_Keyhole_Right | 10.9 x 9.2 x 25.9 | 92,306 | 27,690 / 15,692 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_08_DipLens_Right | 11.3 x 9.2 x 23.9 | 91,868 | 27,560 / 15,616 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_06_Keyhole_Left | 11.1 x 9.2 x 24.4 | 91,652 | 27,494 / 15,580 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_09_Skylight_Left | 10.9 x 9.0 x 26.2 | 91,358 | 27,406 / 15,530 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Shell_Bubble | 15.6 x 8.4 x 14.9 | 89,984 | 26,982 / 15,284 | OK |  |
| TT_Cave_Link_10_UnderCutCrawl_Left | 10.8 x 9.3 x 25.4 | 89,552 | 26,864 / 15,222 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_10_UnderCutCrawl_Right | 10.9 x 9.4 x 25.2 | 89,546 | 26,862 / 15,222 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_07_Porch_Right | 11.1 x 9.2 x 23.4 | 88,168 | 26,450 / 14,988 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Link_07_Porch_Left | 11.1 x 9.3 x 23.6 | 87,910 | 26,372 / 14,944 | UNUSED | replaced by the ~6k baked links |
| TT_Cave_Shell_Shelves | 22.5 x 28.9 x 25.7 | 62,268 | 18,631 / 10,527 | OK |  |
| TT_Cave_Shell_Gallery | 22.9 x 18.7 x 28.9 | 61,834 | 18,452 / 10,396 | OK |  |
| TT_Cave_Shell_Tiers | 25.2 x 19.8 x 24.8 | 61,161 | 18,163 / 10,177 | OK |  |
| TT_Cave_Shell_Undercut | 24.2 x 17.1 x 20.3 | 60,470 | 18,102 / 10,234 | OK |  |
| TT_Cave_Plug_Blister | 9.4 x 7.2 x 4.7 | 8,000 | 2,400 / 1,360 | OK |  |
| TT_Cave_Plug_Hood | 9.5 x 7.6 x 4.7 | 8,000 | 2,400 / 1,360 | OK |  |
| TT_Cave_Plug_Slump | 10.3 x 6.7 x 4.7 | 8,000 | 2,400 / 1,360 | OK |  |
| TT_Cave_Plug_Drape | 9.8 x 7.9 x 4.7 | 7,999 | 2,399 / 1,359 | OK |  |
| TT_Cave_Plug_Wedge | 10.1 x 6.8 x 4.7 | 7,998 | 2,398 / 1,358 | OK |  |
| TT_Cave_Plug_Twin | 10.7 x 6.7 x 4.7 | 7,997 | 2,399 / 1,359 | OK |  |
| TT_Cave_Plug_Talus | 8.9 x 6.5 x 4.7 | 7,995 | 2,397 / 1,359 | OK |  |
| TT_Cave_Plug_Apron | 11.0 x 7.8 x 4.7 | 7,990 | 2,396 / 1,358 | OK |  |
| TT_Cave_Plug_Columns | 9.9 x 6.6 x 4.7 | 7,964 | 2,388 / 1,352 | OK |  |
| TT_Cave_Link_10_UnderCutCrawl | 7.4 x 7.0 x 9.4 | 6,292 | 2,202 / 754 | OK |  |
| TT_Cave_Link_05_Blister | 7.1 x 7.0 x 9.6 | 6,282 | 2,198 / 752 | OK |  |
| TT_Cave_Link_04_Terraces | 7.5 x 6.7 x 8.6 | 6,124 | 2,142 / 732 | OK |  |
| TT_Cave_Link_03_TwinLobe | 7.6 x 6.8 x 9.0 | 6,024 | 2,108 / 722 | OK |  |
| TT_Cave_Link_08_DipLens | 7.3 x 6.9 x 8.2 | 5,774 | 2,020 / 692 | OK |  |
| TT_Cave_Link_09_Skylight | 7.4 x 6.8 x 8.2 | 5,692 | 1,992 / 682 | OK |  |
| TT_Cave_Link_01_Fissure | 7.4 x 7.0 x 8.1 | 5,686 | 1,990 / 682 | OK |  |
| TT_Cave_Link_02_Teardrop | 7.6 x 6.9 x 7.9 | 5,660 | 1,980 / 678 | OK |  |
| TT_Cave_Link_07_Porch | 7.2 x 6.9 x 8.0 | 5,638 | 1,972 / 676 | OK |  |
| TT_Cave_Link_06_Keyhole | 7.2 x 6.8 x 8.2 | 5,618 | 1,966 / 674 | OK |  |
| TT_Cave_Mouthpiece_C_03_TwinLobe | 7.3 x 6.8 x 6.2 | 3,582 | 1,252 / 428 | OK |  |
| TT_Cave_Mouthpiece_C_04_Terraces | 7.0 x 6.6 x 6.0 | 3,450 | 1,206 / 414 | OK |  |
| TT_Cave_Mouthpiece_S_01_Fissure | 7.1 x 6.8 x 5.8 | 3,370 | 1,178 / 404 | OK |  |
| TT_Cave_Mouthpiece_C_07_Porch | 7.2 x 6.7 x 5.4 | 3,328 | 1,164 / 398 | OK |  |
| TT_Cave_Mouthpiece_C_02_Teardrop | 7.4 x 6.7 x 5.7 | 3,316 | 1,160 / 396 | OK |  |
| TT_Cave_Mouthpiece_C_08_DipLens | 7.2 x 6.7 x 5.8 | 3,312 | 1,158 / 396 | OK |  |
| TT_Cave_Mouthpiece_P_05_Blister | 6.7 x 7.0 x 6.3 | 3,312 | 1,156 / 394 | OK |  |
| TT_Cave_Mouthpiece_S_06_Keyhole | 7.2 x 6.8 x 5.5 | 3,304 | 1,156 / 396 | OK |  |
| TT_Cave_Mouthpiece_P_10_UnderCutCrawl | 7.0 x 7.0 x 6.3 | 3,284 | 1,148 / 394 | OK |  |
| TT_Cave_Mouthpiece_C_09_Skylight | 7.2 x 6.8 x 5.7 | 3,226 | 1,128 / 386 | OK |  |
| TT_Cave_Wire_Hook | 0.09 x 0.16 x 0.09 | 592 | none | OK |  |
| TT_Cave_Wire_Ring | 0.07 x 0.07 x 0.01 | 320 | none | OK |  |
| TT_Cave_Wire_Pin_10 | 0.08 x 0.08 x 0.08 | 88 | none | OK |  |
| TT_Cave_Wire_Pin_18 | 0.08 x 0.16 x 0.08 | 88 | none | OK |  |
| TT_Cave_Wire_Pin_30 | 0.08 x 0.28 x 0.08 | 88 | none | OK |  |
| TT_Cave_Wire_Pin_45 | 0.08 x 0.43 x 0.08 | 88 | none | OK |  |
| TT_Cave_Wire_Pin_65 | 0.08 x 0.63 x 0.08 | 88 | none | OK |  |

## Assets/Tunnels/Karez

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| K_Outlet | 3.3 x 3.5 x 16.3 | 28,920 | none | NO LODS | LOD0 fine, add a LOD chain |
| K_Side_C_L | 4.2 x 3.4 x 4.6 | 27,868 | none | NO LODS | LOD0 fine, add a LOD chain |
| K_Side_C_R | 4.2 x 3.4 x 4.6 | 27,764 | none | NO LODS | LOD0 fine, add a LOD chain |
| Karez_ShaftHead | 10.0 x 2.0 x 10.0 | 19,008 | 6,480 / 1,728 | OK |  |
| Trans_K_C | 3.2 x 3.4 x 3.8 | 18,398 | none | NO LODS | LOD0 fine, add a LOD chain |
| K_Shaft | 3.1 x 3.4 x 4.6 | 17,022 | none | NO LODS | LOD0 fine, add a LOD chain |
| Karez_ShaftCollar | 2.2 x 3.4 x 2.0 | 16,938 | none | NO LODS | LOD0 fine, add a LOD chain |
| K_Straight_4 | 3.1 x 3.4 x 4.6 | 15,332 | none | NO LODS | LOD0 fine, add a LOD chain |
| K_Curve_30_L | 4.1 x 3.4 x 5.1 | 14,970 | none | NO LODS | LOD0 fine, add a LOD chain |
| K_Curve_30_R | 4.1 x 3.4 x 5.1 | 14,968 | none | NO LODS | LOD0 fine, add a LOD chain |
| Karez_ShaftCollar_25 | 2.2 x 2.5 x 2.1 | 14,906 | none | NO LODS | LOD0 fine, add a LOD chain |
| Karez_ShaftCollar_17 | 2.1 x 1.7 x 2.0 | 8,266 | none | NO LODS | LOD0 fine, add a LOD chain |
| Karez_ShaftSeg_4 | 2.2 x 4.1 x 2.2 | 5,992 | none | NO LODS | LOD0 fine, add a LOD chain |
| K_Outlet_Bed | 3.3 x 0.82 x 5.8 | 4,352 | none | NO LODS | LOD0 fine, add a LOD chain |
| Karez_ShaftSeg_2 | 2.2 x 2.0 x 2.2 | 3,048 | none | NO LODS | LOD0 fine, add a LOD chain |

## Assets/Tunnels/Rooms

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_Room_CliffDwelling | 8.0 x 4.6 x 7.7 | 30,846 | 15,422 / 7,710 | OK |  |
| TT_Room_Alcove | 10.9 x 5.0 x 9.8 | 26,000 | 13,000 / 9,492 | OK |  |

## Assets/Tunnels/Rooms/Props

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Room_FrontScreen | 3.6 x 2.8 x 0.22 | 16,996 | 8,498 / 4,248 | OK |  |
| Room_LatrinePit | 1.8 x 0.44 x 1.6 | 4,622 | 2,311 / 1,154 | OK |  |
| Room_StovePipe | 0.43 x 3.5 x 3.1 | 4,580 | 2,290 / 1,144 | OK |  |
| Room_BunkLog | 1.1 x 1.9 x 2.2 | 3,238 | 1,618 / 809 | OK |  |
| Room_FireRing | 1.2 x 0.18 x 1.2 | 940 | 470 / 234 | OK |  |
| Room_PitCover | 1.1 x 0.1 x 1.8 | 144 | 72 / 36 | OK |  |

## Assets/Tunnels/TT

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_P_Dogleg_L_Rock | 7.6 x 2.8 x 4.1 | 45,550 | 28,312 / 18,864 / 16,104 | DONE | was 172,894, installed 2026-12-23, not yet seen in the engine |
| TT_P_Dogleg_R_Rock | 7.6 x 2.8 x 4.1 | 45,148 | 27,888 / 18,468 / 15,948 | DONE | was 170,096, installed 2026-12-23, not yet seen in the engine |
| TT_Trans_S_P_Rock | 3.4 x 4.0 x 3.5 | 35,982 | 21,664 / 15,368 / 13,164 | DONE | was 160,693, installed 2026-12-23, not yet seen in the engine |
| TT_P_Straight_4_Rock | 3.0 x 2.8 x 4.5 | 34,036 | 20,478 / 13,854 / 11,954 | DONE | was 159,159, installed 2026-12-23, not yet seen in the engine |
| TT_Trans_C_P_Rock | 3.2 x 3.4 x 3.5 | 28,262 | 18,286 / 12,924 / 11,504 | DONE | was 131,051, installed 2026-12-23, not yet seen in the engine |
| TT_P_Turn90_Rock | 3.5 x 2.8 x 3.5 | 27,480 | 16,648 / 12,376 / 10,728 | DONE | was 120,221, installed 2026-12-23, not yet seen in the engine |
| TT_P_Straight_2_Rock | 3.0 x 2.8 x 2.5 | 20,996 | 13,346 / 9,724 / 8,672 | DONE | was 85,869, installed 2026-12-23, not yet seen in the engine |
| TT_Entry_Horizontal | 14.9 x 14.2 x 5.6 | 39,092 | 13,682 / 4,690 / 2,852 | OK |  |
| TT_Junction | 6.2 x 4.3 x 6.3 | 32,772 | 11,470 / 7,188 | OK |  |
| TT_Room_Crossroads | 9.1 x 4.4 x 9.3 | 31,912 | 16,096 / 7,048 | OK |  |
| TT_C_Entry_Horizontal | 12.7 x 12.7 x 5.6 | 31,294 | 10,952 / 3,754 / 2,342 | OK |  |
| TT_Room_Shura | 9.9 x 4.3 x 8.4 | 28,192 | 14,218 / 5,582 | OK |  |
| TT_Room | 8.1 x 4.5 x 9.0 | 28,104 | 14,174 / 6,586 | OK |  |
| TT_Room_Cache | 9.4 x 4.0 x 9.3 | 27,370 | 13,804 / 5,280 | OK |  |
| TT_Room_Ambush | 8.0 x 4.1 x 9.9 | 27,104 | 13,584 / 5,250 | OK |  |
| TT_P_Entry_Horizontal | 10.7 x 10.4 x 5.7 | 26,672 | 9,444 / 3,200 / 2,356 | OK |  |
| TT_Room_Barracks | 12.1 x 4.1 x 9.0 | 26,018 | 12,768 / 5,278 | OK |  |
| TT_Room_Aid | 9.6 x 4.3 x 9.1 | 25,516 | 12,868 / 5,210 | OK |  |
| TT_Entry_Incline | 15.9 x 7.2 x 14.3 | 25,230 | 8,830 / 3,026 | OK |  |
| TT_C_Junction | 5.8 x 3.4 x 5.9 | 24,656 | 8,628 / 5,514 | OK |  |
| TT_Room_Commander | 8.8 x 4.1 x 8.6 | 24,646 | 12,116 / 5,376 | OK |  |
| TT_Room_Cells | 9.5 x 4.0 x 7.0 | 24,272 | 12,480 / 4,926 | OK |  |
| TT_Entry_Cliff | 3.4 x 8.0 x 13.3 | 23,906 | 8,366 / 2,868 | OK |  |
| TT_P_Junction | 5.3 x 2.8 x 5.3 | 22,270 | 7,794 / 5,116 | OK |  |
| TT_Room_Guardpost | 7.0 x 4.0 x 8.2 | 21,308 | 10,746 / 4,606 | OK |  |
| TT_Dogleg_R_C | 8.0 x 4.8 x 4.7 | 20,878 | 7,306 / 5,030 | OK |  |
| TT_Dogleg_L_C | 8.0 x 4.8 x 4.7 | 20,822 | 7,286 / 5,040 | OK |  |
| TT_Room_Prayer | 7.2 x 4.2 x 7.2 | 20,818 | 10,500 / 4,658 | OK |  |
| TT_Room_Sleeping | 6.7 x 4.2 x 9.1 | 20,146 | 10,160 / 4,282 | OK |  |
| TT_Room_Kitchen | 7.1 x 5.9 x 6.1 | 19,742 | 9,310 / 4,314 | OK |  |
| TT_Dogleg_R | 8.0 x 4.4 x 4.2 | 19,080 | 6,678 / 4,680 | OK |  |
| TT_Dogleg_L | 8.0 x 4.4 x 4.2 | 19,038 | 6,662 / 4,662 | OK |  |
| TT_Turn90_Wide | 5.0 x 4.8 x 5.2 | 18,354 | 6,422 / 4,714 | OK |  |
| TT_Dogleg_R_A | 8.0 x 4.2 x 4.2 | 17,930 | 6,274 / 4,678 | OK |  |
| TT_Dogleg_L_A | 8.0 x 4.2 x 4.2 | 17,928 | 6,274 / 4,678 | OK |  |
| TT_Straight_Wide | 4.0 x 4.8 x 5.6 | 16,774 | 5,870 / 4,498 | OK |  |
| TT_C_Entry_Cliff | 3.2 x 6.8 x 12.3 | 16,402 | 5,740 / 1,968 | OK |  |
| TT_Turn90_C | 3.8 x 4.5 x 3.8 | 15,784 | 5,746 | OK |  |
| TT_Turn90 | 3.8 x 4.4 x 3.8 | 15,456 | 5,714 | OK |  |
| TT_Room_Armory | 7.7 x 4.0 x 8.2 | 15,442 | 7,788 / 3,442 / 2,246 | OK |  |
| TT_Curve_5_C | 4.0 x 4.8 x 4.7 | 15,172 | 5,320 | OK |  |
| TT_Slope_C | 3.9 x 5.6 x 4.6 | 15,036 | 5,308 | OK |  |
| TT_Turn90_A | 3.8 x 4.1 x 3.8 | 15,024 | 5,792 | OK |  |
| TT_Straight_4_C | 4.0 x 4.7 x 4.6 | 14,952 | 5,298 | OK |  |
| TT_Curve_10_C | 4.3 x 4.6 x 4.8 | 14,936 | 5,284 | OK |  |
| TT_Straight_4 | 3.4 x 4.2 x 4.6 | 14,822 | 5,336 | OK |  |
| TT_Slope | 3.4 x 5.2 x 4.6 | 14,740 | 5,272 | OK |  |
| TT_Straight_Narrow | 3.4 x 4.1 x 4.6 | 14,698 | 5,364 | OK |  |
| TT_Straight_4_A | 3.4 x 4.1 x 4.6 | 14,690 | 5,336 | OK |  |
| TT_Curve_5 | 3.6 x 4.4 x 4.7 | 14,630 | 5,288 | OK |  |
| TT_Curve_15_C | 4.1 x 4.8 x 4.9 | 14,606 | 5,388 | OK |  |
| TT_Curve_10 | 3.8 x 4.4 x 4.8 | 14,504 | 5,236 | OK |  |
| TT_Curve_5_A | 3.6 x 4.2 x 4.7 | 14,388 | 5,322 | OK |  |
| TT_Curve_15 | 3.9 x 4.4 x 4.9 | 14,342 | 5,334 | OK |  |
| TT_Slope_A | 3.4 x 5.2 x 4.6 | 14,316 | 5,262 | OK |  |
| TT_Curve_10_A | 3.8 x 4.1 x 4.8 | 14,106 | 5,256 | OK |  |
| TT_Curve_15_A | 3.9 x 4.2 x 4.9 | 13,992 | 5,344 | OK |  |
| TT_P_Entry_Cliff | 3.0 x 5.5 x 10.8 | 13,388 | 4,684 / 1,722 | OK |  |
| TT_C_Dogleg_R | 7.8 x 3.4 x 4.2 | 13,202 | 4,620 / 3,536 | OK |  |
| TT_C_Dogleg_L | 7.8 x 3.4 x 4.2 | 13,178 | 4,612 / 3,534 | OK |  |
| TT_P_Dogleg_R | 7.6 x 2.8 x 4.1 | 12,168 | 4,258 / 3,214 | OK |  |
| TT_P_Dogleg_L | 7.6 x 2.8 x 4.1 | 12,128 | 4,244 / 3,228 | OK |  |
| TT_Straight_2 | 3.4 x 4.4 x 2.6 | 11,900 | 5,356 | OK |  |
| TT_Trans_S_C | 3.4 x 4.0 x 3.6 | 11,676 | 4,652 | OK |  |
| TT_Trans_S_P | 3.4 x 4.0 x 3.5 | 11,342 | 4,808 | OK |  |
| TT_Straight_1 | 3.4 x 4.0 x 1.6 | 10,506 | 5,322 | OK |  |
| TT_C_Straight_4 | 3.2 x 3.4 x 4.6 | 10,440 | 4,028 | OK |  |
| TT_C_Slope | 3.2 x 4.4 x 4.6 | 10,436 | 4,002 | OK |  |
| TT_Trans_C_P | 3.2 x 3.4 x 3.5 | 10,090 | 3,912 | OK |  |
| TT_C_Turn90 | 3.7 x 3.4 x 3.7 | 10,060 | 4,386 | OK |  |
| TT_P_Straight_4 | 3.0 x 2.8 x 4.5 | 9,632 | 3,730 | OK |  |
| TT_P_Slope | 3.0 x 3.6 x 4.5 | 9,590 | 3,720 | OK |  |
| TT_P_Turn90 | 3.5 x 2.8 x 3.5 | 9,120 | 3,930 | OK |  |
| TT_C_Straight_2 | 3.2 x 3.4 x 2.6 | 8,196 | 4,050 | OK |  |
| TT_P_Straight_2 | 3.0 x 2.8 x 2.5 | 7,524 | 3,662 | OK |  |
| TT_End | 3.4 x 4.0 x 1.7 | 6,956 | 2,966 | OK |  |
| TT_C_End | 3.2 x 3.4 x 2.5 | 5,664 | 2,314 | OK |  |
| TT_Plug_StorageNiche | 2.8 x 3.3 x 1.8 | 5,498 | 2,748 / 1,374 | OK |  |
| TT_P_End | 3.0 x 2.8 x 2.5 | 5,244 | 2,082 | OK |  |

## Assets/Tunnels/TT/Support

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_Sup_Collapse_Crouch | 2.3 x 2.9 x 3.2 | 40,402 | 17,642 / 6,304 / 5,320 | DONE | was 138,754, installed 2026-12-23, not yet seen in the engine |
| TT_Sup_Collapse_Prone | 2.3 x 2.9 x 3.2 | 40,630 | 17,096 / 6,558 / 5,600 | DONE | was 134,202, installed 2026-12-23, not yet seen in the engine |
| TT_Sup_Collapse_Blocked | 2.3 x 2.9 x 4.5 | 35,126 | 13,482 / 4,930 / 3,948 | DONE | was 114,570, installed 2026-12-23, not yet seen in the engine |
| TT_Sup_Frame_C | 1.8 x 2.7 x 1.2 | 24,268 | 9,412 / 2,340 / 1,960 | DONE | was 93,288, installed 2026-12-23, not yet seen in the engine |
| TT_Sup_Frame_B | 1.8 x 2.7 x 1.1 | 21,190 | 7,742 / 2,294 / 1,940 | DONE | was 88,898, installed 2026-12-23, not yet seen in the engine |
| TT_Sup_Frame_A | 1.8 x 2.7 x 1.2 | 17,092 | 6,478 / 1,868 / 1,532 | DONE | was 80,648, installed 2026-12-23, not yet seen in the engine |
| TT_Sup_Detail_Dogleg_R_A | 6.2 x 3.3 x 3.5 | 16,440 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Dogleg_R | 6.3 x 3.1 x 3.5 | 16,080 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Dogleg_R_C | 6.8 x 3.5 x 3.8 | 16,080 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Dogleg_L_C | 6.8 x 3.5 x 3.8 | 15,960 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Dogleg_L | 6.4 x 3.1 x 3.5 | 15,840 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Dogleg_L_A | 6.3 x 3.3 x 3.5 | 15,840 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Straight_Wide | 3.2 x 3.5 x 4.8 | 11,840 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Turn90_Wide | 4.2 x 3.4 x 4.4 | 11,620 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Slope_A | 1.9 x 4.0 x 3.8 | 10,360 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Slope | 2.6 x 3.8 x 3.8 | 10,300 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Straight_4 | 2.6 x 2.9 x 3.8 | 10,000 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_10_A | 2.1 x 3.2 x 3.9 | 9,960 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_15 | 2.5 x 3.1 x 4.0 | 9,960 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Slope_C | 3.1 x 4.2 x 3.8 | 9,940 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Straight_4_A | 1.9 x 3.2 x 3.8 | 9,880 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Straight_4_C | 3.1 x 3.4 x 3.8 | 9,880 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Straight_Narrow | 1.9 x 3.3 x 3.8 | 9,880 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_15_A | 2.2 x 3.3 x 3.9 | 9,840 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_5_C | 3.2 x 3.5 x 3.9 | 9,780 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_10_C | 3.2 x 3.3 x 3.9 | 9,600 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_5_A | 2.0 x 3.3 x 3.8 | 9,600 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_10 | 2.5 x 3.1 x 3.9 | 9,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_5 | 2.5 x 3.1 x 3.8 | 9,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Curve_15_C | 2.9 x 3.6 x 3.8 | 9,420 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Turn90 | 2.5 x 3.1 x 2.7 | 7,100 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Turn90_A | 2.6 x 3.1 x 2.5 | 6,620 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Turn90_C | 3.0 x 3.1 x 2.7 | 6,620 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Straight_2 | 2.1 x 3.0 x 1.8 | 5,060 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Lamp | 0.4 x 0.5 x 0.12 | 5,000 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Dogleg_L | 4.6 x 0.11 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Dogleg_L_C | 4.6 x 0.11 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Dogleg_R | 4.7 x 0.1 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Dogleg_R_C | 4.7 x 0.1 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Dogleg_L | 4.7 x 0.1 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Dogleg_L_C | 4.7 x 0.1 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Dogleg_R | 4.6 x 0.11 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Dogleg_R_C | 4.6 x 0.11 x 3.6 | 4,480 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Dogleg_L_A | 4.6 x 0.11 x 3.6 | 4,416 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Dogleg_R_A | 4.7 x 0.11 x 3.6 | 4,416 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Dogleg_L_A | 4.7 x 0.11 x 3.6 | 4,416 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Dogleg_R_A | 4.6 x 0.11 x 3.6 | 4,416 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Turn90_Wide | 3.8 x 0.11 x 3.8 | 3,992 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Lamp_Dst | 0.39 x 0.5 x 0.12 | 3,722 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Straight_Wide | 0.13 x 0.16 x 5.0 | 3,620 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Straight_Wide | 0.13 x 0.16 x 5.0 | 3,620 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_15_A | 0.65 x 0.1 x 4.2 | 3,248 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Slope | 0.13 x 1.2 x 4.0 | 3,248 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Slope_A | 0.24 x 1.2 x 4.0 | 3,248 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Slope_C | 0.13 x 1.2 x 4.0 | 3,248 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Slope | 0.13 x 1.2 x 4.0 | 3,248 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Slope_A | 0.28 x 1.2 x 4.0 | 3,248 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Slope_C | 0.13 x 1.2 x 4.0 | 3,248 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_10 | 0.46 x 0.1 x 4.1 | 3,216 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_10_A | 0.46 x 0.1 x 4.1 | 3,216 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_10_C | 0.46 x 0.1 x 4.1 | 3,216 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_15 | 0.65 x 0.1 x 4.2 | 3,216 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_15_C | 0.65 x 0.1 x 4.2 | 3,216 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_5_A | 0.32 x 0.1 x 4.1 | 3,216 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_5 | 0.28 x 0.1 x 4.1 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Curve_5_C | 0.28 x 0.1 x 4.1 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Straight_4 | 0.13 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Straight_4_A | 0.22 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Straight_4_C | 0.13 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Straight_Narrow | 0.24 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Straight_4 | 0.13 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Straight_4_A | 0.28 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Straight_4_C | 0.13 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Straight_Narrow | 0.26 x 0.16 x 4.0 | 3,068 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_5_C | 0.24 x 0.1 x 4.0 | 3,059 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Turn90 | 2.6 x 0.1 x 2.5 | 3,036 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Turn90_A | 2.6 x 0.1 x 2.5 | 3,036 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_WireL_Turn90_C | 2.6 x 0.1 x 2.5 | 3,036 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_10_A | 0.45 x 0.1 x 3.9 | 3,036 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_5 | 0.23 x 0.1 x 4.0 | 3,036 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_5_A | 0.34 x 0.1 x 4.0 | 3,036 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_15 | 0.53 x 0.1 x 3.8 | 3,028 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_15_A | 0.56 x 0.1 x 3.8 | 3,028 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_10 | 0.37 x 0.1 x 3.9 | 3,027 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_10_C | 0.37 x 0.1 x 3.9 | 3,004 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Curve_15_C | 0.53 x 0.1 x 3.8 | 3,004 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Turn90_Wide | 2.3 x 0.11 x 2.3 | 2,792 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Detail_Straight_1 | 1.9 x 2.4 x 0.84 | 2,380 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Sup_Wire_Turn90 | 1.1 x 0.06 x 1.1 | 1,868 | none | OK |  |
| TT_Sup_Wire_Turn90_A | 1.1 x 0.07 x 1.1 | 1,868 | none | OK |  |
| TT_Sup_Wire_Turn90_C | 1.1 x 0.07 x 1.1 | 1,868 | none | OK |  |
| TT_Sup_WireL_Straight_2 | 0.13 x 0.11 x 2.0 | 1,752 | none | OK |  |
| TT_Sup_Wire_Straight_2 | 0.13 x 0.11 x 2.0 | 1,752 | none | OK |  |
| TT_Sup_WireL_Straight_1 | 0.13 x 0.1 x 1.0 | 936 | none | OK |  |
| TT_Sup_Wire_Straight_1 | 0.13 x 0.1 x 1.0 | 936 | none | OK |  |

## Assets/Tunnels/TT/Support/Rooms

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| TT_Pow_Room_Crossroads | 7.7 x 0.62 x 8.5 | 13,828 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room | 6.5 x 1.2 x 8.4 | 11,180 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Commander | 6.9 x 1.0 x 7.5 | 11,020 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Barracks | 10.8 x 0.92 x 7.9 | 10,156 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Cache | 8.0 x 0.8 x 7.3 | 9,976 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Ambush | 5.0 x 0.82 x 9.0 | 9,760 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Aid | 7.1 x 1.0 x 8.2 | 9,640 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Sleeping | 4.2 x 0.94 x 7.7 | 7,268 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Cells | 8.1 x 0.71 x 3.3 | 7,168 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Guardpost | 3.3 x 0.91 x 7.6 | 6,540 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Prayer | 5.2 x 0.72 x 1.4 | 6,296 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Shura | 3.6 x 0.62 x 3.4 | 6,236 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Kitchen | 3.3 x 0.63 x 3.3 | 5,940 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_Room_Armory | 4.2 x 2.1 x 7.3 | 4,968 | none | NO LODS | LOD0 fine, add a LOD chain |
| TT_Pow_LampBody | 0.12 x 0.2 x 0.12 | 1,499 | 600 | DONE | was 4,176, installed 2026-12-23, not yet seen in the engine |
| TT_Pow_LampBody_Dst | 0.12 x 0.18 x 0.12 | 1,299 | 550 | DONE | was 2,898, installed 2026-12-23, not yet seen in the engine |
| TT_Arms_Cave_Hall_Lake | 25.7 x 2.3 x 19.5 | 160 | none | OK |  |
| TT_Arms_Room | 1.9 x 0.8 x 4.3 | 80 | none | OK |  |
| TT_Arms_Room_Aid | 4.7 x 0.12 x 2.7 | 80 | none | OK |  |
| TT_Arms_Room_Ambush | 3.5 x 0.13 x 3.6 | 80 | none | OK |  |
| TT_Arms_Room_Armory | 3.2 x 0.32 x 4.0 | 80 | none | OK |  |
| TT_Arms_Room_Barracks | 6.5 x 0.5 x 4.2 | 80 | none | OK |  |
| TT_Arms_Room_Cache | 4.7 x 0.13 x 2.2 | 80 | none | OK |  |
| TT_Arms_Room_Commander | 4.2 x 0.13 x 1.4 | 80 | none | OK |  |
| TT_Arms_Room_Crossroads | 4.8 x 0.14 x 1.6 | 60 | none | OK |  |
| TT_Arms_Room_Cells | 0.02 x 0.12 x 0.26 | 40 | none | OK |  |
| TT_Arms_Room_Guardpost | 0.27 x 0.12 x 0.02 | 40 | none | OK |  |
| TT_Arms_Room_Kitchen | 0.17 x 0.12 x 0.02 | 40 | none | OK |  |
| TT_Arms_Room_Prayer | 0.02 x 0.12 x 0.26 | 40 | none | OK |  |
| TT_Arms_Room_Sleeping | 0.23 x 0.12 x 0.02 | 40 | none | OK |  |
| TT_Arms_Room_Shura | 0.01 x 0.11 x 0.01 | 20 | none | OK |  |

## Prefabs/Rocks/Cliffs

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Cliff_DesertSCurve01 | 50.0 x 17.5 x 44.3 | 221,540 | 110,770 / 55,384 / 27,692 / 13,846 / 6,922 / 3,460 | OK |  |
| Cliff_DesertCliffSolid02 | 49.6 x 18.9 x 50.0 | 220,000 | 110,000 / 55,000 / 27,500 / 13,750 / 6,874 / 3,436 | OK |  |
| Cliff_DesertCliffSolid03 | 50.0 x 19.3 x 39.1 | 220,000 | 110,000 / 55,000 / 27,500 / 13,750 / 6,874 / 3,436 | OK |  |
| Cliff_DesertCliffSolid04 | 50.0 x 22.1 x 47.0 | 220,000 | 110,000 / 55,000 / 27,500 / 13,750 / 6,874 / 3,436 | OK |  |
| Cliff_DesertCliffSolid05 | 50.0 x 20.8 x 34.2 | 220,000 | 110,000 / 55,000 / 27,500 / 13,750 / 6,874 / 3,436 | OK |  |
| Cliff_DesertCliffSolid06 | 48.0 x 30.1 x 50.0 | 220,000 | 110,000 / 55,000 / 27,500 / 13,750 / 6,874 / 3,436 | OK |  |
| Cliff_RidgeCliff07Skirt | 53.1 x 29.6 x 46.2 | 220,000 | 110,000 / 55,000 / 27,500 / 13,750 / 6,874 / 3,436 | OK |  |
| Cliff_RedRockPlatformA | 50.0 x 5.4 x 38.9 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RedRockPlatformB | 50.0 x 4.3 x 46.0 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RedRockPlatformC | 50.0 x 5.8 x 31.7 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RedRockPlatformD | 50.0 x 5.9 x 39.0 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RedRockPlatformE | 49.9 x 3.2 x 50.0 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RedRockPlatformF | 50.0 x 6.1 x 39.8 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RedRockPlatformG | 50.0 x 5.7 x 31.9 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RidgeCliff01 | 42.0 x 27.9 x 50.0 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff02 | 40.2 x 25.9 x 50.0 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff03 | 42.7 x 20.5 x 50.0 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff04 | 49.9 x 20.4 x 34.2 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff05 | 50.0 x 22.6 x 49.5 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff07 | 50.1 x 19.9 x 46.8 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff08 | 50.0 x 20.0 x 30.8 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff09 | 38.0 x 10.6 x 50.0 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RidgeCliff10 | 28.4 x 19.2 x 50.1 | 200,000 | 100,000 / 50,000 / 25,000 / 12,500 / 6,250 / 3,124 | OK |  |
| Cliff_RedRockPlatformH | 50.1 x 11.1 x 40.8 | 199,998 | 99,998 / 49,998 / 24,998 / 12,498 / 6,248 / 3,124 | CHECK | flat slab with the budget of a tall cliff; 100-120k may do |
| Cliff_RidgeCliff06 | 47.1 x 16.3 x 50.0 | 199,998 | 99,998 / 49,998 / 24,998 / 12,498 / 6,248 / 3,124 | OK |  |
| Cliff_CrimsonBadlandsRidge | 50.0 x 19.1 x 41.3 | 195,000 | 97,500 / 48,750 / 24,374 / 12,186 / 6,092 / 3,046 | OK |  |
| Cliff_CrimsonMesaCitadel | 50.0 x 22.1 x 40.9 | 195,000 | 97,500 / 48,750 / 24,374 / 12,186 / 6,092 / 3,046 | OK |  |
| Cliff_ErodedDesertCliffs | 50.0 x 15.8 x 47.1 | 194,999 | 97,499 / 48,748 / 24,372 / 12,186 / 6,092 / 3,044 | OK |  |
| Cliff_ErodedDesertEscarpment | 50.0 x 16.9 x 41.5 | 194,999 | 97,499 / 48,749 / 24,373 / 12,187 / 6,093 / 3,045 | OK |  |
| Cliff_DesertFortress | 50.0 x 17.0 x 47.0 | 194,911 | 97,454 / 48,726 / 24,362 / 12,180 / 6,088 / 3,042 | OK |  |
| Cliff_ErodedSandstoneWall | 50.0 x 12.8 x 37.9 | 194,822 | 97,410 / 48,704 / 24,352 / 12,176 / 6,088 / 3,044 | OK |  |
| Cliff_DesertMesaFragment | 48.5 x 25.1 x 22.0 | 194,788 | 97,394 / 48,696 / 24,348 / 12,174 / 6,086 / 3,042 | OK |  |
| Cliff_MesaOfStoneFaces | 49.4 x 29.2 x 20.6 | 194,666 | 97,332 / 48,666 / 24,332 / 12,166 / 6,082 / 3,040 | OK |  |
| Cliff_ErodedCanyonWall | 50.0 x 12.6 x 41.8 | 194,148 | 97,074 / 48,536 / 24,268 / 12,134 / 6,066 / 3,032 | OK |  |
| Cliff_Dwelling | 40.0 x 16.3 x 27.3 | 180,000 | 90,000 / 45,000 / 22,500 / 11,250 / 5,624 / 2,812 | OK |  |
| Cliff_TunnelWalk | 28.9 x 8.1 x 38.0 | 180,000 | 90,000 / 45,000 / 22,500 / 11,250 / 5,624 / 2,812 | OK |  |
| Cliff_Karez | 24.0 x 9.5 x 22.5 | 179,998 | 89,998 / 44,998 / 22,498 / 11,248 / 5,624 / 2,812 | OK |  |
| Cliff_ErodedSandstoneWall02 | 48.4 x 26.8 x 21.3 | 179,560 | 89,780 / 44,890 / 22,444 / 11,222 / 5,610 / 2,804 | OK |  |
| Cliff_DesertMonolith | 44.0 x 39.1 x 45.1 | 163,890 | 81,944 / 40,972 / 20,486 / 10,242 / 5,120 / 2,560 | OK |  |
| Cliff_RedRockCliff04 | 27.4 x 30.0 x 18.4 | 150,316 | 75,158 / 37,578 / 18,788 / 9,394 / 4,696 / 2,348 | OK |  |
| Cliff_RedRockCliff03 | 22.6 x 30.0 x 12.6 | 150,312 | 75,156 / 37,578 / 18,788 / 9,394 / 4,696 / 2,348 | OK |  |
| Cliff_RedRockCliff02 | 23.6 x 30.0 x 14.6 | 150,280 | 75,140 / 37,570 / 18,784 / 9,392 / 4,696 / 2,348 | OK |  |
| Cliff_RedRockCliff05 | 28.1 x 30.0 x 7.7 | 150,276 | 75,138 / 37,568 / 18,784 / 9,392 / 4,696 / 2,348 | OK |  |
| Cliff_RedRockCliff01 | 22.1 x 30.0 x 12.8 | 150,270 | 75,134 / 37,566 / 18,782 / 9,390 / 4,694 / 2,346 | OK |  |
| Cliff_TunnelCrouch | 17.7 x 11.4 x 22.0 | 140,000 | 70,000 / 35,000 / 17,500 / 8,750 / 4,374 / 2,186 | OK |  |
| Cliff_HorseshoeRidge | 50.0 x 15.4 x 48.0 | 132,338 | 66,168 / 33,084 / 16,542 / 8,270 / 4,134 / 2,066 | OK |  |
| Cliff_ErodedCanyonWall_cut | 47.0 x 8.5 x 36.2 | 126,410 | 63,204 / 31,602 / 15,800 / 7,900 / 3,950 / 1,974 | OK |  |
| Cliff_DesertRockSpire04 | 16.6 x 25.0 x 13.5 | 125,486 | 62,742 / 31,370 / 15,684 / 7,842 / 3,920 / 1,960 | OK |  |
| Cliff_DesertRockSpire01 | 16.3 x 25.0 x 16.2 | 125,332 | 62,666 / 31,332 / 15,666 / 7,832 / 3,916 / 1,958 | OK |  |
| Cliff_DesertRockSpire02 | 12.6 x 25.0 x 12.5 | 125,242 | 62,620 / 31,310 / 15,654 / 7,826 / 3,912 / 1,956 | OK |  |
| Cliff_DesertRockSpire03 | 19.4 x 25.0 x 17.3 | 125,000 | 62,500 / 31,250 / 15,624 / 7,812 / 3,906 / 1,952 | OK |  |
| Cliff_DesertRockSpire05 | 19.2 x 25.0 x 16.8 | 125,000 | 62,500 / 31,250 / 15,624 / 7,812 / 3,906 / 1,952 | OK |  |
| Cliff_CrimsonBadlandsRidge_cut | 40.1 x 12.2 x 28.6 | 113,034 | 56,516 / 28,258 / 14,128 / 7,064 / 3,532 / 1,766 | OK |  |
| Cliff_ErodedDesertCliffs_cut | 44.9 x 10.1 x 36.9 | 112,706 | 56,352 / 28,176 / 14,088 / 7,044 / 3,522 / 1,760 | OK |  |
| Cliff_DesertFortress_cut | 42.9 x 10.4 x 32.8 | 110,776 | 55,388 / 27,694 / 13,846 / 6,922 / 3,460 / 1,730 | OK |  |
| Cliff_TunnelProne | 20.0 x 8.0 x 12.3 | 109,998 | 54,998 / 27,498 / 13,748 / 6,874 / 3,436 / 1,718 | OK |  |
| Cliff_CrimsonMesaCitadel_cut | 41.3 x 13.3 x 24.1 | 103,202 | 51,600 / 25,800 / 12,900 / 6,450 / 3,224 / 1,612 | OK |  |
| Cliff_ErodedDesertEscarpment_cut | 44.0 x 10.5 x 29.8 | 100,272 | 50,136 / 25,068 / 12,534 / 6,266 / 3,132 / 1,566 | OK |  |
| Cliff_CrimsonMonolith | 20.1 x 25.0 x 18.4 | 99,940 | 49,970 / 24,984 / 12,492 / 6,246 / 3,122 / 1,560 | OK |  |
| Cliff_WeatheredSandstone | 18.6 x 25.0 x 15.0 | 99,810 | 49,904 / 24,952 / 12,476 / 6,238 / 3,118 / 1,558 | OK |  |
| Cliff_CrimsonSentinel | 17.8 x 25.1 x 14.2 | 99,474 | 49,736 / 24,868 / 12,434 / 6,216 / 3,108 / 1,554 | OK |  |
| Cliff_CrimsonMesaCrown | 25.0 x 23.9 x 24.9 | 95,420 | 47,710 / 23,854 / 11,926 / 5,962 / 2,980 / 1,490 | OK |  |
| Cliff_ErodedRedstoneMonolith | 19.6 x 24.9 x 20.6 | 95,008 | 47,504 / 23,752 / 11,876 / 5,938 / 2,968 / 1,484 | OK |  |
| Stairs_DesertStone_01 | 4.2 x 2.7 x 4.8 | 70,000 | 35,000 / 17,500 / 8,800 / 4,400 / 2,200 / 1,100 | CHECK | 4 m stair; 30-40k may do |
| Cliff_Sandstone_SteppedCanyonWall | 27.9 x 13.5 x 14.3 | 48,000 | none | NO LODS | LOD0 fine, add a LOD chain |
| Cliff_Sandstone_OverhangArch | 27.9 x 13.5 x 17.4 | 44,999 | none | NO LODS | LOD0 fine, add a LOD chain |
| Cliff_Sandstone_HoodooTowers | 23.0 x 15.5 x 18.0 | 44,000 | none | NO LODS | LOD0 fine, add a LOD chain |
| Cliff_Sandstone_SlottedFin | 19.7 x 15.8 x 13.2 | 42,000 | none | NO LODS | LOD0 fine, add a LOD chain |
| Stairs_RedStone_01 | 3.4 x 3.4 x 4.6 | 40,000 | 20,000 / 10,000 / 5,000 / 2,500 / 1,250 / 624 | OK |  |

## Prefabs/Rocks/Debris

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Rock_DesertChunk_01 | 5.0 x 2.7 x 2.3 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_02 | 5.0 x 4.6 x 3.1 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_03 | 5.0 x 1.3 x 2.8 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_04 | 5.0 x 3.5 x 3.8 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_05 | 5.0 x 3.6 x 3.2 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_06 | 5.0 x 4.8 x 2.3 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_07 | 4.3 x 3.4 x 5.0 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_08 | 3.1 x 5.0 x 2.2 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_09 | 5.0 x 3.7 x 4.0 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_11 | 5.0 x 3.5 x 2.8 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_12 | 5.0 x 3.6 x 1.6 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_18 | 4.0 x 3.0 x 5.0 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_20 | 5.0 x 3.8 x 3.0 | 32,000 | 16,000 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_10 | 5.0 x 3.0 x 2.6 | 31,998 | 15,998 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_13 | 5.0 x 1.1 x 2.6 | 31,998 | 15,998 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertChunk_19 | 5.0 x 2.4 x 2.5 | 31,998 | 15,998 / 8,000 / 4,000 / 1,500 | CHECK | 16k may do, compare LOD1 up close |
| Rock_DesertMonolith_A | 0.99 x 0.48 x 1.0 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_DesertMonolith_C | 1.0 x 0.49 x 0.87 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_DesertMonolith_D | 1.0 x 0.56 x 0.76 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_DesertMonolith_E | 0.91 x 0.62 x 1.0 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_DesertMonolith_G | 1.0 x 0.68 x 0.88 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_RoseMesaStone | 0.79 x 0.63 x 1.0 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_RuststoneMonolith | 1.0 x 0.56 x 0.88 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_RuststoneRelic | 1.0 x 0.55 x 1.0 | 15,000 | 7,500 / 3,750 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_DesertMonolith_B | 1.0 x 0.63 x 0.79 | 14,998 | 7,498 / 3,748 / 1,874 / 936 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_DesertMonolith_F | 1.0 x 0.68 x 0.91 | 14,932 | 7,447 / 3,697 / 1,823 / 885 | CHECK | 1 m stone, 4-6k may do; decided 2026-12-23 to leave the stones as they are |
| Rock_Debris_DesertMonolith_A | 0.15 x 0.08 x 0.12 | 420 | 250 / 124 / 62 / 32 | OK |  |
| Rock_Debris_DesertMonolith_B | 0.13 x 0.09 x 0.15 | 420 | 250 / 124 / 62 / 32 | OK |  |
| Rock_Debris_DesertMonolith_C | 0.15 x 0.06 x 0.12 | 420 | 250 / 124 / 62 / 32 | OK |  |
| Rock_Debris_DesertMonolith_D | 0.14 x 0.1 x 0.15 | 420 | 250 / 124 / 62 / 32 | OK |  |
| Rock_Debris_DesertSlab | 0.15 x 0.03 x 0.14 | 420 | 250 / 124 / 62 / 32 | OK |  |
| Rock_Debris_DesertStone | 0.15 x 0.06 x 0.13 | 420 | 250 / 124 / 62 / 32 | OK |  |
| Rock_Debris_WeatheredSandstoneBoulder | 0.15 x 0.1 x 0.13 | 420 | 250 / 124 / 62 / 32 | OK |  |
| Rock_Debris_WeatheredStoneChunk | 0.15 x 0.09 x 0.14 | 420 | 250 / 124 / 62 / 32 | OK |  |

## Prefabs/Rocks/Granite

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| cliff_v6_holefilled_baked | 5.6 x 1.7 x 7.0 | 2,607,474 | none | UNUSED | about 2.6M triangles, one LOD |

## Prefabs/Rocks/StairStones/Data

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| GZ_StairStone_01 | 0.25 x 0.23 x 0.27 | 700 | 320 / 150 / 70 | OK |  |
| GZ_StairStone_02 | 0.26 x 0.24 x 0.28 | 700 | 320 / 150 / 70 | OK |  |
| GZ_StairStone_03 | 0.32 x 0.2 x 0.33 | 700 | 320 / 150 / 70 | OK |  |
| GZ_StairStone_04 | 0.34 x 0.26 x 0.29 | 700 | 320 / 150 / 70 | OK |  |
| GZ_StairStone_05 | 0.32 x 0.2 x 0.28 | 700 | 320 / 150 / 70 | OK |  |
| GZ_StairStone_06 | 0.29 x 0.3 x 0.35 | 700 | 320 / 150 / 70 | OK |  |
| GZ_StairStone_07 | 0.42 x 0.17 x 0.27 | 700 | 320 / 150 / 70 | OK |  |
| GZ_StairStone_08 | 0.41 x 0.24 x 0.28 | 700 | 320 / 150 / 70 | OK |  |

## Prefabs/Rocks/StairStones/Earth/Data

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| GZ_StairEarth_Left_01 | 0.7 x 0.65 x 1.4 | 468 | 162 | OK |  |
| GZ_StairEarth_Left_02 | 0.7 x 0.65 x 1.4 | 468 | 162 | OK |  |
| GZ_StairEarth_Right_01 | 0.7 x 0.65 x 1.4 | 468 | 162 | OK |  |
| GZ_StairEarth_Right_02 | 0.7 x 0.65 x 1.4 | 468 | 162 | OK |  |
| GZ_StairEarth_Mid_01 | 0.56 x 0.65 x 1.4 | 396 | 138 | OK |  |
| GZ_StairEarth_Mid_02 | 0.56 x 0.65 x 1.4 | 396 | 138 | OK |  |
| GZ_StairEarth_Mid_03 | 0.56 x 0.65 x 1.4 | 396 | 138 | OK |  |
| GZ_StairEarth_Mid_04 | 0.56 x 0.65 x 1.4 | 396 | 138 | OK |  |

## Prefabs/Structures/AfghanHouses

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| AfghanHouse_02 | 7.9 x 7.0 x 7.0 | 61,898 | 27,854 / 12,378 | OK |  |
| AfghanHouse_04 | 9.8 x 5.2 x 10.2 | 53,914 | 24,260 / 10,782 | OK |  |
| AfghanHouse_03 | 7.9 x 4.4 x 6.4 | 43,392 | 19,526 / 8,678 | OK |  |
| AfghanHouse_01 | 6.0 x 4.6 x 5.5 | 38,106 | 17,146 / 7,620 | OK |  |
| AfghanHouse_02_FrontDoor | 0.92 x 1.9 x 0.12 | 1,000 | 500 / 250 | OK |  |
| AfghanHouse_04_FrontDoor | 1.1 x 1.9 x 0.12 | 1,000 | 500 / 250 | OK |  |

## Prefabs/Structures/CitadelTower_01

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| CitadelTower_01 | 13.1 x 9.5 x 13.1 | 197,284 | 97,999 / 49,000 / 23,999 / 12,000 / 5,999 / 3,000 / 1,500 | OK |  |

## Prefabs/Structures/DirtWall_01

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| DirtWall_01_GateFrame_Wide | 3.9 x 3.0 x 0.34 | 13,999 | 6,999 / 2,999 / 1,200 | DONE | was 76,944, installed 2026-12-23, not yet seen in the engine |
| DirtWall_01_GateWide | 4.8 x 4.2 x 1.4 | 75,540 | 37,770 / 18,884 / 9,064 / 3,776 | IMPROVE | aim 30-40k |
| DirtWall_01_GateFrame_Wood | 1.8 x 2.8 x 0.28 | 11,999 | 5,999 / 2,599 / 999 | DONE | was 68,232, installed 2026-12-23, not yet seen in the engine |
| DirtWall_01_GateFrame_USSR | 1.8 x 2.8 x 0.27 | 11,999 | 6,000 / 2,600 / 1,000 | DONE | was 65,912, installed 2026-12-23, not yet seen in the engine |
| DirtWall_01_GateFrame_Metal04 | 1.8 x 2.8 x 0.27 | 12,000 | 5,999 / 2,600 / 999 | DONE | was 65,880, installed 2026-12-23, not yet seen in the engine |
| DirtWall_01_Gate | 3.0 x 4.3 x 1.3 | 59,158 | 29,578 / 14,788 / 7,098 / 2,956 | IMPROVE | aim 30-40k |
| DirtWall_01_RoundL_BreachedB | 2.3 x 4.1 x 3.0 | 44,696 | 22,348 / 11,174 / 5,362 / 2,234 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundL_Rubble | 2.5 x 2.0 x 3.0 | 44,688 | 22,344 / 11,172 / 5,362 / 2,234 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundR_BreachedB | 2.3 x 4.2 x 3.0 | 44,682 | 22,340 / 11,170 / 5,360 / 2,234 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundL_BreachedA | 2.3 x 4.2 x 3.0 | 44,674 | 22,336 / 11,168 / 5,360 / 2,232 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundR_Rubble | 2.5 x 2.0 x 3.0 | 44,658 | 22,328 / 11,164 / 5,358 / 2,232 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundR_BreachedA | 2.3 x 4.1 x 2.9 | 44,632 | 22,316 / 11,158 / 5,354 / 2,230 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongL_BreachedA | 2.1 x 4.2 x 3.0 | 41,992 | 20,996 / 10,498 / 5,038 / 2,098 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongL_BreachedB | 2.1 x 4.1 x 3.0 | 41,990 | 20,994 / 10,496 / 5,038 / 2,098 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongR_Rubble | 2.3 x 2.0 x 3.0 | 41,986 | 20,992 / 10,496 / 5,038 / 2,098 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongL_Rubble | 2.3 x 2.0 x 3.0 | 41,982 | 20,990 / 10,494 / 5,036 / 2,098 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongR_BreachedA | 2.1 x 4.2 x 2.9 | 41,978 | 20,988 / 10,494 / 5,036 / 2,098 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongR_BreachedB | 2.1 x 4.2 x 3.0 | 41,952 | 20,976 / 10,488 / 5,034 / 2,096 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBR_BreachedB | 2.0 x 4.2 x 3.0 | 39,702 | 19,850 / 9,924 / 4,764 / 1,984 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBL_Rubble | 2.1 x 2.0 x 3.0 | 39,688 | 19,844 / 9,922 / 4,762 / 1,984 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBR_BreachedA | 2.0 x 4.2 x 3.0 | 39,669 | 19,833 / 9,917 / 4,759 / 1,983 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBR_Rubble | 2.1 x 2.0 x 3.0 | 39,668 | 19,834 / 9,916 / 4,760 / 1,982 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBL_BreachedB | 2.0 x 4.1 x 2.9 | 39,659 | 19,829 / 9,913 / 4,759 / 1,981 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBL_BreachedA | 2.0 x 4.2 x 2.9 | 39,642 | 19,820 / 9,910 / 4,756 / 1,982 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundL_Cracked | 2.2 x 4.2 x 2.0 | 37,664 | 18,832 / 9,416 / 4,518 / 1,882 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundR_Cracked | 2.2 x 4.2 x 1.9 | 37,648 | 18,824 / 9,412 / 4,516 / 1,882 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundL | 2.1 x 4.2 x 1.4 | 35,672 | 17,836 / 8,918 / 4,280 / 1,782 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_RoundR | 2.1 x 4.2 x 1.4 | 35,622 | 17,810 / 8,904 / 4,274 / 1,780 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortR_Rubble | 1.9 x 2.0 x 2.9 | 35,466 | 17,732 / 8,866 / 4,254 / 1,772 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortL_Rubble | 1.9 x 2.0 x 3.0 | 35,454 | 17,726 / 8,862 / 4,254 / 1,772 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortR_BreachedA | 1.7 x 4.2 x 2.9 | 35,454 | 17,726 / 8,862 / 4,254 / 1,772 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortR_BreachedB | 1.7 x 4.2 x 2.9 | 35,450 | 17,724 / 8,862 / 4,254 / 1,772 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortL_BreachedA | 1.7 x 4.1 x 3.0 | 35,428 | 17,714 / 8,856 / 4,250 / 1,770 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortL_BreachedB | 1.7 x 4.1 x 2.9 | 35,412 | 17,706 / 8,852 / 4,248 / 1,770 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongR_Cracked | 2.0 x 4.2 x 1.9 | 34,984 | 17,492 / 8,746 / 4,198 / 1,748 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongL_Cracked | 2.0 x 4.2 x 1.9 | 34,945 | 17,471 / 8,735 / 4,193 / 1,747 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBR_BreachedB | 1.6 x 4.2 x 3.0 | 34,402 | 17,200 / 8,600 / 4,128 / 1,720 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBR_Rubble | 1.8 x 2.0 x 3.0 | 34,398 | 17,198 / 8,598 / 4,126 / 1,718 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBL_BreachedA | 1.6 x 4.2 x 3.0 | 34,394 | 17,196 / 8,598 / 4,126 / 1,718 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBL_Rubble | 1.8 x 2.0 x 2.9 | 34,394 | 17,196 / 8,598 / 4,126 / 1,718 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBR_BreachedA | 1.6 x 4.2 x 3.0 | 34,390 | 17,194 / 8,596 / 4,126 / 1,718 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBL_BreachedB | 1.6 x 4.2 x 2.9 | 34,384 | 17,192 / 8,596 / 4,126 / 1,718 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongR | 1.9 x 4.2 x 1.4 | 32,962 | 16,480 / 8,240 / 3,954 / 1,648 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongL | 1.9 x 4.2 x 1.4 | 32,960 | 16,480 / 8,240 / 3,954 / 1,648 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBR_Cracked | 1.8 x 4.2 x 1.8 | 32,681 | 16,339 / 8,169 / 3,921 / 1,633 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBL_Cracked | 1.8 x 4.2 x 1.8 | 32,656 | 16,328 / 8,164 / 3,918 / 1,632 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSC_BreachedB | 1.4 x 4.2 x 3.0 | 31,052 | 15,526 / 7,762 / 3,726 / 1,552 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSC_Rubble | 1.6 x 2.0 x 3.0 | 31,048 | 15,524 / 7,762 / 3,724 / 1,552 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSC_BreachedA | 1.4 x 4.2 x 3.0 | 31,046 | 15,522 / 7,760 / 3,724 / 1,552 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBR | 1.8 x 4.2 x 1.3 | 30,698 | 15,348 / 7,674 / 3,682 / 1,534 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_LongBL | 1.8 x 4.2 x 1.3 | 30,666 | 15,332 / 7,666 / 3,678 / 1,532 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSB_Rubble | 1.4 x 2.0 x 3.0 | 29,350 | 14,674 / 7,336 / 3,522 / 1,466 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSB_BreachedB | 1.3 x 4.2 x 2.9 | 29,324 | 14,662 / 7,330 / 3,518 / 1,466 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSB_BreachedA | 1.3 x 4.2 x 2.9 | 29,301 | 14,649 / 7,325 / 3,515 / 1,465 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortR_Cracked | 1.6 x 4.2 x 1.8 | 28,433 | 14,215 / 7,107 / 3,411 / 1,421 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortL_Cracked | 1.5 x 4.1 x 1.9 | 28,386 | 14,192 / 7,096 / 3,406 / 1,418 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XS_Rubble | 1.4 x 2.0 x 3.0 | 27,978 | 13,988 / 6,994 / 3,356 / 1,398 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XS_BreachedA | 1.2 x 4.2 x 2.9 | 27,952 | 13,976 / 6,988 / 3,354 / 1,396 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XS_BreachedB | 1.2 x 4.2 x 2.9 | 27,946 | 13,972 / 6,986 / 3,352 / 1,396 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBL_Cracked | 1.5 x 4.2 x 1.8 | 27,420 | 13,710 / 6,854 / 3,290 / 1,370 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBR_Cracked | 1.4 x 4.2 x 2.0 | 27,404 | 13,702 / 6,850 / 3,288 / 1,370 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortR | 1.5 x 4.2 x 1.3 | 26,454 | 13,226 / 6,612 / 3,174 / 1,322 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortL | 1.5 x 4.1 x 1.3 | 26,398 | 13,198 / 6,598 / 3,166 / 1,318 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_Door_WideL | 1.7 x 2.4 x 0.13 | 26,176 | 13,088 / 5,758 / 2,355 / 915 | OK |  |
| DirtWall_01_Door_WideL_Fallen | 1.7 x 2.4 x 0.13 | 26,176 | 13,088 / 5,758 / 2,355 / 915 | OK |  |
| DirtWall_01_Door_WideR | 1.7 x 2.4 x 0.13 | 26,176 | 13,088 / 5,758 / 2,354 / 915 | OK |  |
| DirtWall_01_Door_WideR_Fallen | 1.7 x 2.4 x 0.13 | 26,176 | 13,088 / 5,758 / 2,354 / 915 | OK |  |
| DirtWall_01_ShortBL | 1.4 x 4.2 x 1.2 | 25,426 | 12,712 / 6,356 / 3,050 / 1,270 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_ShortBR | 1.4 x 4.2 x 1.2 | 25,410 | 12,704 / 6,352 / 3,048 / 1,270 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSC_Cracked | 1.6 x 4.2 x 1.9 | 24,047 | 12,023 / 6,010 / 2,884 / 1,202 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSB_Cracked | 1.2 x 4.2 x 2.0 | 22,349 | 11,173 / 5,587 / 2,681 / 1,117 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSC | 1.2 x 4.2 x 1.2 | 22,074 | 11,036 / 5,517 / 2,647 / 1,103 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_Door_Wood | 1.4 x 2.4 x 0.12 | 21,480 | 10,740 / 4,724 / 1,933 / 750 | OK |  |
| DirtWall_01_Door_Wood_Fallen | 1.4 x 2.4 x 0.12 | 21,480 | 10,740 / 4,724 / 1,933 / 750 | OK |  |
| DirtWall_01_XXS_Rubble | 0.9 x 2.0 x 3.0 | 21,018 | 10,508 / 5,254 / 2,522 / 1,050 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XXS_BreachedA | 0.78 x 4.1 x 2.9 | 21,014 | 10,506 / 5,252 / 2,520 / 1,050 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XXS_BreachedB | 0.79 x 4.2 x 2.9 | 21,004 | 10,502 / 5,250 / 2,520 / 1,050 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XS_Cracked | 1.2 x 4.2 x 1.9 | 20,951 | 10,475 / 5,237 / 2,514 / 1,046 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XSB | 1.1 x 4.2 x 1.2 | 20,353 | 10,175 / 5,087 / 2,441 / 1,017 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XS | 1.0 x 4.2 x 1.3 | 18,972 | 9,486 / 4,742 / 2,276 / 948 | CHECK | 2-3 m wall piece; repeated in rows, about half may do |
| DirtWall_01_XXS_Cracked | 1.1 x 4.2 x 1.9 | 13,975 | 6,987 / 3,493 / 1,677 / 697 | OK |  |
| DirtWall_01_XXS | 0.54 x 4.2 x 1.2 | 12,010 | 6,004 / 3,002 / 1,440 / 600 | OK |  |
| DirtWall_01_XXSF | 0.54 x 4.2 x 1.2 | 12,010 | 6,004 / 3,002 / 1,440 / 600 | OK |  |
| DirtWall_01_Door_WideL_Chunk0 | 1.7 x 0.84 x 0.1 | 10,094 | 5,048 / 2,220 / 907 / 352 | OK |  |
| DirtWall_01_Door_Wood_Chunk1 | 1.4 x 0.91 x 0.1 | 9,550 | 4,774 / 2,100 / 859 / 333 | OK |  |
| DirtWall_01_Door_WideR_Chunk3 | 1.6 x 0.77 x 0.09 | 8,934 | 4,466 / 1,964 / 803 / 312 | OK |  |
| DirtWall_01_Door_WideL_Chunk2 | 1.7 x 0.66 x 0.1 | 8,696 | 4,348 / 1,912 / 781 / 304 | OK |  |
| DirtWall_01_Door_Wood_Chunk3 | 1.3 x 0.67 x 0.09 | 8,136 | 4,068 / 1,788 / 732 / 284 | OK |  |
| DirtWall_01_Door_WideR_Chunk4 | 0.9 x 1.2 x 0.12 | 7,006 | 3,502 / 1,540 / 630 / 244 | OK |  |
| DirtWall_01_Door_WideR_Chunk0 | 1.1 x 0.93 x 0.1 | 6,282 | 3,140 / 1,382 / 565 / 218 | OK |  |
| DirtWall_01_Door_WideR_Chunk1 | 1.6 x 1.3 x 0.1 | 5,624 | 2,812 / 1,236 / 505 / 196 | OK |  |
| DirtWall_01_Door_WideL_Chunk1 | 0.95 x 1.5 x 0.12 | 5,508 | 2,754 / 1,210 / 494 / 192 | OK |  |
| DirtWall_01_Door_WideL_Chunk3 | 1.1 x 1.1 x 0.1 | 5,160 | 2,580 / 1,135 / 464 / 180 | OK |  |
| DirtWall_01_Door_Wood_Chunk0 | 1.4 x 0.98 x 0.12 | 4,830 | 2,414 / 1,062 / 433 / 168 | OK |  |
| DirtWall_01_Door_WideR_Chunk2 | 1.2 x 1.2 x 0.09 | 4,326 | 2,162 / 950 / 388 / 150 | OK |  |
| DirtWall_01_Door_Wood_Chunk2 | 1.3 x 1.0 x 0.09 | 3,248 | 1,624 / 714 / 292 / 112 | OK |  |
| DirtWall_01_Door_WideL_Chunk4 | 1.6 x 0.95 x 0.09 | 3,243 | 1,622 / 714 / 292 / 112 | OK |  |

## Prefabs/Structures/FarewellGate_01

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| FarewellGate_01 | 24.6 x 12.4 x 3.8 | 107,480 | 55,804 / 26,738 / 12,918 / 5,381 | OK |  |

## Prefabs/Structures/FarewellGate_01/Windows

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Win_FarewellGate_01 | 0.86 x 1.6 x 0.08 | 264 | none | OK |  |
| Glass_FarewellGate_01_dst | 0.81 x 1.6 x 0.02 | 208 | none | OK |  |
| Glass_FarewellGate_01 | 0.83 x 1.6 x 0.01 | 72 | none | OK |  |

## Prefabs/Structures/Infrastructure/Power/Powerlines/GZ_Connector

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| old_electrical_connector2 | 0.18 x 0.14 x 0.06 | 889 | 444 / 221 / 110 | OK |  |

## Prefabs/Structures/Mosque_01

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Mosque_01 | 20.0 x 19.1 x 25.7 | 48,079 | 24,039 / 12,018 / 4,807 | OK |  |

## Prefabs/Structures/Mosque_01/Windows

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| Glass_Mosque_Drum_dst | 0.61 x 0.13 x 0.01 | 116 | none | OK |  |
| Glass_Mosque_Body_dst | 0.71 x 0.24 x 0.01 | 108 | none | OK |  |
| Glass_Mosque_Body | 1.2 x 2.1 x 0.03 | 64 | none | OK |  |
| Glass_Mosque_Drum | 0.79 x 1.1 x 0.03 | 64 | none | OK |  |
| Win_Mosque_Body | 1.2 x 2.1 x 0.06 | 24 | none | OK |  |
| Win_Mosque_Drum | 0.77 x 1.1 x 0.06 | 24 | none | OK |  |

## Prefabs/Structures/ZohakCastle_01

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| ZohakCastle_01_C | 28.3 x 23.0 x 37.6 | 180,022 | 90,011 / 45,005 / 22,502 / 11,250 / 5,625 | OK |  |
| ZohakCastle_01_B | 28.3 x 24.4 x 32.8 | 165,399 | 82,699 / 41,348 / 20,673 / 10,336 / 5,167 | OK |  |
| ZohakCastle_01_D | 27.5 x 21.0 x 38.4 | 155,302 | 77,651 / 38,824 / 19,412 / 9,705 / 4,852 | OK |  |
| ZohakCastle_01_A | 28.6 x 24.6 x 33.5 | 139,276 | 69,637 / 34,818 / 17,408 / 8,703 / 4,351 | OK |  |

## Prefabs/Vegetation/Tree/GZ_Poplar

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| GZ_Poplar_15m | 4.2 x 15.2 x 4.0 | 18,670 | 9,320 / 4,498 / 2,290 / 1,050 / 426 / 238 / 8 | OK |  |
| GZ_Poplar_12m | 3.0 x 12.1 x 3.1 | 15,415 | 7,631 / 3,752 / 1,898 / 883 / 362 / 206 / 8 | OK |  |
| GZ_Poplar_16m_Stem65 | 3.7 x 16.3 x 3.2 | 13,268 | 6,432 / 3,136 / 1,576 / 747 / 314 / 182 / 8 | OK |  |
| GZ_Poplar_18m_Stem70 | 3.6 x 18.2 x 4.1 | 13,257 | 6,482 / 3,052 / 1,647 / 721 / 300 / 164 / 8 | OK |  |
| GZ_Poplar_Forked | 2.4 x 7.9 x 1.8 | 12,984 | 6,204 / 3,107 / 1,615 / 760 / 371 / 213 / 8 | OK |  |
| GZ_Poplar_14m_Stem60 | 2.7 x 14.2 x 3.5 | 12,915 | 6,334 / 3,039 / 1,542 / 722 / 298 / 174 / 8 | OK |  |
| GZ_Poplar_14m_Out55 | 2.8 x 14.2 x 3.4 | 12,756 | 6,304 / 3,023 / 1,544 / 723 / 298 / 174 / 8 | OK |  |
| GZ_Poplar_12m_Out50 | 2.2 x 11.9 x 2.7 | 12,645 | 6,204 / 3,001 / 1,559 / 715 / 288 / 164 / 8 | OK |  |
| GZ_Poplar_12m_Stem55 | 2.3 x 12.3 x 2.7 | 12,596 | 6,287 / 3,023 / 1,535 / 723 / 298 / 174 / 8 | OK |  |
| GZ_Poplar_9m_Stem35 | 1.9 x 9.0 x 2.2 | 12,327 | 6,144 / 2,946 / 1,530 / 699 / 282 / 158 / 8 | OK |  |
| GZ_Poplar_9m | 2.1 x 8.9 x 2.6 | 12,308 | 6,179 / 2,932 / 1,529 / 699 / 282 / 158 / 8 | OK |  |
| GZ_Poplar_9m_Bent | 2.2 x 8.9 x 2.6 | 12,308 | 6,179 / 2,931 / 1,529 / 699 / 282 / 158 / 8 | OK |  |
| GZ_Poplar_6m_Bent | 1.9 x 6.8 x 2.3 | 12,121 | 6,053 / 2,932 / 1,520 / 699 / 282 / 158 / 8 | OK |  |
| GZ_Poplar_6m | 2.0 x 6.8 x 2.3 | 11,938 | 6,036 / 2,932 / 1,520 / 697 / 280 / 158 / 8 | OK |  |
| GZ_Poplar_8m_Bent | 2.7 x 8.2 x 2.4 | 10,890 | 5,361 / 2,973 / 1,549 / 707 / 286 / 164 / 8 | OK |  |
| GZ_Poplar_8m | 2.5 x 8.2 x 2.4 | 10,857 | 5,337 / 2,968 / 1,539 / 707 / 288 / 164 / 8 | OK |  |
| GZ_Poplar_6m_Stem40 | 1.9 x 6.8 x 2.0 | 10,656 | 5,223 / 2,953 / 1,539 / 707 / 288 / 164 / 8 | OK |  |
| GZ_Poplar_7m | 2.0 x 7.5 x 2.1 | 10,006 | 4,808 / 2,650 / 1,396 / 699 / 282 / 158 / 8 | OK |  |
| GZ_Poplar_7m_Bent | 2.0 x 7.6 x 2.3 | 9,938 | 4,796 / 2,652 / 1,398 / 697 / 282 / 158 / 8 | OK |  |
| GZ_Poplar_5m | 1.2 x 5.3 x 1.4 | 9,612 | 3,753 / 2,345 / 1,223 / 567 / 234 / 134 / 8 | OK |  |
| GZ_Poplar_8m_Out40 | 2.1 x 8.2 x 2.2 | 8,573 | 3,902 / 1,923 / 1,013 / 519 / 204 / 120 / 8 | OK |  |
| GZ_Poplar_8m_Stem50 | 2.4 x 8.3 x 2.1 | 7,866 | 3,570 / 2,142 / 1,126 / 567 / 228 / 132 / 8 | OK |  |
| GZ_Poplar_7m_Stem45 | 1.8 x 7.6 x 1.9 | 7,791 | 3,443 / 2,067 / 1,083 / 551 / 220 / 128 / 8 | OK |  |
| GZ_Poplar_4m | 1.4 x 4.1 x 1.3 | 6,178 | 2,258 / 1,543 / 828 / 427 / 184 / 112 / 8 | OK |  |
| GZ_Poplar_3m | 0.9 x 3.2 x 0.98 | 4,609 | 1,545 / 1,098 / 587 / 305 / 134 / 82 / 8 | OK |  |
| GZ_Poplar_Pollard | 2.6 x 4.8 x 2.3 | 3,297 | 1,779 / 1,002 / 570 / 271 / 149 / 87 / 8 | OK |  |
| GZ_Poplar_2m | 0.78 x 2.1 x 0.75 | 3,285 | 1,581 / 1,052 / 557 / 265 / 118 / 74 / 8 | OK |  |

## Prefabs/Vegetation/Tree/GZ_Poplar/Dst

| Model | Size (m) | LOD0 | Further LODs | Verdict | Note |
|---|---|---:|---|---|---|
| GZ_Poplar_15m_top | 4.2 x 14.3 x 4.0 | 18,494 | 9,328 / 4,538 / 2,358 / 1,118 / 502 / 314 / 10 | OK |  |
| GZ_Poplar_12m_top | 3.0 x 11.3 x 3.1 | 15,239 | 7,639 / 3,792 / 1,966 / 951 / 438 / 282 / 8 | OK |  |
| GZ_Poplar_16m_Stem65_top | 3.7 x 15.4 x 3.2 | 13,092 | 6,440 / 3,176 / 1,644 / 815 / 390 / 258 / 8 | OK |  |
| GZ_Poplar_18m_Stem70_top | 3.6 x 17.3 x 4.1 | 13,092 | 6,509 / 3,118 / 1,713 / 802 / 381 / 245 / 8 | OK |  |
| GZ_Poplar_Forked_top | 2.4 x 7.2 x 1.8 | 12,744 | 6,213 / 3,170 / 1,690 / 836 / 452 / 294 / 6 | OK |  |
| GZ_Poplar_14m_Stem60_top | 2.7 x 13.4 x 3.5 | 12,739 | 6,342 / 3,079 / 1,610 / 790 / 374 / 250 / 8 | OK |  |
| GZ_Poplar_14m_Out55_top | 2.8 x 13.3 x 3.4 | 12,580 | 6,328 / 3,063 / 1,620 / 799 / 374 / 250 / 8 | OK |  |
| GZ_Poplar_12m_Out50_top | 2.1 x 11.1 x 2.7 | 12,437 | 6,231 / 3,064 / 1,624 / 791 / 369 / 245 / 7 | OK |  |
| GZ_Poplar_12m_Stem55_top | 2.3 x 11.5 x 2.7 | 12,388 | 6,295 / 3,063 / 1,603 / 791 / 374 / 250 / 8 | OK |  |
| GZ_Poplar_9m_Stem35_top | 1.9 x 8.2 x 2.2 | 12,151 | 6,171 / 3,009 / 1,595 / 775 / 363 / 239 / 7 | OK |  |
| GZ_Poplar_9m_Bent_top | 2.2 x 8.1 x 2.6 | 12,100 | 6,206 / 2,994 / 1,594 / 775 / 363 / 239 / 6 | OK |  |
| GZ_Poplar_9m_top | 2.1 x 8.1 x 2.6 | 12,100 | 6,206 / 2,995 / 1,594 / 775 / 363 / 239 / 7 | OK |  |
| GZ_Poplar_6m_Bent_top | 1.9 x 6.1 x 2.3 | 11,913 | 6,080 / 2,995 / 1,595 / 775 / 363 / 239 / 7 | OK |  |
| GZ_Poplar_6m_top | 2.0 x 6.1 x 2.3 | 11,730 | 6,063 / 2,995 / 1,595 / 773 / 361 / 239 / 7 | OK |  |
| GZ_Poplar_8m_Bent_top | 2.7 x 7.5 x 2.4 | 10,682 | 5,388 / 3,036 / 1,614 / 783 / 367 / 245 / 7 | OK |  |
| GZ_Poplar_8m_top | 2.5 x 7.5 x 2.4 | 10,617 | 5,364 / 3,031 / 1,604 / 783 / 369 / 245 / 6 | OK |  |
| GZ_Poplar_6m_Stem40_top | 1.9 x 6.1 x 2.0 | 10,448 | 5,250 / 3,016 / 1,604 / 783 / 369 / 245 / 8 | OK |  |
| GZ_Poplar_7m_top | 2.0 x 6.8 x 2.1 | 9,766 | 4,835 / 2,713 / 1,471 / 775 / 363 / 239 / 6 | OK |  |
| GZ_Poplar_7m_Bent_top | 2.0 x 6.9 x 2.3 | 9,730 | 4,823 / 2,715 / 1,463 / 773 / 363 / 239 / 7 | OK |  |
| GZ_Poplar_5m_top | 1.2 x 4.8 x 1.4 | 9,404 | 3,780 / 2,408 / 1,298 / 643 / 315 / 215 / 7 | OK |  |
| GZ_Poplar_8m_Out40_top | 2.1 x 7.5 x 2.2 | 8,365 | 3,929 / 1,986 / 1,078 / 595 / 285 / 201 / 8 | OK |  |
| GZ_Poplar_8m_Stem50_top | 2.4 x 7.5 x 2.1 | 7,658 | 3,597 / 2,205 / 1,191 / 643 / 309 / 213 / 8 | OK |  |
| GZ_Poplar_7m_Stem45_top | 1.8 x 6.9 x 1.9 | 7,583 | 3,470 / 2,130 / 1,148 / 627 / 301 / 209 / 7 | OK |  |
| GZ_Poplar_4m_top | 1.4 x 3.7 x 1.3 | 6,002 | 2,285 / 1,620 / 903 / 503 / 265 / 193 / 7 | OK |  |
| GZ_Poplar_3m_top | 0.9 x 2.9 x 0.98 | 4,433 | 1,572 / 1,175 / 662 / 381 / 215 / 163 / 6 | OK |  |
| GZ_Poplar_Pollard_top | 2.6 x 4.1 x 2.3 | 3,192 | 1,824 / 1,068 / 636 / 352 / 230 / 168 / 8 | OK |  |
| GZ_Poplar_2m_top | 0.78 x 1.9 x 0.75 | 3,141 | 1,626 / 1,129 / 632 / 341 / 199 / 155 / 8 | OK |  |
| GZ_Poplar_7m_Bent_stump | 0.32 x 0.82 x 0.26 | 464 | 189 / 161 | OK |  |
| GZ_Poplar_7m_stump | 0.31 x 0.85 x 0.3 | 464 | 189 / 161 | OK |  |
| GZ_Poplar_8m_Bent_stump | 0.32 x 0.85 x 0.39 | 464 | 189 / 161 | OK |  |
| GZ_Poplar_8m_stump | 0.3 x 0.83 x 0.41 | 464 | 189 / 161 | OK |  |
| GZ_Poplar_9m_stump | 0.4 x 0.84 x 0.32 | 464 | 189 / 161 | OK |  |
| GZ_Poplar_Forked_stump | 0.38 x 0.82 x 0.37 | 464 | 189 / 161 | OK |  |
| GZ_Poplar_12m_Out50_stump | 0.64 x 0.97 x 0.52 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_12m_Stem55_stump | 0.62 x 0.92 x 0.48 | 432 | 184 / 152 | OK |  |
| GZ_Poplar_12m_stump | 0.7 x 0.99 x 0.43 | 432 | 184 / 152 | OK |  |
| GZ_Poplar_5m_stump | 0.23 x 0.66 x 0.2 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_6m_Bent_stump | 0.3 x 0.82 x 0.31 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_6m_Stem40_stump | 0.21 x 0.83 x 0.28 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_6m_stump | 0.24 x 0.81 x 0.3 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_7m_Stem45_stump | 0.36 x 0.87 x 0.34 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_8m_Out40_stump | 0.25 x 0.81 x 0.42 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_8m_Stem50_stump | 0.27 x 0.86 x 0.44 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_9m_Bent_stump | 0.37 x 0.87 x 0.36 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_9m_Stem35_stump | 0.36 x 0.9 x 0.33 | 432 | 189 / 161 | OK |  |
| GZ_Poplar_14m_Out55_stump | 0.57 x 1.0 x 0.61 | 400 | 168 / 152 | OK |  |
| GZ_Poplar_14m_Stem60_stump | 0.58 x 1.0 x 0.66 | 400 | 168 / 136 | OK |  |
| GZ_Poplar_15m_stump | 0.53 x 1.0 x 0.87 | 400 | 168 / 136 | OK |  |
| GZ_Poplar_16m_Stem65_stump | 0.58 x 0.98 x 0.49 | 400 | 168 / 136 | OK |  |
| GZ_Poplar_2m_stump | 0.09 x 0.27 x 0.08 | 400 | 171 / 147 | OK |  |
| GZ_Poplar_3m_stump | 0.16 x 0.38 x 0.16 | 400 | 189 / 147 | OK |  |
| GZ_Poplar_4m_stump | 0.16 x 0.48 x 0.2 | 400 | 189 / 147 | OK |  |
| GZ_Poplar_18m_Stem70_stump | 0.78 x 1.1 x 0.47 | 375 | 189 / 126 | OK |  |
| GZ_Poplar_Pollard_stump | 0.87 x 0.88 x 1.0 | 315 | 153 / 114 | OK |  |
