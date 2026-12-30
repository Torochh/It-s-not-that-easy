"""Automated test suite for It's Not That Easy (v2.0 Terminal RPG)."""

from __future__ import annotations

import os
import pty
import random
import select
import struct
import subprocess
import tempfile
import termios
import time
import unittest
from collections import deque
from pathlib import Path

import fcntl

from game.art import ITEM_GLYPHS, ITEM_ICONS, SPRITES
from game.combat import CombatSession, create_room_combat
from game.data import (
    ACHIEVEMENTS,
    BOSS_TIERS,
    CRAFTING_RECIPES,
    DIFFICULTIES,
    ENEMIES,
    HERO_CLASSES,
    ITEM_SETS,
    ITEMS,
    MYTHIC_DROP_IDS,
    RELICS,
    SLOTS,
    WORLD_BOSSES,
    get_all_enemy_defs,
)
from game.dungeon import DungeonFloor
from game.economy import (
    ROULETTE_MAX_SPINS_PER_FLOOR,
    SHOP_FILTERS,
    buy_item,
    consult_eight_ball,
    get_shop_catalog,
    open_treasure_room,
    resolve_mystery_event,
    roll_relic_choices,
    sell_item,
    sell_other_class_gear,
    spin_roulette,
)
from game.story import build_intro_cutscene, build_victory_cutscene, get_boss_intro, get_floor_cutscene
from game.models import EnemyInstance, Player, compare_equipment
from game.save import (
    evaluate_player_achievements,
    list_saves,
    load_codex,
    load_game,
    load_hall_of_fame,
    record_enemy_kills,
    record_hall_of_fame,
    save_game,
    unlock_achievement,
)


class TestDataIntegrity(unittest.TestCase):
    def test_all_recipes_reference_valid_items(self) -> None:
        for output_id, ingredients in CRAFTING_RECIPES.items():
            self.assertIn(output_id, ITEMS, f"Missing recipe output: {output_id}")
            self.assertTrue(ingredients, f"Empty recipe: {output_id}")
            for ing_id, qty in ingredients.items():
                self.assertIn(ing_id, ITEMS, f"Missing ingredient {ing_id} in {output_id}")
                self.assertGreater(qty, 0)

    def test_all_enemies_and_bosses_valid(self) -> None:
        all_defs = list(ENEMIES.values()) + list(WORLD_BOSSES)
        for tier_list in BOSS_TIERS.values():
            all_defs.extend(tier_list)

        for edef in all_defs:
            self.assertIn(edef.art_key, SPRITES, f"Missing sprite for {edef.id}: {edef.art_key}")
            self.assertTrue(edef.desc.strip(), f"Missing description on enemy {edef.id}")
            for loot_id, weight in edef.loot_table.items():
                self.assertIn(loot_id, ITEMS, f"Invalid loot item {loot_id} on {edef.id}")
                self.assertGreater(weight, 0)
            for gear_id, weight in edef.gear_drop_table.items():
                self.assertIn(gear_id, ITEMS, f"Invalid gear drop {gear_id} on {edef.id}")
                self.assertGreater(weight, 0)
        self.assertGreaterEqual(len(ENEMIES), 20)

    def test_equipment_slots_and_icons_valid(self) -> None:
        for item in ITEMS.values():
            self.assertTrue(item.desc.strip(), f"Missing description on item {item.id}")
            self.assertIn(item.icon_key, ITEM_ICONS, f"Missing ASCII icon {item.icon_key} for {item.id}")
            self.assertIn(item.icon_key, ITEM_GLYPHS, f"Missing glyph {item.icon_key} for {item.id}")
            if item.allowed_class is not None:
                self.assertIn(item.allowed_class, HERO_CLASSES, f"Invalid class on {item.id}")
            if item.category == "equipment":
                self.assertIn(item.slot, SLOTS, f"Invalid slot on {item.id}")
                self.assertFalse(item.stackable, f"Equipment {item.id} should not stack")
        self.assertGreaterEqual(len(MYTHIC_DROP_IDS), 6)
        # Every class has at least 5 exclusive items
        for cid in HERO_CLASSES:
            excl = [it for it in ITEMS.values() if it.allowed_class == cid]
            self.assertGreaterEqual(len(excl), 5, f"Class {cid} has fewer than 5 exclusive items")

    def test_classes_and_sets_reference_valid_items(self) -> None:
        self.assertEqual(len(HERO_CLASSES), 4)
        for cdef in HERO_CLASSES.values():
            for slot, iid in cdef.starting_equipped.items():
                self.assertIn(slot, SLOTS)
                self.assertIn(iid, ITEMS)
            for iid in cdef.starting_items:
                self.assertIn(iid, ITEMS)
        for s in ITEM_SETS:
            for mid in s.member_ids:
                self.assertIn(mid, ITEMS, f"Invalid set member {mid} in {s.id}")
        self.assertGreaterEqual(len(get_all_enemy_defs()), 25)


class TestPlayerAndCrafting(unittest.TestCase):
    def test_six_slot_equipment_and_bonuses(self) -> None:
        p = Player("Tester")
        base_hp = p.max_hp
        p.add_item("gemini_crown", 1)
        idx = next(i for i, e in enumerate(p.inventory) if e.item_id == "gemini_crown")
        ok, _ = p.equip_from_inventory(idx)
        self.assertTrue(ok)
        self.assertEqual(p.equipped["helmet"], "gemini_crown")
        self.assertEqual(p.max_hp, base_hp + ITEMS["gemini_crown"].hp)
        self.assertAlmostEqual(p.xp_bonus, 0.50)
        self.assertAlmostEqual(p.gold_bonus, 0.50)

        ok, _ = p.unequip_slot("helmet")
        self.assertTrue(ok)
        self.assertIsNone(p.equipped["helmet"])
        self.assertEqual(p.item_count("gemini_crown"), 1)

    def test_crafting_decrements_stack_properly(self) -> None:
        p = Player("Kowal")
        p.inventory.clear()
        p.add_item("slime_core", 3)
        p.add_item("water_flask", 2)
        self.assertTrue(p.can_craft("potion_heal"))
        ok, _ = p.craft("potion_heal")
        self.assertTrue(ok)
        # Must NOT delete the entire stack like the old buggy code!
        self.assertEqual(p.item_count("slime_core"), 2)
        self.assertEqual(p.item_count("water_flask"), 1)
        self.assertEqual(p.item_count("potion_heal"), 1)

    def test_equipment_comparison_deltas(self) -> None:
        p = Player("Comparator", hero_class="knight")
        # Starts with old_sword (ATK=6) and leather_armor (DEF=4, HP=15)
        cur, diffs = compare_equipment(p, ITEMS["war_axe"])
        self.assertIsNotNone(cur)
        assert cur is not None
        self.assertEqual(cur.id, "old_sword")
        diff_map = {lbl: (delta, sent) for lbl, delta, sent in diffs}
        self.assertEqual(diff_map["ATK"], ("+22", 1))
        self.assertEqual(diff_map["XP"], ("+20%", 1))
        self.assertEqual(diff_map["Kara"], ("+20%", -1))

        # Empty slot comparison (helmet)
        cur_h, diffs_h = compare_equipment(p, ITEMS["leather_helmet"])
        self.assertIsNone(cur_h)
        diff_h_map = {lbl: (delta, sent) for lbl, delta, sent in diffs_h}
        self.assertEqual(diff_h_map["DEF"], ("+2", 1))
        self.assertEqual(diff_h_map["HP"], ("+10", 1))

    def test_anvil_upgrades_and_set_bonuses(self) -> None:
        p = Player("Smith", hero_class="knight")
        p.gold = 5000
        p.add_item("iron_ingot", 20)
        atk_before = p.attack
        # +1 and +2 have 100% success rate
        ok1, _, lvl1 = p.upgrade_item("old_sword", rng=random.Random(1))
        ok2, _, lvl2 = p.upgrade_item("old_sword", rng=random.Random(1))
        self.assertTrue(ok1 and ok2)
        self.assertEqual(lvl1, 1)
        self.assertEqual(lvl2, 2)
        self.assertGreater(p.attack, atk_before)
        self.assertIn("+2", p.item_display_name("old_sword"))

        # Activate Dragon Set (2+ Dragon pieces -> burn immunity & +14 ATK)
        p.equipped["chest"] = "dragon_armor"
        p.equipped["weapon"] = "dragon_scythe"
        sets = p.active_sets()
        self.assertTrue(any(s.id == "set_dragon" for s in sets))
        self.assertIn("burn", p.immune_effects)
        msg = p.apply_status("burn", 3)
        self.assertNotIn("burn", p.status_effects)
        self.assertIn("odporność", msg)

    def test_all_four_class_skills_and_enemy_intents(self) -> None:
        for cid in ("knight", "rogue", "berserker", "alchemist"):
            p = Player(f"Hero_{cid}", hero_class=cid)
            e1 = EnemyInstance(ENEMIES["cyclops"], floor=2)
            e2 = EnemyInstance(ENEMIES["goblin"], floor=2)
            session = CombatSession(p, [e1, e2], rng=random.Random(42))
            # Intents populated for every enemy
            for en in session.enemies:
                kind, label = session.get_intent_label(en)
                self.assertIn(kind, ("attack", "heavy", "status", "guard", "enrage"))
                self.assertTrue(label)
            ok = session.player_class_skill()
            self.assertTrue(ok)
            self.assertTrue(e1.hp < e1.max_hp or not e1.is_alive)
            if session.state == "ongoing":
                self.assertGreater(p.class_skill_cooldown, 0)

    def test_class_equipment_restrictions_and_gear_drops(self) -> None:
        knight = Player("SirTest", hero_class="knight")
        knight.add_item("shadow_stiletto", 1)  # Rogue only
        idx_rogue = next(i for i, e in enumerate(knight.inventory) if e.item_id == "shadow_stiletto")
        ok, msg = knight.equip_from_inventory(idx_rogue)
        self.assertFalse(ok)
        self.assertIn("Łotrzyk", msg)

        knight.add_item("crusader_halberd", 1)
        knight.add_item("inquisition_pavise", 1)
        idx_h = next(i for i, e in enumerate(knight.inventory) if e.item_id == "crusader_halberd")
        self.assertTrue(knight.equip_from_inventory(idx_h)[0])
        idx_p = next(i for i, e in enumerate(knight.inventory) if e.item_id == "inquisition_pavise")
        self.assertTrue(knight.equip_from_inventory(idx_p)[0])
        self.assertTrue(any(s.id == "set_knight_order" for s in knight.active_sets()))

        # Boss gear drops work
        boss = EnemyInstance(BOSS_TIERS[1][0], floor=1)
        rng = random.Random(1)
        drops = [boss.roll_gear_drop(player_class="knight", rng=rng) for _ in range(25)]
        self.assertTrue(any(d in ITEMS for d in drops))

    def test_sorting_filtering_relics_bounties_and_story(self) -> None:
        # Backpack & shop sorting/filtering
        p = Player("Sorter", hero_class="knight", difficulty="hard")
        p.add_item("iron_ingot", 3)
        p.add_item("shadow_stiletto", 1)  # Rogue only -> sorted after knight/universal gear
        p.add_item("crusader_halberd", 1)  # Knight -> sorted first!
        eq_idx = p.filtered_inventory_indices("equipment")
        self.assertEqual(p.inventory[eq_idx[0]].item_id, "crusader_halberd")
        self.assertEqual(p.inventory[eq_idx[-1]].item_id, "shadow_stiletto")

        # Quick sell other-class gear
        cnt, got_gold = sell_other_class_gear(p)
        self.assertEqual(cnt, 1)
        self.assertGreater(got_gold, 0)

        # Shop filters all work and return sorted lists
        for fkey, _ in SHOP_FILTERS:
            cat = get_shop_catalog(p, filter_key=fkey)
            if fkey == "class":
                self.assertTrue(all(ITEMS[iid].allowed_class == "knight" for iid, _ in cat))
            elif fkey == "material":
                self.assertTrue(all(ITEMS[iid].category == "material" for iid, _ in cat))

        # Boss Relics
        choices = roll_relic_choices(p, count=3, rng=random.Random(2))
        self.assertEqual(len(choices), 3)
        atk_before = p.attack
        ok, _ = p.grant_relic("relic_smith_blessing")
        self.assertTrue(ok)
        self.assertGreater(p.attack, atk_before)
        p.grant_relic("relic_battle_will")
        self.assertEqual(p.cooldown_reduction, 1)

        # Floor bounty & serialization
        df = DungeonFloor(2, rng=random.Random(5))
        self.assertIsNotNone(df.bounty)
        assert df.bounty is not None
        df2 = DungeonFloor.from_dict(df.to_dict())
        self.assertIsNotNone(df2.bounty)

        # Boss Phase 2 & Combat Momentum
        boss = EnemyInstance(BOSS_TIERS[1][0], floor=2, difficulty="hard")
        p2 = Player("BossTester", hero_class="berserker", difficulty="hard")
        p2.momentum = 100
        sess = CombatSession(p2, [boss], is_boss_fight=True, rng=random.Random(9))
        boss.hp = int(boss.max_hp * 0.40)
        sess.player_attack()
        # Momentum consumed to 0
        self.assertEqual(p2.momentum, 0)
        if boss.is_alive:
            self.assertTrue(boss.phase2_triggered)

        # Story cutscenes
        intro = build_intro_cutscene("Hero", "rogue", "Łotrzyk")
        self.assertTrue(intro.lines)
        self.assertIsNotNone(get_floor_cutscene(8))
        self.assertTrue(get_boss_intro("boss_evil_gemini", "Evil Gemini", "boss_admin", 8).lines)
        self.assertTrue(build_victory_cutscene("Hero", "Łotrzyk", 10, 8).lines)

    def test_codex_bestiary_and_achievements(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp)
            achs = record_enemy_kills(["slime", "goblin", "boss_evil_gemini"], initial_pack_size=3, save_dir=sdir)
            ach_ids = {a.id for a in achs}
            self.assertIn("first_blood", ach_ids)
            self.assertIn("pack_slayer", ach_ids)
            self.assertIn("gemini_slayer", ach_ids)

            p = Player("Achiever", hero_class="rogue")
            p.floor = 5
            p.bosses_slain = 1
            p.roulette_balance = 600
            p.item_upgrades["rusted_dagger"] = 5
            p.equipped["helmet"] = "gemini_crown"
            more = evaluate_player_achievements(p, save_dir=sdir)
            more_ids = {a.id for a in more}
            self.assertIn("boss_slayer", more_ids)
            self.assertIn("deep_delver", more_ids)
            self.assertIn("roulette_king", more_ids)
            self.assertIn("master_smith", more_ids)
            self.assertIn("mythic_finder", more_ids)

            codex = load_codex(save_dir=sdir)
            self.assertEqual(codex["bestiary"]["slime"], 1)  # type: ignore[index]
            self.assertIsNotNone(unlock_achievement("eight_ball_fan", save_dir=sdir))
            self.assertIsNone(unlock_achievement("eight_ball_fan", save_dir=sdir))

    def test_level_up_and_skill_points(self) -> None:
        p = Player("Hero")
        _, levels = p.gain_xp(300)
        self.assertTrue(levels)
        self.assertGreaterEqual(p.skill_points, 2)
        hp_before = p.max_hp
        ok, _ = p.allocate_skill("hp")
        self.assertTrue(ok)
        self.assertEqual(p.max_hp, hp_before + 20)


class TestCombat(unittest.TestCase):
    def test_combat_victory_and_dot_kill_rewards(self) -> None:
        rng = random.Random(42)
        p = Player("Wojownik")
        enemy = EnemyInstance(ENEMIES["slime"], floor=1)
        enemy.hp = 4
        session = CombatSession(p, [enemy], rng=rng)
        # Apply bleed; player defends; enemy dies on its own status tick -> must grant rewards!
        enemy.apply_status("bleed", 2)
        session.player_defend()
        self.assertEqual(session.state, "victory")
        self.assertGreater(session.rewards.xp, 0)
        self.assertGreater(session.rewards.gold, 0)
        self.assertEqual(p.enemies_slain, 1)

    def test_resistances_respected(self) -> None:
        skel = EnemyInstance(ENEMIES["skeleton"], floor=1)
        ok, _ = skel.apply_status("bleed", 3)
        self.assertFalse(ok)
        self.assertNotIn("bleed", skel.status_effects)

        slime = EnemyInstance(ENEMIES["slime"], floor=1)
        ok, _ = slime.apply_status("burn", 3)
        self.assertFalse(ok)

    def test_cannot_flee_from_boss(self) -> None:
        p = Player("Hero")
        session = create_room_combat(p, "boss", rng=random.Random(1))
        session.player_flee()
        self.assertEqual(session.state, "ongoing")

    def test_special_single_target_and_cleave_aoe(self) -> None:
        p = Player("Berserker")
        p.equipped["weapon"] = "war_axe"
        e1 = EnemyInstance(ENEMIES["goblin"], floor=1)
        e2 = EnemyInstance(ENEMIES["goblin"], floor=1)
        e3 = EnemyInstance(ENEMIES["slime"], floor=1)
        session = CombatSession(p, [e1, e2, e3], rng=random.Random(7))

        # Duplicate enemy types get numbered labels (#1, #2)
        self.assertEqual(e1.name, "Goblin #1")
        self.assertEqual(e2.name, "Goblin #2")

        # AoE cleave hits ALL living enemies at once
        ok = session.player_cleave()
        self.assertTrue(ok)
        self.assertTrue(e1.hp < e1.max_hp or not e1.is_alive)
        self.assertTrue(e2.hp < e2.max_hp or not e2.is_alive)
        self.assertTrue(e3.hp < e3.max_hp or not e3.is_alive)
        if session.state == "ongoing":
            self.assertGreater(p.cleave_cooldown, 0)
            self.assertFalse(session.player_cleave())

        # Single-target special hits only selected target
        p2 = Player("Duelist")
        t1 = EnemyInstance(ENEMIES["cyclops"], floor=2)
        t2 = EnemyInstance(ENEMIES["cyclops"], floor=2)
        s2 = CombatSession(p2, [t1, t2], rng=random.Random(11))
        s2.cycle_target(1)
        self.assertEqual(s2.selected_enemy, 1)
        self.assertTrue(s2.player_special())
        self.assertEqual(t1.hp, t1.max_hp)
        self.assertLess(t2.hp, t2.max_hp)

    def test_floor3_boss_has_escort(self) -> None:
        p = Player("BossHunter")
        p.floor = 3
        session = create_room_combat(p, "boss", rng=random.Random(12))
        self.assertEqual(len(session.enemies), 2)
        self.assertTrue(session.enemies[0].is_boss)
        self.assertFalse(session.enemies[1].is_boss)


class TestDungeonAndEconomy(unittest.TestCase):
    def test_all_rooms_reachable_by_bfs(self) -> None:
        for floor_num in (1, 2, 5):
            df = DungeonFloor(floor_num, rng=random.Random(floor_num * 13))
            visited = {(df.player_x, df.player_y)}
            q = deque([(df.player_x, df.player_y)])
            while q:
                cx, cy = q.popleft()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if (nx, ny) not in visited and df.is_walkable(nx, ny):
                        visited.add((nx, ny))
                        q.append((nx, ny))
            for room in df.rooms:
                self.assertIn((room.cx, room.cy), visited, f"Room {room.room_type} unreachable on floor {floor_num}")

    def test_boss_unlock_and_stairs(self) -> None:
        df = DungeonFloor(1, rng=random.Random(3))
        self.assertFalse(df.boss_unlocked)
        enemy_rooms = [r for r in df.rooms if r.room_type == "enemy"]
        df.mark_room_cleared(enemy_rooms[0])
        self.assertFalse(df.boss_unlocked)
        df.mark_room_cleared(enemy_rooms[1])
        self.assertTrue(df.boss_unlocked)
        boss_room = next(r for r in df.rooms if r.room_type == "boss")
        df.mark_room_cleared(boss_room)
        self.assertTrue(df.boss_defeated)
        self.assertEqual(df.stairs_pos, (boss_room.cx, boss_room.cy))

    def test_shop_buy_sell_and_roulette(self) -> None:
        p = Player("KupiecTest")
        p.gold = 500
        ok, _ = buy_item(p, "short_sword")
        self.assertTrue(ok)
        # Cannot buy duplicate equipment
        ok2, _ = buy_item(p, "short_sword")
        self.assertFalse(ok2)

        idx = next(i for i, e in enumerate(p.inventory) if e.item_id == "short_sword")
        gold_before = p.gold
        ok_sell, _ = sell_item(p, idx)
        self.assertTrue(ok_sell)
        self.assertGreater(p.gold, gold_before)

        # Roulette spin limit & balance tracking
        p.gold = 1000
        rng = random.Random(99)
        for _ in range(ROULETTE_MAX_SPINS_PER_FLOOR):
            res = spin_roulette(p, 10, "czerwony", rng=rng)
            self.assertTrue(res.ok)
        res_over = spin_roulette(p, 10, "czerwony", rng=rng)
        self.assertFalse(res_over.ok)

    def test_treasure_and_mystery_events(self) -> None:
        p = Player("Odkrywca")
        _, lines = open_treasure_room(p, rng=random.Random(5))
        self.assertTrue(lines)
        out8 = consult_eight_ball(p, rng=random.Random(5))
        self.assertIn("8-Ball", out8.lines[0])
        out_altar = resolve_mystery_event(p, 0, "blood_altar", rng=random.Random(5))
        self.assertTrue(out_altar.lines)

    def test_save_load_and_hall_of_fame(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            save_dir = Path(tmp)
            p = Player("Zapisany")
            p.gold = 777
            p.floor = 3
            df = DungeonFloor(3, rng=random.Random(10))
            save_game(2, p, df, save_dir=save_dir)

            summaries = list_saves(save_dir=save_dir)
            self.assertIsNone(summaries[0])
            self.assertIsNotNone(summaries[1])
            assert summaries[1] is not None
            self.assertEqual(summaries[1]["name"], "Zapisany")

            loaded = load_game(2, save_dir=save_dir)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            lp, ldf = loaded
            self.assertEqual(lp.name, "Zapisany")
            self.assertEqual(lp.gold, 777)
            self.assertEqual(ldf.floor_number, 3)

            record_hall_of_fame(lp, status="Poległy", save_dir=save_dir)
            hof = load_hall_of_fame(save_dir=save_dir)
            self.assertEqual(len(hof), 1)
            self.assertEqual(hof[0]["name"], "Zapisany")


class TestTUISmokePTY(unittest.TestCase):
    def test_launch_navigate_and_quit_cleanly(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        master_fd, slave_fd = pty.openpty()
        # Set terminal window size to 100x32 so curses renders full layout
        winsize = struct.pack("HHHH", 32, 100, 0, 0)
        fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, winsize)

        env = os.environ.copy()
        env["TERM"] = "xterm-256color"
        env["LC_ALL"] = "C.UTF-8"

        proc = subprocess.Popen(
            ["python3", str(repo_root / "main.py")],
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            env=env,
            cwd=str(repo_root),
            close_fds=True,
        )
        os.close(slave_fd)

        def send(data: bytes, pause: float = 0.12) -> None:
            os.write(master_fd, data)
            time.sleep(pause)
            # Drain output buffer
            while True:
                rlist, _, _ = select.select([master_fd], [], [], 0.02)
                if not rlist:
                    break
                try:
                    os.read(master_fd, 4096)
                except OSError:
                    break

        try:
            time.sleep(0.25)
            # Menu: Enter -> New Game -> Enter accept default name -> Enter pick class -> Skip & close Prolog cutscene -> In dungeon
            send(b"\n", 0.2)
            send(b"\n", 0.2)
            send(b"\n", 0.25)
            send(b" ", 0.2)
            send(b"\n", 0.2)
            # Open Inventory + cycle filter [F] -> close, Crafting + [F] -> close, Leveling -> close, Codex -> close, Toggle colors -> Help -> close
            send(b"i", 0.15)
            send(b"f", 0.12)
            send(b"\x1b", 0.15)
            send(b"c", 0.15)
            send(b"f", 0.12)
            send(b"\x1b", 0.15)
            send(b"l", 0.15)
            send(b"\x1b", 0.15)
            send(b"b", 0.15)
            send(b"\t", 0.12)
            send(b"\x1b", 0.15)
            send(b"t", 0.12)
            send(b"t", 0.12)
            send(b"h", 0.15)
            send(b"\n", 0.15)
            # Quit dungeon -> confirm Yes (Enter) -> Menu -> q to quit
            send(b"q", 0.15)
            send(b"\n", 0.2)
            send(b"q", 0.2)

            rc = proc.wait(timeout=5)
            self.assertEqual(rc, 0, f"TUI exited with non-zero code {rc}")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=2)
            os.close(master_fd)


if __name__ == "__main__":
    unittest.main()
