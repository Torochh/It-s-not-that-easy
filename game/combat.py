"""Turn-based tactical combat engine with Enemy Intents, Class Skills & Multi-Enemy packs."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from game.data import (
    BOSS_TIERS,
    FLOOR_MUTATORS,
    ITEMS,
    MYTHIC_DROP_IDS,
    STATUS_NAMES_PL,
    WORLD_BOSSES,
    FloorMutatorDef,
)
from game.models import EnemyInstance, Player, StatusEffect, spawn_enemies_for_floor


@dataclass
class CombatRewards:
    xp: int = 0
    gold: int = 0
    items: List[str] = field(default_factory=list)
    mythic_items: List[str] = field(default_factory=list)
    leveled_to: List[int] = field(default_factory=list)
    defeated_enemy_ids: List[str] = field(default_factory=list)
    initial_enemy_count: int = 1


class CombatSession:
    """Self-contained turn-based battle between the player and 1..3 enemies."""

    def __init__(
        self,
        player: Player,
        enemies: List[EnemyInstance],
        is_boss_fight: bool = False,
        is_world_boss: bool = False,
        mutator: Optional[FloorMutatorDef] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.player = player
        self.enemies: List[EnemyInstance] = enemies
        self._label_duplicate_enemies()
        self.is_boss_fight = is_boss_fight or any(e.is_boss for e in enemies)
        self.is_world_boss = is_world_boss or any(e.is_world_boss for e in enemies)
        self.mutator = mutator or FLOOR_MUTATORS["calm"]
        self.rng = rng or random.Random()

        self.selected_enemy: int = 0
        self.player_defending: bool = False
        self.state: str = "ongoing"  # ongoing, victory, defeat, fled
        self.turn_number: int = 1
        self.rewards = CombatRewards(initial_enemy_count=len(enemies))
        self.log: List[str] = []

        # Per-enemy intent map: id(enemy) -> (kind, display_label)
        self.intents: Dict[int, Tuple[str, str]] = {}
        self._guarding_enemies: set[int] = set()
        self._roll_all_intents()

        if self.is_world_boss:
            self.add_log(f"!!! EVENT: WORLD BOSS — {enemies[0].name} blokuje drogę !!!")
        elif self.is_boss_fight:
            names = ", ".join(e.name for e in enemies)
            self.add_log(f"=== WALKA Z BOSSEM: {names}! ===")
        else:
            names = ", ".join(e.name for e in enemies)
            self.add_log(f"Rozpoczyna się walka z: {names}!")

    def _label_duplicate_enemies(self) -> None:
        counts: Dict[str, int] = {}
        for e in self.enemies:
            counts[e.name] = counts.get(e.name, 0) + 1
        seen: Dict[str, int] = {}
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

    # ---------- Enemy Intents (Slay the Spire style) ----------

    def _estimate_enemy_dmg(self, enemy: EnemyInstance, mult: float = 1.0) -> int:
        raw = enemy.attack * mult * self.mutator.dmg_mult * (1.0 + self.player.dmg_penalty)
        mitigated = raw - self.player.defense * 0.60
        return max(1, int(round(mitigated)))

    def _roll_intent_for(self, enemy: EnemyInstance) -> Tuple[str, str]:
        r = self.rng.random()
        if enemy.is_boss and r < 0.14:
            return ("enrage", "Wzmocnienie (+ATK!)")
        if r < 0.28:
            est = self._estimate_enemy_dmg(enemy, 1.50)
            return ("heavy", f"CIĘŻKI CIOS (~{est}!)")
        if enemy.definition.status_attack and r < 0.48:
            eff_pl = STATUS_NAMES_PL.get(enemy.definition.status_attack[0], enemy.definition.status_attack[0])
            return ("status", f"Klątwa: {eff_pl}")
        if r < 0.58:
            return ("guard", "Garda (+DEF)")
        est = self._estimate_enemy_dmg(enemy, 1.0)
        return ("attack", f"Atak (~{est})")

    def _roll_all_intents(self) -> None:
        self._guarding_enemies.clear()
        for en in self.enemies:
            if en.is_alive:
                intent = self._roll_intent_for(en)
                self.intents[id(en)] = intent
                if intent[0] == "guard":
                    self._guarding_enemies.add(id(en))

    def get_intent_label(self, enemy: EnemyInstance) -> Tuple[str, str]:
        return self.intents.get(id(enemy), ("attack", f"Atak (~{self._estimate_enemy_dmg(enemy)})"))

    # ---------- Damage Calculation ----------

    def _calc_damage(
        self,
        atk: int,
        defense: int,
        crit_chance: float = 0.0,
        armor_pen: float = 0.0,
        multiplier: float = 1.0,
        guaranteed_crit: bool = False,
    ) -> Tuple[int, bool]:
        eff_def = int(defense * (1.0 - armor_pen))
        variance = self.rng.uniform(0.90, 1.12)
        raw = atk * multiplier * self.mutator.dmg_mult * variance
        mitigated = raw - eff_def * 0.60
        is_crit = guaranteed_crit or (self.rng.random() < crit_chance)
        if is_crit:
            mitigated *= 1.65
        dmg = max(1, int(round(mitigated)))
        return dmg, is_crit

    def _effective_enemy_def(self, enemy: EnemyInstance) -> int:
        if id(enemy) in self._guarding_enemies:
            return int(round(enemy.defense * 1.65)) + 3
        return enemy.defense

    def _handle_enemy_defeat(self, enemy: EnemyInstance) -> None:
        self.player.enemies_slain += 1
        self.rewards.defeated_enemy_ids.append(enemy.id)
        if enemy.is_world_boss:
            self.player.world_bosses_slain += 1
            self.player.bosses_slain += 1
        elif enemy.is_boss:
            self.player.bosses_slain += 1

        raw_gold = int(round(self.rng.randint(enemy.gold_min, enemy.gold_max) * self.mutator.gold_mult))
        raw_xp = int(round(enemy.xp_reward * self.mutator.xp_mult))
        gained_gold = self.player.gain_gold(raw_gold)
        gained_xp, leveled = self.player.gain_xp(raw_xp)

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

        gear_id = enemy.roll_gear_drop(player_class=self.player.hero_class, rng=self.rng)
        if gear_id and gear_id in ITEMS:
            self.player.add_item(gear_id, 1)
            self.rewards.items.append(gear_id)
            cls_tag = ""
            if ITEMS[gear_id].allowed_class:
                cls_tag = f" [Klasa]"
            self.add_log(f"Zdobyto sprzęt: {ITEMS[gear_id].name}{cls_tag}!")

        if enemy.is_boss and MYTHIC_DROP_IDS:
            mythic_chance = 0.38 if enemy.is_world_boss else 0.18
            if self.rng.random() < mythic_chance:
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

    def _apply_weapon_procs(self, target: EnemyInstance, dmg: int, bonus_lifesteal: float = 0.0) -> None:
        weapon = self.player.weapon_item
        ls = self.player.lifesteal + bonus_lifesteal
        if ls > 0 and dmg > 0:
            heal_amt = max(1, int(round(dmg * ls)))
            actual = self.player.heal(heal_amt)
            if actual > 0:
                self.add_log(f"Kradzież życia: +{actual} HP.")
        if weapon and weapon.status_effect and target.is_alive:
            eff_name, chance, turns = weapon.status_effect
            if self.player.hero_class == "rogue":
                chance = min(0.95, chance + 0.15)
            if self.rng.random() < chance:
                _, msg = target.apply_status(eff_name, turns)
                self.add_log(msg)

    # ---------- Player Actions ----------

    def _begin_player_turn_checks(self) -> bool:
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

    def _consume_momentum(self) -> Tuple[float, bool]:
        """If Momentum is at 100%, consume it for +35% dmg and guaranteed CRIT!"""
        if self.player.momentum >= 100:
            self.player.momentum = 0
            self.add_log(">>> PEŁNY ZAPAŁ (100%)! +35% obrażeń i gwarantowany KRYTYK! <<<")
            return 1.35, True
        return 1.0, False

    def _gain_momentum(self, amount: int) -> None:
        before = self.player.momentum
        self.player.momentum = min(100, self.player.momentum + amount)
        if before < 100 <= self.player.momentum:
            self.add_log("ZAPAŁ 100%! Następny atak będzie wzmocnionym KRYTYKIEM!")

    def _cd(self, base_turns_plus_one: int) -> int:
        # base_turns_plus_one includes the -1 tick at end of same turn
        return max(2, base_turns_plus_one - self.player.cooldown_reduction)

    def _check_boss_phase2(self) -> None:
        """Bosses enrage below 45% HP: +20% ATK, guaranteed heavy intent, optional minion summon!"""
        for enemy in list(self.enemies):
            if not enemy.is_boss or not enemy.is_alive or enemy.phase2_triggered:
                continue
            if enemy.hp <= int(enemy.max_hp * 0.45):
                enemy.phase2_triggered = True
                bonus_atk = max(3, int(round(enemy.attack * 0.20)))
                enemy.attack += bonus_atk
                self.add_log(f"!!! FAZA 2: {enemy.name} wpada w SZAŁ (+{bonus_atk} ATK)! !!!")
                # Summon backup minion if fighting solo on floor >= 2
                if len(self.enemies) == 1 and self.player.floor >= 2 and self.rng.random() < 0.65:
                    minion = spawn_enemies_for_floor(
                        max(1, self.player.floor - 1), 1, difficulty=self.player.difficulty, rng=self.rng
                    )[0]
                    minion.max_hp = max(18, int(minion.max_hp * 0.55))
                    minion.hp = minion.max_hp
                    minion.attack = max(4, int(minion.attack * 0.75))
                    self.enemies.append(minion)
                    self.intents[id(minion)] = self._roll_intent_for(minion)
                    self.add_log(f"!!! {enemy.name} przyzywa posiłki: {minion.name}! !!!")

    def _finish_player_turn(self) -> None:
        if self.player.special_cooldown > 0:
            self.player.special_cooldown -= 1
        if self.player.cleave_cooldown > 0:
            self.player.cleave_cooldown -= 1
        if self.player.class_skill_cooldown > 0:
            self.player.class_skill_cooldown -= 1
        if self._cleanup_dead_enemies():
            return
        self._check_boss_phase2()
        self._enemy_phase()
        if self.state == "ongoing":
            self._roll_all_intents()
            self.turn_number += 1

    def player_attack(self) -> None:
        if self.state != "ongoing" or not self.enemies:
            return
        self.player_defending = False
        if self._begin_player_turn_checks():
            self._clamp_target()
            target = self.enemies[self.selected_enemy]
            mom_mult, mom_crit = self._consume_momentum()
            dmg, is_crit = self._calc_damage(
                self.player.attack,
                self._effective_enemy_def(target),
                crit_chance=self.player.crit_chance,
                multiplier=self.player.berserker_damage_mult * mom_mult,
                guaranteed_crit=mom_crit,
            )
            target.hp = max(0, target.hp - dmg)
            crit_txt = " [KRYTYK!]" if is_crit else ""
            self.add_log(f"Atakujesz {target.name} za {dmg} dmg!{crit_txt}")
            self._apply_weapon_procs(target, dmg)
            if not mom_crit:
                self._gain_momentum(35 if is_crit else 25)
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
            mom_mult, mom_crit = self._consume_momentum()
            dmg, is_crit = self._calc_damage(
                self.player.attack,
                self._effective_enemy_def(target),
                crit_chance=self.player.crit_chance + 0.12,
                armor_pen=0.50,
                multiplier=1.65 * self.player.berserker_damage_mult * mom_mult,
                guaranteed_crit=mom_crit,
            )
            target.hp = max(0, target.hp - dmg)
            crit_txt = " [KRYTYK!]" if is_crit else ""
            self.add_log(f"SILNY CIOS w {target.name} za {dmg} dmg!{crit_txt}")
            self._apply_weapon_procs(target, dmg)
            if not mom_crit:
                self._gain_momentum(30)
            self.player.special_cooldown = self._cd(4)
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
                "crusader_halberd",
                "butcher_maul",
                "bloodmoon_axe",
            )
            mom_mult, mom_crit = self._consume_momentum()
            mult = (1.15 if is_heavy else 0.82) * self.player.berserker_damage_mult * mom_mult
            pen = 0.25 if is_heavy else 0.10
            label = "ROZPŁATANIE" if is_heavy else "ZAMACH"
            self.add_log(f"Używasz: {label} (wszyscy {len(self.enemies)} wrogowie)!")
            for enemy in list(self.enemies):
                dmg, is_crit = self._calc_damage(
                    self.player.attack,
                    self._effective_enemy_def(enemy),
                    crit_chance=self.player.crit_chance + (0.05 if is_heavy else 0.0),
                    armor_pen=pen,
                    multiplier=mult,
                    guaranteed_crit=mom_crit,
                )
                enemy.hp = max(0, enemy.hp - dmg)
                crit_txt = " [KRYT!]" if is_crit else ""
                self.add_log(f" -> {enemy.name} otrzymuje {dmg} dmg!{crit_txt}")
                self._apply_weapon_procs(enemy, dmg)
            if not mom_crit:
                self._gain_momentum(25)
            self.player.cleave_cooldown = self._cd(3)
        if self.state == "ongoing":
            self._finish_player_turn()
        return True

    def player_class_skill(self) -> bool:
        """Execute the player's unique class ability."""
        if self.state != "ongoing" or not self.enemies:
            return False
        if self.player.class_skill_cooldown > 0:
            self.add_log(
                f"{self.player.class_def.skill_name} ładuje się jeszcze {self.player.class_skill_cooldown} t."
            )
            return False

        self.player_defending = False
        if self._begin_player_turn_checks():
            hc = self.player.hero_class
            self._clamp_target()
            target = self.enemies[self.selected_enemy]

            if hc == "knight":
                # Shield Bash: scales with ATK + DEF, applies Fear (stun) + grants def_up
                power = self.player.attack + int(self.player.defense * 1.4)
                dmg, is_crit = self._calc_damage(
                    power, self._effective_enemy_def(target), crit_chance=self.player.crit_chance, armor_pen=0.35
                )
                target.hp = max(0, target.hp - dmg)
                self.add_log(f"UDERZENIE TARCZĄ w {target.name} za {dmg} dmg!")
                if target.is_alive:
                    _, msg = target.apply_status("fear", 1)
                    self.add_log(msg)
                self.player.status_effects["def_up"] = StatusEffect("def_up", 2, 0.45)
                self.add_log("Zyskujesz Tarczę (+45% DEF na 2 t.)!")
                self.player.class_skill_cooldown = self._cd(4)

            elif hc == "rogue":
                # Backstab: guaranteed crit, +40% bonus if target has any status effect
                bonus_mult = 1.40 if target.status_effects else 1.05
                dmg, _ = self._calc_damage(
                    self.player.attack,
                    self._effective_enemy_def(target),
                    armor_pen=0.45,
                    multiplier=bonus_mult,
                    guaranteed_crit=True,
                )
                target.hp = max(0, target.hp - dmg)
                tag = " (BONUS ZA STATUS!)" if target.status_effects else ""
                self.add_log(f"CIOS W PLECY w {target.name} za {dmg} dmg! [KRYTYK!]{tag}")
                self._apply_weapon_procs(target, dmg)
                self.player.class_skill_cooldown = self._cd(4)

            elif hc == "berserker":
                # Blood Frenzy: AoE strike + 25% lifesteal
                self.add_log(f"KRWAWY SZAŁ! Uderzasz wszystkich ({len(self.enemies)}) wrogów!")
                mult = 1.30 * self.player.berserker_damage_mult
                for enemy in list(self.enemies):
                    dmg, is_crit = self._calc_damage(
                        self.player.attack,
                        self._effective_enemy_def(enemy),
                        crit_chance=self.player.crit_chance + 0.08,
                        armor_pen=0.30,
                        multiplier=mult,
                    )
                    enemy.hp = max(0, enemy.hp - dmg)
                    crit_txt = " [KRYT!]" if is_crit else ""
                    self.add_log(f" -> {enemy.name} otrzymuje {dmg} dmg!{crit_txt}")
                    self._apply_weapon_procs(enemy, dmg, bonus_lifesteal=0.25)
                self.player.class_skill_cooldown = self._cd(5)

            else:
                # Alchemist: Acid Vial — AoE damage + Poison + Burn to ALL enemies
                self.add_log(f"KWASOWA FIOLKA! Obszarowy wybuch na {len(self.enemies)} wrogów!")
                for enemy in list(self.enemies):
                    dmg, _ = self._calc_damage(
                        self.player.attack,
                        enemy.defense,
                        armor_pen=0.60,
                        multiplier=0.85,
                    )
                    enemy.hp = max(0, enemy.hp - dmg)
                    self.add_log(f" -> {enemy.name} otrzymuje {dmg} dmg od kwasu!")
                    if enemy.is_alive:
                        _, m1 = enemy.apply_status("poison", 3)
                        self.add_log(m1)
                        _, m2 = enemy.apply_status("burn", 2)
                        self.add_log(m2)
                self.player.class_skill_cooldown = self._cd(4)

        if self.state == "ongoing":
            self._finish_player_turn()
        return True

    def player_defend(self) -> None:
        if self.state != "ongoing":
            return
        self.player_defending = True
        if self._begin_player_turn_checks():
            healed = self.player.heal(max(3, int(self.player.max_hp * 0.04)))
            if self.player.special_cooldown > 0:
                self.player.special_cooldown = max(0, self.player.special_cooldown - 1)
            if self.player.cleave_cooldown > 0:
                self.player.cleave_cooldown = max(0, self.player.cleave_cooldown - 1)
            if self.player.class_skill_cooldown > 0:
                self.player.class_skill_cooldown = max(0, self.player.class_skill_cooldown - 1)
            self._gain_momentum(20)
            extra = " + Kontratak Tarczą!" if self.player.hero_class == "knight" else ""
            self.add_log(f"Przyjmujesz postawę obronną (-50% dmg, +{healed} HP, +20% Zapału).{extra}")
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
        chance = min(0.88, 0.55 + self.player.dodge_chance + self.mutator.dodge_bonus)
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

            intent_kind, _ = self.get_intent_label(enemy)

            if intent_kind == "guard":
                self.add_log(f"{enemy.name} utrzymuje gardę obronną.")
                continue

            if intent_kind == "enrage":
                bonus = max(2, int(round(enemy.attack * 0.15)))
                enemy.attack += bonus
                self.add_log(f"{enemy.name} wpada w furię! (+{bonus} ATK na stałe!)")
                continue

            # Dodge check
            total_dodge = min(0.65, self.player.dodge_chance + self.mutator.dodge_bonus)
            if self.rng.random() < total_dodge:
                self.add_log(f"Unikasz ciosu {enemy.name}!")
                continue

            mult = 1.0 + self.player.dmg_penalty
            if intent_kind == "heavy":
                mult *= 1.50
            elif intent_kind == "status":
                mult *= 0.75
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
            heavy_txt = " (CIĘŻKI CIOS!)" if intent_kind == "heavy" else ""
            self.add_log(f"{enemy.name} zadaje Ci {dmg} dmg!{heavy_txt}{crit_txt}")

            # Knight passive: Shield Counterattack when defending!
            if self.player_defending and self.player.hero_class == "knight" and self.player.is_alive and enemy.is_alive:
                counter_power = int(round((self.player.attack + self.player.defense) * 0.60))
                cdmg, _ = self._calc_damage(counter_power, enemy.defense, armor_pen=0.25)
                enemy.hp = max(0, enemy.hp - cdmg)
                self.add_log(f"KONTRATAK TARCZĄ! {enemy.name} otrzymuje {cdmg} dmg!")

            # Enemy status proc
            if enemy.definition.status_attack and self.player.is_alive:
                eff_name, chance, turns = enemy.definition.status_attack
                if intent_kind == "status":
                    chance = min(0.95, chance * 2.2)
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
    mutator: Optional[FloorMutatorDef] = None,
    rng: Optional[random.Random] = None,
) -> CombatSession:
    """Factory that builds an encounter appropriate to room type, floor, and difficulty."""
    r = rng or random.Random()
    diff = player.difficulty
    if room_type == "world_boss":
        wb_def = r.choice(WORLD_BOSSES)
        wb = EnemyInstance(wb_def, max(player.floor, 2), difficulty=diff)
        return CombatSession(player, [wb], is_boss_fight=True, is_world_boss=True, mutator=mutator, rng=r)

    if room_type == "boss":
        max_tier = max(BOSS_TIERS.keys())
        tier = min(max_tier, max(1, player.floor))
        boss_def = r.choice(BOSS_TIERS[tier])
        boss = EnemyInstance(boss_def, player.floor, difficulty=diff)
        roster: List[EnemyInstance] = [boss]
        if player.floor >= 3:
            minion = spawn_enemies_for_floor(max(1, player.floor - 1), 1, difficulty=diff, rng=r)[0]
            minion.max_hp = max(22, int(minion.max_hp * 0.70))
            minion.hp = minion.max_hp
            minion.attack = max(5, int(minion.attack * 0.80))
            roster.append(minion)
        return CombatSession(player, roster, is_boss_fight=True, mutator=mutator, rng=r)

    if player.floor == 1:
        count = r.choices([1, 2, 3], weights=[20, 60, 20], k=1)[0]
    elif player.floor <= 3:
        count = r.choices([2, 3], weights=[50, 50], k=1)[0]
    else:
        count = r.choices([2, 3], weights=[30, 70], k=1)[0]

    enemies = spawn_enemies_for_floor(player.floor, count, difficulty=diff, rng=r)
    if count == 3:
        for en in enemies:
            en.max_hp = max(16, int(en.max_hp * 0.90))
            en.hp = en.max_hp
            en.attack = max(4, int(en.attack * 0.95))
    return CombatSession(player, enemies, is_boss_fight=False, mutator=mutator, rng=r)
