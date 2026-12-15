"""Dirt walls, damage states: shared helpers for the damage_*.py scripts (nothing here runs on its own).

The existing pipeline scripts run at import time (they read sys.argv and open files), so their functions are borrowed
by parsing the source and executing only the wanted functions and constants into a private namespace. Whatever the
pipeline scripts get changed to later is picked up without copying code.
"""
import ast
import json
import math
import os
import random
import sys
import types

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))

# family -> (staging folder of its shapes blend, is it cut into two halves)
FAMILIES = {
    "Long": ("work", True), "LongB": ("work", True), "Round": ("work", True), "Short": ("work", True),
    "ShortB": ("work", True), "Plaster": ("work_plaster", True), "PlasterS": ("work_plaster", True),
    "XS": ("work_xs", False), "XXS": ("work_xxs", False),
    "XSB": ("work_xsv", False), "XSC": ("work_xsv", False),
}
STATES = ("", "_Cracked", "_BreachedA", "_BreachedB", "_Rubble")     # the ladder of one half ("" = intact)
HEIGHT = 2.6


def log(tag, m):
    print(f"[{tag}] {m}", flush=True)


def borrow(filename, names, extra=None):
    """A namespace holding the named functions, classes and constants of one of the pipeline scripts."""
    ns = types.ModuleType(os.path.splitext(filename)[0] + "_borrowed")
    d = ns.__dict__
    d.update(bpy=bpy, bmesh=bmesh, np=np, math=math, random=random, sys=sys, os=os, json=json, Matrix=Matrix,
             Vector=Vector, kdtree=kdtree, noise=noise, BVHTree=BVHTree)
    src = open(os.path.join(HERE, filename), encoding="utf-8").read()
    wanted, found, body = set(names), set(), []
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in wanted:
            found.add(node.name)
            body.append(node)
        elif isinstance(node, ast.Assign):
            targets = []
            for t in node.targets:
                targets += list(t.elts) if isinstance(t, ast.Tuple) else [t]
            hit = {t.id for t in targets if isinstance(t, ast.Name)} & wanted
            if hit:
                found |= hit
                body.append(node)
    assert found == wanted, f"{filename}: not found {wanted - found}"
    exec(compile(ast.Module(body=body, type_ignores=[]), filename, "exec"), d)
    if extra:
        d.update(extra)
    return ns


def shape_tools():
    """Geometry helpers of shape_dirt_walls.py."""
    return borrow("shape_dirt_walls.py", {
        "HEIGHT", "BURY", "BODY", "SILL", "material", "new_object", "activate", "apply_modifier", "boolean",
        "duplicate", "remove", "islands", "keep_islands", "extent", "cut", "jagged", "prism", "heap", "join",
        "grounded_only", "is_inside", "settle", "Pile", "clod", "side_of", "crown_height"},
        extra={"log": lambda m: log("SHAPE", m)})


def body_span(me):
    """Where the wall itself starts and ends (percentiles, so a straw tuft or stone does not count)."""
    x = [v.co.x for v in me.vertices if 0.3 < v.co.z < 2.0]
    return float(np.percentile(x, 0.5)), float(np.percentile(x, 99.5))


def mesh_arrays(me):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def smooth_normals(me, iters=3):
    """Vertex normals averaged over a few rings, so a displacement runs straight into the surface."""
    n = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", n)
    n = n.reshape(-1, 3).astype(np.float64)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    for _ in range(iters):
        acc = n.copy()
        np.add.at(acc, e[:, 0], n[e[:, 1]])
        np.add.at(acc, e[:, 1], n[e[:, 0]])
        n = acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-9)
    return n


def clear_custom_normals(ob):
    if ob.data.has_custom_normals:
        bpy.context.view_layer.objects.active = ob
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
