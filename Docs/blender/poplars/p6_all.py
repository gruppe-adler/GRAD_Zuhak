"""Poplar 6: run the Blender steps over several trees (working copy of the source blend open).

    bpy.app.driver_namespace['p6_step'] = 'bake'    # impostor views per tree   -> then: python p6_textures.py
    bpy.app.driver_namespace['p6_step'] = 'build'   # game meshes + FBX per tree -> then: python p6_wb.py <names>
    bpy.app.driver_namespace['p6_names'] = [...]    # optional, default all of TREES
    exec(open(r".../p6_all.py").read())

The shared leaf sprites come from p6_analyze.py + p6_bake.py on the 8 m tree and are not redone here.
"""
import bpy
import os

ROOT = "c:/Users/nomisum/Documents/my games/ArmaReforgerWorkbench/addons/Shashpul/Docs/blender/poplars/"
# game name -> object in the blend
TREES = {'GZ_Poplar_6m': 'Poplar V6_6.6m', 'GZ_Poplar_7m': 'Poplar V6_7.3m', 'GZ_Poplar_8m': 'Poplar V6_8m',
         'GZ_Poplar_9m': 'Poplar V6_8.6m',
         'GZ_Poplar_12m': 'Poplar Grown_12m', 'GZ_Poplar_15m': 'Poplar Grown_15m',  # made by p6_grow.py
         # made by p6_variants.py
         'GZ_Poplar_6m_Bent': 'Poplar Bent_6m', 'GZ_Poplar_7m_Bent': 'Poplar Bent_7m',
         'GZ_Poplar_8m_Bent': 'Poplar Bent_8m', 'GZ_Poplar_9m_Bent': 'Poplar Bent_9m',
         'GZ_Poplar_9m_Stem35': 'Poplar Stem35_9m', 'GZ_Poplar_6m_Stem40': 'Poplar Stem40_6m',
         'GZ_Poplar_7m_Stem45': 'Poplar Stem45_7m', 'GZ_Poplar_8m_Stem50': 'Poplar Stem50_8m',
         'GZ_Poplar_2m': 'Poplar Small_2m', 'GZ_Poplar_3m': 'Poplar Small_3m',
         'GZ_Poplar_4m': 'Poplar Small_4m', 'GZ_Poplar_5m': 'Poplar Small_5m',
         'GZ_Poplar_12m_Stem55': 'Poplar Stem55_12m', 'GZ_Poplar_14m_Stem60': 'Poplar Stem60_14m',
         'GZ_Poplar_16m_Stem65': 'Poplar Stem65_16m', 'GZ_Poplar_18m_Stem70': 'Poplar Stem70_18m',
         'GZ_Poplar_Forked': 'Poplar Forked', 'GZ_Poplar_Pollard': 'Poplar Pollard'}  # made by p6_shapes.py
space = bpy.app.driver_namespace


def run(script):
    exec(compile(open(ROOT + script, encoding="utf-8").read(), script, "exec"), {})


for name in space.get('p6_names') or list(TREES):
    space['p6_tree'], space['p6_name'] = TREES[name], name
    print('=====', name)
    run("p6_analyze.py")
    if space['p6_step'] == 'bake':
        space['p6_part'] = 'impostor'
        run("p6_bake.py")
        space['p6_part'] = 'sprays'
    else:
        run("p6_build.py")
        run("p6_destruct.py")  # stump and felled top, cut from what was just built
