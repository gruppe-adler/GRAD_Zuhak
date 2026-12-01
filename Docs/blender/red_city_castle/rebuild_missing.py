"""Rebuild only the castle textures and models that Workbench has not built yet.

    python rebuild_missing.py

Workbench imports a changed file by itself within seconds, and a second explicit rebuild of the same file while that
runs fails with "Unable to save" (and removes the model). So: wait until the list of unbuilt files stops shrinking,
then ask for the rest one by one.
"""
import os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0]]
src = open(os.path.join(HERE, "rebuild_wb.py")).read().split("for extension, built_ext in")[0]
exec(compile(src, "rebuild_wb.py", "exec"))


def settle(extension, built, patience=45, limit=600):
    """Wait for Workbench's own import: until nothing is left, or the count has not changed for `patience` s."""
    start, last, changed = time.time(), None, time.time()
    while time.time() - start < limit:
        left = len([p for p in files(extension) if stale(p, built)])
        if left == 0:
            return
        if left != last:
            last, changed = left, time.time()
            print("  %d %s still unbuilt" % (left, extension), flush=True)
        elif time.time() - changed > patience:
            return
        time.sleep(3)


STAGES = os.environ.get("STAGES", "tif,fbx").split(",")     # env STAGES=tif or fbx: only that kind
for extension, built in ((".tif", ".edds"), (".fbx", ".xob")):
    if extension[1:] not in STAGES:
        continue
    print("waiting for Workbench's own import of changed %s files..." % extension, flush=True)
    settle(extension, built)
    todo = [p for p in files(extension) if stale(p, built)]
    print("missing or stale %s:" % extension, len(todo), flush=True)
    for path in todo:
        call("EMCP_WB_Resources", action="rebuild", path=path)
        end = time.time() + 180
        while time.time() < end and stale(path, built):
            time.sleep(1)
        print(" ok " if not stale(path, built) else " NOT built ", path, flush=True)
