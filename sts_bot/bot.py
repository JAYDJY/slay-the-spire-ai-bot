#!/usr/bin/env python3
"""Event-driven Slay the Spire local bot over WebSocket (ws://127.0.0.1:19988).

Compatible with the existing CommunicationMod + relay.cjs setup.
Logs every run to logs/run_*.jsonl, escalations to logs/escalations.jsonl,
and appends summary stats to best_result.csv (same pattern as balatro_ai_pk).
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import websockets

import policy

ROOT = Path(__file__).resolve().parent
LOGS_DIR = ROOT / "logs"
CSV_PATH = ROOT / "best_result.csv"
ESC_PATH = LOGS_DIR / "escalations.jsonl"


def compact_snapshot(st: Dict[str, Any]) -> Dict[str, Any]:
    gs = st.get("game_state", {}) or {}
    ss = gs.get("screen_state", {}) or {}
    return {
        "floor": gs.get("floor"),
        "act": gs.get("act"),
        "hp": f"{gs.get('current_hp')}/{gs.get('max_hp')}",
        "gold": gs.get("gold"),
        "screen": gs.get("screen_type"),
        "event_id": ss.get("event_id"),
        "choices": gs.get("choice_list", []),
        "deck_size": len(gs.get("deck", []) or []),
        "relics": [r.get("id") for r in (gs.get("relics", []) or [])],
    }


def append_csv(row: Dict[str, Any]) -> None:
    exists = CSV_PATH.exists()
    fieldnames = ["timestamp", "run_id", "character", "floor", "act", "victory", "hp", "gold", "deck_size", "steps", "duration_s", "last_room", "escalations"]
    with CSV_PATH.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        if not exists:
            w.writeheader()
        w.writerow(row)


async def handle_connection(ws, args):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    run_idx = 0
    run_log_path = None
    run_start = time.time()
    steps = 0
    esc_count = 0
    last_floor = 0
    last_act = 1
    last_hp = "0/0"
    last_gold = 0
    last_deck_size = 0
    last_room = ""
    in_run = False
    last_sig = None
    repeat_count = 0

    def start_new_run():
        nonlocal run_idx, run_log_path, run_start, steps, esc_count, last_floor, last_act, in_run
        run_idx += 1
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_log_path = LOGS_DIR / f"run_{ts}_{run_idx}.jsonl"
        run_start = time.time()
        steps = 0
        esc_count = 0
        last_floor = 0
        last_act = 1
        in_run = True
        print(f"[bot] === Starting Run #{run_idx} (log: {run_log_path.name}) ===", flush=True)

    def finish_run(victory: bool):
        nonlocal in_run
        if not in_run:
            return
        dur = round(time.time() - run_start, 2)
        row = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "run_id": run_idx,
            "character": "IRONCLAD",
            "floor": last_floor,
            "act": last_act,
            "victory": victory,
            "hp": last_hp,
            "gold": last_gold,
            "deck_size": last_deck_size,
            "steps": steps,
            "duration_s": dur,
            "last_room": last_room,
            "escalations": esc_count,
        }
        append_csv(row)
        print(f"[bot] === Run #{run_idx} Finished: floor={last_floor} act={last_act} victory={victory} steps={steps} dur={dur}s escalations={esc_count} ===", flush=True)
        in_run = False

    print("[bot] Relay connected!", flush=True)
    watchdog_pending = False
    watchdog_streak = 0
    while True:
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=15.0)
        except asyncio.TimeoutError:
            watchdog_pending = True
            watchdog_streak += 1
            print(f"[bot] Watchdog #{watchdog_streak}: 15s no state from game, sending 'state'...", flush=True)
            await ws.send("state")
            continue
        except websockets.ConnectionClosed:
            break
        try:
            st = json.loads(raw)
        except Exception:
            continue

        gs_pre = st.get("game_state", {}) or {}
        if not st.get("ready_for_command"):
            if watchdog_pending:
                watchdog_pending = False
                cmds_pre = st.get("available_commands", []) or []
                if gs_pre.get("action_phase") == "WAITING_ON_USER" or (not st.get("in_game") and "start" in cmds_pre):
                    print(f"[bot] Watchdog recovery: acting on WAITING_ON_USER (screen={gs_pre.get('screen_type')}, cmds={cmds_pre})", flush=True)
                    watchdog_streak = 0
                elif watchdog_streak >= 2 and "wait" in cmds_pre:
                    print(f"[bot] Watchdog recovery: sending 'wait 30' to nudge CommunicationMod", flush=True)
                    await ws.send("wait 30")
                    continue
                else:
                    continue
            else:
                continue
        else:
            watchdog_pending = False
            watchdog_streak = 0

        gs = st.get("game_state", {}) or {}
        if st.get("in_game") and gs.get("screen_type") != "GAME_OVER":
            if not in_run:
                start_new_run()
            last_floor = int(gs.get("floor", last_floor) or last_floor)
            last_act = int(gs.get("act", last_act) or last_act)
            last_hp = f"{gs.get('current_hp', 0)}/{gs.get('max_hp', 0)}"
            last_gold = int(gs.get("gold", 0) or 0)
            last_deck_size = len(gs.get("deck", []) or [])
            last_room = str(gs.get("room_type", last_room))

        cmd, note, esc = policy.decide(st)
        # Global anti-loop breaker: never get permanently stuck repeating the exact same command!
        sig = (last_floor, gs.get("screen_type", "MENU"), cmd)
        if st.get("in_game") and sig == last_sig:
            repeat_count += 1
        else:
            last_sig = sig
            repeat_count = 0
        if repeat_count >= 6:
            cmds_now = st.get("available_commands", [])
            for escape in ("confirm", "proceed", "leave", "skip", "end"):
                if escape in cmds_now and escape != cmd:
                    print(f"[bot] ANTI-LOOP: {sig} repeated {repeat_count}x -> forcing '{escape}'", flush=True)
                    cmd, note, esc = escape, f"anti-loop escape ({escape})", f"anti_loop:{gs.get('screen_type')}"
                    repeat_count = 0
                    break
        steps += 1

        # Optional stop floor for testing / human-in-the-loop review
        if args.max_floor and st.get("in_game") and last_floor >= args.max_floor:
            print(f"[bot] Reached target max_floor={args.max_floor} (hp={last_hp}, gold={last_gold}, steps={steps}, dur={time.time()-run_start:.1f}s)!", flush=True)
            finish_run(victory=False)
            await ws.close()
            return

        if run_log_path and st.get("in_game"):
            with run_log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "t": round(time.time() - run_start, 2),
                    "f": last_floor,
                    "scr": gs.get("screen_type"),
                    "cmd": cmd,
                    "note": note,
                    "hp": last_hp,
                    "esc": esc,
                }, ensure_ascii=False) + "\n")

        if esc:
            esc_count += 1
            with ESC_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "ts": datetime.now().isoformat(timespec="seconds"),
                    "run_id": run_idx,
                    "reason": esc,
                    "note": note,
                    "state": compact_snapshot(st),
                }, ensure_ascii=False) + "\n")

        if args.verbose or (steps % 10 == 1) or gs.get("screen_type") in ("MAP", "CARD_REWARD", "REST", "EVENT", "GAME_OVER", "BOSS_REWARD"):
            print(f"[bot] #{steps:03d} F{last_floor:02d} {last_hp:>7} {gs.get('screen_type','MENU'):<13} -> {cmd:<20} ({note})", flush=True)

        if gs.get("screen_type") == "GAME_OVER":
            victory = bool((gs.get("screen_state") or {}).get("victory", False))
            finish_run(victory=victory)
            if victory:
                print(f"[bot] 🏆 VICTORY on Run #{run_idx}!", flush=True)
            if run_idx >= args.runs:
                print(f"[bot] Completed requested {args.runs} run(s). Exiting.", flush=True)
                await ws.send(cmd)
                await asyncio.sleep(0.5)
                await ws.close()
                return

        await ws.send(cmd)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=19988)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--max-floor", type=int, default=0, help="Stop after reaching this floor (0 = play until Game Over)")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    stop_event = asyncio.Event()

    async def handler(ws):
        try:
            await handle_connection(ws, args)
        finally:
            stop_event.set()

    async with websockets.serve(handler, "127.0.0.1", args.port):
        print(f"[bot] Listening on ws://127.0.0.1:{args.port} (runs={args.runs}, max_floor={args.max_floor})", flush=True)
        await stop_event.wait()


if __name__ == "__main__":
    asyncio.run(main())
