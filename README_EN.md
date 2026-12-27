# Slay the Spire Zero-Token AI Bot (Ironclad `v27.1`)

<p align="center">
  <a href="README.md">简体中文</a> | <b>English</b>
</p>

A **zero-LLM-token, pure-Python exact-physics heuristic bot** for *Slay the Spire* (Ironclad) via `CommunicationMod`, paired with a **6–8 way parallel macOS (Apple Silicon) benchmark harness** and a custom **Java speed/QoL mod (`0.5x–8x` clickable speed button + Unlock Everything + hidden console window + high-speed crash fix)**.

> **No GPU training. No per-turn LLM API cost.** Iteratively engineered across **400+ real runs (35+ official Victories)** using forensic `.run` log audits, pro A20 guide research, and strict rollback discipline.

---

## 🏆 Benchmark Results (`v27.1` vs `v27` Large-Sample & 24v24 Head-to-Head)

| Metric | `v1` Baseline | `Bottled AI` (Ref.) | `v27` (48 runs) | **`v27.1` (44 runs)** | **`v27.1` 24v24 Head-to-Head** |
|---|---:|---:|---:|---:|---:|
| **Average Floor** | F6.0 | F32.7 | F36.10 | **F36.55** | **F36.92** *(vs v27 F31.54)* |
| **Act 1 Boss Cleared (F17+)** | 0% | — | 83.3% (40/48) | **84.1% (37/44)** | **83.3% (20/24)** *(vs 66.7%)* |
| **Act 2 Boss Reached (F33+)** | 0% | — | 68.8% (33/48) | **65.9% (29/44)** | **70.8% (17/24)** *(vs 50.0%)* |
| **Act 3 Reached (F34+)** | 0% | — | 43.8% (21/48) | **47.7% (21/44)** | **45.8% (11/24)** *(vs 33.3%)* |
| **Act 3 Final Boss Reached (F50+)** | 0% | — | 35.4% (17/48) | **40.9% (18/44)** | **41.7% (10/24)** *(vs 29.2%)* |
| **Official Victory (F51)** | 0% | 20.0% | 20.8% (10/48) | **22.7% (10/44)** | **20.8% (5/24)** *(vs 16.7%)* |

> *In a clean 24-vs-24 head-to-head on identical hardware, `v27.1` swept `v27` on all 6 metrics with `0` Cursed Key Boss Chest skips and `0` deaths to Darklings, Transient, or Writhing Mass. Peak single-batch win rate: **5/12 (41.7%)**.*

All 3 Act 3 Final Bosses (**Awakened One**, **Time Eater**, **Donu and Deca**) have been defeated repeatedly. Full benchmark history is included in [`sts_bot/best_result.csv`](sts_bot/best_result.csv).

---

## ✨ Key Features

### 1. Exact-Physics Turn-Level DFS Combat Solver (`sts_bot/policy.py`)
- **In-Turn State Propagation**: Simulates live `Strength` updates (`Inflame`, `Spot Weakness`, `Limit Break`, `Flex`), `Vulnerable` (including `Paper Frog` 1.75×), exact `Weak` (×0.75) and `Disarm` incoming-damage reductions, `Artifact` stripping, and hand-exhaustion termination (`Fiend Fire`, `Second Wind`).
- **Relic & Passive Physics**: Models `Pen Nib` (saves 2× hit for heavy nukes), `Orichalcum` (never wastes 1 energy on a 5-block `Defend`), `Feel No Pain` exhaust block, `Flame Barrier` multi-hit counter-damage, and `Barricade` / `Calipers` block banking.
- **Full 65-Monster Act 1–3 Encyclopedia**: Bespoke counters for all 9 Bosses, all 9 Elites, and tricky hallways (`Slime Boss` / `Champ` / `Time Eater` 50% threshold control, `Time Eater` 12-card counter discipline, `Automaton` Stasis Orb focus + Turn 6 Hyper Beam defense-potion saving, `Guardian` Mode Shift & Sharp Hide, `Centurion` before `Mystic`, `SlaverRed` P0, `Spiker` Thorns, `Exploder` P0, `Snake Plant` Malleable, `Writhing Mass` Reactive, `Lagavulin` sleep, `Giant Head` Slow ordering).
- **Dynamic Full-Map DP Lookahead & Archetype Commitment**: Re-plans the full Act DAG every floor based on Act, HP, and Gold; locks into bot-optimal **Strength** or **Block** archetypes (empirically selected over pure Exhaust via 60-run audit); includes Act-aware shop strategy and minigame/event solvers (`Match and Keep!` memory solver, `Mind Bloom`, `Masked Bandits`, `The Nest`, `Back to Basics`, low-HP suicide guard).

### 2. Battle-Tested Automation Infrastructure
- **`sts_bot/bot.py`**: Async WebSocket server for `CommunicationMod` with **15s Watchdog recovery** (handles `WAITING_ON_USER` even when `ready_for_command: false`) and a **global 6-repeat anti-loop breaker**.
- **`sts_bot/run_parallel.py`**: Launches `N` (6–8) isolated game workers via symlinks and `-Duser.home`, **serial GL/Relay startup sync** to eliminate Rosetta OpenGL startup crashes, **automatic crash relaunch** for remaining runs, capped FPS (`45 FPS`), and **automatic clean window teardown** (`SIGKILL` to avoid macOS Rosetta audio `SIGABRT` popups).
- **`resizable_mod/src/resizablewindow/ResizableWindowPatch.java`**: Custom `ModTheSpire` patch providing:
  - Clickable top-panel speed toggle (**`0.5x` – `8x`**) with clamped `getDeltaTime()` and `SafeFontScalePatch` (`scaleX != 0` crash fix at high speed);
  - **Auto-hide `ModTheSpire 3.15.0` white Swing console windows** (`hideModTheSpireConsole()`);
  - **Unlock Everything** (all characters, cards, relics).

---

## 📈 Evolution Highlights (`v1` → `v27`)

| Milestone | Key Upgrade | Batch Avg Floor | Victories |
|---|---|---:|---:|
| `v1` | Initial greedy baseline | F6.0 | 0 |
| `v9` | Turn-level DFS combo planner | F20.3 | 0 |
| `v14` | Full-map DP router + Boss counters | F23.0 | **Victory #1** |
| `v16` | Enemy encyclopedia + `x4` speed mod | F33.8 | **Victory #2** |
| `v20` | Shop blacklist + `Fiend Fire` DFS fix + Curse purge | F35.4 | **2/10 (Double Victory)** |
| `v26` | **Exact-physics combat simulator** (live Str/Weak/Pen Nib/Orichalcum/FNP/Flame Barrier) | F36.4 | **2/12 (Double Victory)** |
| `v27` | Automaton/Champ big-hit potion saving + smart Orb focus | F36.10 (48 runs) / peak F42.33 | 10/48 (20.8% / peak 5/12) |
| **`v27.1`** | **`Cursed Key` Boss Chest fix + Darklings HP-sync + Transient/Fungi/Writhing physics** | **F36.55 (44 runs) / 24v24 F36.92** | **10/44 (22.7%) · Swept 24v24 6/6** |

---

## 📁 Project Structure

```text
.
├── sts_bot/
│   ├── policy.py           # v27 Champion Ironclad heuristic & exact-physics DFS engine
│   ├── bot.py              # WebSocket server + Watchdog recovery + anti-loop breaker
│   ├── run_parallel.py     # 6-way parallel isolated worker runner (auto-closes windows)
│   ├── review.py           # Compact CSV & escalation summary tool
│   └── best_result.csv     # Complete 330-run benchmark history
├── resizable_mod/
│   ├── src/resizablewindow/ResizableWindowPatch.java  # 0.5x-8x speed button + Unlock Everything + crash fix
│   └── classes/ModTheSpire.json
├── docs/
│   └── game-ai-iteration-skill.md  # Reusable Game AI iteration methodology & anti-pitfall playbook
├── start-sts-modded.command        # macOS single-window modded launcher
├── README.md                       # Chinese README (default)
└── README_EN.md                    # English README
```

---

## 🚀 Quick Start (macOS)

1. Install *Slay the Spire* (`/Applications/SlayTheSpire.app`) with matching **ModTheSpire**, **BaseMod**, and **CommunicationMod** (plus a WebSocket relay such as `slay-the-spire-mcp`'s `relay.cjs`).
2. Install Python dependency:
   ```bash
   pip3 install websockets
   ```
3. Run a 6-worker × 2-run parallel benchmark at `8x` speed:
   ```bash
   python3 -u sts_bot/run_parallel.py --workers 6 --runs 2 --width 1024 --height 576 --fps 45 --speed 8.0
   ```
4. Summarize results:
   ```bash
   python3 sts_bot/review.py
   ```

---

## 📄 License

MIT License — see [`LICENSE`](LICENSE). *Slay the Spire* game files and third-party mods are not included in this repository.
