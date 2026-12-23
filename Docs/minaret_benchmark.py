"""Automated render benchmark runner for Arma Reforger Workbench (port 5775).

Uses EnfusionMCP's NET API (`EMCP_WB_EditorControl`, `GZ_WB_RenderBenchmark`) to:
  1. Ensure Workbench is in Play Mode (switches to Play Mode automatically unless --no-auto-play).
  2. Run `GZ_MinaretRenderBenchmark` one or more times.
  3. Poll until completion and output structured JSON or a summary table.

Examples:
    python Docs/minaret_benchmark.py
    python Docs/minaret_benchmark.py --runs 3 --json
    python Docs/minaret_benchmark.py --cam-pos "1919.24 -31.35 1130.2" --ang-away "0.3 -88.91 0" --ang-snap "0.3 90 0"
"""
import argparse
import json
import socket
import statistics
import struct
import sys
import time


def _pascal(text: str) -> bytes:
    data = text.encode("utf-8")
    return struct.pack("<i", len(data)) + data


def call_wb(func: str, host: str = "127.0.0.1", port: int = 5775, timeout: float = 30.0, **params) -> dict:
    payload = {k: v for k, v in params.items() if v is not None}
    payload["APIFunc"] = func
    req = struct.pack("<i", 1) + _pascal("EnfusionMCP") + _pascal("JsonRPC") + _pascal(json.dumps(payload))

    with socket.create_connection((host, port), timeout=5.0) as s:
        s.settimeout(timeout)
        s.sendall(req)
        s.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)

    reply = b"".join(chunks)
    if len(reply) < 4:
        raise RuntimeError(f"Empty/short reply from Workbench ({len(reply)} bytes)")

    offset = 0
    n_status = struct.unpack_from("<i", reply, offset)[0]
    offset += 4
    status = reply[offset:offset + n_status].decode("utf-8", "ignore")
    offset += n_status
    if status != "Ok":
        raise RuntimeError(f"Workbench NET API error: {status}")

    if offset + 4 <= len(reply):
        n_json = struct.unpack_from("<i", reply, offset)[0]
        offset += 4
        body = reply[offset:offset + n_json].decode("utf-8", "ignore")
        return json.loads(body) if body else {}
    return {}


def ensure_play_mode(host: str, port: int, auto_play: bool, wait_s: float) -> bool:
    st = call_wb("GZ_WB_RenderBenchmark", host=host, port=port, action="status")
    if st.get("inPlayMode"):
        return False

    if not auto_play:
        raise RuntimeError("Workbench is not in Play Mode (pass without --no-auto-play to start it automatically).")

    call_wb("EMCP_WB_EditorControl", host=host, port=port, action="play", debugMode=False, fullScreen=False)
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        time.sleep(0.5)
        try:
            st = call_wb("GZ_WB_RenderBenchmark", host=host, port=port, action="status")
            if st.get("inPlayMode"):
                return True
        except (OSError, RuntimeError):
            pass

    raise TimeoutError(f"Workbench did not enter Play Mode within {wait_s:.1f}s.")


def run_once(args) -> dict:
    start_resp = call_wb(
        "GZ_WB_RenderBenchmark",
        host=args.host,
        port=args.port,
        action="start",
        targetName=args.target,
        targetPrefab=args.target_prefab,
        targetPos=args.target_pos,
        camPos=args.cam_pos,
        camAngAway=args.ang_away,
        camAngSnap=args.ang_snap,
        warmupMs=args.warmup_ms,
        postFrames=args.post_frames,
        timeoutMs=args.timeout_ms,
    )
    if start_resp.get("status") != "started":
        raise RuntimeError(f"Failed to start benchmark: {start_resp}")

    run_id = start_resp.get("runId")
    poll_timeout_s = (args.warmup_ms + args.timeout_ms) / 1000.0 + 15.0
    deadline = time.monotonic() + poll_timeout_s

    while time.monotonic() < deadline:
        time.sleep(0.15)
        st = call_wb("GZ_WB_RenderBenchmark", host=args.host, port=args.port, action="status")
        bench_state = st.get("benchState")
        if st.get("runId") == run_id and bench_state in ("done", "timeout", "error"):
            return st
        if bench_state == "error" and st.get("runId") in (run_id, None, 0):
            return st

    raise TimeoutError(f"Benchmark run #{run_id} did not finish within {poll_timeout_s:.1f}s.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Big_Minaret_02_1 render benchmark via Workbench NET API.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5775)
    parser.add_argument("--runs", type=int, default=1, help="Number of benchmark runs to execute.")
    parser.add_argument("--target", default=None, help="Target entity name (default: Big_Minaret_02_1).")
    parser.add_argument("--target-prefab", default=None, help="Fallback prefab substring (default: Big_Minaret_02).")
    parser.add_argument("--target-pos", default=None, help="Fallback search position 'x y z'.")
    parser.add_argument("--cam-pos", default=None, help="Camera position 'x y z'.")
    parser.add_argument("--ang-away", default=None, help="Away camera angles 'pitch yaw roll'.")
    parser.add_argument("--ang-snap", default=None, help="Snap camera angles 'pitch yaw roll'.")
    parser.add_argument("--warmup-ms", type=int, default=1000)
    parser.add_argument("--post-frames", type=int, default=30)
    parser.add_argument("--timeout-ms", type=int, default=5000)
    parser.add_argument("--play-wait-s", type=float, default=30.0)
    parser.add_argument("--no-auto-play", action="store_true", help="Fail instead of switching Workbench to Play Mode.")
    parser.add_argument("--keep-play", action="store_true", help="Leave Play Mode running after finishing.")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON.")
    args = parser.parse_args()

    started_play = False
    results = []
    try:
        started_play = ensure_play_mode(args.host, args.port, not args.no_auto_play, args.play_wait_s)
        for _ in range(max(1, args.runs)):
            results.append(run_once(args))
    finally:
        if started_play and not args.keep_play:
            try:
                call_wb("EMCP_WB_EditorControl", host=args.host, port=args.port, action="stop")
            except Exception:
                pass

    any_timeout = any(r.get("timedOut") or r.get("benchState") == "timeout" for r in results)
    any_error = any(r.get("benchState") == "error" for r in results)

    summary = {
        "runs": results,
        "count": len(results),
        "timedOut": any_timeout,
        "error": any_error,
    }
    vis_ms = [r["firstVisibleMs"] for r in results if not r.get("timedOut") and r.get("firstVisibleMs", -1) >= 0]
    post_avg = [r["postAvgMs"] for r in results if r.get("postAvgMs") is not None]
    away_avg = [r["awayAvgMs"] for r in results if r.get("awayAvgMs") is not None]
    if vis_ms:
        summary["firstVisibleMs_median"] = statistics.median(vis_ms)
        summary["firstVisibleMs_min"] = min(vis_ms)
        summary["firstVisibleMs_max"] = max(vis_ms)
    if post_avg:
        summary["postAvgMs_median"] = round(statistics.median(post_avg), 2)
    if away_avg:
        summary["awayAvgMs_median"] = round(statistics.median(away_avg), 2)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for r in results:
            print(r.get("summary") or json.dumps(r))
        if len(results) > 1 and vis_ms:
            print(
                f"Aggregate ({len(results)} runs): "
                f"firstVisibleMs median={summary['firstVisibleMs_median']} ms "
                f"(min={summary['firstVisibleMs_min']}, max={summary['firstVisibleMs_max']}), "
                f"awayAvgMs median={summary.get('awayAvgMs_median')}, "
                f"postAvgMs median={summary.get('postAvgMs_median')}"
            )

    if any_error:
        return 1
    if any_timeout:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
