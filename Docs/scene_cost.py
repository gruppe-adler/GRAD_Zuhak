"""What does a view cost? One Workbench Play session, camera held still, groups of objects hidden and shown in turn.

    python Docs/scene_cost.py OUT_DIR [--pid WORKBENCH_PID --gpu-script gpu.ps1]

Needs the world open in edit mode. Saves nothing in the world; stops the Play it started. Every "hidden" sample is compared
with the full-view samples right before and after it, because frame times drift within a Play session.
"""
import argparse, json, os, statistics as st, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minaret_benchmark as m

NAMES = {0: "cliffs", 1: "stones", 2: "trees", 3: "bushes, plants", 4: "structures, props", 5: "tunnels", 6: "the rest", 100: "sun shadows"}
POS = "1919.24 -31.35 1130.2"
WEST, EAST = "0.3 -88.91 0", "0.3 90 0"


def call(action, **kw):
    r = m.call_wb("GZ_WB_SceneCost", action=action, **kw)
    if r.get("status") != "ok":
        raise RuntimeError(f"{action}: {r}")
    return r


def sample(seconds=3.0, settle=1.2):
    time.sleep(settle)
    call("reset"); t0 = time.time(); time.sleep(seconds); r = call("read")
    return dict(t0=t0, t1=time.time(), avg=r["average"], med=r["median"], max=r["slowest"], n=r["frames"])


def main():
    p = argparse.ArgumentParser(); p.add_argument("out"); p.add_argument("--pid"); p.add_argument("--gpu-script"); p.add_argument("--rounds", type=int, default=3)
    a = p.parse_args(); os.makedirs(a.out, exist_ok=True); gpu_log = os.path.join(a.out, "gpu.txt")
    if m.call_wb("GZ_WB_RenderBenchmark", action="status").get("inPlayMode"):
        sys.exit("already in Play: not mine, stopping")
    rows, gpu = [], None

    def note(kind, view="west", **kw):
        r = dict(kind=kind, view=view, **kw, **sample()); rows.append(r)
        print(f"{kind:8} {view:5} {str(kw):42} avg {r['avg']:6.2f}  median {r['med']:5.1f}  max {r['max']:4}  frames {r['n']}", flush=True)

    m.ensure_play_mode("127.0.0.1", 5775, True, 150)
    try:
        if a.pid and a.gpu_script:
            gpu = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", a.gpu_script, a.pid, gpu_log])
        time.sleep(30)
        print(call("begin", pos=POS, ang=WEST)["message"], flush=True)
        for i in range(16):
            note("drift")
        for rnd in range(a.rounds):
            order = list(NAMES) if rnd % 2 == 0 else list(NAMES)[::-1]
            note("full")
            for g in order:
                n = call("hide", group=g)["count"]; note("hidden", group=g, changed=n)
                call("show", group=g); note("full")
        for d in (300, 600):
            for g in (1, 2, 3):
                call("hide", group=g, distance=d)
            note("far", group=d); 
            for g in (1, 2, 3):
                call("show", group=g)
            note("full")
        for g in range(7):
            call("hide", group=g)
        for i in range(3):
            note("nothing")
        call("hide", group=100); note("nothing", group=100); call("show", group=100)
        for g in range(7):
            call("show", group=g)
        for i in range(2):
            note("full")
        call("look", pos=POS, ang=EAST)
        for i in range(2):
            note("full", "east")
        call("look", pos=POS, ang=WEST); time.sleep(1); call("mark"); time.sleep(2)
        print("drawn, west:", call("drawn")["count"], flush=True)
    finally:
        try:
            m.call_wb("GZ_WB_SceneCost", action="end")
        finally:
            m.call_wb("EMCP_WB_EditorControl", action="stop")
            if gpu:
                gpu.kill()
            json.dump(rows, open(os.path.join(a.out, "scene.json"), "w"), indent=1)

    load = []
    if os.path.exists(gpu_log):
        load = [tuple(map(float, l.split(";"))) for l in open(gpu_log) if ";" in l]

    def gpu_of(r):
        v = [x for t, x in load if r["t0"] * 1000 + 800 <= t <= r["t1"] * 1000 + 200]
        return st.mean(v) if v else float("nan")

    print("\nsaved by hiding, ms (each against the full view before and after it)")
    for g, name in NAMES.items():
        d, u = [], []
        for i, r in enumerate(rows):
            if r["kind"] == "hidden" and r["group"] == g:
                d.append((rows[i - 1]["avg"] + rows[i + 1]["avg"]) / 2 - r["avg"]); u.append(gpu_of(r))
        print(f"{name:18} mean {st.mean(d):6.2f}  each {[round(x, 2) for x in d]}  GPU {st.mean(u):.0f} %")
    for kind in ("drift", "full", "far", "nothing"):
        for view in ("west", "east"):
            s = [r for r in rows if r["kind"] == kind and r["view"] == view]
            if s:
                print(f"{kind:8} {view}: {[round(r['avg'], 1) for r in s]}  GPU {[round(gpu_of(r)) if gpu_of(r) == gpu_of(r) else None for r in s]}")


if __name__ == "__main__":
    main()
