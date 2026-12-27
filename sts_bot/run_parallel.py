#!/usr/bin/env python3
"""Launch N parallel isolated Slay the Spire bot workers (small windowed 640x360).

Uses symlinks for read-only game jars/JRE (~0 extra disk space),
per-worker betaPreferences/ and -Duser.home for independent ports & saves,
and sets each worker's display to 640x360 windowed so 4 windows fit in a 2x2 grid.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

APP_RES = Path("/Applications/SlayTheSpire.app/Contents/Resources")
STS_ROOT = Path("/Users/dingjinyu/Documents/deepseek-harness/default-workspace/slay-the-spire")
BOT_DIR = STS_ROOT / "sts_bot"
WORKERS_DIR = STS_ROOT / "workers"
RELAY_CJS = STS_ROOT / "slay-the-spire-mcp" / "relay" / "relay.cjs"
NODE_BIN = "/opt/homebrew/bin/node"

BASE_PORT = 19988
SHARED_SYMLINKS = ["desktop-1.0.jar", "jre", "ModTheSpire.jar", "mods", "mts-launcher.jar", "config.json"]


def setup_worker(idx: int, base_port: int, width: int, height: int, fps: int) -> tuple[Path, int]:
    port = base_port + idx
    wdir = WORKERS_DIR / f"w{idx}"
    wdir.mkdir(parents=True, exist_ok=True)

    # Symlink shared read-only game files
    for name in SHARED_SYMLINKS:
        src = APP_RES / name
        dst = wdir / name
        if dst.is_symlink() or dst.exists():
            if dst.is_symlink() and dst.resolve() == src.resolve():
                continue
            if dst.is_symlink():
                dst.unlink()
        if src.exists() and not dst.exists():
            dst.symlink_to(src)

    # Isolated preferences (copy once so each worker has Fast Mode, STSTips, Ambience Off)
    prefs_dst = wdir / "betaPreferences"
    if not prefs_dst.exists():
        shutil.copytree(APP_RES / "betaPreferences", prefs_dst)

    # Ensure sound ambience is off in worker prefs
    (prefs_dst / "STSSound").write_text('{\n  "Ambience On": "false",\n  "Mute in Bg": "true"\n}\n', encoding="utf-8")

    # Small windowed display config so 4 windows fit in a 2x2 grid without overlapping
    (wdir / "info.displayconfig").write_text(f"{width}\n{height}\n{fps}\nfalse\nfalse\nfalse\n", encoding="utf-8")

    # Isolated ModTheSpire / CommunicationMod preferences via -Duser.home=<wdir>
    mts_prefs = wdir / "Library" / "Preferences" / "ModTheSpire"
    comm_prefs = mts_prefs / "CommunicationMod"
    comm_prefs.mkdir(parents=True, exist_ok=True)

    (mts_prefs / "mod_lists.json").write_text(
        '{\n  "defaultList": "<Default>",\n  "lists": {\n    "<Default>": [\n      "BaseMod.jar",\n      "CommunicationMod.jar",\n      "ResizableWindow.jar"\n    ]\n  }\n}\n',
        encoding="utf-8",
    )

    relay_sh = wdir / "relay.sh"
    relay_sh.write_text(
        f"#!/bin/sh\nexport STS_WS_URL=ws://127.0.0.1:{port}\nexec {NODE_BIN} {RELAY_CJS}\n",
        encoding="utf-8",
    )
    os.chmod(relay_sh, 0o755)

    (comm_prefs / "config.properties").write_text(
        f"command={relay_sh}\nrunAtGameStart=true\nverbose=false\nmaxInitializationTimeout=10\n",
        encoding="utf-8",
    )

    (wdir / "sendToDevs").mkdir(exist_ok=True)
    return wdir, port


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--base-port", type=int, default=BASE_PORT)
    parser.add_argument("--runs", type=int, default=3, help="Runs per worker")
    parser.add_argument("--width", type=int, default=1024)
    parser.add_argument("--height", type=int, default=576)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--speed", type=float, default=4.0, help="Animation speed multiplier (1.0 - 8.0)")
    parser.add_argument("--stop-on-victory", action="store_true", help="Stop entire batch immediately on first victory")
    args = parser.parse_args()

    bot_procs = []
    game_procs = []
    log_files = []

    print(f"[parallel] Setting up {args.workers} workers ({args.width}x{args.height} windowed, {args.runs} runs each)...", flush=True)
    for i in range(args.workers):
        wdir, port = setup_worker(i, args.base_port, args.width, args.height, args.fps)
        bot_log = open(f"/tmp/sts_w{i}_bot.log", "w", encoding="utf-8")
        game_log = open(f"/tmp/sts_w{i}_game.log", "w", encoding="utf-8")
        log_files.extend([bot_log, game_log])

        bp = subprocess.Popen(
            [sys.executable, "-u", str(BOT_DIR / "bot.py"), "--port", str(port), "--runs", str(args.runs)],
            cwd=str(BOT_DIR),
            stdout=bot_log,
            stderr=subprocess.STDOUT,
        )
        bot_procs.append((i, port, bp))
        print(f"[parallel] w{i}: bot started on port {port} (pid={bp.pid})", flush=True)

    time.sleep(1.5)

    def launch_game(i: int):
        wdir = WORKERS_DIR / f"w{i}"
        game_log = log_files[i * 2 + 1]
        return subprocess.Popen(
            [
                str(APP_RES / "jre" / "bin" / "java"),
                f"-Duser.home={wdir}",
                f"-Dsts.width={args.width}",
                f"-Dsts.height={args.height}",
                f"-Dsts.fps={args.fps}",
                f"-Dsts.speed={args.speed}",
                "-jar",
                str(wdir / "ModTheSpire.jar"),
                "--skip-launcher",
            ],
            cwd=str(wdir),
            stdout=game_log,
            stderr=subprocess.STDOUT,
        )

    for i in range(args.workers):
        gp = launch_game(i)
        game_procs.append([i, gp, 0])  # [worker_idx, proc, retry_count]
        print(f"[parallel] w{i}: game started (pid={gp.pid}), waiting for GL/Relay init...", flush=True)
        # Wait up to 22s for this worker's LWJGL + Relay to connect before starting the next window
        # (prevents Rosetta x86_64 OpenGL concurrent startup SIGABRT crashes!)
        t0 = time.time()
        while time.time() - t0 < 22.0:
            if gp.poll() is not None:
                print(f"[parallel] w{i}: startup crash detected (rc={gp.returncode}), will auto-retry!", flush=True)
                break
            if "Relay connected!" in Path(f"/tmp/sts_w{i}_bot.log").read_text(encoding="utf-8", errors="ignore"):
                time.sleep(1.5)
                break
            time.sleep(1.0)

    print("[parallel] All workers launched! Monitoring...", flush=True)
    victory_worker = None
    seen_victories = set()
    try:
        while True:
            alive = sum(1 for _, _, bp in bot_procs if bp.poll() is None)
            # Auto-monitor game processes: if a game crashed before completing its runs, relaunch bot (if needed) + game (max 2 retries)!
            for entry in game_procs:
                i, gp, retries = entry
                _, port, bp = bot_procs[i]
                bot_txt = Path(f"/tmp/sts_w{i}_bot.log").read_text(encoding="utf-8", errors="ignore")
                done_runs = bot_txt.count("Finished: floor=")
                if gp.poll() is not None and done_runs < args.runs and retries < 2:
                    entry[2] += 1
                    rem = args.runs - done_runs
                    print(f"[parallel] w{i}: game exited early (rc={gp.returncode}, done={done_runs}/{args.runs}), auto-relaunching ({rem} runs left, retry {entry[2]}/2)...", flush=True)
                    if bp.poll() is not None:
                        bot_log = open(f"/tmp/sts_w{i}_bot.log", "a", encoding="utf-8")
                        log_files.append(bot_log)
                        bp = subprocess.Popen(
                            [sys.executable, "-u", str(BOT_DIR / "bot.py"), "--port", str(port), "--runs", str(rem)],
                            cwd=str(BOT_DIR),
                            stdout=bot_log,
                            stderr=subprocess.STDOUT,
                        )
                        bot_procs[i] = (i, port, bp)
                        time.sleep(1.0)
                    entry[1] = launch_game(i)
                    time.sleep(3.0)
            # Check if any worker scored VICTORY
            for i, port, bp in bot_procs:
                if i not in seen_victories:
                    txt = Path(f"/tmp/sts_w{i}_bot.log").read_text(encoding="utf-8", errors="ignore")
                    if "VICTORY on Run" in txt:
                        seen_victories.add(i)
                        print(f"[parallel] 🏆 VICTORY DETECTED on worker w{i} (port {port})!", flush=True)
                        if args.stop_on_victory:
                            victory_worker = i
                            break
            if victory_worker is not None or alive == 0:
                break
            time.sleep(5)
    finally:
        # Auto-close all game windows & bot processes on finish (SIGKILL avoids Rosetta audio SIGABRT popup!)
        for _, _, bp in bot_procs:
            if bp.poll() is None:
                try:
                    bp.kill()
                except Exception:
                    pass
        for _, gp, _ in game_procs:
            if gp.poll() is None:
                try:
                    gp.kill()
                except Exception:
                    pass
        for f in log_files:
            try:
                f.close()
            except Exception:
                pass

    if victory_worker is not None:
        return

    print("[parallel] All bot workers finished & windows closed cleanly!", flush=True)
    for i, port, bp in bot_procs:
        print(f"\n=== w{i} (port {port}) tail ===", flush=True)
        lines = Path(f"/tmp/sts_w{i}_bot.log").read_text(encoding="utf-8", errors="ignore").splitlines()
        for line in lines[-12:]:
            print(line, flush=True)


if __name__ == "__main__":
    main()
