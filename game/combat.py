"""Turn-based tactical combat engine."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from game.data import BOSS_TIERS, ITEMS, MYTHIC_DROP_IDS, WORLD_BOSSES
from game.models import EnemyInstance, Player, spawn_enemies_for_floor


@dataclass
class CombatRewards:
    xp: int = 0
    gold: int = 0
    items: List[str] = field(default_factory=list)
    mythic_items: List[str] = field(default_factory=list)
    leveled_to: List[int] = field(default_factory=list)


class CombatSession:
    """Self-contained turn-based battle between the player and 1..3 enemies."""

    def __init__(
        self,
        player: Player,
        enemies: List[EnemyInstance],
        is_boss_fight: bool = False,
        is_world_boss: bool = False,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.player = player
        self.enemies: List[EnemyInstance] = enemies
        self._label_duplicate_enemies()
        self.is_boss_fight = is_boss_fight or any(e.is_boss for e in enemies)
        self.is_world_boss = is_world_boss or any(e.is_world_boss for e in enemies)
        self.rng = rng or random.Random()

        self.selected_enemy: int = 0
        self.player_defending: bool = False
        self.state: str = "ongoing"  # ongoing, victory, defeat, fled
        self.turn_number: int = 1
        self.rewards = CombatRewards()
        self.log: List[str] = []

        if self.is_world_boss:
            self.add_log(f"!!! EVENT: WORLD BOSS — {enemies[0].name} blokuje drogę !!!")
        elif self.is_boss_fight:
            self.add_log(f"=== WALKA Z BOSSEM: {enemies[0].name}! ===")
        else:
            names = ", ".join(e.name for e in enemies)
            self.add_log(f"Rozpoczyna się walka z: {names}!")

    def _label_duplicate_enemies(self) -> None:
        counts: dict[str, int] = {}
        for e in self.enemies:
            counts[e.name] = counts.get(e.name, 0) + 1
        seen: dict[str, int] = {}
        for e in self.enemies:
            if counts[e.name] > 1:
                idx = seen.get(e.name, 0) + 1
                seen[e.name] = idx
                e.name = f"{e.name} #{idx}"

    def add_log(self, msg: str) -> None:
        self.log.append(msg)
        if len(self.log) > 60:
            self.log = self.log[-60:]

    def _clamp_target(self) -> None:
        if not self.enemies:
            self.selected_enemy = 0
        else:
            self.selected_enemy = max(0, min(self.selected_enemy, len(self.enemies) - 1))

    def cycle_target(self, delta: int) -> None:
        if self.enemies:
            self.selected_enemy = (self.selected_enemy + delta) % len(self.enemies)

    # ---------- Damage Calculation ----------

    def _calc_damage(
        self,
        atk: int,
        defense: int,
        crit_chance: float = 0.0,
        armor_pen: float = 0.0,
        multiplier: float = 1.0,
    ) -> Tuple[int, bool]:
        eff_def = int(defense * (1.0 - armor_pen))
        variance = self.rng.uniform(0.90, 1.12)
        raw = atk * multiplier * variance
        mitigated = raw - eff_def * 0.60
        is_crit = self.rng.random() < crit_chance
        if is_crit:
            mitigated *= 1.65
        dmg = max(1, int(round(mitigated)))
        return dmg, is_crit

    def _handle_enemy_defeat(self, enemy: EnemyInstance) -> None:
        self.player.enemies_slain += 1
        if enemy.is_world_boss:
            self.player.world_bosses_slain += 1
            self.player.bosses_slain += 1
        elif enemy.is_boss:
            self.player.bosses_slain += 1

        raw_gold = self.rng.randint(enemy.gold_min, enemy.gold_max)
        gained_gold = self.player.gain_gold(raw_gold)
        gained_xp, leveled = self.player.gain_xp(enemy.xp_reward)

        self.rewards.gold += gained_gold
        self.rewards.xp += gained_xp
        self.rewards.leveled_to.extend(leveled)

        self.add_log(f"Pokonano {enemy.name}! (+{gained_xp} XP, +{gained_gold} Złota)")
        for lvl in leveled:
            self.add_log(f"*** AWANS NA POZIOM {lvl}! (+2 pkt umiejętności) ***")

        loot_id = enemy.roll_loot(self.rng)
        if loot_id and loot_id in ITEMS:
            self.player.add_item(loot_id, 1)
            self.rewards.items.append(loot_id)
            self.add_log(f"Łup: {ITEMS[loot_id].name}!")

        # Mythic rare drop roll for bosses (from dc_bot RARE_DROPS)
        if enemy.is_boss and MYTHIC_DROP_IDS:
            mythic_chance = 0.35 if enemy.is_world_boss else 0.18
            if self.rng.random() < mythic_chance:
                # Prefer a mythic the player doesn't already own/equip
                owned = {e.item_id for e in self.player.inventory} | set(self.player.equipped.values())
                candidates = [m for m in MYTHIC_DROP_IDS if m not in owned] or MYTHIC_DROP_IDS
                drop_id = self.rng.choice(candidates)
                self.player.add_item(drop_id, 1)
                self.rewards.mythic_items.append(drop_id)
                self.add_log(f"*** MITYCZNY DROP: {ITEMS[drop_id].name}! ***")

    def _cleanup_dead_enemies(self) -> bool:
        alive: List[EnemyInstance] = []
        for enemy in self.enemies:
            if enemy.is_alive:
                alive.append(enemy)
            else:
                self._handle_enemy_defeat(enemy)
        self.enemies = alive
        self._clamp_target()
        if not self.enemies:
            self.state = "victory"
            self.player.clear_combat_debuffs()
            self.add_log("ZWYCIĘSTWO! Wszyscy wrogowie pokonani!")
            return True
        return False

    def _apply_weapon_procs(self, target: EnemyInstance, dmg: int) -> None:
        weapon = self.player.weapon_item
        if self.player.lifesteal > 0 and dmg > 0:
            heal_amt = max(1, int(round(dmg * self.player.lifesteal)))
            actual = self.player.heal(heal_amt)
            if actual > 0:
                self.add_log(f"Kradzież życia: +{actual} HP.")
        if weapon and weapon.status_effect and target.is_alive:
            eff_name, chance, turns = weapon.status_effect
            if self.rng.random() < chance:
                _, msg = target.apply_status(eff_name, turns)
                self.add_log(msg)

    # ---------- Player Actions ----------

    def _begin_player_turn_checks(self) -> bool:
        """Tick player status effects before acting. Returns True if player can act."""
        logs, stunned = self.player.tick_status_effects()
        for line in logs:
            self.add_log(line)
        if not self.player.is_alive:
            self.state = "defeat"
            self.add_log("Zginąłeś od efektów statusowych...")
            return False
        if stunned:
            return False
        return True

    def _finish_player_turn(self) -> None:
        if self.player.special_cooldown > 0:
            self.player.special_cooldown -= 1
        if self.player.cleave_cooldown > 0:
            self.player.cleave_cooldown -= 1
        if self._cleanup_dead_enemies():
            return
        self._enemy_phase()
        self.turn_number += 1

    def player_attack(self) -> None:
        if self.state != "ongoing" or not self.enemies:
            return
        self.player_defending = False
        if self._begin_player_turn_checks():
            self._clamp_target()
            target = self.enemies[self.selected_enemy]
            dmg, is_crit = self._calc_damage(
                self.player.attack, target.defense, crit_chance=self.player.crit_chance
            )
            target.hp = max(0, target.hp - dmg)
            crit_txt = " [KRYTYK!]" if is_crit else ""
            self.add_log(f"Atakujesz {target.name} za {dmg} dmg!{crit_txt}")
            self._apply_weapon_procs(target, dmg)
        if self.state == "ongoing":
            self._finish_player_turn()

    def player_special(self) -> bool:
        """Single-target heavy strike ignoring 50% enemy defense."""
        if self.state != "ongoing" or not self.enemies:
            return False
        if self.player.special_cooldown > 0:
            self.add_log(f"Silny Cios ładuje się jeszcze {self.player.special_cooldown} t.")
            return False

        self.player_defending = False
        if self._begin_player_turn_checks():
            self._clamp_target()
            target = self.enemies[self.selected_enemy]
            dmg, is_crit = self._calc_damage(
                self.player.attack,
                target.defense,
                crit_chance=self.player.crit_chance + 0.12,
                armor_pen=0.50,
                multiplier=1.65,
            )
            target.hp = max(0, target.hp - dmg)
            crit_txt = " [KRYTYK!]" if is_crit else ""
            self.add_log(f"SILNY CIOS w {target.name} za {dmg} dmg!{crit_txt}")
            self._apply_weapon_procs(target, dmg)
            self.player.special_cooldown = 4  # decremented at end of turn -> 3 turns wait
        if self.state == "ongoing":
            self._finish_player_turn()
        return True

    def player_cleave(self) -> bool:
        """Area-of-effect sweep hitting ALL living enemies at once."""
        if self.state != "ongoing" or not self.enemies:
            return False
        if self.player.cleave_cooldown > 0:
            self.add_log(f"Zamach ładuje się jeszcze {self.player.cleave_cooldown} t.")
            return False

        self.player_defending = False
        if self._begin_player_turn_checks():
            weapon = self.player.weapon_item
            is_heavy = weapon is not None and weapon.id in (
                "bleeding_axe",
                "war_axe",
                "greatsword",
                "dragon_scythe",
                "cyclops_club",
            )
            mult = 1.15 if is_heavy else 0.82
            pen = 0.25 if is_heavy else 0.10
            label = "ROZPŁATANIE" if is_heavy else "ZAMACH"
            self.add_log(f"Używasz: {label} (atak na wszystkich {len(self.enemies)} wrogów)!")
            for enemy in list(self.enemies):
                dmg, is_crit = self._calc_damage(
                    self.player.attack,
                    enemy.defense,
                    crit_chance=self.player.crit_chance + (0.05 if is_heavy else 0.0),
                    armor_pen=pen,
                    multiplier=mult,
                )
                enemy.hp = max(0, enemy.hp - dmg)
                crit_txt = " [KRYT!]" if is_crit else ""
                self.add_log(f" -> {enemy.name} otrzymuje {dmg} dmg!{crit_txt}")
                self._apply_weapon_procs(enemy, dmg)
            self.player.cleave_cooldown = 3  # decremented at end of turn -> 2 turns wait
        if self.state == "ongoing":
            self._finish_player_turn()
        return True

    def player_defend(self) -> None:
        if self.state != "ongoing":
            return
        self.player_defending = True
        if self._begin_player_turn_checks():
            healed = self.player.heal(max(4, int(self.player.max_hp * 0.06)))
            if self.player.special_cooldown > 0:
                self.player.special_cooldown = max(0, self.player.special_cooldown - 1)
            if self.player.cleave_cooldown > 0:
                self.player.cleave_cooldown = max(0, self.player.cleave_cooldown - 1)
            self.add_log(f"Przyjmujesz postawę obronną (-50% dmg, +{healed} HP skupienia).")
        if self.state == "ongoing":
            self._finish_player_turn()

    def player_use_item(self, inv_index: int) -> bool:
        if self.state != "ongoing":
            return False
        self.player_defending = False
        ok, msg = self.player.use_consumable(inv_index)
        if not ok:
            self.add_log(msg)
            return False
        self.add_log(msg)
        # Using an item still ticks DoTs lightly and lets enemies respond
        if self.state == "ongoing":
            self._finish_player_turn()
        return True

    def player_flee(self) -> None:
        if self.state != "ongoing":
            return
        if self.is_boss_fight:
            self.add_log("Nie można uciec przed Bossem!")
            return
        self.player_defending = False
        if not self._begin_player_turn_checks():
            if self.state == "ongoing":
                self._finish_player_turn()
            return
        chance = min(0.88, 0.55 + self.player.dodge_chance)
        if self.rng.random() < chance:
            self.state = "fled"
            self.player.clear_combat_debuffs()
            self.add_log("Udało Ci się uciec z walki!")
            return
        self.add_log("Ucieczka nieudana! Wrogowie atakują!")
        self._finish_player_turn()

    # ---------- Enemy Phase ----------

    def _enemy_phase(self) -> None:
        for enemy in list(self.enemies):
            if not enemy.is_alive:
                continue
            logs, skip_turn = enemy.tick_status_effects(self.player.floor)
            for line in logs:
                self.add_log(line)
            if not enemy.is_alive:
                continue
            if skip_turn:
                continue

            # Dodge check
            if self.rng.random() < self.player.dodge_chance:
                self.add_log(f"Unikasz ciosu {enemy.name}!")
                continue

            # Damage calculation with player defense, defending stance, and cursed dmg_penalty
            mult = 1.0 + self.player.dmg_penalty
            if self.player_defending:
                mult *= 0.50
            dmg, is_crit = self._calc_damage(
                enemy.attack,
                self.player.defense,
                crit_chance=0.06 if not enemy.is_boss else 0.12,
                multiplier=mult,
            )
            self.player.hp = max(0, self.player.hp - dmg)
            crit_txt = " [KRYT!]" if is_crit else ""
            self.add_log(f"{enemy.name} zadaje Ci {dmg} dmg!{crit_txt}")

            # Enemy status proc
            if enemy.definition.status_attack and self.player.is_alive:
                eff_name, chance, turns = enemy.definition.status_attack
                if self.player_defending:
                    chance *= 0.5
                if self.rng.random() < chance:
                    self.add_log(self.player.apply_status(eff_name, turns))

            if not self.player.is_alive:
                self.state = "defeat"
                self.add_log("Padłeś w boju...")
                return

        self.player_defending = False
        self._cleanup_dead_enemies()


def create_room_combat(
    player: Player,
    room_type: str,
    rng: Optional[random.Random] = None,
) -> CombatSession:
    """Factory that builds an encounter appropriate to room type and floor."""
    r = rng or random.Random()
    if room_type == "world_boss":
        wb_def = r.choice(WORLD_BOSSES)
        wb = EnemyInstance(wb_def, max(player.floor, 2))
        return CombatSession(player, [wb], is_boss_fight=True, is_world_boss=True, rng=r)

    if room_type == "boss":
        max_tier = max(BOSS_TIERS.keys())
        tier = min(max_tier, max(1, player.floor))
        boss_def = r.choice(BOSS_TIERS[tier])
        boss = EnemyInstance(boss_def, player.floor)
        roster: List[EnemyInstance] = [boss]
        # On floors >= 3, bosses bring a weaker minion escort so target priority matters!
        if player.floor >= 3:
            minion = spawn_enemies_for_floor(max(1, player.floor - 1), 1, rng=r)[0]
            minion.max_hp = max(20, int(minion.max_hp * 0.65))
            minion.hp = minion.max_hp
            minion.attack = max(4, int(minion.attack * 0.75))
            roster.append(minion)
        return CombatSession(player, roster, is_boss_fight=True, rng=r)

    # Regular enemy room: frequent multi-enemy packs (1-3 enemies right from floor 1)
    if player.floor == 1:
        count = r.choices([1, 2, 3], weights=[20, 60, 20], k=1)[0]
    elif player.floor <= 3:
        count = r.choices([2, 3], weights=[55, 45], k=1)[0]
    else:
        count = r.choices([2, 3], weights=[35, 65], k=1)[0]

    enemies = spawn_enemies_for_floor(player.floor, count, rng=r)
    # Slightly tune pack enemy HP & ATK for 3-enemy packs so multi-enemy fights stay fair & tactical
    if count == 3:
        for en in enemies:
            en.max_hp = max(14, int(en.max_hp * 0.78))
            en.hp = en.max_hp
            en.attack = max(3, int(en.attack * 0.85))
    elif count == 2:
        for en in enemies:
            en.max_hp = max(16, int(en.max_hp * 0.90))
            en.hp = en.max_hp
            en.attack = max(4, int(en.attack * 0.92))
    return CombatSession(player, enemies, is_boss_fight=False, rng=r)
