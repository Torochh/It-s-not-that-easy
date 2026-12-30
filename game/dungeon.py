"""Procedural ASCII dungeon floor map with connected rooms and interactive tiles."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from game.data import FLOOR_BIOMES, FLOOR_MUTATORS, FloorMutatorDef


# Tile types:
# '#' = wall, '.' = walkable floor/corridor, ' ' = void
# Room triggers live on center markers (and room interiors track cleared state)

ROOM_SYMBOLS: Dict[str, str] = {
    "start": "+",
    "enemy": "E",
    "treasure": "$",
    "merchant": "M",
    "forge": "C",
    "mystery": "?",
    "boss": "B",
    "world_boss": "W",
    "stairs": ">",
}

ROOM_LABELS_PL: Dict[str, str] = {
    "start": "Sala Wejściowa",
    "enemy": "Komnata Wrogów",
    "treasure": "Skarbiec",
    "merchant": "Kupiec i Tawerna",
    "forge": "Kuźnia i Ognisko",
    "mystery": "Tajemnicza Komnata",
    "boss": "Sala Bossa",
    "world_boss": "Portal World Bossa!",
    "stairs": "Zejście niżej",
}


@dataclass
class FloorBounty:
    kind: str  # clear_all_enemies, slay_enemies, visit_mystery, forge_action
    title: str
    target: int
    progress: int = 0
    completed: bool = False

    def to_dict(self) -> Dict[str, object]:
        return {
            "kind": self.kind,
            "title": self.title,
            "target": self.target,
            "progress": self.progress,
            "completed": self.completed,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, object]) -> "FloorBounty":
        return cls(
            kind=str(d["kind"]),
            title=str(d["title"]),
            target=int(d.get("target", 1)),
            progress=int(d.get("progress", 0)),
            completed=bool(d.get("completed", False)),
        )


@dataclass
class RoomNode:
    id: int
    room_type: str  # start, enemy, treasure, merchant, forge, mystery, boss, world_boss
    x: int  # top-left x on grid
    y: int  # top-left y on grid
    w: int
    h: int
    cleared: bool = False
    visited: bool = False
    rested: bool = False  # for forge campfire rest

    @property
    def cx(self) -> int:
        return self.x + self.w // 2

    @property
    def cy(self) -> int:
        return self.y + self.h // 2

    def contains(self, px: int, py: int) -> bool:
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "room_type": self.room_type,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "cleared": self.cleared,
            "visited": self.visited,
            "rested": self.rested,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, object]) -> "RoomNode":
        return cls(
            id=int(d["id"]),
            room_type=str(d["room_type"]),
            x=int(d["x"]),
            y=int(d["y"]),
            w=int(d["w"]),
            h=int(d["h"]),
            cleared=bool(d.get("cleared", False)),
            visited=bool(d.get("visited", False)),
            rested=bool(d.get("rested", False)),
        )


class DungeonFloor:
    """Grid-based connected dungeon floor for WASD exploration."""

    WIDTH = 49
    HEIGHT = 19

    def __init__(
        self,
        floor_number: int,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.floor_number = floor_number
        self.width = self.WIDTH
        self.height = self.HEIGHT
        self.grid: List[List[str]] = [[" " for _ in range(self.width)] for _ in range(self.height)]
        self.rooms: List[RoomNode] = []
        self.player_x: int = 0
        self.player_y: int = 0
        self.boss_unlocked: bool = False
        self.boss_defeated: bool = False
        self.stairs_pos: Optional[Tuple[int, int]] = None
        self.required_enemy_clears: int = 2
        self.biome_name: str = FLOOR_BIOMES[(floor_number - 1) % len(FLOOR_BIOMES)]
        self.mutator_id: str = "calm"
        self.bounty: Optional[FloorBounty] = None
        self._generate(rng or random.Random())

    @property
    def mutator(self) -> FloorMutatorDef:
        return FLOOR_MUTATORS.get(self.mutator_id, FLOOR_MUTATORS["calm"])

    def advance_bounty(self, event_kind: str, amount: int = 1) -> bool:
        """Advance floor bounty progress. Returns True on the exact tick it completes."""
        if not self.bounty or self.bounty.completed or self.bounty.kind != event_kind:
            return False
        self.bounty.progress = min(self.bounty.target, self.bounty.progress + amount)
        if self.bounty.progress >= self.bounty.target:
            self.bounty.completed = True
            return True
        return False

    def _carve_rect(self, x: int, y: int, w: int, h: int) -> None:
        for ry in range(y - 1, y + h + 1):
            for rx in range(x - 1, x + w + 1):
                if 0 <= rx < self.width and 0 <= ry < self.height:
                    if self.grid[ry][rx] == " ":
                        self.grid[ry][rx] = "#"
        for ry in range(y, y + h):
            for rx in range(x, x + w):
                if 0 <= rx < self.width and 0 <= ry < self.height:
                    self.grid[ry][rx] = "."

    def _carve_corridor(self, x1: int, y1: int, x2: int, y2: int) -> None:
        cx, cy = x1, y1
        while cx != x2:
            self._carve_floor_tile(cx, cy)
            cx += 1 if x2 > cx else -1
        while cy != y2:
            self._carve_floor_tile(cx, cy)
            cy += 1 if y2 > cy else -1
        self._carve_floor_tile(x2, y2)

    def _carve_floor_tile(self, x: int, y: int) -> None:
        if not (1 <= x < self.width - 1 and 1 <= y < self.height - 1):
            return
        self.grid[y][x] = "."
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.width and 0 <= ny < self.height:
                    if self.grid[ny][nx] == " ":
                        self.grid[ny][nx] = "#"

    def _generate(self, rng: random.Random) -> None:
        # 3x3 logical layout of chambers with varied offsets so every floor looks clean and readable:
        # Row 0: [TL]    [TOP: Boss]   [TR]
        # Row 1: [ML]    [CENTER:Start][MR]
        # Row 2: [BL]    [BOT: Forge]  [BR]
        # Guaranteed: Start (center), Boss (top), Forge (bottom), Merchant, at least 3 Enemy rooms,
        # plus Treasure / Mystery / optional World Boss!
        side_slots = [
            (2, 1, 9, 5),    # TL
            (38, 1, 9, 5),   # TR
            (2, 7, 9, 5),    # ML
            (38, 7, 9, 5),   # MR
            (2, 13, 9, 5),   # BL
            (38, 13, 9, 5),  # BR
        ]
        # Pick a floor mutator on floors >= 2 for run variety
        if self.floor_number >= 2:
            pool = [mid for mid in FLOOR_MUTATORS.keys() if mid != "calm"]
            self.mutator_id = rng.choice(pool)
        else:
            self.mutator_id = "calm"

        side_types = ["enemy", "enemy", "enemy", "merchant", "treasure", "mystery"]
        # On floors >= 2, chance to replace one side room with World Boss!
        wb_chance = 0.18 + self.mutator.world_boss_bonus
        if self.floor_number >= 2 and rng.random() < wb_chance:
            side_types[5] = "world_boss"
        rng.shuffle(side_types)

        # Core rooms
        center = RoomNode(0, "start", 20, 7, 9, 5, cleared=True, visited=True)
        boss = RoomNode(1, "boss", 20, 1, 9, 5, cleared=False)
        forge = RoomNode(2, "forge", 20, 13, 9, 5, cleared=False)
        self.rooms = [center, boss, forge]

        for idx, ((rx, ry, rw, rh), rtype) in enumerate(zip(side_slots, side_types), start=3):
            self.rooms.append(RoomNode(idx, rtype, rx, ry, rw, rh, cleared=False))

        for room in self.rooms:
            self._carve_rect(room.x, room.y, room.w, room.h)

        # Connect rooms in an atmospheric dungeon web
        edges = [
            (0, 1),  # center -> boss
            (0, 2),  # center -> forge
            (0, 5),  # center -> ML
            (0, 6),  # center -> MR
            (3, 5),  # TL -> ML
            (5, 7),  # ML -> BL
            (4, 6),  # TR -> MR
            (6, 8),  # MR -> BR
            (3, 1),  # TL -> boss
            (4, 1),  # TR -> boss
            (7, 2),  # BL -> forge
            (8, 2),  # BR -> forge
        ]
        for a, b in edges:
            ra, rb = self.rooms[a], self.rooms[b]
            self._carve_corridor(ra.cx, ra.cy, rb.cx, rb.cy)

        self.player_x = center.cx
        self.player_y = center.cy
        self.required_enemy_clears = 2
        self._roll_bounty(rng)
        self._update_boss_unlock()

    def _roll_bounty(self, rng: random.Random) -> None:
        has_mystery = any(r.room_type == "mystery" for r in self.rooms)
        options = [
            FloorBounty("clear_all_enemies", "Wyczyść wszystkie 3 komnaty [E]", 3),
            FloorBounty("slay_enemies", "Pokonaj 5 przeciwników na piętrze", 5),
            FloorBounty("forge_action", "Wykuj lub ulepsz coś w Kuźni [C]", 1),
        ]
        if has_mystery:
            options.append(FloorBounty("visit_mystery", "Zbadaj Tajemniczą Komnatę [?]", 1))
        self.bounty = rng.choice(options)

    def enemy_rooms_cleared_count(self) -> int:
        return sum(1 for r in self.rooms if r.room_type == "enemy" and r.cleared)

    def _update_boss_unlock(self) -> None:
        if self.enemy_rooms_cleared_count() >= self.required_enemy_clears:
            self.boss_unlocked = True

    def mark_room_cleared(self, room: RoomNode) -> None:
        room.cleared = True
        room.visited = True
        if room.room_type == "boss":
            self.boss_defeated = True
            self.stairs_pos = (room.cx, room.cy)
        self._update_boss_unlock()

    def get_room_at(self, x: int, y: int) -> Optional[RoomNode]:
        for room in self.rooms:
            if room.contains(x, y):
                return room
        return None

    def is_walkable(self, x: int, y: int) -> bool:
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False
        return self.grid[y][x] == "."

    def move_player(self, dx: int, dy: int) -> Tuple[bool, Optional[RoomNode], bool]:
        """Attempt to move player by (dx, dy).

        Returns (moved, room_entered_or_current, stepped_on_stairs).
        """
        nx = self.player_x + dx
        ny = self.player_y + dy
        if not self.is_walkable(nx, ny):
            return False, None, False
        self.player_x = nx
        self.player_y = ny

        if self.stairs_pos and (nx, ny) == self.stairs_pos:
            return True, self.get_room_at(nx, ny), True

        room = self.get_room_at(nx, ny)
        if room:
            room.visited = True
        return True, room, False

    def get_marker_at(self, x: int, y: int) -> Optional[Tuple[str, str]]:
        """Returns (symbol, style_key) if a special marker sits on (x, y)."""
        if x == self.player_x and y == self.player_y:
            return "@", "player"
        if self.stairs_pos and (x, y) == self.stairs_pos:
            return ">", "stairs"
        for room in self.rooms:
            if room.cx == x and room.cy == y:
                if room.room_type == "start":
                    return "+", "start"
                if room.room_type in ("merchant", "forge"):
                    return ROOM_SYMBOLS[room.room_type], room.room_type
                if room.cleared:
                    return "·", "cleared"
                if room.room_type == "boss":
                    return ("B", "boss") if self.boss_unlocked else ("X", "locked")
                return ROOM_SYMBOLS.get(room.room_type, "?"), room.room_type
        return None

    def to_dict(self) -> Dict[str, object]:
        return {
            "floor_number": self.floor_number,
            "grid": ["".join(row) for row in self.grid],
            "rooms": [r.to_dict() for r in self.rooms],
            "player_x": self.player_x,
            "player_y": self.player_y,
            "boss_unlocked": self.boss_unlocked,
            "boss_defeated": self.boss_defeated,
            "stairs_pos": list(self.stairs_pos) if self.stairs_pos else None,
            "required_enemy_clears": self.required_enemy_clears,
            "biome_name": self.biome_name,
            "mutator_id": self.mutator_id,
            "bounty": self.bounty.to_dict() if self.bounty else None,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, object]) -> "DungeonFloor":
        df = cls.__new__(cls)
        df.floor_number = int(d.get("floor_number", 1))
        df.width = cls.WIDTH
        df.height = cls.HEIGHT
        raw_grid = d.get("grid", [])
        df.grid = [list(str(row)) for row in raw_grid]
        df.rooms = [RoomNode.from_dict(r) for r in d.get("rooms", [])]  # type: ignore[arg-type]
        df.player_x = int(d.get("player_x", 24))
        df.player_y = int(d.get("player_y", 9))
        df.boss_unlocked = bool(d.get("boss_unlocked", False))
        df.boss_defeated = bool(d.get("boss_defeated", False))
        sp = d.get("stairs_pos")
        df.stairs_pos = (int(sp[0]), int(sp[1])) if isinstance(sp, list) and len(sp) == 2 else None
        df.required_enemy_clears = int(d.get("required_enemy_clears", 2))
        df.biome_name = str(
            d.get("biome_name", FLOOR_BIOMES[(df.floor_number - 1) % len(FLOOR_BIOMES)])
        )
        mid = str(d.get("mutator_id", "calm"))
        df.mutator_id = mid if mid in FLOOR_MUTATORS else "calm"
        raw_b = d.get("bounty")
        df.bounty = FloorBounty.from_dict(raw_b) if isinstance(raw_b, dict) else None
        return df
