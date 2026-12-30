"""Core domain models: Player, EnemyInstance, Inventory, Equipment, Crafting."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from game.data import (
    CRAFTING_RECIPES,
    ENEMIES,
    ITEMS,
    SLOTS,
    STATUS_NAMES_PL,
    EnemyDef,
    ItemDef,
)


@dataclass
class InventoryEntry:
    item_id: str
    quantity: int = 1

    @property
    def item(self) -> ItemDef:
        return ITEMS[self.item_id]

    def to_dict(self) -> Dict[str, object]:
        return {"item_id": self.item_id, "quantity": self.quantity}

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "InventoryEntry":
        return cls(item_id=str(data["item_id"]), quantity=int(data.get("quantity", 1)))


@dataclass
class StatusEffect:
    name: str  # bleed, poison, burn, freeze, fear, atk_up, def_up
    turns: int
    magnitude: float = 0.0

    def to_dict(self) -> Dict[str, object]:
        return {"name": self.name, "turns": self.turns, "magnitude": self.magnitude}

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "StatusEffect":
        return cls(
            name=str(data["name"]),
            turns=int(data["turns"]),
            magnitude=float(data.get("magnitude", 0.0)),
        )


def xp_needed_for_level(level: int) -> int:
    return int(100 * (level ** 1.25))


def scaled_shop_price(base_price: int, level: int) -> int:
    return int(base_price * (1.0 + max(0, level - 1) * 0.03))


class Player:
    """Hero state including 6-slot gear, stats, skills, inventory, and progression."""

    def __init__(self, name: str = "Wędrowiec") -> None:
        self.name: str = name
        self.level: int = 1
        self.xp: int = 0
        self.gold: int = 100
        self.skill_points: int = 0

        # Base stats (before equipment & buffs)
        self.base_max_hp: int = 110
        self.base_atk: int = 10
        self.base_def: int = 4
        self.base_crit: float = 0.08
        self.base_dodge: float = 0.04

        # Skill allocation counters
        self.hp_points: int = 0
        self.atk_points: int = 0
        self.def_points: int = 0
        self.luck_points: int = 0

        # 6 equipment slots (from dc_bot)
        self.equipped: Dict[str, Optional[str]] = {slot: None for slot in SLOTS}

        # Inventory & active effects
        self.inventory: List[InventoryEntry] = []
        self.status_effects: Dict[str, StatusEffect] = {}
        self.hp: int = self.max_hp

        # Run statistics
        self.floor: int = 1
        self.rooms_cleared_total: int = 0
        self.enemies_slain: int = 0
        self.bosses_slain: int = 0
        self.world_bosses_slain: int = 0
        self.roulette_balance: int = 0
        self.roulette_spins_floor: int = 0
        self.special_cooldown: int = 0
        self.cleave_cooldown: int = 0

        self._give_starting_gear()

    def _give_starting_gear(self) -> None:
        self.equipped["weapon"] = "old_sword"
        self.equipped["chest"] = "leather_armor"
        self.add_item("potion_heal", 3)
        self.add_item("fresh_bread", 2)
        self.add_item("water_flask", 2)
        self.add_item("slime_core", 1)
        self.hp = self.max_hp

    # ---------- Derived Stats ----------

    def _equipped_items(self) -> List[ItemDef]:
        result: List[ItemDef] = []
        for slot in SLOTS:
            item_id = self.equipped.get(slot)
            if item_id and item_id in ITEMS:
                result.append(ITEMS[item_id])
        return result

    @property
    def max_hp(self) -> int:
        bonus = sum(it.hp for it in self._equipped_items())
        return self.base_max_hp + (self.level - 1) * 15 + bonus

    @property
    def attack(self) -> int:
        base = self.base_atk + (self.level - 1) * 2 + sum(it.atk for it in self._equipped_items())
        if "atk_up" in self.status_effects:
            base = int(round(base * (1.0 + self.status_effects["atk_up"].magnitude)))
        return max(1, base)

    @property
    def defense(self) -> int:
        base = self.base_def + (self.level - 1) + sum(it.def_ for it in self._equipped_items())
        if "def_up" in self.status_effects:
            base = int(round(base * (1.0 + self.status_effects["def_up"].magnitude)))
        return max(0, base)

    @property
    def crit_chance(self) -> float:
        bonus = sum(it.crit for it in self._equipped_items())
        return min(0.75, self.base_crit + self.luck_points * 0.02 + bonus)

    @property
    def dodge_chance(self) -> float:
        bonus = sum(it.dodge for it in self._equipped_items())
        return min(0.50, self.base_dodge + bonus)

    @property
    def xp_bonus(self) -> float:
        return sum(it.xp_bonus for it in self._equipped_items())

    @property
    def gold_bonus(self) -> float:
        return sum(it.gold_bonus for it in self._equipped_items()) + self.luck_points * 0.03

    @property
    def dmg_penalty(self) -> float:
        return sum(it.dmg_penalty for it in self._equipped_items())

    @property
    def lifesteal(self) -> float:
        return sum(it.lifesteal for it in self._equipped_items())

    @property
    def weapon_item(self) -> Optional[ItemDef]:
        wid = self.equipped.get("weapon")
        return ITEMS[wid] if wid and wid in ITEMS else None

    @property
    def xp_to_next(self) -> int:
        return xp_needed_for_level(self.level)

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    def clamp_hp(self) -> None:
        self.hp = max(0, min(self.hp, self.max_hp))

    def heal(self, amount: int) -> int:
        before = self.hp
        self.hp = min(self.max_hp, self.hp + max(0, amount))
        return self.hp - before

    # ---------- Inventory ----------

    def item_count(self, item_id: str) -> int:
        return sum(entry.quantity for entry in self.inventory if entry.item_id == item_id)

    def add_item(self, item_id: str, quantity: int = 1) -> None:
        if item_id not in ITEMS or quantity <= 0:
            return
        item_def = ITEMS[item_id]
        if item_def.stackable:
            for entry in self.inventory:
                if entry.item_id == item_id:
                    entry.quantity += quantity
                    return
            self.inventory.append(InventoryEntry(item_id=item_id, quantity=quantity))
        else:
            for _ in range(quantity):
                self.inventory.append(InventoryEntry(item_id=item_id, quantity=1))

    def remove_item(self, item_id: str, quantity: int = 1) -> bool:
        if quantity <= 0:
            return True
        if self.item_count(item_id) < quantity:
            return False
        remaining = quantity
        new_inv: List[InventoryEntry] = []
        for entry in self.inventory:
            if entry.item_id == item_id and remaining > 0:
                if entry.quantity > remaining:
                    entry.quantity -= remaining
                    remaining = 0
                    new_inv.append(entry)
                else:
                    remaining -= entry.quantity
            else:
                new_inv.append(entry)
        self.inventory = new_inv
        return True

    def equip_from_inventory(self, inv_index: int) -> Tuple[bool, str]:
        if not (0 <= inv_index < len(self.inventory)):
            return False, "Nieprawidłowy przedmiot."
        entry = self.inventory[inv_index]
        item = entry.item
        if item.category != "equipment" or not item.slot:
            return False, f"Nie można założyć: {item.name}."

        old_id = self.equipped.get(item.slot)
        self.inventory.pop(inv_index)
        if old_id and old_id in ITEMS:
            self.add_item(old_id, 1)
        self.equipped[item.slot] = item.id
        self.clamp_hp()
        return True, f"Założono {item.name}!"

    def unequip_slot(self, slot: str) -> Tuple[bool, str]:
        old_id = self.equipped.get(slot)
        if not old_id:
            return False, "Ten slot jest już pusty."
        self.equipped[slot] = None
        self.add_item(old_id, 1)
        self.clamp_hp()
        return True, f"Zdjęto {ITEMS[old_id].name}."

    def use_consumable(self, inv_index: int) -> Tuple[bool, str]:
        if not (0 <= inv_index < len(self.inventory)):
            return False, "Nieprawidłowy przedmiot."
        entry = self.inventory[inv_index]
        item = entry.item
        if item.category != "consumable":
            return False, f"Nie można użyć: {item.name}."

        parts: List[str] = []
        if item.heal > 0:
            healed = self.heal(item.heal)
            parts.append(f"+{healed} HP")
        if item.buff:
            b_type, mag, turns = item.buff
            if b_type == "cleanse":
                removed = [k for k in list(self.status_effects) if k in ("bleed", "poison", "burn", "freeze", "fear")]
                for k in removed:
                    del self.status_effects[k]
                parts.append("oczyszczono efekty" if removed else "brak negatywnych efektów")
            else:
                self.status_effects[b_type] = StatusEffect(b_type, turns, mag)
                parts.append(f"{STATUS_NAMES_PL.get(b_type, b_type)} ({turns} t.)")

        entry.quantity -= 1
        if entry.quantity <= 0:
            self.inventory.pop(inv_index)
        summary = ", ".join(parts) if parts else "efekt aktywowany"
        return True, f"Użyto {item.name}: {summary}."

    # ---------- Crafting ----------

    def can_craft(self, recipe_id: str) -> bool:
        reqs = CRAFTING_RECIPES.get(recipe_id)
        if not reqs:
            return False
        return all(self.item_count(ing) >= qty for ing, qty in reqs.items())

    def craft(self, recipe_id: str) -> Tuple[bool, str]:
        if recipe_id not in CRAFTING_RECIPES or recipe_id not in ITEMS:
            return False, "Nieznana receptura."
        if not self.can_craft(recipe_id):
            return False, "Brak wymaganych składników."
        for ing, qty in CRAFTING_RECIPES[recipe_id].items():
            self.remove_item(ing, qty)
        self.add_item(recipe_id, 1)
        return True, f"Wykuto: {ITEMS[recipe_id].name}!"

    # ---------- Progression ----------

    def gain_xp(self, raw_xp: int) -> Tuple[int, List[int]]:
        gained = max(1, int(round(raw_xp * (1.0 + self.xp_bonus))))
        self.xp += gained
        leveled_to: List[int] = []
        while self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level += 1
            self.skill_points += 2
            self.heal(25)
            leveled_to.append(self.level)
        return gained, leveled_to

    def gain_gold(self, raw_gold: int) -> int:
        gained = max(1, int(round(raw_gold * (1.0 + self.gold_bonus))))
        self.gold += gained
        return gained

    def allocate_skill(self, stat: str) -> Tuple[bool, str]:
        if self.skill_points <= 0:
            return False, "Brak punktów umiejętności!"
        if stat == "hp":
            self.base_max_hp += 20
            self.hp = min(self.max_hp, self.hp + 20)
            self.hp_points += 1
            msg = "+20 Maks. HP"
        elif stat == "atk":
            self.base_atk += 3
            self.atk_points += 1
            msg = "+3 Ataku"
        elif stat == "def":
            self.base_def += 2
            self.def_points += 1
            msg = "+2 Obrony"
        elif stat == "luck":
            self.luck_points += 1
            msg = "+2% Krytyka, +3% Złota"
        else:
            return False, "Nieznana statystyka."
        self.skill_points -= 1
        return True, f"Przydzielono punkt: {msg}!"

    # ---------- Status Effects ----------

    def apply_status(self, effect_name: str, turns: int, magnitude: float = 0.0) -> str:
        self.status_effects[effect_name] = StatusEffect(effect_name, turns, magnitude)
        pl = STATUS_NAMES_PL.get(effect_name, effect_name)
        return f"Otrzymujesz efekt: {pl} ({turns} t.)!"

    def tick_status_effects(self) -> Tuple[List[str], bool]:
        """Process active status effects at start of player turn.

        Returns (log_messages, is_stunned).
        """
        logs: List[str] = []
        stunned = False
        to_remove: List[str] = []
        for name, eff in list(self.status_effects.items()):
            if name == "bleed":
                dmg = 4 + self.floor
                self.hp = max(0, self.hp - dmg)
                logs.append(f"Krwawienie zadaje Ci {dmg} obrażeń!")
            elif name == "poison":
                dmg = 3 + self.floor
                self.hp = max(0, self.hp - dmg)
                logs.append(f"Trucizna zadaje Ci {dmg} obrażeń!")
            elif name == "burn":
                dmg = 6 + self.floor
                self.hp = max(0, self.hp - dmg)
                logs.append(f"Podpalenie zadaje Ci {dmg} obrażeń!")
            elif name == "fear":
                stunned = True
                logs.append("Strach Cię paraliżuje! Tracisz turę!")
            elif name == "freeze":
                if random.random() < 0.5:
                    stunned = True
                    logs.append("Mróz skuwa Twoje mięśnie! Tracisz turę!")
                else:
                    logs.append("Przełamujesz chłód zamrożenia!")

            eff.turns -= 1
            if eff.turns <= 0:
                to_remove.append(name)

        for name in to_remove:
            del self.status_effects[name]
            logs.append(f"Efekt {STATUS_NAMES_PL.get(name, name)} wygasł.")
        return logs, stunned

    def clear_combat_debuffs(self) -> None:
        for k in ("bleed", "poison", "burn", "freeze", "fear"):
            self.status_effects.pop(k, None)
        self.special_cooldown = 0
        self.cleave_cooldown = 0

    # ---------- Serialization ----------

    def to_dict(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "level": self.level,
            "xp": self.xp,
            "gold": self.gold,
            "skill_points": self.skill_points,
            "base_max_hp": self.base_max_hp,
            "base_atk": self.base_atk,
            "base_def": self.base_def,
            "base_crit": self.base_crit,
            "base_dodge": self.base_dodge,
            "hp_points": self.hp_points,
            "atk_points": self.atk_points,
            "def_points": self.def_points,
            "luck_points": self.luck_points,
            "equipped": dict(self.equipped),
            "inventory": [e.to_dict() for e in self.inventory],
            "status_effects": {k: v.to_dict() for k, v in self.status_effects.items()},
            "hp": self.hp,
            "floor": self.floor,
            "rooms_cleared_total": self.rooms_cleared_total,
            "enemies_slain": self.enemies_slain,
            "bosses_slain": self.bosses_slain,
            "world_bosses_slain": self.world_bosses_slain,
            "roulette_balance": self.roulette_balance,
            "roulette_spins_floor": self.roulette_spins_floor,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "Player":
        p = cls.__new__(cls)
        p.name = str(data.get("name", "Wędrowiec"))
        p.level = int(data.get("level", 1))
        p.xp = int(data.get("xp", 0))
        p.gold = int(data.get("gold", 100))
        p.skill_points = int(data.get("skill_points", 0))
        p.base_max_hp = int(data.get("base_max_hp", 110))
        p.base_atk = int(data.get("base_atk", 10))
        p.base_def = int(data.get("base_def", 4))
        p.base_crit = float(data.get("base_crit", 0.08))
        p.base_dodge = float(data.get("base_dodge", 0.04))
        p.hp_points = int(data.get("hp_points", 0))
        p.atk_points = int(data.get("atk_points", 0))
        p.def_points = int(data.get("def_points", 0))
        p.luck_points = int(data.get("luck_points", 0))

        raw_eq = data.get("equipped", {})
        p.equipped = {slot: None for slot in SLOTS}
        if isinstance(raw_eq, dict):
            for slot in SLOTS:
                val = raw_eq.get(slot)
                if val in ITEMS:
                    p.equipped[slot] = val

        raw_inv = data.get("inventory", [])
        p.inventory = []
        if isinstance(raw_inv, list):
            for item_d in raw_inv:
                if isinstance(item_d, dict) and item_d.get("item_id") in ITEMS:
                    p.inventory.append(InventoryEntry.from_dict(item_d))

        raw_st = data.get("status_effects", {})
        p.status_effects = {}
        if isinstance(raw_st, dict):
            for k, v in raw_st.items():
                if isinstance(v, dict):
                    p.status_effects[k] = StatusEffect.from_dict(v)

        p.floor = int(data.get("floor", 1))
        p.rooms_cleared_total = int(data.get("rooms_cleared_total", 0))
        p.enemies_slain = int(data.get("enemies_slain", 0))
        p.bosses_slain = int(data.get("bosses_slain", 0))
        p.world_bosses_slain = int(data.get("world_bosses_slain", 0))
        p.roulette_balance = int(data.get("roulette_balance", 0))
        p.roulette_spins_floor = int(data.get("roulette_spins_floor", 0))
        p.special_cooldown = 0
        p.cleave_cooldown = 0
        p.hp = int(data.get("hp", p.max_hp))
        p.clamp_hp()
        return p


class EnemyInstance:
    """Live combat instance of an enemy or boss."""

    def __init__(self, definition: EnemyDef, floor: int) -> None:
        self.definition = definition
        self.id = definition.id
        self.name = definition.name
        self.art_key = definition.art_key
        self.is_boss = definition.is_boss
        self.is_world_boss = definition.is_world_boss
        self.resistances = set(definition.resistances)

        scale = max(0, floor - definition.min_floor)
        hp_mult = 1.0 + scale * (0.16 if definition.is_boss else 0.14)
        atk_mult = 1.0 + scale * 0.12
        def_add = scale

        self.max_hp = int(round(definition.base_hp * hp_mult))
        self.hp = self.max_hp
        self.attack = int(round(definition.base_atk * atk_mult))
        self.defense = definition.base_def + def_add
        self.xp_reward = int(round(definition.xp * (1.0 + scale * 0.15)))
        self.gold_min = int(round(definition.gold_min * (1.0 + scale * 0.15)))
        self.gold_max = int(round(definition.gold_max * (1.0 + scale * 0.15)))
        self.status_effects: Dict[str, StatusEffect] = {}

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    def apply_status(self, effect_name: str, turns: int) -> Tuple[bool, str]:
        pl = STATUS_NAMES_PL.get(effect_name, effect_name)
        if effect_name in self.resistances:
            return False, f"{self.name} jest odporny na {pl}!"
        self.status_effects[effect_name] = StatusEffect(effect_name, turns)
        return True, f"{self.name} otrzymuje {pl} ({turns} t.)!"

    def tick_status_effects(self, floor: int) -> Tuple[List[str], bool]:
        """Process enemy status effects. Returns (logs, skip_turn)."""
        logs: List[str] = []
        skip_turn = False
        to_remove: List[str] = []

        for name, eff in list(self.status_effects.items()):
            if name == "bleed":
                dmg = 5 + floor * 2
                self.hp = max(0, self.hp - dmg)
                logs.append(f"{self.name} krwawi za {dmg} dmg!")
            elif name == "poison":
                dmg = 4 + floor * 2
                self.hp = max(0, self.hp - dmg)
                logs.append(f"{self.name} cierpi od trucizny (-{dmg} HP)!")
            elif name == "burn":
                dmg = 7 + floor * 2
                self.hp = max(0, self.hp - dmg)
                logs.append(f"{self.name} płonie za {dmg} dmg!")
            elif name == "freeze":
                skip_turn = True
                logs.append(f"{self.name} jest zamrożony i traci turę!")
            elif name == "fear":
                skip_turn = True
                logs.append(f"{self.name} kuli się ze strachu!")

            eff.turns -= 1
            if eff.turns <= 0:
                to_remove.append(name)

        for name in to_remove:
            del self.status_effects[name]

        return logs, skip_turn

    def roll_loot(self, rng: Optional[random.Random] = None) -> Optional[str]:
        r = rng or random
        if not self.definition.loot_table:
            return None
        if r.random() > self.definition.loot_chance:
            return None
        total = sum(self.definition.loot_table.values())
        pick = r.randint(1, total)
        acc = 0
        for item_id, weight in self.definition.loot_table.items():
            acc += weight
            if pick <= acc:
                return item_id
        return None


def compare_equipment(
    player: Player, candidate: ItemDef
) -> Tuple[Optional[ItemDef], List[Tuple[str, str, int]]]:
    """Compare a candidate equipment item against what the player currently wears on that slot.

    Returns (current_item_or_None, diffs) where each diff is (stat_label, delta_str, sentiment):
      sentiment > 0: upgrade (green)
      sentiment < 0: downgrade (red)
      sentiment == 0: unchanged
    """
    if candidate.category != "equipment" or not candidate.slot:
        return None, []
    cur_id = player.equipped.get(candidate.slot)
    current = ITEMS.get(cur_id) if cur_id else None

    def _diff_int(label: str, new_v: int, old_v: int, invert: bool = False) -> Optional[Tuple[str, str, int]]:
        if new_v == 0 and old_v == 0:
            return None
        d = new_v - old_v
        if d == 0:
            return (label, "0", 0)
        sign = "+" if d > 0 else ""
        sentiment = (-d) if invert else d
        return (label, f"{sign}{d}", 1 if sentiment > 0 else -1)

    def _diff_pct(label: str, new_v: float, old_v: float, invert: bool = False) -> Optional[Tuple[str, str, int]]:
        nv = int(round(new_v * 100))
        ov = int(round(old_v * 100))
        if nv == 0 and ov == 0:
            return None
        d = nv - ov
        if d == 0:
            return (label, "0%", 0)
        sign = "+" if d > 0 else ""
        sentiment = (-d) if invert else d
        return (label, f"{sign}{d}%", 1 if sentiment > 0 else -1)

    old_atk = current.atk if current else 0
    old_def = current.def_ if current else 0
    old_hp = current.hp if current else 0
    old_crit = current.crit if current else 0.0
    old_dodge = current.dodge if current else 0.0
    old_ls = current.lifesteal if current else 0.0
    old_xp = current.xp_bonus if current else 0.0
    old_gold = current.gold_bonus if current else 0.0
    old_pen = current.dmg_penalty if current else 0.0

    raw = [
        _diff_int("ATK", candidate.atk, old_atk),
        _diff_int("DEF", candidate.def_, old_def),
        _diff_int("HP", candidate.hp, old_hp),
        _diff_pct("Kryt", candidate.crit, old_crit),
        _diff_pct("Unik", candidate.dodge, old_dodge),
        _diff_pct("Kradz.", candidate.lifesteal, old_ls),
        _diff_pct("XP", candidate.xp_bonus, old_xp),
        _diff_pct("Gold", candidate.gold_bonus, old_gold),
        _diff_pct("Kara", candidate.dmg_penalty, old_pen, invert=True),
    ]
    return current, [x for x in raw if x is not None]


def spawn_enemies_for_floor(floor: int, count: int, rng: Optional[random.Random] = None) -> List[EnemyInstance]:
    r = rng or random
    eligible = [e for e in ENEMIES.values() if e.min_floor <= floor]
    if not eligible:
        eligible = list(ENEMIES.values())
    # Prefer enemies closer to the current floor for good progression
    weights = [max(1, 5 - max(0, floor - e.min_floor)) for e in eligible]
    chosen = r.choices(eligible, weights=weights, k=count)
    return [EnemyInstance(e, floor) for e in chosen]
