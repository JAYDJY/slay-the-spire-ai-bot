"""Ironclad heuristic policy for Slay the Spire (CommunicationMod JSON state).

Edit THIS file during post-run AI review iterations.
Keep it pure (state dict -> (command_str, note_str, escalate_reason_or_None)).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

# Higher = better for Ironclad Act 1-3 baseline
CARD_TIER: Dict[str, int] = {
    # S-tier
    "Offering": 98,
    "Corruption": 96,
    "Barricade": 85,
    "Impervious": 94,
    "Reaper": 95,
    "Feed": 94,
    "Limit Break": 90,
    "Feel No Pain": 92,
    "Dark Embrace": 92,
    "Battle Trance": 92,
    "Shrug It Off": 88,
    "Flame Barrier": 88,
    "Whirlwind": 90,
    "Immolate": 95,
    "Demon Form": 84,
    "Fiend Fire": 90,
    # A-tier
    "Pommel Strike": 82,
    "Twin Strike": 78,
    "Cleave": 76,
    "Uppercut": 86,
    "Carnage": 84,
    "Bludgeon": 82,
    "Hemokinesis": 82,
    "Disarm": 88,
    "Shockwave": 89,
    "Metallicize": 80,
    "Inflame": 86,
    "Spot Weakness": 86,
    "Ghostly Armor": 76,
    "Power Through": 82,
    "True Grit": 78,
    "Armaments": 80,
    "Anger": 74,
    "Headbutt": 78,
    "Iron Wave": 75,
    "Body Slam": 74,
    "Sword Boomerang": 74,
    "Pummel": 75,
    "Dropkick": 72,
    "Burning Pact": 80,
    "Second Wind": 84,
    "Entrench": 72,
    "Exhume": 82,
    "Juggernaut": 76,
    # B-tier
    "Clothesline": 68,
    "Thunderclap": 66,
    "Heavy Blade": 66,
    "Perfected Strike": 60,
    "Rampage": 55,
    "Blood for Blood": 68,
    "Combust": 70,
    "Evolve": 72,
    "Fire Breathing": 64,
    "Bloodletting": 70,
    "Seeing Red": 72,
    "Flex": 58,
    "Warcry": 56,
    "Havoc": 58,
    "Double Tap": 70,
    "Intimidate": 62,
    "Sentinel": 54,
    "Dual Wield": 62,
    # Colorless / Event S-tier cards
    "Apotheosis": 99,
    "Master of Strategy": 95,
    "HandOfGreed": 94,
    "RitualDagger": 94,
    "Dark Shackles": 90,
    "PanicButton": 88,
    "Flash of Steel": 84,
    "Finesse": 84,
    "Apparition": 88,
    "Bite": 80,
    # Avoid / weak early
    "Clash": 25,
    "Wild Strike": 35,
    "Reckless Charge": 32,
    "Searing Blow": 30,
    "Berserk": 40,
    "Sever Soul": 48,
    "Brutality": 55,
    "Rupture": 42,
}

UPGRADE_PRIORITY: Dict[str, int] = {
    "Bash": 90,
    "Armaments": 95,
    "True Grit": 92,
    "Pommel Strike": 85,
    "Shrug It Off": 80,
    "Inflame": 88,
    "Uppercut": 90,
    "Shockwave": 88,
    "Immolate": 92,
    "Whirlwind": 92,
    "Carnage": 84,
    "Bludgeon": 86,
    "Battle Trance": 82,
    "Offering": 88,
    "Limit Break": 94,
    "Flame Barrier": 84,
    "Disarm": 86,
    "Metallicize": 80,
    "Twin Strike": 75,
    "Cleave": 74,
    "Hemokinesis": 82,
    "Body Slam": 90,
    "Apotheosis": 99,
    "RitualDagger": 92,
    "Dark Shackles": 86,
    "Strike_R": 30,
    "Defend_R": 35,
}

# Max copies we want of certain cards to prevent deck bloat
MAX_COPIES: Dict[str, int] = {
    "Battle Trance": 2,
    "Offering": 2,
    "Corruption": 1,
    "Barricade": 1,
    "Demon Form": 1,
    "Feel No Pain": 2,
    "Dark Embrace": 1,
    "Inflame": 2,
    "Metallicize": 2,
    "Combust": 1,
    "Evolve": 1,
    "Fire Breathing": 1,
    "Limit Break": 1,
    "Twin Strike": 2,
    "Sword Boomerang": 2,
    "Headbutt": 2,
    "Uppercut": 3,
    "Anger": 1,
    "Pommel Strike": 3,
    "Body Slam": 1,
    "Metallicize": 2,
}


def _plan_dp_map_route(
    gs: Dict[str, Any],
    next_nodes: List[Dict[str, Any]],
) -> Tuple[int, float, str]:
    """Act-aware Dynamic Programming lookahead over the full Act DAG (gs['map']).

    Re-plans dynamically every floor based on current Act, HP ratio, and Gold:
      - Act 1: hunt Elites (relics) with Campfire safety nets (Boss heals after Act 1).
      - Act 2: play safer ("逃课"): prefer ? Events, Campfires, and Shops over Elites.
      - Act 3: spend Gold at Shops, upgrade/rest at Campfires, take Elites only when healthy.
    Returns (best_choice_index, best_score, preview_str).
    """
    raw_map = gs.get("map", []) or []
    act = int(gs.get("act", 1) or 1)
    hp = int(gs.get("current_hp", 0) or 0)
    max_hp = max(1, int(gs.get("max_hp", 1) or 1))
    hp_ratio = hp / max_hp
    gold = int(gs.get("gold", 0) or 0)

    nodes: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for n in raw_map:
        nodes[(int(n["x"]), int(n["y"]))] = n

    def base_val(sym: str, y: int) -> float:
        if sym == "T":
            return 25.0
        if act == 1:
            if sym == "E":
                if y <= 4:
                    return -10.0  # shouldn't happen normally
                if hp_ratio >= 0.65:
                    return 38.0
                if hp_ratio >= 0.48:
                    return 12.0
                return -42.0
            if sym == "R":
                return 65.0 if hp_ratio < 0.55 else 34.0
            if sym == "$":
                if gold >= 200:
                    return 95.0
                return 42.0 if gold >= 150 else 10.0
            if sym == "M":
                return 22.0 if y <= 5 else 16.0
            if sym == "?":
                return 24.0 if hp_ratio < 0.55 else 18.0
        elif act == 2:
            # Act 2: hunt Elites ONLY when near full HP (>=85% -> like v20!), spend gold at Shops!
            if sym == "E":
                return 16.0 if hp_ratio >= 0.85 else -55.0
            if sym == "R":
                return 80.0 if hp_ratio < 0.65 else 48.0
            if sym == "$":
                if gold >= 200:
                    return 90.0
                return 48.0 if gold >= 150 else 18.0
            if sym == "?":
                return 34.0
            if sym == "M":
                return 12.0
        else:
            # Act 3: take Elites only when healthy (>=82% HP), spend gold at Shops before F50!
            if sym == "E":
                return 18.0 if hp_ratio >= 0.82 else -50.0
            if sym == "R":
                return 80.0 if hp_ratio < 0.65 else 52.0
            if sym == "$":
                return 78.0 if gold >= 160 else 22.0
            if sym == "?":
                return 34.0
            if sym == "M":
                return 12.0
        return 10.0

    memo: Dict[Tuple[int, int], Tuple[float, List[str]]] = {}

    def dp(coord: Tuple[int, int]) -> Tuple[float, List[str]]:
        if coord in memo:
            return memo[coord]
        node = nodes.get(coord)
        if not node:
            return (0.0, [])
        sym = str(node.get("symbol", "?"))
        y = int(node.get("y", 0))
        val = base_val(sym, y)
        children = node.get("children", []) or []
        best_child_val = 0.0
        best_child_path: List[str] = []
        best_child_sym = ""
        for ch in children:
            c_coord = (int(ch["x"]), int(ch["y"]))
            c_node = nodes.get(c_coord)
            c_sym = str(c_node.get("symbol", "")) if c_node else ""
            cv, cp = dp(c_coord)
            # Synergy bonus: Campfire right before/after Elite
            bonus = 0.0
            if (sym == "R" and c_sym == "E") or (sym == "E" and c_sym == "R"):
                bonus = 16.0 if act == 1 else 10.0
            if cv + bonus > best_child_val or not best_child_path:
                best_child_val = cv + bonus
                best_child_path = cp
                best_child_sym = c_sym
        # Flexibility bonus: forks (2+ children) let us pivot if HP drops!
        flex_bonus = 10.0 if len(children) >= 2 else 0.0
        # Dead-end Elite trap penalty: forced single-path into an Elite without a Campfire!
        trap_pen = 0.0
        if len(children) == 1 and sym != "R":
            only_c = nodes.get((int(children[0]["x"]), int(children[0]["y"])))
            if only_c and str(only_c.get("symbol", "")) == "E" and hp_ratio < 0.80:
                trap_pen = -22.0 if act == 1 else -35.0
        res = (val + flex_bonus + trap_pen + best_child_val, [sym] + best_child_path)
        memo[coord] = res
        return res

    best_i = 0
    best_score = -1e9
    best_preview = ""
    for i, nn in enumerate(next_nodes):
        coord = (int(nn["x"]), int(nn["y"]))
        sc, path = dp(coord)
        if sc > best_score:
            best_score = sc
            best_i = i
            best_preview = "->".join(path[:6])
    return best_i, best_score, best_preview


AOE_CARDS = {"Cleave", "Whirlwind", "Immolate", "Thunderclap", "Reaper"}
POWER_PRIORITY = {"Demon Form", "Corruption", "Feel No Pain", "Dark Embrace", "Inflame", "Metallicize", "Barricade", "Evolve", "Combust", "Fire Breathing", "Juggernaut"}


def _incoming_damage(monsters: List[Dict[str, Any]]) -> int:
    total = 0
    for m in monsters:
        if m.get("is_gone") or m.get("current_hp", 0) <= 0:
            continue
        intent = str(m.get("intent", ""))
        if "ATTACK" in intent:
            dmg = max(0, int(m.get("move_adjusted_damage", 0) or 0))
            hits = max(1, int(m.get("move_hits", 1) or 1))
            total += dmg * hits
    return total


def _has_power(entity: Dict[str, Any], power_id: str) -> int:
    for pw in entity.get("powers", []):
        if pw.get("id") == power_id:
            return int(pw.get("amount", 0) or 0)
    return 0


def _card_block_est(card: Dict[str, Any]) -> int:
    cid = card.get("id", "")
    upg = card.get("upgrades", 0) > 0
    table = {
        "Defend_R": 8 if upg else 5,
        "Shrug It Off": 11 if upg else 8,
        "Iron Wave": 7 if upg else 5,
        "Flame Barrier": 16 if upg else 12,
        "Ghostly Armor": 13 if upg else 10,
        "Power Through": 20 if upg else 15,
        "True Grit": 9 if upg else 7,
        "Impervious": 40 if upg else 30,
        "Armaments": 5,
    }
    return table.get(cid, 0)


def _card_dmg_est(card: Dict[str, Any], target: Dict[str, Any]) -> int:
    cid = card.get("id", "")
    upg = card.get("upgrades", 0) > 0
    table = {
        "Strike_R": 9 if upg else 6,
        "Bash": 10 if upg else 8,
        "Pommel Strike": 10 if upg else 9,
        "Twin Strike": 14 if upg else 10,
        "Cleave": 11 if upg else 8,
        "Iron Wave": 7 if upg else 5,
        "Uppercut": 13,
        "Carnage": 28 if upg else 20,
        "Bludgeon": 42 if upg else 32,
        "Hemokinesis": 20 if upg else 15,
        "Clothesline": 14 if upg else 12,
        "Anger": 8 if upg else 6,
        "Headbutt": 12 if upg else 9,
        "Sword Boomerang": 12 if upg else 9,
        "Pummel": 10 if upg else 8,
        "Immolate": 28 if upg else 21,
        "Thunderclap": 7 if upg else 4,
    }
    base = table.get(cid, 6 if card.get("type") == "ATTACK" else 0)
    if _has_power(target, "Vulnerable") > 0:
        base = int(base * 1.5)
    return base


def _pick_target(monsters: List[Dict[str, Any]]) -> Tuple[int, Dict[str, Any]]:
    alive = [
        (i, m) for i, m in enumerate(monsters)
        if not m.get("is_gone") and m.get("current_hp", 0) > 0
    ]
    if not alive:
        return 0, {}
    # Full Enemy Encyclopedia target priorities (Act 1-3 Elites & Bosses):
    # P0: Daggers (Reptomancer), Donu (Act 3 Boss), Cultists (Awakened One), Blue Slaver (Vuln), Gremlin minions (Gremlin Leader), TorchHead (Collector)
    # P1: Outer Sentries (0 or 2), Taskmaster, Flying Byrds
    def score(item: Tuple[int, Dict[str, Any]]) -> Tuple[int, int, int, int]:
        idx, m = item
        mid = str(m.get("id", "")) + " " + str(m.get("name", ""))
        prio = 2
        if any(k in mid for k in ("Dagger", "飞刀", "Donu", "甜圈", "Cultist", "邪教徒", "SlaverRed", "红奴隶", "BronzeOrb", "铜球", "Centurion", "百夫长", "Exploder", "爆炸", "GremlinWizard", "地精巫师", "BanditPointy", "尖嘴")):
            prio = 0
        elif any(k in mid for k in ("SlaverBlue", "蓝奴隶")):
            prio = 1
        elif "Gremlin" in mid and "Leader" not in mid and "Nob" not in mid and "头目" not in mid and "大块头" not in mid:
            prio = 0  # Gremlin Leader minions!
        elif ("Sentry" in mid or "哨卫" in mid) and idx in (0, 2):
            prio = 1  # Kill outer Sentries first!
        elif any(k in mid for k in ("Taskmaster", "监工", "Byrd", "异鸟", "TorchHead", "火炬")):
            prio = 1
        ehp = int(m.get("current_hp", 999)) + int(m.get("block", 0))
        attacking = 0 if "ATTACK" in str(m.get("intent", "")) else 1
        dmg = -int(m.get("move_adjusted_damage", 0) or 0)
        return (prio, ehp, attacking, dmg)

    alive.sort(key=score)
    return alive[0]


def _effective_block(card: Dict[str, Any], player: Dict[str, Any]) -> int:
    base = _card_block_est(card)
    if base <= 0:
        return 0
    val = base + _has_power(player, "Dexterity")
    if _has_power(player, "Frail") > 0:
        val = int(val * 0.75)
    return max(0, val)


def _effective_dmg(
    card: Dict[str, Any],
    player: Dict[str, Any],
    enemy_vuln: int,
    hand_size: int = 5,
    str_override: Optional[int] = None,
    vuln_mult: float = 1.5,
    pen_nib_2x: bool = False,
) -> int:
    cid = card.get("id", "")
    upg = card.get("upgrades", 0) > 0
    if cid == "Body Slam":
        val = int(player.get("block", 0) or 0)
        if _has_power(player, "Weak") > 0:
            val = int(val * 0.75)
        if enemy_vuln > 0:
            val = int(val * vuln_mult)
        if pen_nib_2x:
            val *= 2
        return max(0, val)
    table = {
        "Strike_R": 9 if upg else 6,
        "Bash": 10 if upg else 8,
        "Pommel Strike": 10 if upg else 9,
        "Twin Strike": 14 if upg else 10,
        "Cleave": 11 if upg else 8,
        "Iron Wave": 7 if upg else 5,
        "Uppercut": 13,
        "Carnage": 28 if upg else 20,
        "Bludgeon": 42 if upg else 32,
        "Hemokinesis": 20 if upg else 15,
        "Clothesline": 14 if upg else 12,
        "Anger": 8 if upg else 6,
        "Headbutt": 12 if upg else 9,
        "Sword Boomerang": 12 if upg else 9,
        "Pummel": 10 if upg else 8,
        "Immolate": 28 if upg else 21,
        "Thunderclap": 7 if upg else 4,
        "Feed": 12 if upg else 10,
        "Reaper": 5 if upg else 4,
        "Blood for Blood": 22 if upg else 18,
        "Dropkick": 8 if upg else 5,
        "Rampage": 12 if upg else 8,
        "Wild Strike": 17 if upg else 12,
        "Reckless Charge": 10 if upg else 7,
        "Perfected Strike": 18 if upg else 14,
        "Sever Soul": 22 if upg else 16,
        "Fiend Fire": (10 if upg else 7) * max(1, hand_size - 1),
        "RitualDagger": int(card.get("misc", 15) or 15),
        "HandOfGreed": 25 if upg else 20,
        "Flash of Steel": 6 if upg else 3,
    }
    base = table.get(cid, 6 if card.get("type") == "ATTACK" else 0)
    if base <= 0:
        return 0
    str_amt = _has_power(player, "Strength") if str_override is None else str_override
    if cid == "Heavy Blade":
        str_mult = 5 if upg else 3
        val = 14 + str_amt * str_mult
    elif cid == "Twin Strike":
        val = base + str_amt * 2
    elif cid == "Pummel":
        val = base + str_amt * (5 if upg else 4)
    elif cid == "Sword Boomerang":
        val = base + str_amt * (4 if upg else 3)
    elif cid == "Fiend Fire":
        val = base + str_amt * max(1, hand_size - 1)
    else:
        val = base + str_amt
    if _has_power(player, "Weak") > 0:
        val = int(val * 0.75)
    if enemy_vuln > 0:
        val = int(val * vuln_mult)
    if pen_nib_2x:
        val *= 2
    return max(0, val)


def _plan_best_turn_move(
    playable: List[Tuple[int, Dict[str, Any]]],
    player: Dict[str, Any],
    monsters: List[Dict[str, Any]],
    has_nob: bool,
    relics: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Tuple[str, str]]:
    """Lightweight DFS combo planner for the current turn (exact energy/lethal/block/relic/strength/weak physics)."""
    alive = [
        (i, m) for i, m in enumerate(monsters)
        if not m.get("is_gone") and m.get("current_hp", 0) > 0
    ]
    if not alive or not playable:
        return None
    energy0 = int(player.get("energy", 0) or 0)
    block0 = int(player.get("block", 0) or 0)
    hp = int(player.get("current_hp", 0) or 0)
    relic_list = relics or []
    relic_ids = {str(r.get("id", "")) for r in relic_list}
    has_orichalcum = "Orichalcum" in relic_ids
    has_calipers = "Calipers" in relic_ids
    vuln_mult = 1.75 if "Paper Frog" in relic_ids else 1.5
    pen_nib_ready0 = any(str(r.get("id", "")) == "Pen Nib" and int(r.get("counter", 0) or 0) == 9 for r in relic_list)
    fnp_amt = _has_power(player, "Feel No Pain")
    has_corruption_power = _has_power(player, "Corruption") > 0

    m_indices = [i for i, _ in alive]
    ehp0 = tuple(int(m.get("current_hp", 0)) + int(m.get("block", 0)) for _, m in alive)
    vuln0 = tuple(_has_power(m, "Vulnerable") for _, m in alive)
    hits0 = tuple(
        max(1, int(m.get("move_hits", 1) or 1)) if "ATTACK" in str(m.get("intent", "")) else 0
        for _, m in alive
    )
    inc0 = tuple(
        max(0, int(m.get("move_adjusted_damage", 0) or 0)) * hits0[k]
        for k, (_, m) in enumerate(alive)
    )
    total_enemy_hits = sum(hits0)
    # --- Full Enemy Encyclopedia Mechanical Detection (Act 1-3 Hallways, Elites, Bosses) ---
    sharp_hide_total = sum(_has_power(m, "Sharp Hide") for _, m in alive)  # The Guardian Defensive Mode
    thorns0 = tuple(_has_power(m, "Thorns") for _, m in alive)             # Act 3 Spiker Thorns!
    malleable0 = tuple(_has_power(m, "Malleable") for _, m in alive)       # Act 2 Snake Plant Malleable!
    reactive0 = tuple(_has_power(m, "Reactive") > 0 for _, m in alive)     # Act 3 Writhing Mass Reactive!
    implant_intent0 = tuple(str(m.get("intent", "")) == "STRONG_DEBUFF" for _, m in alive)  # Writhing Mass Parasite curse!
    shifting0 = tuple(_has_power(m, "Shifting") > 0 for _, m in alive)     # Act 3 Transient Shifting (-1 atk per 1 dmg dealt)!
    spore_cloud0 = tuple(_has_power(m, "Spore Cloud") > 0 for _, m in alive)  # Fungi Beast: 2 Vulnerable on death!
    angry0 = tuple(_has_power(m, "Angry") > 0 for _, m in alive)           # Mad Gremlin: gains Str every hit!
    has_hex = _has_power(player, "Hex") > 0                                # Act 2 Chosen Hex (Skills add Dazed)!
    player_vuln0 = _has_power(player, "Vulnerable") > 0
    player_artifact = _has_power(player, "Artifact")
    mode_shift0 = tuple(_has_power(m, "Mode Shift") for _, m in alive)     # The Guardian Offensive Mode break threshold!
    weak0 = tuple(_has_power(m, "Weak") for _, m in alive)
    artifact0 = tuple(_has_power(m, "Artifact") for _, m in alive)         # Donu & Deca (2), Automaton (3), Spheric Guardian (3)!
    intangible0 = tuple(_has_power(m, "Intangible") > 0 for _, m in alive) # Nemesis intangible turns!
    flight0 = tuple(_has_power(m, "Flight") for _, m in alive)             # Act 2 Byrds flying!
    max_hp0 = tuple(int(m.get("max_hp", 100) or 100) for _, m in alive)
    cur_hp0 = tuple(int(m.get("current_hp", 0) or 0) for _, m in alive)
    split_boss_k = [
        k for k, (_, m) in enumerate(alive)
        if int(m.get("max_hp", 0) or 0) >= 130 and any(tag in (str(m.get("id", "")) + " " + str(m.get("name", ""))) for tag in (
            "SlimeBoss", "史莱姆老大", "Champ", "第一勇士", "TimeEater", "时间吞噬者"
        ))
    ]
    has_curiosity = any(_has_power(m, "Curiosity") > 0 for _, m in alive)  # Awakened One Phase 1
    time_warp_amt = max((_has_power(m, "Time Warp") for _, m in alive), default=0)  # Time Eater exact 0..11 counter!
    has_time_warp = any(any(pw.get("id") == "Time Warp" for pw in m.get("powers", [])) for _, m in alive)
    is_hexaghost = any(("Hexaghost" in str(m.get("id", "")) or "六火" in str(m.get("name", ""))) for _, m in alive)
    is_champ = any(("Champ" in str(m.get("id", "")) or "第一勇士" in str(m.get("name", ""))) for _, m in alive)
    is_giant_head = any(("GiantHead" in str(m.get("id", "")) or "巨首" in str(m.get("name", ""))) for _, m in alive)
    is_book_of_stabbing = any(("BookOfStabbing" in str(m.get("id", "")) or "刺" in str(m.get("name", ""))) for _, m in alive)
    is_dps_race = any(
        any(tag in str(m.get("id", "")) for tag in ("OrbWalker", "SpireGrowth", "Looter", "Mugger"))
        for _, m in alive
    )
    is_darklings = any("Darkling" in str(m.get("id", "")) or "暗黑灵" in str(m.get("name", "")) for _, m in alive)
    has_half_dead_darkling = any(
        ("Darkling" in str(m.get("id", "")) or "暗黑灵" in str(m.get("name", "")))
        and not m.get("is_gone") and int(m.get("current_hp", 0) or 0) <= 0
        for m in monsters
    )
    is_lagavulin_asleep = any(
        ("Lagavulin" in str(m.get("id", "")) or "乐加维林" in str(m.get("name", "")))
        and str(m.get("intent", "")) == "SLEEP"
        for _, m in alive
    )
    any_multihit = any(int(m.get("move_hits", 1) or 1) >= 2 and "ATTACK" in str(m.get("intent", "")) for _, m in alive)
    max_single_inc = max(inc0) if inc0 else 0
    # Against Automaton: focus the lowest-HP BronzeOrb when 2 Orbs are up (or an Orb is already damaged <=35 HP);
    # don't waste 4 turns killing a full-HP 2nd Orb while Automaton charges Hyper Beam!
    bronze_orbs_k = [
        k for k, (_, m) in enumerate(alive)
        if "BronzeOrb" in str(m.get("id", "")) or "铜球" in str(m.get("name", ""))
    ]
    priority_focus_k = [
        k for k, (_, m) in enumerate(alive)
        if any(tag in (str(m.get("id", "")) + " " + str(m.get("name", ""))) for tag in (
            "Donu", "甜圈", "Cultist", "邪教徒", "Dagger", "飞刀", "SlaverRed", "红奴隶", "Centurion", "百夫长", "Exploder", "爆炸", "GremlinWizard", "地精巫师", "BanditPointy", "尖嘴"
        ))
        or (("Sentry" in str(m.get("id", "")) or "哨卫" in str(m.get("name", ""))) and m_indices[k] in (0, 2))
        or ("Gremlin" in str(m.get("id", "")) and "Leader" not in str(m.get("id", "")) and "Nob" not in str(m.get("id", "")))
    ]
    if bronze_orbs_k:
        low_orb = min(bronze_orbs_k, key=lambda k: ehp0[k])
        if len(bronze_orbs_k) >= 2 or ehp0[low_orb] <= 35:
            priority_focus_k.append(low_orb)
    # Against The Collector: keep TorchHeads cleared while Collector > 120 HP, then nuke Collector directly!
    collector_low = any(
        ("TheCollector" in (str(m.get("id", "")) + " " + str(m.get("name", ""))) or "收藏家" in str(m.get("name", "")))
        and int(m.get("current_hp", 999)) <= 120
        for _, m in alive
    )
    for k, (_, m) in enumerate(alive):
        mid_k = str(m.get("id", "")) + " " + str(m.get("name", ""))
        if ("TorchHead" in mid_k or "火炬" in mid_k) and not collector_low:
            priority_focus_k.append(k)
        elif ("TheCollector" in mid_k or "收藏家" in mid_k) and collector_low:
            priority_focus_k.append(k)

    MULTI_HIT_COUNT = {"Twin Strike": 2, "Pummel": 4, "Sword Boomerang": 3, "Whirlwind": max(1, energy0)}
    LOW_VALUE_FOR_TIME_EATER = {"Anger", "Finesse", "Warcry", "Flex", "Slimed", "Havoc"}
    DRAW_FIRST_CARDS = {"Offering", "Battle Trance", "Master of Strategy", "Shrug It Off", "Pommel Strike", "Burning Pact", "Finesse", "Flash of Steel"}

    # Filter out useless/dangerous cards from search space
    candidates = []
    for hand_idx, c in playable:
        cid = str(c.get("id", ""))
        cost = int(c.get("cost", 0) or 0)
        if cost < 0:  # X-cost like Whirlwind: treat as energy0
            cost = max(1, energy0)
        if cid in {"Bloodletting", "Offering"} and hp <= 14:
            continue
        if c.get("type") == "CURSE":
            continue
        candidates.append((hand_idx, c, cost))
    if not candidates:
        return None

    nodes_visited = 0
    MAX_NODES = 650
    best_score = -1e9
    best_first: Optional[Tuple[str, str]] = None
    player_str = _has_power(player, "Strength")
    has_barricade = _has_power(player, "Barricade") > 0
    hand_size0 = len(playable)
    any_enemy_attacking = any(d > 0 for d in inc0)
    has_power_in_hand = any(c.get("type") == "POWER" for _, c, _ in candidates)
    non_attacks_in_hand = sum(1 for _, c, _ in candidates if c.get("type") != "ATTACK")
    is_big_fight = any(int(m.get("max_hp", 0) or 0) >= 120 for _, m in alive)
    str_down0 = tuple(0 for _ in alive)

    def eval_state(
        ehp: Tuple[int, ...],
        block: int,
        bonus: float,
        intangible: bool = False,
        cards_played: int = 0,
        weak: Tuple[int, ...] = weak0,
        str_down: Tuple[int, ...] = str_down0,
    ) -> float:
        eff_block = block + (6 if (has_orichalcum and block == 0) else 0)
        if intangible:
            rem_inc = sum(1 for k in range(len(m_indices)) if ehp[k] > 0 and inc0[k] > 0)
        else:
            rem_inc = 0
            spore_triggered = any(spore_cloud0[k] and ehp[k] <= 0 for k in range(len(m_indices)))
            for k in range(len(m_indices)):
                if ehp[k] <= 0 or inc0[k] <= 0:
                    continue
                # Guardian Mode Shift: breaking Mode Shift threshold cancels its big attack this turn!
                if mode_shift0[k] > 0 and (ehp0[k] - ehp[k]) >= mode_shift0[k]:
                    continue
                e_inc = max(0, inc0[k] - str_down[k] * hits0[k])
                if shifting0[k]:
                    # Transient Shifting: every 1 damage dealt reduces its attack THIS turn by 1!
                    e_inc = max(0, e_inc - (ehp0[k] - max(0, ehp[k])))
                if weak[k] > 0 and weak0[k] == 0:
                    e_inc = int(e_inc * 0.75)
                if spore_triggered and not player_vuln0 and player_artifact == 0:
                    # Killing a Fungi Beast triggers Spore Cloud (2 Vulnerable -> remaining attacks hit 1.5x!)
                    e_inc = int(e_inc * 1.5)
                rem_inc += e_inc
        dmg_taken = max(0, rem_inc - eff_block)
        if has_barricade:
            excess_blk_bonus = max(0, eff_block - rem_inc) * 1.4
        elif has_calipers:
            excess_blk_bonus = max(0, eff_block - rem_inc - 15) * 0.9
        else:
            excess_blk_bonus = 0.0
        kills = sum(1 for k in range(len(m_indices)) if ehp[k] <= 0)
        dmg_dealt = sum(ehp0[k] - max(0, ehp[k]) for k in range(len(m_indices)))
        # Darklings (3-blob revive): equalize HP bars before killing one so all 3 die together with 0 revives!
        darkling_adj = 0.0
        kill_score = kills * 24.0
        if is_darklings and len(m_indices) >= 2:
            rem_ehps = [max(0, h) for h in ehp]
            if all(h <= 0 for h in rem_ehps):
                kill_score = 90.0  # Wiped all remaining Darklings simultaneously!
            elif not has_half_dead_darkling:
                # Penalize uneven HP spread & penalize killing 1 Darkling while another still has >22 HP!
                spread = max(rem_ehps) - min(rem_ehps)
                darkling_adj -= spread * 0.55
                if kills > 0 and max(rem_ehps) > 22:
                    kill_score = -18.0  # Don't trigger a revive cycle while others are still healthy!
        lethal_pen = -300.0 if dmg_taken >= hp else 0.0
        # Target focus bonuses for priority threats (Donu, Cultists, Daggers, Blue Slaver, BronzeOrb)
        focus_bonus = 0.0
        for k in priority_focus_k:
            focus_bonus += (ehp0[k] - max(0, ehp[k])) * 0.9
            if ehp[k] <= 0:
                focus_bonus += 22.0  # Huge bonus for cleanly finishing a BronzeOrb/Dagger/Cultist!
        # Slime Boss, The Champ, & Time Eater 50% threshold control (high-HP bosses only, >=130 max_hp!):
        # Don't awkwardly poke just below 50% (bad split / enraged Execute / Haste heal+cleanse!); burst deep past 50% instead!
        threshold_adj = 0.0
        for k in split_boss_k:
            half = max_hp0[k] // 2
            if cur_hp0[k] > half and ehp[k] > 0:
                if (half - 10) <= ehp[k] <= half:
                    threshold_adj -= 12.0
                elif ehp[k] < (half - 18):
                    threshold_adj += 22.0
        # Time Eater 12-card counter discipline (Baalorlord / Jorbs rule):
        # NEVER end turn stranded at 11 cards (leaving only 1 card next turn)! Prefer hitting 12 cleanly or stopping <= 9.
        tw_adj = 0.0
        if has_time_warp and cards_played > 0:
            end_tw = (time_warp_amt + cards_played) % 12
            if end_tw == 11:
                tw_adj -= 28.0
            elif end_tw == 10:
                tw_adj -= 12.0
            elif time_warp_amt + cards_played == 12:
                tw_adj += 14.0
        # Hyper Beam / massive attack survival mode (e.g. Bronze Automaton Turn 6!)
        dmg_w = 1.9 if (is_hexaghost or is_giant_head or is_book_of_stabbing or is_dps_race or has_half_dead_darkling) else 1.45
        # Lagavulin asleep: ONLY delay waking if we have an unplayed Power card in hand!
        sleep_pen = -14.0 if (is_lagavulin_asleep and has_power_in_hand and 0 < dmg_dealt < 16) else 0.0
        blk_w = 4.5 if max_single_inc >= 35 else 2.8
        return bonus + excess_blk_bonus + focus_bonus + threshold_adj + tw_adj + sleep_pen + darkling_adj + kill_score + dmg_dealt * dmg_w - dmg_taken * blk_w + lethal_pen

    def dfs(
        used_mask: int,
        energy: int,
        block: int,
        ehp: Tuple[int, ...],
        vuln: Tuple[int, ...],
        bonus: float,
        depth: int,
        first_move: Optional[Tuple[str, str]],
        intangible: bool = False,
        artifact: Tuple[int, ...] = artifact0,
        cur_str: int = player_str,
        weak: Tuple[int, ...] = weak0,
        str_down: Tuple[int, ...] = str_down0,
        pen_nib: bool = pen_nib_ready0,
    ) -> None:
        nonlocal nodes_visited, best_score, best_first
        nodes_visited += 1
        sc = eval_state(ehp, block, bonus, intangible, depth, weak, str_down)
        if sc > best_score and first_move is not None:
            best_score = sc
            best_first = first_move
        # Stop expanding if Time Eater's 12th card ends the turn!
        if has_time_warp and (time_warp_amt + depth) >= 12:
            return
        if depth >= 6 or energy <= 0 or nodes_visited >= MAX_NODES:
            return
        if all(h <= 0 for h in ehp):
            return

        # Deduplicate identical (id, cost, upgrades) at this depth to avoid wasting search budget on 4x Strike_R!
        seen_keys = set()
        for ci, (hand_idx, c, cost) in enumerate(candidates):
            if used_mask & (1 << ci):
                continue
            if cost > energy:
                continue
            cid = str(c.get("id", ""))
            ckey = (cid, cost, int(c.get("upgrades", 0) or 0))
            if ckey in seen_keys:
                continue
            seen_keys.add(ckey)

            ctype = str(c.get("type", ""))
            upg = c.get("upgrades", 0) > 0
            new_block = block + _effective_block(c, player)
            new_bonus = bonus
            new_energy = energy - cost
            new_intangible = intangible
            new_str = cur_str
            # Feel No Pain exact free block on Exhaust cards (and Skills under Corruption!)
            if fnp_amt > 0 and (c.get("exhausts") or (has_corruption_power and ctype == "SKILL") or cid in {"True Grit", "Burning Pact"}):
                new_block += fnp_amt
            # Flame Barrier exact counter-damage against attacking multi-hit enemies!
            if cid == "Flame Barrier" and total_enemy_hits > 0:
                new_bonus += total_enemy_hits * (6 if upg else 4) * 1.45

            # Special card heuristics + Boss counters
            if ctype == "POWER":
                if cid == "Inflame":
                    new_str += 3 if upg else 2
                if has_curiosity:
                    # Awakened One Phase 1: play true win-condition scalers (Corruption/Demon Form/Barricade/Inflame/FNP/DE); hold minor filler powers!
                    if cid == "Corruption":
                        new_bonus += 62.0
                    elif cid in {"Demon Form", "Barricade"}:
                        new_bonus += 52.0
                    elif cid in {"Feel No Pain", "Dark Embrace"}:
                        new_bonus += 36.0
                    elif cid == "Inflame":
                        new_bonus += 28.0
                    else:
                        new_bonus -= 22.0
                else:
                    # In Boss / Elite fights (is_big_fight), 3-cost win-condition Powers MUST beat playing Defend_R x3!
                    if cid == "Corruption":
                        new_bonus += 78.0 if is_big_fight else 42.0
                    elif cid in {"Demon Form", "Barricade"}:
                        new_bonus += 70.0 if is_big_fight else 32.0
                    elif cid in {"Feel No Pain", "Dark Embrace"}:
                        new_bonus += 50.0 if is_big_fight else 30.0
                    elif cid == "Inflame":
                        new_bonus += 42.0 if is_big_fight else 26.0
                    elif cid in POWER_PRIORITY:
                        new_bonus += 32.0 if is_champ else 22.0
            # Key Ironclad scaling / defense / utility skills with EXACT in-turn Strength updates!
            if cid == "Spot Weakness":
                if any_enemy_attacking:
                    new_str += 4 if upg else 3
                    new_bonus += 24.0
                else:
                    new_bonus -= 5.0
            elif cid == "Limit Break":
                if cur_str > 0:
                    new_str = cur_str * 2
                    new_bonus += max(8.0, cur_str * 10.0)
                else:
                    new_bonus -= 5.0
            elif cid == "Entrench":
                new_block = block * 2
            elif cid == "Second Wind":
                rem_non_atks = sum(
                    1 for j, (_, cj, _) in enumerate(candidates)
                    if j != ci and not (used_mask & (1 << j)) and cj.get("type") != "ATTACK"
                )
                per = (7 if upg else 5) + fnp_amt
                new_block = block + per * rem_non_atks
            elif cid in {"Apparition", "Ghostly"}:
                new_intangible = True
                new_bonus += 10.0
            elif cid == "Double Tap":
                # Only valuable if there is an Attack we can actually play right after with remaining energy!
                has_followup_atk = any(
                    j != ci and not (used_mask & (1 << j)) and cj.get("type") == "ATTACK" and costj <= new_energy
                    for j, (_, cj, costj) in enumerate(candidates)
                )
                new_bonus += 18.0 if has_followup_atk else -8.0
            elif cid == "Exhume":
                new_bonus += 12.0
            elif cid == "Burning Pact":
                new_bonus += 8.0
            elif cid == "Seeing Red":
                new_energy += 2
                new_bonus += 4.0
            elif cid == "Flex":
                new_str += 4 if upg else 2
                new_bonus += 6.0
            elif cid == "Sentinel":
                new_block = block + (8 if upg else 5)
            # The Guardian Sharp Hide thorns penalty on multi-hit attacks!
            if sharp_hide_total > 0 and ctype == "ATTACK":
                hits = MULTI_HIT_COUNT.get(cid, 1)
                new_bonus -= sharp_hide_total * hits * 2.6
            # Time Eater anti-spam: don't burn card counter on weak 0-cost fillers!
            if has_time_warp and cid in LOW_VALUE_FOR_TIME_EATER:
                new_bonus -= 16.0
            if has_time_warp and cid in {"Bludgeon", "Carnage", "Fiend Fire", "Impervious", "Demon Form", "Limit Break"}:
                new_bonus += 10.0
            if cid == "Power Through":
                new_bonus -= 7.5  # Wound penalty: only worth it to save real damage
            if cid == "Bloodletting":
                new_energy += 2
                new_bonus -= 4.5
            if cid == "Offering":
                new_energy += 2
                new_bonus += 10.0
            if cid == "Battle Trance":
                new_bonus += 9.0
            if cid == "Shrug It Off":
                new_bonus += 4.5
            if cid == "Apotheosis":
                new_bonus += 32.0
            if cid == "Master of Strategy":
                new_bonus += 14.0
            if cid == "PanicButton":
                new_block += 40 if c.get("upgrades", 0) > 0 else 30
            if cid == "Armaments":
                new_bonus += 4.0
            # Draw-First Ordering: at depth==0, slightly prefer playing draw cards FIRST so we see drawn cards before spending remaining energy!
            if depth == 0 and cid in DRAW_FIRST_CARDS and energy >= cost + 1:
                new_bonus += 1.8
            # Giant Head Slow stacking: play non-Attack / 0-cost cards BEFORE big Attacks (+10% damage per card played!)
            if is_giant_head and depth == 0 and ctype != "ATTACK" and energy >= cost + 1:
                new_bonus += 2.5
            if cid == "Slimed":
                new_bonus -= 1.0
            if has_nob and ctype == "SKILL":
                new_bonus -= 26.0
            if has_hex and ctype == "SKILL" and cid not in {"Impervious", "Flame Barrier", "Shrug It Off", "Offering", "Battle Trance", "Shockwave", "Disarm"}:
                new_bonus -= 5.0  # Chosen Hex: avoid spamming low-value Skills that shuffle Dazed!

            # Damage & Vulnerable (with exact live Strength, Paper Frog, and Pen Nib 2x!)
            if cid in AOE_CARDS:
                if cid == "Whirlwind":
                    hits = energy
                    d_list = [ehp[k] - _effective_dmg(c, player, vuln[k], hand_size0, new_str, vuln_mult, pen_nib) * hits for k in range(len(m_indices))]
                    new_energy = 0
                else:
                    d_list = [ehp[k] - _effective_dmg(c, player, vuln[k], hand_size0, new_str, vuln_mult, pen_nib) for k in range(len(m_indices))]
                    if cid == "Reaper":
                        total_reap = sum(max(0, min(ehp[k], _effective_dmg(c, player, vuln[k], hand_size0, new_str, vuln_mult, pen_nib))) for k in range(len(m_indices)) if ehp[k] > 0)
                        new_bonus += total_reap * 1.8  # Healing value!
                new_ehp = tuple(d_list)
                art_l = list(artifact)
                vuln_l = list(vuln)
                if cid == "Thunderclap":
                    for k in range(len(m_indices)):
                        if ehp[k] > 0:
                            if art_l[k] > 0:
                                art_l[k] -= 1
                                new_bonus += 2.5  # Stripping Artifact is useful!
                            else:
                                vuln_l[k] += 1
                fm = first_move or (f"play {hand_idx}", f"combo aoe {cid}")
                dfs(used_mask | (1 << ci), new_energy, new_block, new_ehp, tuple(vuln_l), new_bonus, depth + 1, fm, new_intangible, tuple(art_l), new_str, weak, str_down, False)
            elif c.get("has_target") and ctype == "ATTACK":
                # Try attacking alive targets (lowest HP & highest incoming dmg; plus highest HP for Darklings HP-equalizing!)
                alive_k = [k for k in range(len(m_indices)) if ehp[k] > 0]
                t_choices = {min(alive_k, key=lambda k: ehp[k]), max(alive_k, key=lambda k: inc0[k])}
                if is_darklings and not has_half_dead_darkling:
                    t_choices.add(max(alive_k, key=lambda k: ehp[k]))
                for k in sorted(t_choices):
                    rem_hand = max(1, hand_size0 - depth)
                    dmg = _effective_dmg(c, player, vuln[k], rem_hand, new_str, vuln_mult, pen_nib)
                    b2 = new_bonus
                    blk2 = new_block
                    next_mask = used_mask | (1 << ci)
                    if cid == "Fiend Fire":
                        # Fiend Fire exhausts the ENTIRE remaining hand! No more cards can be played after it!
                        next_mask = (1 << len(candidates)) - 1
                        if fnp_amt > 0:
                            blk2 += fnp_amt * max(0, rem_hand - 1)
                        if any(inc0[j] > 0 for j in range(len(m_indices)) if ehp[j] > 0) and (ehp[k] - dmg) > 0:
                            b2 -= 10.0  # Don't recklessly exhaust block cards unless killing or safe!
                    # Nemesis Intangible: damage is capped at 1 per hit — don't waste big bombs!
                    if intangible0[k]:
                        hits_n = MULTI_HIT_COUNT.get(cid, 1)
                        dmg = hits_n
                        if cost >= 2 or cid in {"Fiend Fire", "Bludgeon", "Carnage", "Heavy Blade"}:
                            b2 -= 18.0
                    # Byrds Flying: half damage until knocked down; multi-hits knock them down!
                    elif flight0[k] > 0:
                        hits_n = MULTI_HIT_COUNT.get(cid, 1)
                        if hits_n >= 2:
                            b2 += 16.0
                        else:
                            dmg = max(1, dmg // 2)
                    # Act 3 Spiker Thorns: penalize multi-hit attacks that take massive self-damage!
                    if thorns0[k] > 0:
                        hits_n = MULTI_HIT_COUNT.get(cid, 1)
                        b2 -= thorns0[k] * hits_n * 2.6
                    # Act 2 Snake Plant Malleable: multi-hit attacks feed extra Block (+3/+4/+5 per hit)!
                    if malleable0[k] > 0:
                        hits_n = MULTI_HIT_COUNT.get(cid, 1)
                        if hits_n >= 2:
                            b2 -= (hits_n - 1) * 5.0
                    # Act 3 Writhing Mass Reactive:
                    # - If it's about to Implant Parasite curse (STRONG_DEBUFF), MUST hit it to re-roll intent!
                    # - Otherwise, don't poke with a tiny leftover attack when its intent is already safely blocked!
                    if reactive0[k] and ehp[k] - dmg > 0:
                        if implant_intent0[k]:
                            b2 += 28.0
                        elif inc0[k] <= blk2 and dmg < 14:
                            b2 -= 14.0
                    # Mad Gremlin (Angry): avoid non-lethal multi-hit pokes that stack its Strength!
                    if angry0[k] and ehp[k] - dmg > 0:
                        hits_n = MULTI_HIT_COUNT.get(cid, 1)
                        if hits_n >= 2:
                            b2 -= (hits_n - 1) * 6.0
                    ehp_l = list(ehp)
                    ehp_l[k] -= dmg
                    vuln_l = list(vuln)
                    art_l = list(artifact)
                    weak_l = list(weak)
                    if cid in {"Feed", "RitualDagger", "HandOfGreed"} and ehp_l[k] <= 0:
                        b2 += 22.0  # Permanent Max HP / Ritual Dagger scaling / Gold!
                    if cid in {"Bash", "Uppercut", "Shockwave"} and ehp_l[k] > 0:
                        if art_l[k] > 0:
                            art_l[k] -= 1
                            b2 += 2.5
                        elif vuln_l[k] == 0:
                            vuln_l[k] += 2
                            if ehp_l[k] >= 12:
                                b2 += 8.0
                    # Exact Weak application: updates weak_l[k] so eval_state reduces rem_inc by exact 25%!
                    if cid in {"Uppercut", "Clothesline"} and ehp_l[k] > 0:
                        if art_l[k] > 0:
                            art_l[k] -= 1
                            b2 += 2.5
                        elif weak_l[k] == 0:
                            weak_l[k] += 2
                            b2 += 4.0
                    fm = first_move or (f"play {hand_idx} {m_indices[k]}", f"combo {cid}->{m_indices[k]}")
                    dfs(next_mask, new_energy, blk2, tuple(ehp_l), tuple(vuln_l), b2, depth + 1, fm, new_intangible, tuple(art_l), new_str, tuple(weak_l), str_down, False)
            else:
                vuln_l = list(vuln)
                art_l = list(artifact)
                weak_l = list(weak)
                str_down_l = list(str_down)
                b2 = new_bonus
                if cid == "Shockwave":
                    for k in range(len(m_indices)):
                        if ehp[k] > 0:
                            if art_l[k] > 0:
                                art_l[k] -= 1
                                b2 += 3.0
                            elif vuln_l[k] == 0:
                                vuln_l[k] += 2
                                b2 += 6.0
                            if art_l[k] > 0:
                                art_l[k] -= 1
                                b2 += 3.0
                            elif weak_l[k] == 0:
                                weak_l[k] += 3
                                b2 += 4.0
                if cid == "Intimidate":
                    for k in range(len(m_indices)):
                        if ehp[k] > 0:
                            if art_l[k] > 0:
                                art_l[k] -= 1
                                b2 += 3.0
                            elif weak_l[k] == 0:
                                weak_l[k] += 2
                                b2 += 3.0
                if cid == "Disarm":
                    # Pick best target WITHOUT Artifact if available; NEVER waste exhausting Disarm into Artifact!
                    alive_k = [k for k in range(len(m_indices)) if ehp[k] > 0]
                    no_art = [k for k in alive_k if art_l[k] == 0]
                    if no_art:
                        tk_idx = max(no_art, key=lambda k: inc0[k])
                        str_down_l[tk_idx] += 3 if upg else 2
                        b2 += 24.0 if any_multihit else 14.0
                    else:
                        tk_idx = alive_k[0]
                        b2 -= 12.0  # Save Disarm until Artifact is stripped!
                    t_arg = f" {m_indices[tk_idx]}" if c.get("has_target") else ""
                elif cid == "Dark Shackles":
                    alive_k = [k for k in range(len(m_indices)) if ehp[k] > 0]
                    no_art_atk = [k for k in alive_k if art_l[k] == 0 and inc0[k] >= 10]
                    if no_art_atk:
                        tk_idx = max(no_art_atk, key=lambda k: inc0[k])
                        str_down_l[tk_idx] += 15 if upg else 9
                        t_arg = f" {m_indices[tk_idx]}"
                    else:
                        tk_idx = alive_k[0]
                        b2 -= 6.0
                        t_arg = f" {m_indices[tk_idx]}"
                # For Spot Weakness, target an attacking monster if possible!
                elif cid == "Spot Weakness" and c.get("has_target"):
                    atk_ks = [k for k in range(len(m_indices)) if ehp[k] > 0 and inc0[k] > 0]
                    tk = m_indices[atk_ks[0]] if atk_ks else m_indices[0]
                    t_arg = f" {tk}"
                else:
                    t_arg = f" {m_indices[0]}" if c.get("has_target") else ""
                next_mask_s = used_mask | (1 << ci)
                if cid == "Second Wind":
                    # Second Wind exhausts all remaining non-attack cards in hand!
                    for j, (_, cj, _) in enumerate(candidates):
                        if cj.get("type") != "ATTACK":
                            next_mask_s |= (1 << j)
                fm = first_move or (f"play {hand_idx}{t_arg}", f"combo {cid}")
                dfs(next_mask_s, new_energy, new_block, ehp, tuple(vuln_l), b2, depth + 1, fm, new_intangible, tuple(art_l), new_str, tuple(weak_l), tuple(str_down_l), pen_nib)

    # Baseline: end turn doing nothing
    best_score = eval_state(ehp0, block0, 0.0)
    dfs(0, energy0, block0, ehp0, vuln0, 0.0, 0, None)
    return best_first


def choose_combat_action(gs: Dict[str, Any], cmds: List[str]) -> Tuple[str, str, Optional[str]]:
    cs = gs.get("combat_state", {})
    player = cs.get("player", {})
    monsters = cs.get("monsters", [])
    hand = cs.get("hand", [])
    energy = int(player.get("energy", 0) or 0)
    cur_block = int(player.get("block", 0) or 0)
    inc_dmg = _incoming_damage(monsters)
    need_block = max(0, inc_dmg - cur_block)
    alive = [(i, m) for i, m in enumerate(monsters) if not m.get("is_gone") and m.get("current_hp", 0) > 0]
    t_idx, target = _pick_target(monsters)

    playable = [(i + 1, c) for i, c in enumerate(hand) if c.get("is_playable")]
    if not playable or energy <= 0 or not alive:
        return "end", f"end turn (inc={inc_dmg}, blk={cur_block})", None

    # 0. Anti-Gremlin Nob check: if any enemy has "Anger" (Enrage), avoid Skills unless saving lethal!
    has_nob = any(_has_power(m, "Anger") > 0 for _, m in alive)
    hp = int(player.get("current_hp", 0) or 0)
    is_elite_or_boss = gs.get("room_type") in ("MonsterRoomElite", "MonsterRoomBoss")

    # 0.5 Smart Potion Use (Act-aware & type-aware timing: never waste Block Potion on 0-attack turns; never hoard to death!)
    BAD_BLIND_POTIONS = {"Potion Slot", "SmokeBomb", "ElixirPotion", "SneckoOil", "GamblersBrew", "LiquidMemories", "StancePotion", "EntropicBrew"}
    DEFENSE_POTS = {"Block Potion", "GhostInAJar", "Weak Potion", "SpeedPotion"}
    SCALING_POTS = {"CultistPotion", "Strength Potion", "Dexterity Potion", "EssenceOfSteel", "HeartOfIron", "LiquidBronze", "Ancient Potion", "PowerPotion"}
    BURST_POTS = {"Fire Potion", "Explosive Potion", "FearPotion", "AttackPotion", "SteroidPotion", "Energy Potion", "Swift Potion", "SkillPotion", "DuplicationPotion", "ColorlessPotion"}
    if "potion" in cmds:
        potions = gs.get("potions", []) or []
        is_boss = gs.get("room_type") == "MonsterRoomBoss"
        is_elite = gs.get("room_type") == "MonsterRoomElite"
        act_now = int(gs.get("act", 1) or 1)
        max_hp_p = max(1, int(player.get("max_hp", 80) or 80))
        hp_ratio_p = hp / max_hp_p
        in_danger = (need_block >= hp and inc_dmg > 0) or (hp <= 25 and inc_dmg >= 10)
        elite_needs_pot = is_elite and (has_nob or hp_ratio_p < 0.72 or inc_dmg >= 16 or len(alive) >= 2)
        hard_hallway = (not is_boss and not is_elite and need_block >= 18 and (act_now >= 2 or hp_ratio_p < 0.65))
        # Detect Big-Hit Bosses (Automaton Hyper Beam / Champ Phase 2 Execute): save Defense Potions for the 45-60 dmg nuke!
        is_automaton_boss = any("Automaton" in str(m.get("id", "")) or "机械人偶" in str(m.get("name", "")) for _, m in alive)
        is_champ_p1 = any(
            ("Champ" in str(m.get("id", "")) or "第一勇士" in str(m.get("name", "")))
            and int(m.get("current_hp", 0)) > int(m.get("max_hp", 420) or 420) // 2
            for _, m in alive
        )
        for p_idx, pot in enumerate(potions):
            if not pot.get("can_use"):
                continue
            pid = str(pot.get("id", ""))
            if pid in BAD_BLIND_POTIONS or "Smoke" in pid or "Elixir" in pid or "Snecko" in pid or "Gambler" in pid:
                continue
            # 1. Fruit Juice: permanent +5 Max HP — drink immediately!
            if pid == "Fruit Juice":
                return f"potion use {p_idx}", "potion Fruit Juice (+5 Max HP)", None
            # 2. Healing / Regen potions: drink whenever missing enough HP to get full value (don't die holding it!)
            if pid in {"Regen Potion", "BloodPotion"} and (hp <= max_hp_p - 15 or hp < 55):
                return f"potion use {p_idx}", f"potion {pid} (hp={hp}/{max_hp_p})", None
            # 3. Defense potions: ONLY drink when actually taking real unblocked damage!
            # Against Automaton / Champ Phase 1, SAVE Defense Potions for Turn 6 Hyper Beam / Execute (>=30 dmg) unless lethal!
            if pid in DEFENSE_POTS:
                if (is_automaton_boss or is_champ_p1) and not in_danger and need_block < 30:
                    continue
                if (in_danger and inc_dmg > 0) or (is_boss and need_block >= 14) or (is_elite and need_block >= 14) or (need_block >= 18):
                    if pot.get("requires_target"):
                        return f"potion use {p_idx} {t_idx}", f"def potion {pid}->{t_idx} (need={need_block})", None
                    return f"potion use {p_idx}", f"def potion {pid} (need={need_block})", None
                continue
            # 4. Scaling / Multi-turn potions: pop early in Bosses and hard Elites (maximum turns of value!)
            if pid in SCALING_POTS:
                if is_boss or elite_needs_pot or in_danger or (act_now == 3 and hp_ratio_p < 0.65):
                    return f"potion use {p_idx}", f"scale potion {pid}", None
                continue
            # 5. Explosive Potion: AoE specialist vs Sentries / Slavers / Collector / Gremlin Leader / Reptomancer / Slime split!
            if pid == "Explosive Potion":
                if (len(alive) >= 2 and (is_boss or is_elite or need_block >= 15)) or in_danger:
                    return f"potion use {p_idx}", f"aoe potion Explosive (n={len(alive)})", None
                continue
            # 6. Burst / Offensive / Utility potions: Boss, Elite race (Nob/Lagavulin), lethal danger, or brutal hallway!
            if is_boss or elite_needs_pot or in_danger or hard_hallway:
                if pid in {"SteroidPotion", "DuplicationPotion"} and energy <= 0:
                    continue  # Need energy/cards to benefit from Flex/Duplication!
                if pot.get("requires_target"):
                    return f"potion use {p_idx} {t_idx}", f"burst potion {pid}->{t_idx}", None
                return f"potion use {p_idx}", f"burst potion {pid}", None

    # 1. Turn-level combo planner (looks ahead over whole hand within current energy + exact relic/buff physics!)
    planned = _plan_best_turn_move(playable, player, monsters, has_nob, gs.get("relics", []))
    if planned is not None:
        return planned[0], planned[1], None

    return "end", f"end turn (nob={has_nob}, unused_e={energy}, inc={inc_dmg}, blk={cur_block})", None


def _detect_archetype(deck: List[Dict[str, Any]], relics: List[Dict[str, Any]]) -> Tuple[str, Dict[str, float]]:
    """Detect and lock Ironclad's bot-optimal winning archetypes: STRENGTH or BLOCK (proven by 60-run audit).

    Never lock into pure EXHAUST (0/23 F50 for 1-turn DFS); Exhaust cards remain great support/block pieces!
    """
    counts: Dict[str, int] = {}
    for dc in deck:
        did = str(dc.get("id", ""))
        counts[did] = counts.get(did, 0) + 1
    rids = {str(r.get("id", "")) for r in relics}

    s_strength = (
        counts.get("Demon Form", 0) * 4.0
        + counts.get("Spot Weakness", 0) * 3.0
        + counts.get("Inflame", 0) * 3.0
        + counts.get("Limit Break", 0) * 3.0
        + counts.get("Reaper", 0) * 3.0
        + counts.get("Heavy Blade", 0) * 2.0
        + counts.get("Sword Boomerang", 0) * 1.5
        + counts.get("Twin Strike", 0) * 1.5
        + counts.get("Pummel", 0) * 1.5
        + counts.get("Whirlwind", 0) * 1.5
        + (3.0 if "Shuriken" in rids else 0.0)
        + (2.0 if "Vajra" in rids else 0.0)
        + (2.0 if "Girya" in rids else 0.0)
        + (2.0 if "Red Skull" in rids else 0.0)
    )
    has_block_keystone = counts.get("Barricade", 0) > 0 or "Calipers" in rids
    s_block = (
        counts.get("Barricade", 0) * 5.0
        + counts.get("Entrench", 0) * 3.5
        + counts.get("Body Slam", 0) * 2.5
        + counts.get("Impervious", 0) * 2.5
        + counts.get("Juggernaut", 0) * 2.5
        + counts.get("Power Through", 0) * 2.0
        + counts.get("Second Wind", 0) * 2.0
        + counts.get("Flame Barrier", 0) * 2.0
        + (5.0 if "Calipers" in rids else 0.0)
    )
    scores = {"STRENGTH": s_strength, "BLOCK": s_block if has_block_keystone else 0.0}
    if has_block_keystone and s_block >= s_strength and s_block >= 5.0:
        return "BLOCK", scores
    if s_strength >= 4.0:
        return "STRENGTH", scores
    return "FLEX", scores


def decide(st: Dict[str, Any]) -> Tuple[str, str, Optional[str]]:
    """Return (command, note, escalation_reason)."""
    cmds = st.get("available_commands", [])
    if not st.get("in_game"):
        if "start" in cmds:
            return "start ironclad", "start ironclad run", None
        return "state", "waiting at menu", None

    gs = st.get("game_state", {})
    screen = gs.get("screen_type", "NONE")
    screen_name = gs.get("screen_name", "NONE")
    ss = gs.get("screen_state", {}) or {}
    choices = gs.get("choice_list", []) or []
    hp = int(gs.get("current_hp", 0) or 0)
    max_hp = max(1, int(gs.get("max_hp", 1) or 1))
    hp_ratio = hp / max_hp
    floor = int(gs.get("floor", 0) or 0)

    # FTUE popup safety (rotate click positions so it can never get stuck)
    if screen_name == "FTUE" and "click" in cmds:
        _ftue_cycle = [
            "click left 960 540",
            "click left 1536 820",
            "click left 960 800",
            "key Confirm",
            "click left 1200 700",
        ]
        idx = int(getattr(decide, "_ftue_i", 0))
        decide._ftue_i = idx + 1  # type: ignore[attr-defined]
        return _ftue_cycle[idx % len(_ftue_cycle)], "dismiss FTUE popup", None

    # Combat
    if screen == "NONE" and gs.get("room_phase") == "COMBAT":
        if "play" in cmds:
            return choose_combat_action(gs, cmds)
        if "end" in cmds:
            return "end", "no play cmd, end turn", None
        return "wait 15", "wait combat animation", None

    # Game Over
    if screen == "GAME_OVER":
        return "proceed" if "proceed" in cmds else "key Confirm", f"game over floor={floor}", None

    if floor == 0:
        decide._skipped_card_floor = -1  # type: ignore[attr-defined]
        decide._visited_shop_floor = -1  # type: ignore[attr-defined]
        decide._match_mem = {}  # type: ignore[attr-defined]
        decide._match_floor = -1  # type: ignore[attr-defined]

    # Combat Reward
    if screen == "COMBAT_REWARD":
        skipped_floor = getattr(decide, "_skipped_card_floor", -1)
        has_sozu = any(r.get("id") == "Sozu" for r in (gs.get("relics", []) or []))
        has_empty_potion = (not has_sozu) and any(p.get("id") == "Potion Slot" for p in (gs.get("potions", []) or []))
        if "choose" in cmds and choices:
            # Take gold / relic / card / potion (only if slot available!) in order
            for i, ch in enumerate(choices):
                low = str(ch).lower()
                if "card" in low and skipped_floor == floor:
                    continue
                if "potion" in low and not has_empty_potion:
                    continue
                if any(k in low for k in ("gold", "relic", "emerald", "ruby", "sapphire", "card", "potion")):
                    return f"choose {i}", f"reward {ch}", None
        if "proceed" in cmds:
            return "proceed", "leave reward", None

    # Card Reward
    if screen == "CARD_REWARD":
        cards = ss.get("cards", []) or []
        deck = gs.get("deck", []) or []
        deck_size = len(deck)
        counts: Dict[str, int] = {}
        for dc in deck:
            did = str(dc.get("id", ""))
            counts[did] = counts.get(did, 0) + 1
        best_i, best_score = -1, 0
        act = int(gs.get("act", 1) or 1)
        has_pyramid = any(r.get("id") == "Runic Pyramid" for r in (gs.get("relics", []) or []))
        has_snecko = any(r.get("id") == "Snecko Eye" for r in (gs.get("relics", []) or []))
        has_corruption = counts.get("Corruption", 0) > 0
        owned_relic_ids = {str(r.get("id", "")) for r in (gs.get("relics", []) or [])}
        has_str = (
            any(counts.get(k, 0) > 0 for k in ("Inflame", "Spot Weakness", "Demon Form", "Flex"))
            or any(r in owned_relic_ids for r in ("Vajra", "Shuriken", "Girya", "Red Skull", "MutagenicStrength", "Du-Vu Doll"))
        )
        has_big_block = any(counts.get(k, 0) > 0 for k in ("Barricade", "Impervious", "Power Through", "Flame Barrier", "Second Wind", "Shrug It Off"))
        has_body_slam = counts.get("Body Slam", 0) > 0
        has_aoe = any(counts.get(k, 0) > 0 for k in AOE_CARDS)
        arch, _ = _detect_archetype(deck, gs.get("relics", []) or [])
        ARCH_CORE = {
            "STRENGTH": {
                "Limit Break", "Reaper", "Spot Weakness", "Inflame", "Demon Form", "Heavy Blade",
                "Sword Boomerang", "Twin Strike", "Pummel", "Whirlwind", "Offering", "Battle Trance",
                "Headbutt", "Disarm", "Shockwave", "Impervious", "Shrug It Off", "Flame Barrier",
                "Power Through", "True Grit",
            },
            "BLOCK": {
                "Barricade", "Entrench", "Body Slam", "Impervious", "Power Through", "Second Wind",
                "Flame Barrier", "Shrug It Off", "Ghostly Armor", "Feel No Pain", "Corruption",
                "Metallicize", "Juggernaut", "True Grit", "Disarm", "Shockwave", "PanicButton",
            },
        }
        ARCH_ANTI = {
            "STRENGTH": {"Barricade", "Entrench", "Body Slam", "Juggernaut", "Sentinel", "Rupture"},
            "BLOCK": {"Demon Form", "Limit Break", "Heavy Blade", "Perfected Strike"},
        }
        FRONTLOAD = {"Carnage", "Immolate", "Fiend Fire", "Bludgeon", "Hemokinesis", "Twin Strike", "Pommel Strike", "Uppercut", "Clothesline", "Anger", "Headbutt"}
        SLOW_SCALING = {"Demon Form", "Barricade", "Limit Break", "Entrench", "Juggernaut", "Rupture"}
        TRUE_SCALING = {"Inflame", "Spot Weakness", "Demon Form", "Corruption", "Barricade"}
        BLOCK_MITIGATION = {
            "Shrug It Off", "Flame Barrier", "Impervious", "Power Through", "True Grit",
            "Ghostly Armor", "Second Wind", "Disarm", "Shockwave", "Metallicize",
            "Barricade", "PanicButton", "Dark Shackles", "Feel No Pain",
        }
        GENERIC_ACT1_ATTACKS = {
            "Twin Strike", "Iron Wave", "Clothesline", "Headbutt", "Perfected Strike",
            "Blood for Blood", "Pummel", "Anger", "Sword Boomerang", "Dropkick", "Wild Strike", "Reckless Charge",
        }
        non_strike_attacks = sum(1 for dc in deck if dc.get("type") == "ATTACK" and dc.get("id") not in ("Strike_R", "Bash"))
        exhaust_count = sum(1 for dc in deck if dc.get("exhausts") or dc.get("id") in ("True Grit", "Burning Pact", "Second Wind", "Fiend Fire", "Corruption"))
        scaling_count = sum(counts.get(k, 0) for k in TRUE_SCALING)
        if has_str:
            scaling_count += counts.get("Limit Break", 0)
        if exhaust_count >= 3:
            scaling_count += counts.get("Feel No Pain", 0) + counts.get("Dark Embrace", 0)
        real_block_count = sum(counts.get(k, 0) for k in BLOCK_MITIGATION)
        for i, c in enumerate(cards):
            cid = str(c.get("id", ""))
            ctype = str(c.get("type", ""))
            sc = CARD_TIER.get(cid, 50)
            if c.get("upgrades", 0) > 0:
                sc += 6
            # --- Act 1 Attack Quota (NEVER enter F16 Boss with 0-1 Attacks!) ---
            if act == 1 and floor <= 11 and non_strike_attacks < 3:
                if ctype == "ATTACK" and cid not in {"Clash", "Searing Blow", "Perfected Strike"}:
                    sc += 22
                elif ctype != "ATTACK" and cid not in {"Shrug It Off", "Flame Barrier", "Battle Trance", "Offering"}:
                    sc -= 18
            # --- True Scaling Quota (Need 2+ real scalers for F33/F50 Bosses!) ---
            if floor >= 11 and scaling_count < 2:
                if cid in TRUE_SCALING or (cid == "Limit Break" and has_str):
                    sc += 24
            # --- Act 2/3 Block & Mitigation Quota (balanced so we keep high DPS too!) ---
            if floor >= 13 and real_block_count < 5 and cid in BLOCK_MITIGATION:
                sc += 10
            # --- Act 2/3 Attack Bloat Suppression (gentle penalty so we don't starve damage!) ---
            if act >= 2 and non_strike_attacks >= 6:
                if cid in GENERIC_ACT1_ATTACKS and not (has_str and cid in {"Twin Strike", "Sword Boomerang", "Pummel"}):
                    sc -= 10
                elif cid == "Cleave" and has_aoe:
                    sc -= 14
            # --- Baalorlord / Jorbs Act-aware drafting ---
            if act == 1:
                if floor <= 8 and cid in FRONTLOAD:
                    sc += 14  # Act 1 frontload solves Nob / Lagavulin / Sentries!
                if floor <= 12 and cid in SLOW_SCALING:
                    sc -= 24  # Don't die holding 3-cost scaling powers in Act 1
                if cid == "Heavy Blade" and not has_str:
                    sc -= 18  # Worse Strike without Str
            elif act >= 2:
                if not has_aoe and cid in AOE_CARDS:
                    sc += 18  # AoE is mandatory in Act 2!
                if cid in {"Shockwave", "Uppercut", "Disarm"}:
                    sc += 10  # Weak/Vuln/Str-down saves massive HP in Act 2
            # --- Anti-dead-card guards (NEVER draft Limit Break / Entrench / Heavy Blade / Body Slam without enabler!) ---
            if cid == "Limit Break" and not has_str:
                sc -= 55
            if cid == "Heavy Blade" and not has_str:
                sc -= 24
            if cid == "Entrench" and not has_big_block:
                sc -= 35
            if cid == "Body Slam" and not has_big_block:
                sc -= 24
            # --- Archetype Commitment Lock (EXHAUST / STRENGTH / BLOCK) ---
            if arch != "FLEX":
                if cid in ARCH_CORE[arch]:
                    sc += 24
                elif cid in ARCH_ANTI[arch]:
                    sc -= 18
            # --- Archetype synergy ---
            if has_corruption and cid in {"Feel No Pain", "Dark Embrace", "Barricade", "Shrug It Off", "Second Wind", "Flame Barrier"}:
                sc += 18
            if has_str and cid in {"Twin Strike", "Pummel", "Sword Boomerang", "Heavy Blade", "Limit Break", "Reaper"}:
                sc += 14
            if has_body_slam and cid in {"Impervious", "Flame Barrier", "Power Through", "Shrug It Off", "Barricade", "Entrench"}:
                sc += 12
            if has_pyramid:
                if c.get("cost", 1) == 0 or c.get("exhausts"):
                    sc += 12
                elif c.get("cost", 1) >= 2 and c.get("type") == "ATTACK" and sc < 85:
                    sc -= 15
            if has_snecko:
                if c.get("cost", 1) >= 2:
                    sc += 14
                elif c.get("cost", 1) == 0:
                    sc -= 18
            # --- Boss-aware drafting (we know gs['act_boss'] from Floor 0!) ---
            act_boss = str(gs.get("act_boss", ""))
            if act_boss == "The Guardian" and cid in {"Flame Barrier", "Disarm", "Carnage", "Bludgeon", "Hemokinesis"}:
                sc += 10
            elif act_boss == "Slime Boss" and cid in {"Immolate", "Whirlwind", "Fiend Fire", "Bludgeon", "Carnage"}:
                sc += 10
            elif act_boss == "Hexaghost" and cid in {"Disarm", "Spot Weakness", "Inflame", "Whirlwind", "Carnage", "Bludgeon"}:
                sc += 10
            elif act_boss == "Awakened One" and c.get("type") == "POWER" and cid not in {"Corruption", "Feel No Pain", "Dark Embrace", "Barricade"}:
                sc -= 14
            elif act_boss == "Time Eater" and c.get("cost", 1) == 0 and cid not in {"Offering", "Battle Trance"}:
                sc -= 12
            if cid in MAX_COPIES and counts.get(cid, 0) >= MAX_COPIES[cid]:
                sc -= 40  # avoid bloating with too many duplicates
            if sc > best_score:
                best_i, best_score = i, sc
        # Balanced deck discipline (restored winning v16/v17 curve so Act 2 decks aren't starved of Block/Draw!):
        # CRITICAL: If room_phase == "COMBAT" (Attack/Skill/Power/Colorless Potion, Discovery, Nilry's Codex),
        # NEVER skip free combat cards!
        is_combat_discovery = (gs.get("room_phase") == "COMBAT")
        if is_combat_discovery:
            min_pick_score = 0
        elif deck_size >= 28:
            min_pick_score = 90
        elif deck_size >= 24:
            min_pick_score = 82
        elif deck_size >= 16:
            min_pick_score = 68
        else:
            min_pick_score = 0
        if best_i >= 0 and best_score >= min_pick_score:
            chosen = cards[best_i]
            return f"choose {best_i}", f"pick card {chosen.get('id')} [{arch}] (score={best_score})", None
        decide._skipped_card_floor = floor  # type: ignore[attr-defined]
        if "skip" in cmds:
            return "skip", f"skip weak cards (best={best_score})", None
        if "proceed" in cmds:
            return "proceed", f"skip weak cards (best={best_score})", None
        return f"choose {max(0, best_i)}", "fallback card pick", None

    # Rest site (rest harder before Boss floors 15/32/49; EXCEPT Hexaghost whose Inferno scales with HP!)
    if screen == "REST":
        opts = ss.get("rest_options", []) or choices
        act_boss = str(gs.get("act_boss", ""))
        if floor == 15 and ("Hexaghost" in act_boss or "六火" in act_boss):
            rest_threshold = 0.50  # Upgrade for faster race instead of inflating Inferno!
        elif floor in (15, 32, 49):
            rest_threshold = 0.72
        elif int(gs.get("act", 1) or 1) >= 2:
            rest_threshold = 0.62
        else:
            rest_threshold = 0.55
        if hp_ratio < rest_threshold and "rest" in [str(o).lower() for o in opts]:
            for i, o in enumerate(opts):
                if "rest" in str(o).lower():
                    return f"choose {i}", f"rest (hp={hp}/{max_hp})", None
        for i, o in enumerate(opts):
            if "smith" in str(o).lower():
                return f"choose {i}", f"smith (hp={hp}/{max_hp})", None
        if "choose" in cmds and opts:
            return "choose 0", f"rest fallback {opts[0]}", None
        if "proceed" in cmds:
            return "proceed", "leave rest", None

    # Grid select (e.g., Smith upgrade / card remove / Empty Cage / Astrolabe)
    if screen == "GRID":
        cards = ss.get("cards", []) or []
        selected = ss.get("selected_cards", []) or []
        num_needed = int(ss.get("num_cards", 1) or 1)
        # If enough cards are already selected and confirm/proceed is available, confirm immediately!
        if len(selected) >= num_needed:
            if "confirm" in cmds:
                return "confirm", f"confirm grid ({len(selected)}/{num_needed})", None
            if "proceed" in cmds:
                return "proceed", f"proceed grid ({len(selected)}/{num_needed})", None
        if cards and "choose" in cmds:
            for_upgrade = ss.get("for_upgrade", False)
            for_purge = ss.get("for_purge", False)
            for_transform = ss.get("for_transform", False)
            selected_uuids = {c.get("uuid") for c in selected if c.get("uuid")}
            unselected = [(i, c) for i, c in enumerate(cards) if c.get("uuid") not in selected_uuids]
            if unselected:
                if for_purge or for_transform:
                    # ALWAYS purge Curses FIRST (Normality/Regret/Pain/Doubt/Shame/Writhe/Parasite/Decay/Injury/Clumsy)!
                    if for_purge:
                        for pref_c in ("Normality", "Regret", "Pain", "Doubt", "Shame", "Decay", "Writhe", "Parasite", "Injury", "Clumsy"):
                            for i, c in unselected:
                                if c.get("id") == pref_c:
                                    return f"choose {i}", f"grid purge CURSE {pref_c}", None
                        for i, c in unselected:
                            if c.get("type") == "CURSE":
                                return f"choose {i}", f"grid purge CURSE {c.get('id')}", None
                    for pref in ("Strike_R", "Defend_R"):
                        for i, c in unselected:
                            if c.get("id") == pref:
                                return f"choose {i}", f"grid purge/xform {pref}", None
                    return f"choose {unselected[0][0]}", f"grid purge/xform {unselected[0][1].get('id')}", None
                # For Headbutt / Exhume (in-combat grid pick, NOT upgrade): pick highest combat impact card!
                if not for_upgrade:
                    COMBAT_RETRIEVE = {
                        "Limit Break": 100, "Offering": 99, "Impervious": 98, "Fiend Fire": 96,
                        "Reaper": 95, "Spot Weakness": 94, "Entrench": 93, "Body Slam": 92,
                        "Shockwave": 91, "Disarm": 90, "Whirlwind": 89, "Immolate": 88,
                        "Bludgeon": 87, "Heavy Blade": 86, "Carnage": 85, "Flame Barrier": 84,
                        "Shrug It Off": 83, "Feed": 82, "Battle Trance": 81, "Uppercut": 80,
                    }
                    best_i, best_c = max(unselected, key=lambda ic: COMBAT_RETRIEVE.get(ic[1].get("id", ""), CARD_TIER.get(ic[1].get("id", ""), 40)))
                    return f"choose {best_i}", f"grid retrieve {best_c.get('id')}", None
                best_i, best_c = max(unselected, key=lambda ic: UPGRADE_PRIORITY.get(ic[1].get("id", ""), 50))
                return f"choose {best_i}", f"grid pick {best_c.get('id')} (upgrade={for_upgrade})", None
        if "confirm" in cmds:
            return "confirm", "confirm grid", None
        if "proceed" in cmds:
            return "proceed", "proceed grid", None

    # Hand select (e.g., True Grit / Armaments / Warcry / Power Through)
    if screen == "HAND_SELECT":
        hand_cards = ss.get("cards", []) or []
        if hand_cards and "choose" in cmds:
            # Prefer upgrading/exhausting Strike/Defend
            for i, c in enumerate(hand_cards):
                if c.get("id") in ("Wound", "Slimed", "Dazed", "Burn", "Void", "Injury", "CurseOfTheBell", "Parasite", "Regret", "Doubt", "Shame", "Clumsy", "Pain", "Decay", "Writhe", "Normality") or c.get("type") in ("STATUS", "CURSE"):
                    return f"choose {i}", f"hand_select trash {c.get('id')}", None
            for i, c in enumerate(hand_cards):
                if c.get("id") in ("Strike_R", "Defend_R"):
                    return f"choose {i}", f"hand_select {c.get('id')}", None
            return "choose 0", f"hand_select {hand_cards[0].get('id')}", None
        if choices and "choose" in cmds:
            for i, ch in enumerate(choices):
                if str(ch) in ("打击", "防御", "Strike", "Defend"):
                    return f"choose {i}", f"hand_select {ch}", None
            return "choose 0", f"hand_select {choices[0]}", None
        if "confirm" in cmds:
            return "confirm", "confirm hand_select", None
        if "proceed" in cmds:
            return "proceed", "proceed hand_select", None

    # Map navigation (dynamic Act-aware DP full-map lookahead!)
    if screen == "MAP":
        next_nodes = ss.get("next_nodes", []) or []
        if "choose" in cmds and choices == ["boss"]:
            return "choose 0", "enter Boss", None
        if "choose" in cmds and next_nodes:
            if len(next_nodes) == 1:
                chosen = next_nodes[0]
                return "choose 0", f"map only -> {chosen.get('symbol')} (x={chosen.get('x')},y={chosen.get('y')})", None
            best_i, best_sc, preview = _plan_dp_map_route(gs, next_nodes)
            chosen = next_nodes[best_i]
            return f"choose {best_i}", f"DP map ({preview}, sc={best_sc:.0f})", None
        if "proceed" in cmds:
            return "proceed", "map proceed", None

    # Event (Neow + common events; unknown events escalate!)
    if screen == "EVENT":
        ev_id = str(ss.get("event_id", ""))
        options = ss.get("options", []) or []
        enabled = [o for o in options if not o.get("disabled")]
        if not enabled:
            if "proceed" in cmds:
                return "proceed", f"event leave {ev_id}", None
            if "leave" in cmds:
                return "leave", f"event leave {ev_id}", None
            return "wait 15", f"event wait {ev_id}", None
        if ev_id == "Neow Event":
            if len(enabled) == 1:
                return f"choose {enabled[0]['choice_index']}", "neow talk/leave", None
            # Pass 1: clean positive options (no -24 HP, no Curse, no 1-HP Lament!)
            for kw in (
                "100 金币", "随机获得一个普通遗物", "移除", "去除", "Remove",
                "升级", "Upgrade", "变化", "Transform", "最大生命", "Max HP",
                "稀有牌", "Rare", "遗物", "Relic", "获得", "Gain",
            ):
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if any(bad in txt for bad in ("1 点生命", "1 HP", "诅咒", "Curse", "伤害", "damage", "失去", "Lose")):
                        continue
                    if kw in txt:
                        return f"choose {o['choice_index']}", f"neow clean {o.get('label')}", None
            # Pass 2: high-upside trade-offs (250g / Boss Swap / Rare Relic) if no clean pick matched
            for kw in ("250", "Boss", "稀有遗物", "Rare Relic", "去除 2", "变化 2"):
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if "诅咒" in txt or "Curse" in txt:
                        continue
                    if kw in txt:
                        return f"choose {o['choice_index']}", f"neow trade {o.get('label')}", None
            return f"choose {enabled[0]['choice_index']}", f"neow default {enabled[0].get('label')}", None

        if ev_id == "Scrap Ooze":
            # Reach in while healthy (great early relic EV), leave below 55 HP
            if hp >= 55:
                return f"choose {enabled[0]['choice_index']}", f"scrap ooze reach (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"scrap ooze leave (hp={hp})", None

        if ev_id == "Dead Adventurer":
            if hp >= 65 and len(enabled) >= 2:
                return f"choose {enabled[0]['choice_index']}", f"dead adventurer search (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"dead adventurer leave (hp={hp})", None

        if ev_id == "Golden Wing":
            if hp >= 50:
                return f"choose {enabled[0]['choice_index']}", f"golden wing pray/purge (hp={hp})", None
            for o in enabled:
                if "摧毁" in str(o.get("text", "")) or "Destroy" in str(o.get("text", "")):
                    return f"choose {o['choice_index']}", f"golden wing gold (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"golden wing leave (hp={hp})", None

        if ev_id == "Purifier":
            return f"choose {enabled[0]['choice_index']}", "purifier purge Strike", None

        if ev_id == "Living Wall":
            # Forget (remove a Strike) is consistently strong
            return f"choose {enabled[0]['choice_index']}", "living wall purge Strike", None

        if ev_id == "World of Goop":
            if hp >= 55:
                return f"choose {enabled[0]['choice_index']}", f"world of goop take gold (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"world of goop leave (hp={hp})", None

        if ev_id == "Mushrooms":
            if hp >= 55:
                return f"choose {enabled[0]['choice_index']}", f"mushrooms stomp (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"mushrooms heal (hp={hp})", None

        if ev_id == "Wheel of Change":
            return f"choose {enabled[0]['choice_index']}", "wheel of change spin", None

        if ev_id == "The Cleric":
            if hp_ratio < 0.70:
                return f"choose {enabled[0]['choice_index']}", f"cleric heal (hp={hp})", None
            for o in enabled:
                if "净化" in str(o.get("text", "")) or "Purify" in str(o.get("text", "")):
                    return f"choose {o['choice_index']}", "cleric purge Strike", None
            return f"choose {enabled[-1]['choice_index']}", "cleric leave", None

        if ev_id == "Liars Game":
            # Refuse (index 1 / last) to avoid the Doubt curse!
            for o in enabled:
                if "反对" in str(o.get("text", "")) or "Leave" in str(o.get("text", "")) or "Refuse" in str(o.get("text", "")):
                    return f"choose {o['choice_index']}", "liars game refuse", None
            return f"choose {enabled[-1]['choice_index']}", "liars game refuse", None

        if ev_id == "The Mausoleum":
            if hp_ratio < 0.72:
                return f"choose {enabled[-1]['choice_index']}", "mausoleum leave", None
            return f"choose {enabled[0]['choice_index']}", "mausoleum open", None

        if ev_id == "N'loth":
            # Never trade away core/boss relics — safest default is Leave!
            return f"choose {enabled[-1]['choice_index']}", "nloth leave (keep relics)", None

        if ev_id == "Colosseum":
            # Stage 1: only 1 option (Fight Slavers). Stage 2: Option 0 = COWARDICE (Leave!), Option 1 = VICTORY (Fight Nob+Taskmaster)!
            if len(enabled) >= 2:
                if hp < 62:
                    for o in enabled:
                        txt = str(o.get("text", ""))
                        if any(k in txt for k in ("懦弱", "逃跑", "离开", "COWARDICE", "Leave", "Flee")):
                            return f"choose {o['choice_index']}", f"colosseum leave safely (hp={hp})", None
                    return f"choose {enabled[0]['choice_index']}", f"colosseum leave opt0 (hp={hp})", None
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if any(k in txt for k in ("胜利", "战斗", "VICTORY", "Fight")):
                        return f"choose {o['choice_index']}", f"colosseum fight 2nd (hp={hp})", None
            return f"choose {enabled[0]['choice_index']}", f"colosseum stage1 (hp={hp})", None

        if ev_id == "Ghosts":
            # Refuse Apparitions by default so we don't halve Max HP to 30-40 and get 1-shot in Act 2/3!
            return f"choose {enabled[-1]['choice_index']}", "ghosts refuse (keep max hp)", None

        if ev_id == "Addict":
            # Pay 85 gold for a Relic instead of taking the Shame curse!
            gold_now = int(gs.get("gold", 0) or 0)
            if gold_now >= 85:
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if "金币" in txt or "Gold" in txt or "85" in txt:
                        return f"choose {o['choice_index']}", f"addict pay 85g (gold={gold_now})", None
            return f"choose {enabled[-1]['choice_index']}", f"addict leave (gold={gold_now})", None

        if ev_id == "Match and Keep!":
            # Memory solver for Match and Keep! (5 flips over 12 face-down cards):
            # Track revealed labels per choice_index on this floor; ONLY deliberately match high-tier cards
            # and actively AVOID matching Curses (Injury/Clumsy/Decay/Pain/Regret/Doubt/Shame/Normality/Writhe)!
            if getattr(decide, "_match_floor", -1) != floor:
                decide._match_floor = floor  # type: ignore[attr-defined]
                decide._match_mem = {}  # type: ignore[attr-defined]
                decide._match_tried = set()  # type: ignore[attr-defined]
            mem: Dict[int, str] = getattr(decide, "_match_mem", {})
            tried: set = getattr(decide, "_match_tried", set())
            CURSE_KWS = ("诅咒", "受伤", "笨拙", "腐朽", "疼痛", "悔恨", "疑虑", "羞耻", "凡庸", "扭曲",
                         "Curse", "Injury", "Clumsy", "Decay", "Pain", "Regret", "Doubt", "Shame", "Normality", "Writhe")
            GOOD_KWS = ("祭品", "腐化", "壁垒", "岿然不动", "死神", "狂宴", "突破极限", "无惧疼痛", "黑暗之拥",
                        "战斗专注", "耸肩无视", "火焰屏障", "旋风斩", "焚烧", "恶魔形态", "恶魔之焰", "上勾拳",
                        "震荡波", "缴械", "燃烧", "观察弱点", "飞剑回旋镖", "剑柄打击", "双发", "重锤", "放血",
                        "Offering", "Corruption", "Barricade", "Impervious", "Reaper", "Feed", "Limit Break",
                        "Feel No Pain", "Dark Embrace", "Battle Trance", "Shrug It Off", "Flame Barrier",
                        "Whirlwind", "Immolate", "Demon Form", "Fiend Fire", "Uppercut", "Shockwave", "Disarm",
                        "Inflame", "Spot Weakness", "Pommel Strike", "Carnage", "Bludgeon", "Hemokinesis")
            # Record any revealed card labels from options/text
            for o in enabled:
                cidx = int(o.get("choice_index", 0))
                lbl = str(o.get("label", "") or o.get("text", "")).strip()
                if lbl and lbl not in ("翻开", "Flip", "?", "Card", "卡牌") and not lbl.startswith("翻开"):
                    mem[cidx] = lbl
            # If we see two indices with the SAME good card label, match them!
            by_lbl: Dict[str, List[int]] = {}
            enabled_idxs = [int(o["choice_index"]) for o in enabled]
            for cidx in enabled_idxs:
                lbl = mem.get(cidx, "")
                if lbl and not any(bk in lbl for bk in CURSE_KWS):
                    by_lbl.setdefault(lbl, []).append(cidx)
            for lbl, idxs in by_lbl.items():
                if len(idxs) >= 2 and any(gk in lbl for gk in GOOD_KWS):
                    pick = idxs[0] if idxs[0] not in tried else idxs[1]
                    tried.add(pick)
                    return f"choose {pick}", f"match&keep pair good {lbl}", None
            # Otherwise pick an unvisited index that is NOT a known curse!
            for cidx in enabled_idxs:
                if cidx not in tried and not any(bk in mem.get(cidx, "") for bk in CURSE_KWS):
                    tried.add(cidx)
                    return f"choose {cidx}", f"match&keep explore #{cidx}", None
            # Fallback: any non-curse enabled option
            for o in enabled:
                cidx = int(o["choice_index"])
                if not any(bk in mem.get(cidx, "") for bk in CURSE_KWS):
                    return f"choose {cidx}", f"match&keep safe #{cidx}", None
            return f"choose {enabled[-1]['choice_index']}", "match&keep fallback", None

        if ev_id in ("Mind Bloom", "MindBloom"):
            # Act 3 God Event: ALWAYS pick "I am War" (fight Act 1 Boss -> free Rare Relic + 100g + card)!
            # NEVER pick "I am Rich" (2 Normality curses) or "I am Awake" (no healing).
            for o in enabled:
                txt = str(o.get("text", ""))
                if "战争" in txt or "War" in txt or "第一阶段" in txt or "Act 1" in txt:
                    return f"choose {o['choice_index']}", "mind bloom -> I am War!", None
            return f"choose {enabled[0]['choice_index']}", "mind bloom default", None

        if ev_id == "Masked Bandits":
            # Fight ONLY when HP >= 58 to win Red Mask safely (fighting at 41 HP dropped us to 8 HP and killed the run!)
            if hp >= 58:
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if "战斗" in txt or "Fight" in txt:
                        return f"choose {o['choice_index']}", f"masked bandits fight (hp={hp})", None
            return f"choose {enabled[0]['choice_index']}", f"masked bandits pay (hp={hp})", None

        if ev_id in ("The Nest", "Nest"):
            # Stay in Line (-6 HP) for Ritual Dagger when HP >= 40 (scales into a 60-100+ dmg boss killer!)
            if hp >= 40:
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if "仪式匕首" in txt or "Ritual Dagger" in txt or "排队" in txt or "Stay in Line" in txt:
                        return f"choose {o['choice_index']}", f"the nest -> Ritual Dagger (hp={hp})", None
            return f"choose {enabled[0]['choice_index']}", f"the nest -> gold (hp={hp})", None

        if ev_id == "Back to Basics":
            # Simplicity (Upgrade ALL Strikes & Defends) beats removing 1 card whenever basics >= 5!
            basics = sum(1 for dc in (gs.get("deck", []) or []) if dc.get("id") in ("Strike_R", "Defend_R") and dc.get("upgrades", 0) == 0)
            if basics >= 5:
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if "质朴" in txt or "Simplicity" in txt or "升级所有" in txt or "Upgrade all" in txt:
                        return f"choose {o['choice_index']}", f"back to basics -> upgrade {basics} basics", None
            return f"choose {enabled[0]['choice_index']}", "back to basics -> remove Strike", None

        if ev_id == "FaceTrader":
            # Avoid the 40% Gremlin Visage trap (permanent Turn 1 Weak)! Touch if healthy, else Leave.
            if hp_ratio >= 0.70:
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if "触摸" in txt or "Touch" in txt:
                        return f"choose {o['choice_index']}", f"face trader touch (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"face trader leave (hp={hp})", None

        if ev_id == "The Woman in Blue":
            gold_now = int(gs.get("gold", 0) or 0)
            has_sozu_ev = any(r.get("id") == "Sozu" for r in (gs.get("relics", []) or []))
            empty_pots = 0 if has_sozu_ev else sum(1 for p in (gs.get("potions", []) or []) if p.get("id") == "Potion Slot")
            if empty_pots >= 2 and gold_now >= 90 and len(enabled) >= 2:
                return f"choose {enabled[1]['choice_index']}", f"woman in blue buy 2 potions (gold={gold_now})", None
            if empty_pots >= 1 and gold_now >= 50:
                return f"choose {enabled[0]['choice_index']}", f"woman in blue buy 1 potion (gold={gold_now})", None
            return f"choose {enabled[-1]['choice_index']}", f"woman in blue leave (pots_free={empty_pots})", None

        if ev_id == "The Joust":
            # Murderer (70% win -> 100g) is steady positive EV; Owner (30% -> 250g) is higher variance
            return f"choose {enabled[0]['choice_index']}", "the joust bet murderer", None

        if ev_id == "Forgotten Altar":
            # If we have Golden Idol -> Bloody Idol; else only Sacrifice if HP > 50% (never suicide in EventRoom!)
            for o in enabled:
                txt = str(o.get("text", ""))
                if "血色神像" in txt or "Bloody Idol" in txt:
                    return f"choose {o['choice_index']}", "forgotten altar -> Bloody Idol", None
            if hp_ratio >= 0.52:
                for o in enabled:
                    txt = str(o.get("text", ""))
                    if "献祭" in txt or "Sacrifice" in txt:
                        return f"choose {o['choice_index']}", f"forgotten altar sacrifice (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"forgotten altar desecrate safe (hp={hp})", None

        if ev_id == "Sensory Stone":
            # Free 1 Colorless card (0 HP lost) is high-floor and safe!
            return f"choose {enabled[0]['choice_index']}", "sensory stone 1 free colorless", None

        if ev_id == "Golden Shrine":
            # Pray (+100g), NEVER Desecrate (Regret curse!)
            return f"choose {enabled[0]['choice_index']}", "golden shrine pray +100g", None

        if ev_id in ("Transmorgrifier", "Designer", "Lab", "Fountain of Cleansing", "SecretPortal", "WeMeetAgain"):
            if ev_id == "SecretPortal":
                # Never skip Act 3 floors unless HP is high and deck is already complete
                return f"choose {enabled[-1]['choice_index']}", "secret portal leave", None
            return f"choose {enabled[0]['choice_index']}", f"{ev_id} safe pick", None

        if ev_id == "Knowing Skull":
            # Never bleed to death in Knowing Skull! Leave when HP < 55
            if hp < 55:
                return f"choose {enabled[-1]['choice_index']}", f"knowing skull leave (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"knowing skull leave safe (hp={hp})", None

        if ev_id == "Winding Halls":
            # Madness x2 (lose HP) vs Heal (take Writhe) vs Lose 5% Max HP (safest!)
            if hp_ratio < 0.55 and len(enabled) >= 2:
                return f"choose {enabled[1]['choice_index']}", f"winding halls heal (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"winding halls retrace safe (hp={hp})", None

        if ev_id == "Tomb of Lord Red Mask":
            # If we have Red Mask -> free 222g! Otherwise leave (don't pay all gold)
            for o in enabled:
                txt = str(o.get("text", ""))
                if "222" in txt or "戴上" in txt or "Don" in txt:
                    return f"choose {o['choice_index']}", "tomb red mask +222g", None
            return f"choose {enabled[-1]['choice_index']}", "tomb red mask leave", None

        if ev_id == "Falling":
            # Choose the least painful card to lose (Strike/Defend if offered, else last option)
            for o in enabled:
                txt = str(o.get("text", ""))
                if any(k in txt for k in ("打击", "防御", "Strike", "Defend")):
                    return f"choose {o['choice_index']}", f"falling drop basic {o.get('label')}", None
            return f"choose {enabled[-1]['choice_index']}", f"falling drop {enabled[-1].get('label')}", None

        if ev_id == "Beggar":
            gold_now = int(gs.get("gold", 0) or 0)
            if gold_now >= 75:
                return f"choose {enabled[0]['choice_index']}", "beggar pay 75g purge Strike", None
            return f"choose {enabled[-1]['choice_index']}", "beggar leave", None

        if ev_id == "NoteForYourself":
            return f"choose {enabled[-1]['choice_index']}", "note for yourself ignore", None

        if ev_id == "Upgrade Shrine":
            return f"choose {enabled[0]['choice_index']}", "upgrade shrine pray", None

        if ev_id == "Bonfire Elementals":
            return f"choose {enabled[0]['choice_index']}", "bonfire elementals offer", None

        if ev_id == "Big Fish":
            if hp_ratio < 0.68:
                return f"choose {enabled[0]['choice_index']}", f"big fish banana (hp={hp})", None
            if len(enabled) >= 2:
                return f"choose {enabled[1]['choice_index']}", "big fish donut (+5 max hp)", None
            return f"choose {enabled[0]['choice_index']}", "big fish default", None

        if ev_id == "Cursed Tome":
            if hp >= 50:
                return f"choose {enabled[0]['choice_index']}", f"cursed tome read (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"cursed tome leave (hp={hp})", None

        if ev_id == "Drug Dealer":
            # Mutagenic Strength (free +3 Str turn 1) is the strongest option
            for o in enabled:
                if "突变" in str(o.get("text", "")) or "Mutagen" in str(o.get("text", "")):
                    return f"choose {o['choice_index']}", "drug dealer mutagenic strength", None
            return f"choose {enabled[0]['choice_index']}", "drug dealer default", None

        if ev_id == "Shining Light":
            if hp >= 50:
                return f"choose {enabled[0]['choice_index']}", f"shining light enter (hp={hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"shining light leave (hp={hp})", None

        if ev_id == "The Library":
            if hp < 58 and len(enabled) >= 2:
                return f"choose {enabled[-1]['choice_index']}", f"library sleep (hp={hp})", None
            return f"choose {enabled[0]['choice_index']}", f"library read (hp={hp})", None

        if ev_id == "Golden Idol":
            # Take the idol, then pay HP / Max HP instead of taking the Injury curse!
            for o in enabled:
                txt = str(o.get("text", ""))
                if "最大生命" in txt or "Max HP" in txt:
                    return f"choose {o['choice_index']}", "golden idol pay max hp", None
                if "生命" in txt or "HP" in txt:
                    return f"choose {o['choice_index']}", "golden idol pay hp", None
            return f"choose {enabled[0]['choice_index']}", f"golden idol -> {enabled[0].get('label')}", None

        if ev_id == "Mysterious Sphere":
            # Act 3 2x Orb Walkers fight is lethal unless near full HP! Default Leave!
            if hp_ratio >= 0.90:
                return f"choose {enabled[0]['choice_index']}", f"mysterious sphere fight (hp={hp}/{max_hp})", None
            return f"choose {enabled[-1]['choice_index']}", f"mysterious sphere leave (hp={hp}/{max_hp})", None

        if ev_id == "Vampires":
            # Only trade Blood Vial (0 Max HP lost!). Never lose 30% Max HP on Ironclad (Hyper Beam / Execute 1-shot trap)!
            for o in enabled:
                txt = str(o.get("text", ""))
                if "鲜血小瓶" in txt or "Blood Vial" in txt:
                    return f"choose {o['choice_index']}", "vampires trade Blood Vial (0 max hp lost!)", None
            return f"choose {enabled[-1]['choice_index']}", "vampires refuse (keep max hp)", None

        # Unknown event: safety guard against low-HP suicide (never click HP-loss/Curse option when low HP!)
        esc = f"unknown_event:{ev_id}"
        if hp <= 25 or hp_ratio < 0.35:
            for o in reversed(enabled):
                txt = str(o.get("text", ""))
                if not any(bad in txt for bad in ("失去", "伤害", "生命", "诅咒", "Lose", "damage", "HP", "Curse")):
                    return f"choose {o['choice_index']}", f"event({ev_id}) low-hp safe -> {o.get('label')}", esc
            return f"choose {enabled[-1]['choice_index']}", f"event({ev_id}) low-hp leave -> {enabled[-1].get('label')}", esc
        return f"choose {enabled[0]['choice_index']}", f"event({ev_id}) -> {enabled[0].get('label')}", esc

    # Shop room entry (before SHOP_SCREEN) - visit at most ONCE per floor!
    if screen == "SHOP_ROOM":
        gold = int(gs.get("gold", 0) or 0)
        act_shop = int(gs.get("act", 1) or 1)
        visited_shop_floor = getattr(decide, "_visited_shop_floor", -1)
        min_gold = 50 if act_shop >= 3 else 75
        if visited_shop_floor != floor and gold >= min_gold and "choose" in cmds and choices:
            decide._visited_shop_floor = floor  # type: ignore[attr-defined]
            return "choose 0", f"enter shop (act={act_shop}, gold={gold})", None
        if "proceed" in cmds:
            return "proceed", f"leave shop room (gold={gold})", None

    # Shop (Baalorlord / Jorbs Act-aware Gold Allocation: Act 1 Survival/Snowball, Act 2 Scaling/Remove/Potions, Act 3 Dump All Gold!)
    if screen == "SHOP_SCREEN":
        gold = int(gs.get("gold", 0) or 0)
        act_shop = int(gs.get("act", 1) or 1)
        deck_shop = gs.get("deck", []) or []
        non_strike_atks = sum(1 for dc in deck_shop if dc.get("type") == "ATTACK" and dc.get("id") not in ("Strike_R", "Bash"))
        has_curse_in_deck = any(dc.get("type") == "CURSE" for dc in deck_shop)
        has_sozu_shop = any(r.get("id") == "Sozu" for r in (gs.get("relics", []) or []))
        has_empty_pot = (not has_sozu_shop) and any(p.get("id") == "Potion Slot" for p in (gs.get("potions", []) or []))
        SHOP_RELIC_BLACKLIST = {
            "PrismaticShard", "Brimstone", "Strange Spoon", "Runic Dome", "Tiny Chest",
            "Snecko Skull", "Juzu Bracelet", "CeramicFish", "Darkstone Periapt", "Boot",
        }
        TOP_SHOP_RELICS = {
            "Membership Card", "Orange Pellets", "Clockwork Souvenir", "Chemical X",
            "Bronze Scales", "Bag of Preparation", "Bag of Marbles", "Anchor", "HornCleat",
            "Meat on the Bone", "Shuriken", "Kunai", "Paper Frog", "Akabeko", "Vajra",
            "Oddly Smooth Stone", "Thread and Needle", "FossilizedHelix", "Torii",
            "Tungsten Rod", "Incense Burner", "Mummified Hand", "Dead Branch",
            "Charon's Ashes", "Ice Cream", "Orichalcum", "Pen Nib", "Lantern",
            "Centennial Puzzle", "Frozen Egg 2", "Molten Egg 2", "Toxic Egg 2",
            "Medical Kit", "Toolbox", "Brimstone_NO", "Pocketwatch", "Captain's Wheel",
        }
        GOOD_SHOP_POTIONS = {
            "CultistPotion", "Strength Potion", "Dexterity Potion", "Block Potion", "Fire Potion",
            "Explosive Potion", "HeartOfIron", "DuplicationPotion", "GhostInAJar", "SpeedPotion",
            "SteroidPotion", "FairyPotion", "Regen Potion", "EssenceOfSteel", "LiquidBronze",
            "Ancient Potion", "FearPotion", "PowerPotion", "Energy Potion",
        }

        def _buy_relic_if(pred) -> Optional[Tuple[str, str, Optional[str]]]:
            for r in (ss.get("relics", []) or []):
                rid = str(r.get("id", ""))
                if rid in SHOP_RELIC_BLACKLIST:
                    continue
                if act_shop >= 3 and rid in ("Membership Card", "MawBank", "MealTicket", "Courier"):
                    continue
                if rid == "Lee's Waffle" and hp_ratio >= 0.72:
                    continue
                if int(r.get("price", 9999)) <= gold and pred(rid) and "choose" in cmds:
                    rname = str(r.get("name", "")).lower()
                    for i, ch in enumerate(choices):
                        if str(ch).lower() == rname:
                            return f"choose {i}", f"shop buy relic {r['name']} (act={act_shop})", None
            return None

        def _try_purge() -> Optional[Tuple[str, str, Optional[str]]]:
            if ss.get("purge_available") and int(ss.get("purge_cost", 999)) <= gold and "choose" in cmds:
                for i, ch in enumerate(choices):
                    if "purge" in str(ch).lower():
                        return f"choose {i}", f"shop purge (act={act_shop}, cost={ss.get('purge_cost')})", None
            return None

        def _buy_card(min_tier: int) -> Optional[Tuple[str, str, Optional[str]]]:
            for c in (ss.get("cards", []) or []):
                cid = str(c.get("id", ""))
                if int(c.get("price", 9999)) <= gold and CARD_TIER.get(cid, 0) >= min_tier and "choose" in cmds:
                    cname = str(c.get("name", "")).lower()
                    for i, ch in enumerate(choices):
                        if str(ch).lower() == cname:
                            return f"choose {i}", f"shop buy card {cid} (act={act_shop})", None
            return None

        def _buy_potion() -> Optional[Tuple[str, str, Optional[str]]]:
            if not has_empty_pot or "choose" not in cmds:
                return None
            for p in (ss.get("potions", []) or []):
                pid = str(p.get("id", ""))
                if pid in GOOD_SHOP_POTIONS and int(p.get("price", 9999)) <= gold:
                    pname = str(p.get("name", "")).lower()
                    for i, ch in enumerate(choices):
                        if str(ch).lower() == pname:
                            return f"choose {i}", f"shop buy potion {pid} (act={act_shop})", None
            return None

        # Always buy Membership Card FIRST in Act 1/2 (50% off everything else in this & future shops!)
        if act_shop <= 2:
            res = _buy_relic_if(lambda rid: rid == "Membership Card")
            if res:
                return res

        if act_shop == 1:
            # Act 1: 1) Emergency Attack/AoE if deck lacks damage -> 2) Any non-blacklisted combat Relic -> 3) Remove Curse/Strike (if >=2 attacks) -> 4) S-tier card -> 5) Elite/Boss Potion
            if non_strike_atks < 2:
                res = _buy_card(78)
                if res:
                    return res
            res = _buy_relic_if(lambda rid: True)
            if res:
                return res
            if has_curse_in_deck or non_strike_atks >= 2:
                res = _try_purge()
                if res:
                    return res
            res = _buy_card(84)
            if res:
                return res
            res = _buy_potion()
            if res:
                return res
        elif act_shop == 2:
            # Act 2: 1) Remove Curse/Strike -> 2) Any non-blacklisted combat Relic -> 3) Boss/Elite Potion -> 4) S/A-tier card
            res = _try_purge()
            if res:
                return res
            res = _buy_relic_if(lambda rid: True)
            if res:
                return res
            res = _buy_potion()
            if res:
                return res
            res = _buy_card(84)
            if res:
                return res
        else:
            # Act 3: DUMP ALL GOLD before Final Boss! 1) Remove Strike/Curse -> 2) Fill ALL Potion slots -> 3) Any non-blacklisted combat Relic -> 4) S/A-tier card
            res = _try_purge()
            if res:
                return res
            res = _buy_potion()
            if res:
                return res
            res = _buy_relic_if(lambda rid: True)
            if res:
                return res
            res = _buy_card(84)
            if res:
                return res

        if "leave" in cmds:
            return "leave", "leave shop", None
        if "proceed" in cmds:
            return "proceed", "proceed shop", None

    # Boss Reward / Treasure (conservative high-floor relic selection + anti-synergy guards!)
    if screen == "BOSS_REWARD":
        relics = ss.get("relics", []) or []
        if "choose" in cmds and relics:
            owned_relics = {str(r.get("id", "")) for r in (gs.get("relics", []) or [])}
            deck_ids = {str(c.get("id", "")) for c in (gs.get("deck", []) or [])}
            has_sustain = (
                "Reaper" in deck_ids
                or "Bite" in deck_ids
                or any(k in owned_relics for k in ("Black Blood", "Meat on the Bone"))
            )
            boss_tier = {
                "Cursed Key": 96,         # Safe +1 energy (we skip chests!)
                "Runic Pyramid": 95,
                "Fusion Hammer": 94,
                "Snecko Eye": 93,
                "Mark of Pain": 91,
                "Sozu": 89,
                "Black Blood": 88,        # Very high floor (+12 HP/fight)
                "Coffee Dripper": 95 if has_sustain else 42,  # NEVER take no-rest without sustain!
                "Pandora's Box": 82,
                "Astrolabe": 80,
                "Velvet Choker": 76,
                "SacredBark": 78,
                "Empty Cage": 75,
                "Calling Bell": 73,
                "Ectoplasm": 72,
                "Philosopher's Stone": 64, # High risk (+1 Str to Act 2/3 multi-hitters: Byrds/Automaton/Champ/Time Eater!)
                "Tiny House": 58,
                "Runic Dome": 20,         # High risk (blind intents)
            }
            def relic_score(rid: str) -> int:
                sc = boss_tier.get(rid, 60)
                # NEVER combine Snecko Eye + Runic Pyramid (classic suicide anti-synergy!)
                if rid == "Runic Pyramid" and "Snecko Eye" in owned_relics:
                    return -100
                if rid == "Snecko Eye" and "Runic Pyramid" in owned_relics:
                    return -100
                # Don't take Velvet Choker with Corruption/Offering/Battle Trance spam decks!
                if rid == "Velvet Choker" and any(k in deck_ids for k in ("Corruption", "Offering", "Battle Trance", "Anger")):
                    sc -= 35
                return sc
            best_i = max(range(len(relics)), key=lambda i: relic_score(str(relics[i].get("id", ""))))
            return f"choose {best_i}", f"boss relic -> {relics[best_i].get('id')}", None
        if "proceed" in cmds:
            return "proceed", "leave BOSS_REWARD", None
    if screen == "CHEST":
        relics = gs.get("relics", []) or []
        has_cursed_key = any(r.get("id") == "Cursed Key" for r in relics)
        has_omamori = any(r.get("id") == "Omamori" and int(r.get("counter", 0) or 0) > 0 for r in relics)
        # CRITICAL: Cursed Key ONLY curses non-Boss chests! NEVER skip TreasureRoomBoss (Floor 17 / 34)!
        is_boss_chest = (gs.get("room_type") == "TreasureRoomBoss" or floor in (17, 34))
        if has_cursed_key and not has_omamori and not is_boss_chest and "proceed" in cmds:
            return "proceed", "skip non-boss chest (Cursed Key)", None
        if "choose" in cmds and choices:
            return "choose 0", f"CHEST -> {choices[0]}", None
        if "proceed" in cmds:
            return "proceed", "leave CHEST", None

    # Generic fallback
    if "proceed" in cmds:
        return "proceed", f"proceed ({screen})", f"unknown_screen:{screen}"
    if "choose" in cmds and choices:
        return "choose 0", f"choose 0 ({screen})", f"unknown_screen:{screen}"
    if "state" in cmds:
        return "state", f"poll ({screen})", None
    return "wait 15", f"wait ({screen})", None
