#!/usr/bin/env python3
"""Generate a compact Markdown review summary of recent Slay the Spire bot runs.

Designed to be read in 1 turn by an AI agent (~20 lines, tiny token footprint)
to propose concrete edits to policy.py.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "best_result.csv"
ESC_PATH = ROOT / "logs" / "escalations.jsonl"


def main():
    if not CSV_PATH.exists():
        print("No runs recorded yet (best_result.csv missing).")
        return

    with CSV_PATH.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("No runs recorded yet.")
        return

    floors = [int(r["floor"]) for r in rows]
    wins = sum(1 for r in rows if r["victory"] == "True")
    durs = [float(r["duration_s"]) for r in rows]
    rooms = Counter(r["last_room"] for r in rows)

    print(f"# STS Bot Review ({len(rows)} runs)")
    print(f"- Wins: {wins}/{len(rows)} | Avg Floor: {sum(floors)/len(floors):.1f} | Best Floor: {max(floors)} | Avg Time: {sum(durs)/len(durs):.1f}s")
    print(f"- Common Death Rooms: {dict(rooms.most_common(5))}")
    print("\n## Recent Runs")
    for r in rows[-5:]:
        print(f"- Run #{r['run_id']}: F{r['floor']} (Act {r['act']}) HP={r['hp']} Gold={r['gold']} Deck={r['deck_size']} Steps={r['steps']} Time={r['duration_s']}s Esc={r['escalations']}")

    if ESC_PATH.exists():
        reasons = Counter()
        samples = {}
        with ESC_PATH.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                e = json.loads(line)
                reasons[e["reason"]] += 1
                samples.setdefault(e["reason"], e.get("state", {}))
        print("\n## Top Escalations (for policy.py iteration)")
        for reason, cnt in reasons.most_common(8):
            st = samples[reason]
            print(f"- `{reason}` x{cnt} (e.g. F{st.get('floor')} HP={st.get('hp')} choices={st.get('choices')})")


if __name__ == "__main__":
    main()
