---
name: game-ai-iteration
description: >-
  End-to-end methodology and anti-pitfall playbook for building, benchmarking, and iteratively optimizing local AI game-playing bots (0-token local solver + parallel runner + forensic log review + pro-guide research + strict rollback discipline). Use whenever tasked with teaching an AI to play, beat, or achieve high win rates in roguelikes, deckbuilders, action-roguelikes, or strategy games (e.g. Slay the Spire, Balatro, Brotato, Hades, Isaac, etc.).
---

# Game AI Local-Solver Iteration Playbook

A battle-tested framework (proven across Balatro, Brotato, and 330+ runs / 23 Victories in Slay the Spire) for taking a game AI from `0%` to consistent high win rates **without burning LLM tokens per move** and **without repeating avoidable mistakes**.

---

## Core Architecture: Local Zero-Token Solver + Parallel Batch Loop

Never call an LLM on every frame or every turn. Instead, separate **fast local execution** from **offline AI engineering**:

```
[Local Policy / Exact-Physics Solver]
        │  (0 LLM tokens/run, parallel N workers at 4x-8x speed)
        ▼
[Batch Run: 12+ full runs -> auto-close all windows cleanly]
        │
        ▼
[Forensic Audit of Official Run Logs + Turn-by-Turn Death Logs]
        │
        ▼
[Pro Forum / Wiki / High-Difficulty Guide Research (NO 闭门造车!)]
        │
        ▼
[Targeted Code Upgrade + Unit Tests] ──(Regression?)──► [Immediate Rollback to policy_best.py]
```

### Infrastructure Checklist (Do This on Day 1)
1. **Isolated Parallel Workers & Memory Sweet Spot**: Run `4–6` isolated instances (`workers/w0..w5` with symlinks for read-only binaries, isolated config/save dirs). Measure real `memory_pressure` & `vm.swapusage` before scaling higher (e.g., on 16 GB RAM, `6` workers is the zero-pressure sweet spot for active desktop use; `8` workers pushes swap and is AFK-only).
2. **Serial Init Sync & Auto-Relaunch**: Wait for each worker's GL/Relay connection before launching the next window (eliminates concurrent OpenGL/Rosetta startup `SIGABRT` crashes). In the monitor loop, track `completed_runs < target_runs` (NOT just `bot.poll() is None`!) so if a game crashes and disconnects its bot, the harness automatically relaunches **both** bot (for remaining runs) and game window.
3. **Clean Desktop (Hide Console Windows + Auto-Close)**: Hide mod-loader debug/console frames (`f.setVisible(false)`) so only clean game windows appear. Always auto-close all game windows when a batch finishes (on macOS/Rosetta, mute ambience audio and use `SIGKILL` on teardown to avoid audio-thread `SIGABRT` popups).
4. **Speed Multiplier + FPS Cap**: Patch game delta-time / animation speed to `4x–8x` (clamp max `dt` and guard font/UI scale `>= 0.001f` to prevent `scaleX == 0` crashes), and cap FPS (`30–45 FPS`) so parallel windows use minimal CPU.
5. **Watchdog & Anti-Loop Breaker**:
   - Add a 15s watchdog that queries state. If the game reports `WAITING_ON_USER` with actionable commands even when `ready_for_command == false`, **act on it immediately** instead of discarding it in an infinite timeout loop.
   - Add a global repeat breaker (e.g., 6 identical `(stage, screen, cmd)` repeats → force safe escape like `confirm`/`proceed`/`leave`/`skip`/`end`).
6. **Full Batch Completion**: Never exit a worker early after 1 Victory when benchmarking `--runs N`; always complete all `N` runs so win-rate statistics stay unbiased.

---

## Pillar 1: Complete Game Encyclopedia Audit (NEVER Rely on Memory!)

Before optimizing combat, **extract 100% of enemies, bosses, events, and minigames directly from game files (jar/pak/data) or the official Wiki** — never rely on memory!

1. **Audit Every Phase, Minion, Split, and Buff**:
   - Do NOT stop at Layer 1 of a boss's mechanics. For EVERY boss and elite, list:
     - Phase 1 → Phase 2 transitions (HP thresholds like 50% split / heal / cleanse / enrage)
     - **Secondary splits & summons** (e.g., Slime Boss's child slimes *also* split; Automaton's Bronze Orbs steal rare cards via Stasis; Collector resummons Torch Heads; Reptomancer's Daggers explode Turn 2)
     - **Starting buffs & status traps** (e.g., Artifact blocking your best debuff, Thorns/Sharp Hide punishing multi-hits, Intangible capping damage to 1, Flight halving single-hits, Malleable punishing weak multi-hits, Reactive re-rolling intents on pokes)
2. **Target Priority Rules (Counter-Intuitive Traps!)**:
   - Explicitly code every counter-intuitive focus order from pro guides:
     - Don't blindly focus "lowest HP" or "healer first" (e.g., in *Centurion + Mystic*, killing the healer first enrages the knight into multi-hit Fury — **kill the front knight first!**).
     - Identify and P0-focus high-threat chargers/buffers/summons (`SlaverRed` Entangle, `Donu` Strength buffer, `Cultist` Ritual, `Exploder` Turn 3 bomb, `GremlinWizard` charge, `BronzeOrb` Stasis).
3. **Minigames & Recurring Events**:
   - Research and implement **every** minigame and recurring event upfront (e.g. memory solver for matching games that avoids curses; safe HP thresholds for combat/HP-loss events; never blindly clicking option `0` on unknown events when HP is low!).
   - Verify exact **internal event IDs** (e.g., `"MindBloom"` vs `"Mind Bloom"`, `"Nest"` vs `"The Nest"`) and **exact button order** (e.g., `Colosseum` Option `0` is Leave, Option `1` is Fight!).

---

## Pillar 2: Pro Forum Research & Archetype Commitment (NO 闭门造车!)

Whenever a batch loses to a specific boss, stage, or scaling check, **proactively search high-level player discussions** (Reddit, Wiki, top A20/High-Heat streamers like Baalorlord, Jorbs, Xecnar, Haelian, etc.) before writing code.

### 1. Sacred Archetype Backbone (流派主心骨绝对不能散！)
- **Problem**: Static per-card tier tables draft a soup of individually "good" cards that don't scale together, losing to late-game bosses. Worse, adding boss-specific drafting bonuses later silently destroys your winning archetype!
- **Solution**: Identify the game's top 1–2 empirically verified winning archetypes, **lock into one once you acquire a true keystone**, boost on-archetype cards (`+20..+25`), and filter off-archetype bloat (`-15..-18`).
- **IRON LAW — Protect the Backbone**: Once your winning archetype(s) are proven (e.g., `STRENGTH` / `BLOCK` in Slay the Spire, Heavy Cannon in Brotato), treat them as an **untouchable backbone**. Every future monster/boss fix MUST be a **pure combat-execution or physics improvement on top of that backbone** — NEVER dilute the archetype with off-archetype "boss counter" drafting bonuses or weaken core energy/economy relic weights!
- **Empirical Bot-Fit Test (CRITICAL!)**:
  - Not every top *human* archetype fits a local solver!
  - Always measure **per-archetype win rate and avg stage** across 50+ runs. Keep the archetypes your solver plays near-optimally (e.g. in Slay the Spire, 1-turn DFS dominated with **Strength** and **Barricade/Block**, while pure **Exhaust** went `0/23` to F50 because it requires 5-turn horizon planning!).
- **Anti-Premature-Lock Guard**: Never trigger an archetype lock from generic filler cards (e.g., 2× `Twin Strike` locking `STRENGTH` with 0 Strength-gaining cards). Require a **real keystone**.

### 2. Stage-by-Stage Economy, Routing & Consumables
- **Dynamic Global Pathing (DP Lookahead)**: Evaluate the full stage map DAG dynamically at every node using current Stage, HP ratio, and Gold:
  - Early game: snowball (hunt elites/rewards with safety nets).
  - Mid/Late game: balance reward hunting when healthy vs pivoting aggressively to Rest/Safe nodes when injured (`<45%` HP).
  - Economic discipline: force Shop visits when holding large unspent gold (never die at a boss holding `250–500g`!).
- **Stage-Aware Shop Strategy (Blacklist, NOT Whitelist!)**:
  - Early: immediate survival/damage solvers + discount relics + core removal.
  - Mid: deck thinning (ALWAYS purge Curses/penalties BEFORE starter cards!) + run-defining items + boss consumables.
  - Late: **dump 100% of remaining gold** before the final boss (removal + full consumable slots + combat items).
- **Consumable / Potion Discipline**:
  - Classify consumables by role: *Permanent/Immediate* (use right away), *Healing* (use before lethal risk), *Scaling* (pop Turn 1–2 of bosses/elites), *Defense* (ONLY use when taking real unblocked damage — **save for Boss nuke turns like Hyper Beam / Execute**, NEVER waste on 0-attack buff turns!), *AoE/Burst* (use on multi-enemy races or brutal hallways to save HP for upgrades).

---

## Pillar 3: Build an Exact Game-Physics Combat Engine

The single biggest win-rate leap always comes from replacing rough heuristic scores with **exact in-turn game physics**:

1. **In-Turn State Propagation**: When simulating Action A before Action B in the same turn, update live state (`Strength`, `Vulnerable`, `Weak`, `Artifact`, `Energy`, `Block`, `One-shot 2× multipliers like Pen Nib`, `Hand exhaustion like Fiend Fire / Second Wind`).
2. **Exact Damage Mitigation Math**: Simulate exact incoming damage reduction from newly applied `Weak` (`×0.75`), `Strength Down` (`-N × hits`), `Mode Shift` breaks, and `Intangible`.
3. **Relic / Passive / End-of-Turn Triggers**: Simulate passive triggers (`Orichalcum` +6 at 0 block, `Metallicize` / `Plated Armor` end-of-turn block, `Feel No Pain` exhaust block, `Flame Barrier` counter-damage × enemy hits, `Barricade` / `Calipers` block banking, `Paper Frog` 1.75× Vulnerable).
4. **Draw-First & Debuff-First Ordering**: Give card-draw actions a slight depth-0 tie-break priority so the solver sees newly drawn options before committing remaining resources.
5. **Win-Condition Setup Priority**: Ensure high-cost game-winning setup powers (`Corruption`, `Demon Form`, `Barricade`) outscore playing generic filler defense on non-lethal boss turns.

---

## Pillar 4: Scientific Iteration & Strict Rollback Discipline

Follow this loop on every single version (`vN → vN+1`):

1. **Checkpoint Before Editing**: Always keep `policy_best.py` pointing to the highest-performing verified version.
2. **Unit Test Every New Rule**: Run a 3-second Python unit test verifying each new mechanic before launching a 10-minute batch.
3. **Forensic Audit (Never Guess!)**:
   - Inspect **official run save files** (floor/stage reached, `killed_by`, turns, damage taken, deck composition, unspent gold, relics, rest/upgrade ratio).
   - When a strong deck loses unexpectedly, **read the turn-by-turn combat log** — that's where hidden simulator bugs hide (e.g., `Fiend Fire` not exhausting the hand in DFS, or mid-combat `CARD_REWARD` skipping free cards!).
4. **Immediate Rollback on Regression**:
   - If `vN+1` drops in avg stage or win rate compared to `policy_best.py`, **immediately revert to `policy_best.py`**, isolate which change caused the regression, and try a different angle.
   - Never stack 5 speculative changes on top of a regressed version!
5. **Sample Size & Anti-Selection-Bias Discipline**:
   - High-variance roguelikes have huge small-sample noise (`n=12` has ~`±23%` win-rate / `±8` floor 95% CI — **use 12 runs ONLY for crash/smoke checks, never to declare a champion!**).
   - **Sweet spot for A/B iteration**: **`24–32` runs** (e.g., `6×4 = 24` runs, peak precision-per-minute); **Champion / README confirmation**: **`48+` runs** cumulative.
   - **Never compare against a cherry-picked peak batch**: When deciding whether `vN+1` truly beats `vN`, run a **clean head-to-head 24 vs 24** under identical settings (ignoring old lucky streaks like `5/12`).

---

## Top Pitfalls & How to Avoid Them (Hard-Won Lessons)

| Pitfall | Real Failure Example | How to Avoid It |
|---|---|---|
| **Over-narrow Shop Whitelist** | Hand-written `TOP_SHOP_RELICS` missed 15+ A/S-tier relics (`Nunchaku`, `Art of War`, `Calipers`, etc.), tanking win rate across 3 versions. | Use a **short Blacklist** of genuinely harmful/trap items; buy all other affordable combat upgrades. |
| **Over-tightened Deck Cap** | Lowering skip threshold too aggressively starved mid-game decks of block/draw while 7–8 starter cards remained. | Pair deck thinning with removal rate; never starve mid-game survival cards. |
| **Shared UI Screen Opposite Semantics** | `CARD_REWARD` (post-combat permanent draft vs mid-combat free discovery) and `HAND_SELECT` (Upgrade vs Exhaust) shared one handler, skipping free boss cards and upgrading Strikes. | Always branch on **context** (`room_phase == "COMBAT"`, `for_upgrade` vs `for_purge` vs `for_transform`, screen prompt text). |
| **Half-Baked Boss Mechanics** | Coded Slime Boss split (forgot child splits); coded Automaton Hyper Beam (forgot Stasis Orbs & Artifact); coded Champ 50% threshold with too-heavy penalty (ended turn with 3 unused energy!). | Audit **every phase/minion/buff** from game files, and verify threshold penalties never force 0-card turns. |
| **Relic Anti-Synergy Traps** | Taking `Coffee Dripper` (no resting) because `Regal Pillow` (+15 HP on rest!) was mistakenly counted as "sustain"; clicking shop potions with `Sozu` (blocks all potions). | Explicitly guard mutually exclusive relics (`Snecko + Pyramid`, `Sozu + potions`, `Coffee Dripper` requires real combat sustain only). |
| **Low-HP Event Suicide** | Unknown events defaulted to `choose 0`, killing low-HP runs in HP-loss events (`Forgotten Altar`, `Mysterious Sphere`, `Colosseum` inverted leave button). | Add a global low-HP guard on unknown events that avoids HP-loss/Curse text, and match explicit button text instead of assuming `enabled[-1]` is always Leave. |
| **Diluting Core Archetype for One Boss** | Adding `+12` off-archetype drafting bonuses to counter Act 2 Bosses shattered the core archetype and plunged avg floor from F40 to F20. | Treat proven winning archetypes as a **sacred backbone**; counter specific monsters via pure combat-physics/targeting rules without touching drafting/archetype weights. |
| **Skipping Progression Chests / Rewards** | `Cursed Key` chest-skip logic accidentally skipped Act 2 **Boss Chests** (`boss_relics: ['Cursed Key', None]`). | Always distinguish normal optional chests from mandatory progression/boss reward rooms (`room_type == "TreasureRoomBoss"`). |
