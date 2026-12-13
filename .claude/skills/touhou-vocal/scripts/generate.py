"""1曲を staged / streaming で生成し、FLAC・MP3・ABC と計測値を --out に保存する。

使い方: generate.sh streaming --prompt DIR --out DIR [--score FILE.abc] [--bpm N] [--duration S] [--seed N] [--title T]
DIR には caption.txt（英語の説明文）と lyrics.txt（タグ付きの歌詞）を置く。
サービスを止めて起動し直すので、モデルロード時間も毎回計測する。終わってもサービスは動いたままで、Web UI で聴ける。
メモリは公式の acemusic profile と同じく、プロセスの phys_footprint（Metal込み）と
ioreg の AGX "In use system memory"（デバイス全体）を0.5秒ごとに読む。
"""

import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(os.environ["ACE_ROOT"])
ACEMUSIC = str(ROOT / "bin" / "acemusic")
CONFIG = Path(os.environ["XDG_CONFIG_HOME"]) / "acemusic"
MODELS = ROOT / "models"
SONGS = ROOT / "xdg" / "data" / "acemusic" / "songs"
GIB = 2**30


class MacUsage(ctypes.Structure):
    _fields_ = [
        ("uuid", ctypes.c_uint8 * 16),
        ("prior_to_footprint", ctypes.c_uint64 * 7),
        ("footprint", ctypes.c_uint64),
        ("prior_to_peak", ctypes.c_uint64 * 20),
        ("lifetime_peak", ctypes.c_uint64),
        ("remaining", ctypes.c_uint64 * 6),
    ]


_rusage = ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage
_rusage.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.POINTER(MacUsage))
_rusage.restype = ctypes.c_int


def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def owned_processes():
    """このディレクトリの acemusic とその子プロセス（モデルのワーカー）の pid -> rss(byte)。"""
    rows = []
    for line in sh("ps", "-axo", "pid=,ppid=,rss=,command=").splitlines():
        m = re.match(r"\s*(\d+)\s+(\d+)\s+(\d+)\s+(.*)", line)
        if m:
            rows.append((int(m[1]), int(m[2]), int(m[3]) * 1024, m[4]))
    exes = (str(ROOT / "bin" / "acemusic"), str(ROOT / "repo" / ".venv" / "bin" / "python"))
    owned = {pid for pid, _, _, cmd in rows if cmd.startswith(exes) and "bench.py" not in cmd}
    while children := {pid for pid, ppid, _, _ in rows if ppid in owned} - owned:
        owned |= children
    return {pid: rss for pid, _, rss, _ in rows if pid in owned}


def swap_used():
    m = re.search(r"used = ([\d.]+)M", sh("sysctl", "vm.swapusage"))
    return float(m[1]) * 2**20


def swap_counters():
    text = sh("vm_stat")
    page = int(re.search(r"page size of (\d+)", text)[1])
    ins = int(re.search(r"Swapins:\s+(\d+)", text)[1])
    outs = int(re.search(r"Swapouts:\s+(\d+)", text)[1])
    return ins * page, outs * page


def agx_in_use():
    m = re.search(r'"In use system memory"\s*=\s*(\d+)', sh("ioreg", "-r", "-d", "1", "-c", "AGXAccelerator", "-l"))
    return int(m[1]) if m else None


class Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.stop = threading.Event()
        self.t0 = time.monotonic()
        self.series = []
        self.lifetime = {}

    def run(self):
        while not self.stop.is_set():
            procs = owned_processes()
            footprint = 0
            for pid in procs:
                u = MacUsage()
                if _rusage(pid, 4, ctypes.byref(u)) == 0:
                    footprint += u.footprint
                    self.lifetime[pid] = max(self.lifetime.get(pid, 0), u.lifetime_peak)
            self.series.append(
                {
                    "t": round(time.monotonic() - self.t0, 2),
                    "footprint": footprint,
                    "rss": sum(procs.values()),
                    "agx": agx_in_use(),
                    "swap": swap_used(),
                    "nproc": len(procs),
                }
            )
            self.stop.wait(0.5)


def service_url():
    try:
        state = json.loads((CONFIG / "service.json").read_text())
        for key in ("url", "address", "base_url"):
            if isinstance(state.get(key), str) and state[key].startswith("http"):
                return state[key].rstrip("/")
        if "port" in state:
            return f"http://127.0.0.1:{state['port']}"
    except (OSError, ValueError):
        pass
    return "http://127.0.0.1:23765"


def call(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(service_url() + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    return json.loads(raw) if raw[:1] in (b"{", b"[") else raw


def write_launch(staged):
    path = CONFIG / "settings.json"
    CONFIG.mkdir(parents=True, exist_ok=True)
    settings = json.loads(path.read_text()) if path.exists() else {}
    settings["launch"] = {"mode": "manual", "staged": staged}
    path.write_text(json.dumps(settings, indent=2, ensure_ascii=False))


def stop_service():
    subprocess.run([ACEMUSIC, "service", "stop", "-q"], capture_output=True)
    for _ in range(60):
        if not owned_processes():
            return
        time.sleep(1)
    raise SystemExit(f"service did not exit: {owned_processes()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["staged", "streaming"])
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--bpm", type=int)
    ap.add_argument("--duration", type=float)
    ap.add_argument("--title", help="Web UI のライブラリでの曲名")
    ap.add_argument("--score", help="この ABC の楽譜に沿って作る（楽譜を書く段階を飛ばす）")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    prompt = Path(args.prompt)

    stop_service()
    write_launch(args.mode == "staged")
    swap0, (sin0, sout0) = swap_used(), swap_counters()
    agx0 = agx_in_use()
    sampler = Sampler()
    sampler.start()

    t_load = time.monotonic()
    start = subprocess.run(
        [ACEMUSIC, "service", "start", "--models", str(MODELS), "--out", str(SONGS), "--json"],
        capture_output=True,
        text=True,
    )
    t_ready = time.monotonic()
    if start.returncode:
        sampler.stop.set()
        raise SystemExit(f"service start failed:\n{start.stdout}\n{start.stderr}")
    startup, launch, info = call("/api/startup"), call("/api/launch"), call("/api/info")
    print(f"[{args.mode}] models ready in {t_ready - t_load:.1f}s", flush=True)

    request = {
        "caption": (prompt / "caption.txt").read_text().strip(),
        "lyrics": (prompt / "lyrics.txt").read_text().strip(),
        "timesignature": 4,
        "seed": args.seed,
        "abc": True,
        "streaming": True,
    }
    request.update({k: v for k, v in (("bpm", args.bpm), ("duration", args.duration)) if v is not None})
    if args.score:
        request.pop("abc")
        request["score"] = Path(args.score).read_text()
    t_post = time.monotonic()
    song = call("/api/sessions", request)
    sid = song["id"]
    events, seen, t_first, status = [], 0, None, song["status"]
    while True:
        page = call(f"/api/sessions/{sid}/events?since={seen}")
        now = time.monotonic()
        for ev in page["events"]:
            seen = ev["seq"]
            ev["wall"] = round(now - t_post, 2)
            events.append(ev)
            if ev["event"] == "first_pcm" and t_first is None:
                t_first = now
                print(f"[{args.mode}] first audio after {now - t_post:.1f}s", flush=True)
            elif ev["event"] == "stage_end":
                print(f"[{args.mode}] stage {ev.get('stage')} done: {ev.get('tokens')} tokens in {ev.get('seconds')}s", flush=True)
            elif ev["event"] in ("warning", "error"):
                print(f"[{args.mode}] {ev['event']}: {ev.get('message')}", flush=True)
        status = page["status"]
        if status in ("complete", "stopped", "failed"):
            break
        time.sleep(0.25)
    t_done = time.monotonic()
    time.sleep(2)
    sampler.stop.set()
    sampler.join()
    if status != "complete":
        raise SystemExit(f"song ended with status {status}; events in memory: {events[-5:]}")

    stem = out / out.name
    if args.title:
        call(f"/api/sessions/{sid}/song", {"title": args.title})
    Path(f"{stem}.flac").write_bytes(call(f"/api/sessions/{sid}/flac"))
    Path(f"{stem}.mp3").write_bytes(call(f"/api/sessions/{sid}/mp3"))
    subprocess.run([ACEMUSIC, "score", sid, "-o", f"{stem}.abc", "-q"], check=True)
    samples = next((e["samples"] for e in reversed(events) if e["event"] == "status" and "samples" in e), None)
    audio_s = samples / 48000 if samples else None
    plan = next((e["metadata"] for e in events if e["event"] == "metadata"), None)

    series = sampler.series
    peak_fp = max(p["footprint"] for p in series)
    agx_vals = [p["agx"] for p in series if p["agx"] is not None]
    swap_peak = max(p["swap"] for p in series)
    sin1, sout1 = swap_counters()
    gen_s = t_done - t_post
    metrics = {
        "mode": args.mode,
        "song_id": sid,
        "seed": args.seed,
        "plan": plan,
        "audio_seconds": audio_s,
        "model_load_seconds": round(t_ready - t_load, 2),
        "first_audio_seconds": round(t_first - t_post, 2) if t_first else None,
        "total_generation_seconds": round(gen_s, 2),
        "rtf": round(gen_s / audio_s, 3) if audio_s else None,
        "speed_x_realtime": round(audio_s / gen_s, 3) if audio_s else None,
        "peak_process_footprint_gib": round(peak_fp / GIB, 2),
        "sum_lifetime_peak_footprint_gib": round(sum(sampler.lifetime.values()) / GIB, 2),
        "peak_process_rss_gib": round(max(p["rss"] for p in series) / GIB, 2),
        "gpu_in_use_baseline_gib": round(agx0 / GIB, 2) if agx0 else None,
        "gpu_in_use_peak_gib": round(max(agx_vals) / GIB, 2) if agx_vals else None,
        "gpu_in_use_peak_increase_gib": round((max(agx_vals) - agx0) / GIB, 2) if agx_vals and agx0 else None,
        "swap_used_before_gib": round(swap0 / GIB, 2),
        "swap_used_peak_gib": round(swap_peak / GIB, 2),
        "swap_used_after_gib": round(swap_used() / GIB, 2),
        "swap_used_peak_increase_gib": round((swap_peak - swap0) / GIB, 2),
        "swapins_gib": round((sin1 - sin0) / GIB, 3),
        "swapouts_gib": round((sout1 - sout0) / GIB, 3),
        "stages": [e for e in events if e["event"] == "stage_end"],
        "startup": startup,
        "launch": launch,
        "info": info,
        "request": request,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
    (out / "events.json").write_text(json.dumps(events, indent=2, ensure_ascii=False))
    (out / "memory_series.json").write_text(json.dumps(series))
    keys = [k for k in metrics if k not in ("stages", "startup", "launch", "info", "request", "plan")]
    print(json.dumps({k: metrics[k] for k in keys}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
