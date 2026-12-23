"""Frame drops while turning: one Workbench Play session, camera turning on the spot, groups hidden in turn or fixed at a LOD.

    python Docs/turn_cost.py OUT_DIR

Each changed run is compared with the full-view runs right before and after it. Also a still west view for cliffs, the cliffs'
own stones and forced cliff LODs. Saves nothing in the world; stops the Play it started.
"""
import json, os, statistics as st, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minaret_benchmark as m
from scene_cost import call, POS, WEST

CASES = {"cliffs hidden": ("hide", 0), "cliff stones hidden": ("hide", 7), "loose stones hidden": ("hide", 1), "trees hidden": ("hide", 2),
         "structures hidden": ("hide", 4), "tunnels hidden": ("hide", 5), "cliffs at LOD 0": ("lod", 0), "cliffs at LOD 4": ("lod", 4)}
STILL = ["cliffs hidden", "cliff stones hidden", "cliffs at LOD 0", "cliffs at LOD 4"]
rows = []


def change(case, on):
    kind, v = CASES[case]
    if kind == "hide":
        call("hide" if on else "show", group=v)
    else:
        call("lod", group=0, distance=v if on else -1)


def sample(mode, case, seconds):
    call("spin", distance=180 if mode == "turn" else 0)
    if mode == "still":
        call("look", pos=POS, ang=WEST)
    time.sleep(1.0); call("reset"); time.sleep(seconds)
    f = [int(x) for x in call("frames")["message"].split()][1:]; s = sorted(f)
    r = dict(mode=mode, case=case, avg=st.mean(f), p95=s[int(len(s) * .95)], p99=s[int(len(s) * .99)], max=s[-1], over50=sum(x > 50 for x in f), n=len(f), frames=f)
    rows.append(r)
    print(f"{mode:5} {case:22} avg {r['avg']:6.2f}  p95 {r['p95']:4}  p99 {r['p99']:4}  max {r['max']:4}  over 50 ms: {r['over50']:3} of {r['n']}", flush=True)


def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    if m.call_wb("GZ_WB_RenderBenchmark", action="status").get("inPlayMode"):
        sys.exit("already in Play: not mine, stopping")
    m.ensure_play_mode("127.0.0.1", 5775, True, 150)
    try:
        time.sleep(40); print(call("begin", pos=POS, ang=WEST)["message"], flush=True)
        sample("turn", "first turns", 4); sample("turn", "warm-up", 6)
        for rnd in range(3):
            order = list(CASES) if rnd % 2 == 0 else list(CASES)[::-1]
            sample("turn", "full", 4)
            for c in order:
                change(c, True); sample("turn", c, 4); change(c, False); sample("turn", "full", 4)
        for rnd in range(3):
            sample("still", "full", 3)
            for c in STILL:
                change(c, True); sample("still", c, 3); change(c, False); sample("still", "full", 3)
    finally:
        try:
            m.call_wb("GZ_WB_SceneCost", action="end")
        finally:
            m.call_wb("EMCP_WB_EditorControl", action="stop"); json.dump(rows, open(os.path.join(out, "turn.json"), "w"))
    print("\nfull minus case (positive: the case is faster)")
    for mode in ("turn", "still"):
        base = [r for r in rows if r["mode"] == mode and r["case"] == "full"]
        print(mode, "full: avg %.2f  p95 %.0f  p99 %.0f  worst %d  over 50 ms %.1f %%" % (*(st.mean(r[k] for r in base) for k in ("avg", "p95", "p99")), max(r["max"] for r in base), 100 * sum(r["over50"] for r in base) / sum(r["n"] for r in base)))
        for c in CASES:
            i = [i for i, r in enumerate(rows) if r["mode"] == mode and r["case"] == c]
            if i:
                d = {k: [(rows[j - 1][k] + rows[j + 1][k]) / 2 - rows[j][k] for j in i] for k in ("avg", "p95", "p99")}
                print(f"  {c:22} avg {st.mean(d['avg']):6.2f} {[round(x, 1) for x in d['avg']]}  p95 {st.mean(d['p95']):6.1f}  p99 {st.mean(d['p99']):6.1f}")


if __name__ == "__main__":
    main()
