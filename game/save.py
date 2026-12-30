"""JSON Save/Load (3 slots + autosave), Hall of Fame, and Bestiary/Achievements Codex."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from game.data import ACHIEVEMENTS, HERO_CLASSES, ITEMS, AchievementDef
from game.dungeon import DungeonFloor
from game.models import MAX_UPGRADE_LEVEL, Player


DEFAULT_SAVE_DIR = Path(__file__).resolve().parent.parent / "saves"


def _save_path(slot: int, save_dir: Path = DEFAULT_SAVE_DIR) -> Path:
    return save_dir / f"slot_{slot}.json"


def _hof_path(save_dir: Path = DEFAULT_SAVE_DIR) -> Path:
    return save_dir / "hall_of_fame.json"


def _codex_path(save_dir: Path = DEFAULT_SAVE_DIR) -> Path:
    return save_dir / "codex.json"


def save_game(
    slot: int,
    player: Player,
    dungeon: DungeonFloor,
    save_dir: Path = DEFAULT_SAVE_DIR,
) -> Path:
    save_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 3,
        "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "player": player.to_dict(),
        "dungeon": dungeon.to_dict(),
    }
    path = _save_path(slot, save_dir)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_game(
    slot: int,
    save_dir: Path = DEFAULT_SAVE_DIR,
) -> Optional[Tuple[Player, DungeonFloor]]:
    path = _save_path(slot, save_dir)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        player = Player.from_dict(data["player"])
        dungeon = DungeonFloor.from_dict(data["dungeon"])
        return player, dungeon
    except (OSError, KeyError, ValueError, TypeError):
        return None


def list_saves(save_dir: Path = DEFAULT_SAVE_DIR) -> List[Optional[Dict[str, object]]]:
    """Return summary dicts for slots 1..3 (None if empty)."""
    summaries: List[Optional[Dict[str, object]]] = []
    for slot in (1, 2, 3):
        path = _save_path(slot, save_dir)
        if not path.exists():
            summaries.append(None)
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            p = data["player"]
            hc = str(p.get("hero_class", "knight"))
            cname = HERO_CLASSES[hc].name if hc in HERO_CLASSES else "Rycerz"
            summaries.append(
                {
                    "slot": slot,
                    "name": p.get("name", "Wędrowiec"),
                    "hero_class": cname,
                    "level": p.get("level", 1),
                    "floor": p.get("floor", 1),
                    "gold": p.get("gold", 0),
                    "bosses": p.get("bosses_slain", 0),
                    "saved_at": data.get("saved_at", ""),
                }
            )
        except (OSError, KeyError, ValueError, TypeError):
            summaries.append(None)
    return summaries


def record_hall_of_fame(
    player: Player,
    status: str = "Poległy",
    save_dir: Path = DEFAULT_SAVE_DIR,
) -> None:
    save_dir.mkdir(parents=True, exist_ok=True)
    path = _hof_path(save_dir)
    entries = load_hall_of_fame(save_dir)
    entries.append(
        {
            "name": player.name,
            "hero_class": player.class_def.name,
            "level": player.level,
            "floor": player.floor,
            "bosses": player.bosses_slain,
            "enemies": player.enemies_slain,
            "gold": player.gold,
            "roulette_balance": player.roulette_balance,
            "status": status,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
    )
    entries.sort(
        key=lambda e: (int(e.get("floor", 1)), int(e.get("level", 1)), int(e.get("bosses", 0))),
        reverse=True,
    )
    entries = entries[:15]
    path.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")


def load_hall_of_fame(save_dir: Path = DEFAULT_SAVE_DIR) -> List[Dict[str, object]]:
    path = _hof_path(save_dir)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


# ===================== PERSISTENT BESTIARY & ACHIEVEMENTS =====================

def load_codex(save_dir: Path = DEFAULT_SAVE_DIR) -> Dict[str, object]:
    path = _codex_path(save_dir)
    if not path.exists():
        return {"bestiary": {}, "achievements": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        best = data.get("bestiary", {})
        achs = data.get("achievements", [])
        return {
            "bestiary": best if isinstance(best, dict) else {},
            "achievements": achs if isinstance(achs, list) else [],
        }
    except (OSError, ValueError):
        return {"bestiary": {}, "achievements": []}


def _save_codex(codex: Dict[str, object], save_dir: Path = DEFAULT_SAVE_DIR) -> None:
    save_dir.mkdir(parents=True, exist_ok=True)
    _codex_path(save_dir).write_text(
        json.dumps(codex, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def unlock_achievement(
    ach_id: str, save_dir: Path = DEFAULT_SAVE_DIR
) -> Optional[AchievementDef]:
    if ach_id not in ACHIEVEMENTS:
        return None
    codex = load_codex(save_dir)
    achs: List[str] = codex["achievements"]  # type: ignore[assignment]
    if ach_id in achs:
        return None
    achs.append(ach_id)
    _save_codex(codex, save_dir)
    return ACHIEVEMENTS[ach_id]


def record_enemy_kills(
    enemy_ids: List[str],
    initial_pack_size: int = 1,
    save_dir: Path = DEFAULT_SAVE_DIR,
) -> List[AchievementDef]:
    if not enemy_ids:
        return []
    codex = load_codex(save_dir)
    best: Dict[str, int] = codex["bestiary"]  # type: ignore[assignment]
    achs: List[str] = codex["achievements"]  # type: ignore[assignment]
    newly: List[AchievementDef] = []

    for eid in enemy_ids:
        best[eid] = int(best.get(eid, 0)) + 1

    def _try_unlock(aid: str) -> None:
        if aid in ACHIEVEMENTS and aid not in achs:
            achs.append(aid)
            newly.append(ACHIEVEMENTS[aid])

    _try_unlock("first_blood")
    if initial_pack_size >= 3:
        _try_unlock("pack_slayer")
    if "boss_evil_gemini" in enemy_ids:
        _try_unlock("gemini_slayer")

    _save_codex(codex, save_dir)
    return newly


def evaluate_player_achievements(
    player: Player, save_dir: Path = DEFAULT_SAVE_DIR
) -> List[AchievementDef]:
    """Check milestone achievements from current player state."""
    codex = load_codex(save_dir)
    achs: List[str] = codex["achievements"]  # type: ignore[assignment]
    newly: List[AchievementDef] = []

    def _try(aid: str, cond: bool) -> None:
        if cond and aid in ACHIEVEMENTS and aid not in achs:
            achs.append(aid)
            newly.append(ACHIEVEMENTS[aid])

    _try("boss_slayer", player.bosses_slain >= 1)
    _try("world_boss_slayer", player.world_bosses_slain >= 1)
    _try("deep_delver", player.floor >= 5)
    _try("roulette_king", player.roulette_balance >= 500)
    _try("roulette_broke", player.roulette_balance <= -300)
    _try("set_collector", len(player.active_sets()) >= 1)
    _try("master_smith", any(lvl >= MAX_UPGRADE_LEVEL for lvl in player.item_upgrades.values()))

    has_mythic = any(
        ITEMS[iid].rarity == "mythic"
        for iid in ([e.item_id for e in player.inventory] + [v for v in player.equipped.values() if v])
        if iid in ITEMS
    )
    _try("mythic_finder", has_mythic)

    if newly:
        _save_codex(codex, save_dir)
    return newly
