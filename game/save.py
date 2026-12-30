"""JSON Save/Load (3 slots + autosave) and local Hall of Fame leaderboard."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from game.dungeon import DungeonFloor
from game.models import Player


DEFAULT_SAVE_DIR = Path(__file__).resolve().parent.parent / "saves"


def _save_path(slot: int, save_dir: Path = DEFAULT_SAVE_DIR) -> Path:
    return save_dir / f"slot_{slot}.json"


def _hof_path(save_dir: Path = DEFAULT_SAVE_DIR) -> Path:
    return save_dir / "hall_of_fame.json"


def save_game(
    slot: int,
    player: Player,
    dungeon: DungeonFloor,
    save_dir: Path = DEFAULT_SAVE_DIR,
) -> Path:
    save_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 2,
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
            summaries.append(
                {
                    "slot": slot,
                    "name": p.get("name", "Wędrowiec"),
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
