"""Full-screen minimalist terminal TUI built with Python's built-in curses.

Color philosophy:
- Monochrome-first layout (default terminal fg/bg + A_BOLD / A_DIM / A_REVERSE).
- Minimal semantic color accents ONLY where they convey immediate state:
  HP bars/values, enemies/danger, gold/mythic highlights, crafting checks,
  and roulette colors.
- Three selectable color modes:
    * "theme" (default): uses ANSI colors 1-7 so accents harmonize with the
      user's terminal theme.
    * "fixed": uses fixed xterm-256 indices (16-255) that ignore 16-color
      terminal themes for consistent hue across terminals.
    * "mono": pure monochrome (no colors at all).
"""

from __future__ import annotations

import curses
import locale
import random
import time
from typing import Dict, List, Optional, Tuple

from game.art import TITLE_BANNER, get_sprite
from game.combat import CombatSession, create_room_combat
from game.data import (
    CRAFTING_RECIPES,
    ITEMS,
    RARITY_NAMES_PL,
    SLOT_NAMES_PL,
    SLOTS,
    STATUS_NAMES_PL,
    ItemDef,
)
from game.dungeon import ROOM_LABELS_PL, DungeonFloor, RoomNode
from game.economy import (
    ROULETTE_MAX_SPINS_PER_FLOOR,
    buy_item,
    get_shop_catalog,
    open_treasure_room,
    resolve_mystery_event,
    sell_item,
    sell_price,
    spin_roulette,
)
from game.models import Player, compare_equipment
from game.save import list_saves, load_game, load_hall_of_fame, record_hall_of_fame, save_game


# Minimal semantic color pair IDs
P_PLAIN = 1
P_RED = 2      # Low HP, enemy HP, danger, incoming dmg, roulette red
P_GREEN = 3    # Good HP, healing, stairs, craftable ok, roulette green
P_GOLD = 4     # Mid HP, gold/treasure, mythic/level-up subtle accent
P_RED_BG = 5   # Roulette red result badge
P_GREEN_BG = 6 # Roulette green result badge

COLOR_MODES = ("theme", "fixed", "mono")
COLOR_MODE_LABELS = {
    "theme": "Minimalne (Motyw terminala)",
    "fixed": "Minimalne (Stała paleta 256)",
    "mono": "Czyste Mono (Bez kolorów)",
}


def apply_color_mode(mode: str) -> None:
    """Configure minimal curses color pairs for the chosen color mode."""
    if not curses.has_colors():
        return
    curses.start_color()
    try:
        curses.use_default_colors()
        bg = -1
        fg = -1
    except curses.error:
        bg = curses.COLOR_BLACK
        fg = curses.COLOR_WHITE

    if mode == "mono":
        for pid in (P_PLAIN, P_RED, P_GREEN, P_GOLD):
            curses.init_pair(pid, fg, bg)
        curses.init_pair(P_RED_BG, bg if bg != -1 else curses.COLOR_BLACK, fg if fg != -1 else curses.COLOR_WHITE)
        curses.init_pair(P_GREEN_BG, bg if bg != -1 else curses.COLOR_BLACK, fg if fg != -1 else curses.COLOR_WHITE)
        return

    use_256 = mode == "fixed" and curses.COLORS >= 256
    c_red = 196 if use_256 else curses.COLOR_RED
    c_green = 77 if use_256 else curses.COLOR_GREEN
    c_gold = 220 if use_256 else curses.COLOR_YELLOW
    c_white = 231 if use_256 else curses.COLOR_WHITE
    c_black = 16 if use_256 else curses.COLOR_BLACK

    curses.init_pair(P_PLAIN, fg, bg)
    curses.init_pair(P_RED, c_red, bg)
    curses.init_pair(P_GREEN, c_green, bg)
    curses.init_pair(P_GOLD, c_gold, bg)
    curses.init_pair(P_RED_BG, c_white, c_red)
    curses.init_pair(P_GREEN_BG, c_black, c_green)


def a_plain() -> int:
    return curses.color_pair(P_PLAIN)


def a_dim() -> int:
    return curses.color_pair(P_PLAIN) | curses.A_DIM


def a_bold() -> int:
    return curses.color_pair(P_PLAIN) | curses.A_BOLD


def a_sel() -> int:
    return curses.A_REVERSE | curses.A_BOLD


def a_red(bold: bool = False) -> int:
    return curses.color_pair(P_RED) | (curses.A_BOLD if bold else 0)


def a_green(bold: bool = False) -> int:
    return curses.color_pair(P_GREEN) | (curses.A_BOLD if bold else 0)


def a_gold(bold: bool = False) -> int:
    return curses.color_pair(P_GOLD) | (curses.A_BOLD if bold else 0)


def hp_attr(current: int, maximum: int, bold: bool = False) -> int:
    ratio = current / max(1, maximum)
    if ratio > 0.55:
        return a_green(bold)
    if ratio > 0.25:
        return a_gold(bold)
    return a_red(bold)


def item_name_attr(item: ItemDef) -> int:
    """Minimal rarity styling: monochrome except subtle gold for Mythic items."""
    if item.rarity == "mythic":
        return a_gold(bold=True)
    if item.rarity == "epic":
        return a_bold()
    return a_plain()


def safe_addstr(win: curses.window, y: int, x: int, text: str, attr: int = 0) -> None:
    max_y, max_x = win.getmaxyx()
    if y < 0 or y >= max_y or x >= max_x:
        return
    if x < 0:
        text = text[-x:]
        x = 0
    avail = max_x - x - 1
    if avail <= 0:
        return
    try:
        win.addstr(y, x, text[:avail], attr)
    except curses.error:
        pass


def draw_box(
    win: curses.window,
    y: int,
    x: int,
    h: int,
    w: int,
    title: str = "",
    attr: Optional[int] = None,
    double: bool = False,
) -> None:
    if h < 2 or w < 2:
        return
    b_attr = a_dim() if attr is None else attr
    tl, tr, bl, br, hz, vt = ("╔", "╗", "╚", "╝", "═", "║") if double else ("┌", "┐", "└", "┘", "─", "│")
    safe_addstr(win, y, x, tl + hz * (w - 2) + tr, b_attr)
    for row in range(y + 1, y + h - 1):
        safe_addstr(win, row, x, vt, b_attr)
        safe_addstr(win, row, x + w - 1, vt, b_attr)
    safe_addstr(win, y + h - 1, x, bl + hz * (w - 2) + br, b_attr)
    if title and w > 6:
        label = f" {title} "
        safe_addstr(win, y, x + 2, label[: w - 4], a_bold())


def draw_bar(
    win: curses.window,
    y: int,
    x: int,
    width: int,
    current: int,
    maximum: int,
    full_attr: int,
    empty_attr: int,
) -> None:
    if width <= 0:
        return
    ratio = 0.0 if maximum <= 0 else max(0.0, min(1.0, current / maximum))
    filled = int(round(ratio * width))
    safe_addstr(win, y, x, "█" * filled, full_attr)
    safe_addstr(win, y, x + filled, "░" * (width - filled), empty_attr)


def item_stat_lines(item: ItemDef) -> List[str]:
    lines: List[str] = []
    rar = RARITY_NAMES_PL.get(item.rarity, item.rarity)
    if item.slot:
        lines.append(f"Typ: {SLOT_NAMES_PL[item.slot]} | {rar}")
    else:
        cat_pl = {"consumable": "Zużywalny", "material": "Materiał"}.get(item.category, item.category)
        lines.append(f"Typ: {cat_pl} | {rar}")

    bonuses: List[str] = []
    if item.atk:
        bonuses.append(f"+{item.atk} ATK")
    if item.def_:
        bonuses.append(f"+{item.def_} DEF")
    if item.hp:
        bonuses.append(f"+{item.hp} HP")
    if item.crit:
        bonuses.append(f"+{int(item.crit * 100)}% Kryt")
    if item.dodge:
        bonuses.append(f"+{int(item.dodge * 100)}% Unik")
    if item.lifesteal:
        bonuses.append(f"{int(item.lifesteal * 100)}% Kradzież HP")
    if bonuses:
        lines.append("Staty: " + ", ".join(bonuses))

    extras: List[str] = []
    if item.xp_bonus:
        extras.append(f"+{int(item.xp_bonus * 100)}% XP")
    if item.gold_bonus:
        extras.append(f"+{int(item.gold_bonus * 100)}% Gold")
    if item.dmg_penalty:
        extras.append(f"KARA: +{int(item.dmg_penalty * 100)}% dmg!")
    if extras:
        lines.append("Bonusy: " + ", ".join(extras))

    if item.status_effect:
        eff, ch, turns = item.status_effect
        lines.append(f"Efekt: {STATUS_NAMES_PL.get(eff, eff)} ({int(ch * 100)}%, {turns}t)")
    if item.heal:
        lines.append(f"Leczenie: +{item.heal} HP")
    if item.buff:
        b_type, mag, turns = item.buff
        if b_type == "cleanse":
            lines.append("Usuwa negatywne efekty statusowe")
        else:
            lines.append(f"Buff: {STATUS_NAMES_PL.get(b_type, b_type)} +{int(mag * 100)}% ({turns}t)")

    lines.append(f"Wartość sprzedaży: {sell_price(item.id)} Gold")
    lines.append("")
    words = item.desc.split()
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 > 32:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


def draw_comparison_block(
    win: curses.window,
    y: int,
    x: int,
    width: int,
    max_y: int,
    player: Player,
    item: ItemDef,
) -> int:
    """Render live stat delta comparison vs currently equipped item on same slot.

    Returns the next free y coordinate.
    """
    if item.category != "equipment" or not item.slot or y >= max_y:
        return y
    current, diffs = compare_equipment(player, item)
    slot_lbl = SLOT_NAMES_PL[item.slot]

    safe_addstr(win, y, x, f"── PORÓWNANIE ({slot_lbl}) ──"[:width], a_dim())
    y += 1
    if y >= max_y:
        return y

    if current and current.id == item.id:
        safe_addstr(win, y, x, "Aktualnie założone na tym slocie.", a_dim())
        return y + 1

    cur_name = current.name if current else "— Pusto —"
    safe_addstr(win, y, x, f"Masz: {cur_name}"[:width], a_plain())
    y += 1
    if y >= max_y or not diffs:
        return y

    cx = x
    for label, delta_str, sentiment in diffs:
        token = f"{label} {delta_str}  "
        if cx + len(token) > x + width and cx > x:
            y += 1
            cx = x
            if y >= max_y:
                return y
        safe_addstr(win, y, cx, f"{label} ", a_dim())
        d_attr = a_green(bold=True) if sentiment > 0 else (a_red(bold=True) if sentiment < 0 else a_dim())
        safe_addstr(win, y, cx + len(label) + 1, delta_str, d_attr)
        cx += len(token)
    return y + 1


def draw_equipped_summary_box(
    win: curses.window,
    y: int,
    x: int,
    h: int,
    w: int,
    player: Player,
    highlight_slot: Optional[str] = None,
) -> None:
    """Render a compact 6-slot equipped gear box for comparison in Shop/Crafting."""
    if h < 4 or w < 20:
        return
    draw_box(win, y, x, h, w, "TWÓJ EKWIPUNEK (6 SLOTÓW)", a_dim())
    for idx, slot in enumerate(SLOTS):
        row_y = y + 1 + idx
        if row_y >= y + h - 1:
            break
        is_hl = slot == highlight_slot
        iid = player.equipped.get(slot)
        lbl = SLOT_NAMES_PL[slot]
        prefix = "► " if is_hl else "  "
        if iid and iid in ITEMS:
            it = ITEMS[iid]
            short_stats = []
            if it.atk:
                short_stats.append(f"A{it.atk}")
            if it.def_:
                short_stats.append(f"D{it.def_}")
            if it.hp:
                short_stats.append(f"H{it.hp}")
            st_s = f" ({'/'.join(short_stats)})" if short_stats else ""
            val = f"{it.name}{st_s}"
            val_attr = a_bold() if is_hl else item_name_attr(it)
        else:
            val = "— Pusto —"
            val_attr = a_bold() if is_hl else a_dim()
        safe_addstr(win, row_y, x + 1, f"{prefix}{lbl:<8}: ", a_bold() if is_hl else a_dim())
        safe_addstr(win, row_y, x + 13, val[: max(4, w - 15)], val_attr)


class TerminalRPGApp:
    """Main interactive curses application controller."""

    MIN_W = 84
    MIN_H = 26

    def __init__(self, stdscr: curses.window, color_mode: str = "theme") -> None:
        self.stdscr = stdscr
        self.color_mode = color_mode if color_mode in COLOR_MODES else "theme"
        self.player: Optional[Player] = None
        self.dungeon: Optional[DungeonFloor] = None
        self.world_log: List[str] = []
        self.rng = random.Random()
        self.running = True

        curses.curs_set(0)
        self.stdscr.keypad(True)
        apply_color_mode(self.color_mode)

    def cycle_color_mode(self) -> None:
        idx = COLOR_MODES.index(self.color_mode)
        self.color_mode = COLOR_MODES[(idx + 1) % len(COLOR_MODES)]
        apply_color_mode(self.color_mode)

    def push_log(self, msg: str) -> None:
        self.world_log.append(msg)
        if len(self.world_log) > 30:
            self.world_log = self.world_log[-30:]

    def _check_size(self) -> bool:
        h, w = self.stdscr.getmaxyx()
        if h >= self.MIN_H and w >= self.MIN_W:
            return True
        self.stdscr.erase()
        safe_addstr(
            self.stdscr,
            h // 2 - 1,
            max(0, (w - 44) // 2),
            f"Terminal za mały ({w}x{h}). Powiększ do min. {self.MIN_W}x{self.MIN_H}.",
            a_bold(),
        )
        safe_addstr(
            self.stdscr,
            h // 2 + 1,
            max(0, (w - 28) // 2),
            "Naciśnij dowolny klawisz...",
            a_dim(),
        )
        self.stdscr.refresh()
        self.stdscr.getch()
        return False

    # =========================================================================
    # MAIN ENTRY / TITLE MENU
    # =========================================================================

    def run(self) -> None:
        while self.running:
            action = self.screen_title_menu()
            if action == "quit":
                break
            if action == "new":
                name = self.prompt_hero_name()
                if name is None:
                    continue
                self.player = Player(name=name)
                self.dungeon = DungeonFloor(1, rng=self.rng)
                self.world_log = [
                    f"Witaj w lochach, {self.player.name}! It's Not That Easy.",
                    "Wyczyść min. 2 komnaty [E], aby odblokować Salę Bossa [B].",
                ]
                self.explore_loop()
            elif action == "load":
                loaded = self.screen_save_load(mode="load")
                if loaded:
                    self.player, self.dungeon = loaded
                    self.world_log = [
                        f"Wczytano bohatera {self.player.name} (Piętro {self.player.floor})."
                    ]
                    self.explore_loop()
            elif action == "hof":
                self.screen_hall_of_fame()

    def screen_title_menu(self) -> str:
        sel = 0
        while True:
            if not self._check_size():
                continue
            options = [
                ("Nowa Gra", "new"),
                ("Wczytaj Grę", "load"),
                ("Sala Chwały (Ranking)", "hof"),
                (f"Kolory: {COLOR_MODE_LABELS[self.color_mode]}", "colors"),
                ("Wyjście", "quit"),
            ]
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()

            start_y = max(1, (h - 23) // 2)
            for idx, line in enumerate(TITLE_BANNER):
                bx = max(0, (w - len(line)) // 2)
                attr = a_bold() if idx < 5 else a_plain()
                safe_addstr(self.stdscr, start_y + idx, bx, line, attr)

            sub = "Terminal Roguelike RPG  •  v2.0"
            safe_addstr(
                self.stdscr,
                start_y + len(TITLE_BANNER) + 1,
                max(0, (w - len(sub)) // 2),
                sub,
                a_dim(),
            )

            box_w = 46
            box_h = len(options) + 4
            box_x = max(0, (w - box_w) // 2)
            box_y = start_y + len(TITLE_BANNER) + 3
            draw_box(self.stdscr, box_y, box_x, box_h, box_w, "MENU GŁÓWNE", a_plain(), double=True)

            for i, (label, _) in enumerate(options):
                row_y = box_y + 2 + i
                txt = f" ▸ {label}" if i == sel else f"   {label}"
                attr = a_sel() if i == sel else a_plain()
                safe_addstr(self.stdscr, row_y, box_x + 2, txt[: box_w - 4].ljust(box_w - 4), attr)

            hint = "[↑/↓ lub W/S] Wybór   [Enter] Zatwierdź   [T] Tryb kolorów   [Q] Wyjście"
            safe_addstr(self.stdscr, h - 2, max(0, (w - len(hint)) // 2), hint, a_dim())
            self.stdscr.refresh()

            key = self.stdscr.getch()
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % len(options)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % len(options)
            elif key in (ord("t"), ord("T")):
                self.cycle_color_mode()
            elif key in (curses.KEY_ENTER, 10, 13):
                chosen = options[sel][1]
                if chosen == "colors":
                    self.cycle_color_mode()
                else:
                    return chosen
            elif key in (ord("q"), ord("Q"), 27):
                return "quit"

    def prompt_hero_name(self) -> Optional[str]:
        buf = "Wędrowiec"
        curses.curs_set(1)
        try:
            while True:
                if not self._check_size():
                    continue
                self.stdscr.erase()
                h, w = self.stdscr.getmaxyx()
                bw, bh = 52, 9
                bx, by = (w - bw) // 2, (h - bh) // 2
                draw_box(self.stdscr, by, bx, bh, bw, "NOWY BOHATER", a_plain(), double=True)
                safe_addstr(self.stdscr, by + 2, bx + 3, "Podaj imię swojego bohatera:", a_plain())
                safe_addstr(self.stdscr, by + 4, bx + 3, f"> {buf:<24}", a_bold())
                safe_addstr(self.stdscr, by + 6, bx + 3, "[Enter] Rozpocznij   [Esc] Anuluj", a_dim())
                try:
                    self.stdscr.move(by + 4, bx + 5 + len(buf))
                except curses.error:
                    pass
                self.stdscr.refresh()

                ch = self.stdscr.get_wch()
                if ch in ("\n", "\r", curses.KEY_ENTER):
                    name = buf.strip() or "Wędrowiec"
                    return name[:20]
                if ch == "\x1b":
                    return None
                if ch in (curses.KEY_BACKSPACE, "\b", "\x7f"):
                    buf = buf[:-1]
                elif isinstance(ch, str) and ch.isprintable() and len(buf) < 20:
                    buf += ch
        finally:
            curses.curs_set(0)

    # =========================================================================
    # EXPLORATION LOOP
    # =========================================================================

    def explore_loop(self) -> None:
        assert self.player is not None and self.dungeon is not None
        while self.running and self.player.is_alive:
            if not self._check_size():
                continue
            self._render_exploration()
            key = self.stdscr.getch()

            if key == curses.KEY_RESIZE:
                continue

            dx = dy = 0
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                dy = -1
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                dy = 1
            elif key in (curses.KEY_LEFT, ord("a"), ord("A")):
                dx = -1
            elif key in (curses.KEY_RIGHT, ord("d"), ord("D")):
                dx = 1
            elif key in (ord("i"), ord("I"), 9):
                self.screen_inventory()
                continue
            elif key in (ord("c"), ord("C")):
                self.screen_crafting()
                continue
            elif key in (ord("l"), ord("L")):
                self.screen_leveling()
                continue
            elif key in (ord("k"), ord("K")):
                self.screen_save_load(mode="save")
                continue
            elif key in (ord("t"), ord("T")):
                self.cycle_color_mode()
                self.push_log(f"Tryb kolorów: {COLOR_MODE_LABELS[self.color_mode]}")
                continue
            elif key in (ord("h"), ord("H"), ord("?")):
                self.screen_help()
                continue
            elif key in (curses.KEY_ENTER, 10, 13, ord(" ")):
                if self.dungeon.stairs_pos and (self.dungeon.player_x, self.dungeon.player_y) == self.dungeon.stairs_pos:
                    self._descend_next_floor()
                    continue
                cur_room = self.dungeon.get_room_at(self.dungeon.player_x, self.dungeon.player_y)
                if cur_room:
                    self._handle_room_entry(cur_room)
                continue
            elif key in (ord("q"), ord("Q"), 27):
                if self.confirm_dialog("Wyjść do menu głównego? (Niezapisany postęp zniknie)"):
                    return
                continue

            if dx != 0 or dy != 0:
                moved, room, on_stairs = self.dungeon.move_player(dx, dy)
                if not moved:
                    continue
                if on_stairs:
                    self._descend_next_floor()
                    continue
                if room:
                    self._handle_room_entry(room)

        if self.player and not self.player.is_alive:
            self.screen_game_over()

    def _descend_next_floor(self) -> None:
        assert self.player is not None and self.dungeon is not None
        self.player.floor += 1
        self.player.roulette_spins_floor = 0
        healed = self.player.heal(int(self.player.max_hp * 0.25))
        self.dungeon = DungeonFloor(self.player.floor, rng=self.rng)
        save_game(1, self.player, self.dungeon)
        self.push_log(f"Schodzisz na PIĘTRO {self.player.floor}! (+{healed} HP, autozapis slot 1).")
        if any(r.room_type == "world_boss" for r in self.dungeon.rooms):
            self.push_log("UWAGA: Na tym piętrze wyczuwasz obecność WORLD BOSSA [W]!")

    def _handle_room_entry(self, room: RoomNode) -> None:
        assert self.player is not None and self.dungeon is not None
        at_center = self.dungeon.player_x == room.cx and self.dungeon.player_y == room.cy

        if room.room_type == "merchant":
            if at_center:
                self.screen_merchant()
            return

        if room.room_type == "forge":
            if at_center:
                self.screen_forge(room)
            return

        if room.cleared:
            return

        if room.room_type == "enemy":
            session = create_room_combat(self.player, "enemy", rng=self.rng)
            outcome = self.screen_combat(session)
            if outcome == "victory":
                self.dungeon.mark_room_cleared(room)
                self.player.rooms_cleared_total += 1
                self.push_log(
                    f"Wyczyszczono komnatę! (+{session.rewards.xp} XP, +{session.rewards.gold} Gold)"
                )
                if self.dungeon.boss_unlocked:
                    self.push_log("SALA BOSSA [B] ZOSTAŁA ODBLOKOWANA!")
            elif outcome == "fled":
                start = self.dungeon.rooms[0]
                self.dungeon.player_x, self.dungeon.player_y = start.cx, start.cy
                self.push_log("Uciekłeś do Sali Wejściowej!")

        elif room.room_type == "boss":
            if not self.dungeon.boss_unlocked:
                rem = self.dungeon.required_enemy_clears - self.dungeon.enemy_rooms_cleared_count()
                self.push_log(f"Sala Bossa zamknięta! Pokonaj jeszcze {rem} komnat(y) wrogów [E].")
                return
            if not at_center:
                return
            if not self.confirm_dialog(f"Wejść do Sali Bossa na Piętrze {self.player.floor}? (Brak ucieczki!)"):
                return
            session = create_room_combat(self.player, "boss", rng=self.rng)
            outcome = self.screen_combat(session)
            if outcome == "victory":
                self.dungeon.mark_room_cleared(room)
                self.player.rooms_cleared_total += 1
                self.push_log("POKONAŁEŚ BOSSA PIĘTRA! Schody [>] na kolejne piętro są otwarte!")

        elif room.room_type == "world_boss":
            if not at_center:
                return
            if not self.confirm_dialog("!!! PORTAL WORLD BOSSA !!! Bardzo trudna walka o MITYKI. Walczysz?"):
                return
            session = create_room_combat(self.player, "world_boss", rng=self.rng)
            outcome = self.screen_combat(session)
            if outcome == "victory":
                self.dungeon.mark_room_cleared(room)
                self.player.rooms_cleared_total += 1
                self.push_log("LEGENDARNE ZWYCIĘSTWO! Pokonałeś WORLD BOSSA!")

        elif room.room_type == "treasure":
            if not at_center:
                return
            title, lines = open_treasure_room(self.player, rng=self.rng)
            self.dungeon.mark_room_cleared(room)
            self.player.rooms_cleared_total += 1
            self.show_event_modal(title, "chest", lines)
            self.push_log(lines[0])

        elif room.room_type == "mystery":
            if not at_center:
                return
            self._run_mystery_room(room)

    def _run_mystery_room(self, room: RoomNode) -> None:
        assert self.player is not None and self.dungeon is not None
        event_kind = self.rng.choice(["eightball", "blood_altar", "giga_pech"])
        if event_kind == "eightball":
            title = "KAPLICZKA MAGICZNEJ KULI 8-BALL"
            art = "eightball"
            desc = [
                "Na kamiennym postumencie unosi się czarna, lśniąca Kula 8-Ball.",
                "Szept w głowie pyta: 'Czy los Ci dzisiaj sprzyja?'",
            ]
            choices = ["Potrząśnij Kulą i poznaj wyrok losu", "Omiń kapliczkę"]
        elif event_kind == "blood_altar":
            title = "MROCZNY OŁTARZ KRWI"
            art = "demon"
            cost = max(10, int(self.player.max_hp * 0.22))
            desc = [
                "Starożytny ołtarz pulsuje czerwonym blaskiem.",
                f"Oferuje stałe +2 Bazowego Ataku w zamian za -{cost} HP.",
            ]
            choices = [f"Złóż krwawą ofiarę (-{cost} HP -> +2 ATK)", "Odejdź bez ryzyka"]
        else:
            title = "ZASADZKA W CIEMNOŚCI!"
            art = "goblin"
            ransom = max(15, int(self.player.gold * 0.20))
            desc = [
                "Z cienia wyskakuje banda rabusiów lochów!",
                "Domagają się okupu, ale widzisz też lukę do ucieczki...",
            ]
            choices = [
                f"Zapłać okup ({ransom} Gold)",
                "Walcz z rabusiami!",
                "Zaryzykuj sprytny manewr (55% Łup / 45% GIGA PECH!)",
            ]

        choice = self.show_choice_modal(title, art, desc, choices)
        outcome = resolve_mystery_event(self.player, choice, event_kind, rng=self.rng)
        self.dungeon.mark_room_cleared(room)
        self.player.rooms_cleared_total += 1
        self.show_event_modal(outcome.title, outcome.art_key, outcome.lines)
        if outcome.lines:
            self.push_log(outcome.lines[0])
        if outcome.trigger_ambush:
            session = create_room_combat(self.player, "enemy", rng=self.rng)
            self.screen_combat(session)

    def _render_exploration(self) -> None:
        assert self.player is not None and self.dungeon is not None
        self.stdscr.erase()
        h, w = self.stdscr.getmaxyx()

        map_box_w = self.dungeon.width + 4  # 53
        map_box_h = self.dungeon.height + 2  # 21
        hud_x = map_box_w + 1
        hud_w = max(30, w - hud_x - 1)

        # ---- Map Box (monochrome frame, minimal semantic map accents) ----
        draw_box(self.stdscr, 0, 0, map_box_h, map_box_w, f"PIĘTRO {self.player.floor} — LOCHY", a_dim(), double=True)

        marker_styles = {
            "player": a_bold(),
            "enemy": a_red(bold=True),
            "boss": a_red(bold=True),
            "world_boss": a_red(bold=True),
            "treasure": a_gold(bold=True),
            "stairs": a_green(bold=True),
            "merchant": a_bold(),
            "forge": a_bold(),
            "mystery": a_bold(),
            "locked": a_dim(),
            "start": a_dim(),
            "cleared": a_dim(),
        }

        for gy in range(self.dungeon.height):
            for gx in range(self.dungeon.width):
                marker = self.dungeon.get_marker_at(gx, gy)
                if marker:
                    sym, skey = marker
                    safe_addstr(self.stdscr, 1 + gy, 2 + gx, sym, marker_styles.get(skey, a_plain()))
                else:
                    tile = self.dungeon.grid[gy][gx]
                    if tile == "#":
                        safe_addstr(self.stdscr, 1 + gy, 2 + gx, "█", a_dim())
                    elif tile == ".":
                        safe_addstr(self.stdscr, 1 + gy, 2 + gx, "·", a_dim())

        # ---- Legend & Event Log under Map ----
        log_y = map_box_h
        log_h = max(4, h - log_y - 1)
        draw_box(self.stdscr, log_y, 0, log_h, map_box_w, "DZIENNIK & LEGENDA", a_dim())
        legend = "@ Ty | E Wróg | $ Skarb | M Kupiec | C Kuźnia | ? Los | B Boss | > Zejście"
        safe_addstr(self.stdscr, log_y + 1, 2, legend[: map_box_w - 4], a_dim())
        visible_logs = max(1, log_h - 3)
        for i, line in enumerate(self.world_log[-visible_logs:]):
            safe_addstr(self.stdscr, log_y + 2 + i, 2, line[: map_box_w - 4], a_plain())

        # ---- Right HUD Panel ----
        hud_h = h - 1
        draw_box(self.stdscr, 0, hud_x, hud_h, hud_w, f"BOHATER: {self.player.name}", a_dim(), double=True)

        y = 1
        p = self.player
        safe_addstr(self.stdscr, y, hud_x + 2, f"Poziom: {p.level}   Złoto: ", a_bold())
        safe_addstr(self.stdscr, y, hud_x + 2 + len(f"Poziom: {p.level}   Złoto: "), f"{p.gold} G", a_gold(bold=True))
        y += 1

        # HP Bar (primary semantic color accent!)
        h_attr = hp_attr(p.hp, p.max_hp, bold=True)
        safe_addstr(self.stdscr, y, hud_x + 2, f"HP: {p.hp}/{p.max_hp}", h_attr)
        y += 1
        bar_w = max(10, hud_w - 4)
        draw_bar(self.stdscr, y, hud_x + 2, bar_w, p.hp, p.max_hp, hp_attr(p.hp, p.max_hp), a_dim())
        y += 1

        # XP Bar (monochrome clean bar)
        safe_addstr(self.stdscr, y, hud_x + 2, f"XP: {p.xp}/{p.xp_to_next}", a_dim())
        y += 1
        draw_bar(self.stdscr, y, hud_x + 2, bar_w, p.xp, p.xp_to_next, a_plain(), a_dim())
        y += 2

        safe_addstr(self.stdscr, y, hud_x + 2, f"ATK: {p.attack:<4} DEF: {p.defense:<4}", a_bold())
        y += 1
        safe_addstr(
            self.stdscr,
            y,
            hud_x + 2,
            f"Kryt: {int(p.crit_chance * 100)}%   Unik: {int(p.dodge_chance * 100)}%",
            a_plain(),
        )
        y += 1
        safe_addstr(
            self.stdscr,
            y,
            hud_x + 2,
            f"Bonus XP: +{int(p.xp_bonus * 100)}%  Gold: +{int(p.gold_bonus * 100)}%",
            a_dim(),
        )
        y += 1
        if p.dmg_penalty > 0:
            safe_addstr(
                self.stdscr,
                y,
                hud_x + 2,
                f"KLĄTWA: +{int(p.dmg_penalty * 100)}% otrzym. dmg!",
                a_red(bold=True),
            )
            y += 1

        if p.skill_points > 0:
            safe_addstr(
                self.stdscr,
                y,
                hud_x + 2,
                f"[L] +{p.skill_points} pkt umiejętności!",
                a_gold(bold=True),
            )
            y += 1

        y += 1
        safe_addstr(self.stdscr, y, hud_x + 2, "─── EKWIPUNEK (6 SLOTÓW) ───", a_dim())
        y += 1
        for slot in SLOTS:
            if y >= hud_h - 5:
                break
            iid = p.equipped.get(slot)
            slot_lbl = SLOT_NAMES_PL[slot]
            if iid and iid in ITEMS:
                it = ITEMS[iid]
                safe_addstr(self.stdscr, y, hud_x + 2, f"{slot_lbl:<9}: ", a_dim())
                safe_addstr(self.stdscr, y, hud_x + 13, it.name[: max(5, hud_w - 15)], item_name_attr(it))
            else:
                safe_addstr(self.stdscr, y, hud_x + 2, f"{slot_lbl:<9}: —", a_dim())
            y += 1

        y += 1
        if y < hud_h - 3:
            cleared = self.dungeon.enemy_rooms_cleared_count()
            req = self.dungeon.required_enemy_clears
            if self.dungeon.boss_defeated:
                btxt = "Boss pokonany! Zejdź na [>]"
                battr = a_green(bold=True)
            elif self.dungeon.boss_unlocked:
                btxt = "SALA BOSSA [B] ODBLOKOWANA!"
                battr = a_red(bold=True)
            else:
                btxt = f"Do Bossa: {cleared}/{req} komnat [E]"
                battr = a_plain()
            safe_addstr(self.stdscr, y, hud_x + 2, btxt[: hud_w - 4], battr)
            y += 1

        if y < hud_h - 1:
            cur_room = self.dungeon.get_room_at(self.dungeon.player_x, self.dungeon.player_y)
            rname = ROOM_LABELS_PL.get(cur_room.room_type, "Korytarz") if cur_room else "Korytarz"
            safe_addstr(self.stdscr, y, hud_x + 2, f"Miejsce: {rname}", a_dim())
            y += 1
        if y < hud_h - 1:
            safe_addstr(
                self.stdscr,
                y,
                hud_x + 2,
                f"Bossy: {p.bosses_slain} | Wrogowie: {p.enemies_slain}",
                a_dim(),
            )

        # ---- Bottom Command Bar (clean reverse monochrome) ----
        bar = " [WASD] Ruch  [I] Ekwipunek  [C] Crafting  [L] Poziom  [K] Zapis  [T] Kolory  [H] Pomoc  [Q] Menu "
        safe_addstr(self.stdscr, h - 1, 0, bar.ljust(w - 1), curses.A_REVERSE)
        self.stdscr.refresh()

    # =========================================================================
    # COMBAT SCREEN (multi-enemy target switching + AoE Cleave)
    # =========================================================================

    def screen_combat(self, session: CombatSession) -> str:
        actions = [
            "1. Atak (cel)",
            "2. Silny Cios (cel)",
            "3. Zamach (WSZYSCY)",
            "4. Obrona (+Skupienie)",
            "5. Przedmiot",
            "6. Ucieczka",
        ]
        sel = 0
        while True:
            if not self._check_size():
                continue
            self._render_combat(session, actions, sel)
            key = self.stdscr.getch()

            if session.state != "ongoing":
                if key in (curses.KEY_ENTER, 10, 13, ord(" "), 27):
                    return session.state
                continue

            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % len(actions)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % len(actions)
            elif key in (curses.KEY_LEFT, ord("a"), ord("A")):
                session.cycle_target(-1)
            elif key in (curses.KEY_RIGHT, ord("d"), ord("D"), 9):  # Right/D/Tab
                session.cycle_target(1)
            elif key in (ord("1"), ord("2"), ord("3"), ord("4"), ord("5"), ord("6")):
                sel = key - ord("1")
                self._execute_combat_choice(session, sel)
            elif key in (curses.KEY_ENTER, 10, 13):
                self._execute_combat_choice(session, sel)

    def _execute_combat_choice(self, session: CombatSession, sel: int) -> None:
        if sel == 0:
            session.player_attack()
        elif sel == 1:
            session.player_special()
        elif sel == 2:
            session.player_cleave()
        elif sel == 3:
            session.player_defend()
        elif sel == 4:
            chosen_idx = self.screen_combat_item_picker()
            if chosen_idx is not None:
                session.player_use_item(chosen_idx)
        elif sel == 5:
            session.player_flee()

    def screen_combat_item_picker(self) -> Optional[int]:
        assert self.player is not None
        consumables = [
            (idx, entry)
            for idx, entry in enumerate(self.player.inventory)
            if entry.item.category == "consumable"
        ]
        if not consumables:
            self.show_event_modal("PLECAK", "chest", ["Nie masz żadnych mikstur ani jedzenia!"])
            return None

        sel = 0
        while True:
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            bw, bh = 58, min(18, len(consumables) + 7)
            bx, by = (w - bw) // 2, (h - bh) // 2
            draw_box(self.stdscr, by, bx, bh, bw, "WYBIERZ PRZEDMIOT W WALCE", a_plain(), double=True)
            for i, (_, entry) in enumerate(consumables[: bh - 5]):
                it = entry.item
                row = f" {it.name} (x{entry.quantity}) — {it.desc}"
                attr = a_sel() if i == sel else a_plain()
                safe_addstr(self.stdscr, by + 2 + i, bx + 2, row[: bw - 4].ljust(bw - 4), attr)
            safe_addstr(self.stdscr, by + bh - 2, bx + 2, "[Enter] Użyj   [Esc] Powrót", a_dim())
            self.stdscr.refresh()
            key = self.stdscr.getch()
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % len(consumables)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % len(consumables)
            elif key in (curses.KEY_ENTER, 10, 13):
                return consumables[sel][0]
            elif key in (27, ord("q"), ord("Q")):
                return None

    def _render_combat(self, session: CombatSession, actions: List[str], sel: int) -> None:
        self.stdscr.erase()
        h, w = self.stdscr.getmaxyx()
        p = session.player

        # Top Arena Panel
        arena_h = 12
        n_enemies = len(session.enemies)
        if session.is_world_boss:
            title = f"WORLD BOSS — TURA {session.turn_number}"
        elif session.is_boss_fight:
            title = f"WALKA Z BOSSEM ({n_enemies} wrog.) — TURA {session.turn_number}"
        else:
            title = f"WALKA ({n_enemies} wrog.) — TURA {session.turn_number}  |  [←/→ lub Tab] Zmień cel"

        draw_box(self.stdscr, 0, 0, arena_h, w, title, a_dim(), double=True)

        if session.enemies:
            target = session.enemies[session.selected_enemy]
            sprite = get_sprite(target.art_key)
            sx = 3
            for i, sline in enumerate(sprite[: arena_h - 3]):
                safe_addstr(self.stdscr, 2 + i, sx, sline, a_plain())

            # Enemy cards side-by-side (supports 1..3 enemies cleanly!)
            card_x = 26
            card_w = max(18, (w - card_x - 2) // max(1, n_enemies))
            for idx, en in enumerate(session.enemies):
                cx = card_x + idx * card_w
                is_sel = idx == session.selected_enemy
                card_title = f"► CEL {idx + 1}/{n_enemies} ◄" if is_sel else f"WRÓG {idx + 1}/{n_enemies}"
                draw_box(
                    self.stdscr,
                    1,
                    cx,
                    arena_h - 2,
                    card_w - 1,
                    card_title,
                    a_plain() if is_sel else a_dim(),
                    double=is_sel,
                )
                safe_addstr(
                    self.stdscr,
                    2,
                    cx + 2,
                    en.name[: card_w - 4],
                    a_bold() if is_sel else a_plain(),
                )
                safe_addstr(
                    self.stdscr,
                    3,
                    cx + 2,
                    f"HP: {en.hp}/{en.max_hp}",
                    a_red(bold=is_sel),
                )
                draw_bar(
                    self.stdscr,
                    4,
                    cx + 2,
                    max(6, card_w - 5),
                    en.hp,
                    en.max_hp,
                    a_red(),
                    a_dim(),
                )
                safe_addstr(
                    self.stdscr,
                    5,
                    cx + 2,
                    f"ATK:{en.attack} DEF:{en.defense}",
                    a_plain() if is_sel else a_dim(),
                )
                if en.resistances:
                    res_txt = "Odp: " + ",".join(STATUS_NAMES_PL.get(r, r)[:4] for r in sorted(en.resistances))
                    safe_addstr(self.stdscr, 6, cx + 2, res_txt[: card_w - 4], a_dim())
                if en.status_effects:
                    st_txt = " ".join(f"[{STATUS_NAMES_PL.get(k, k)[:3]}:{v.turns}]" for k, v in en.status_effects.items())
                    safe_addstr(self.stdscr, 7, cx + 2, st_txt[: card_w - 4], a_gold(bold=True))
        else:
            msg = "WSZYSCY PRZECIWNICY POKONANI!"
            safe_addstr(self.stdscr, arena_h // 2, max(2, (w - len(msg)) // 2), msg, a_green(bold=True))

        # Middle: Actions (left) + Player Status (right)
        mid_y = arena_h
        mid_h = 8
        act_w = 40
        draw_box(self.stdscr, mid_y, 0, mid_h, act_w, "AKCJE (1-6 / Enter)", a_dim())
        if session.state == "ongoing":
            for i, label in enumerate(actions):
                extra = ""
                if i == 1 and p.special_cooldown > 0:
                    extra = f" [CD:{p.special_cooldown}]"
                elif i == 2:
                    if p.cleave_cooldown > 0:
                        extra = f" [CD:{p.cleave_cooldown}]"
                    elif n_enemies > 1:
                        extra = f" ({n_enemies})"
                elif i == 5 and session.is_boss_fight:
                    extra = " [ZABL.]"
                txt = f" {label}{extra}"
                attr = a_sel() if i == sel else a_plain()
                safe_addstr(self.stdscr, mid_y + 1 + i, 2, txt[: act_w - 4].ljust(act_w - 4), attr)
        else:
            if session.state == "victory":
                banner, b_attr = "ZWYCIĘSTWO!", a_green(bold=True)
            elif session.state == "fled":
                banner, b_attr = "UCIECZKA!", a_gold(bold=True)
            else:
                banner, b_attr = "PORAŻKA...", a_red(bold=True)
            safe_addstr(self.stdscr, mid_y + 2, 4, banner, b_attr)
            if session.state == "victory":
                safe_addstr(
                    self.stdscr,
                    mid_y + 3,
                    4,
                    f"+{session.rewards.xp} XP  +{session.rewards.gold} Gold",
                    a_gold(),
                )
            safe_addstr(self.stdscr, mid_y + 5, 4, "[Enter] Kontynuuj...", a_bold())

        # Hero combat box
        hero_x = act_w + 1
        hero_w = max(20, w - hero_x)
        draw_box(self.stdscr, mid_y, hero_x, mid_h, hero_w, f"{p.name} (Poz. {p.level})", a_dim())
        safe_addstr(self.stdscr, mid_y + 1, hero_x + 2, f"HP: {p.hp}/{p.max_hp}", hp_attr(p.hp, p.max_hp, bold=True))
        draw_bar(
            self.stdscr,
            mid_y + 2,
            hero_x + 2,
            max(10, hero_w - 4),
            p.hp,
            p.max_hp,
            hp_attr(p.hp, p.max_hp),
            a_dim(),
        )
        safe_addstr(
            self.stdscr,
            mid_y + 3,
            hero_x + 2,
            f"ATK: {p.attack}   DEF: {p.defense}   Kryt: {int(p.crit_chance * 100)}%",
            a_plain(),
        )
        wname = p.weapon_item.name if p.weapon_item else "Pięści"
        safe_addstr(self.stdscr, mid_y + 4, hero_x + 2, f"Broń: {wname}", a_dim())
        if p.status_effects:
            st = " ".join(f"[{STATUS_NAMES_PL.get(k, k)}:{v.turns}]" for k, v in p.status_effects.items())
            safe_addstr(self.stdscr, mid_y + 5, hero_x + 2, f"Efekty: {st}"[: hero_w - 4], a_gold(bold=True))
        else:
            safe_addstr(self.stdscr, mid_y + 5, hero_x + 2, "Efekty: Brak", a_dim())

        # Bottom Combat Log
        log_y = mid_y + mid_h
        log_h = max(4, h - log_y)
        draw_box(self.stdscr, log_y, 0, log_h, w, "LOG WALKI", a_dim())
        max_lines = max(1, log_h - 2)
        for i, line in enumerate(session.log[-max_lines:]):
            attr = a_plain()
            if "MITYCZNY" in line or "AWANS" in line:
                attr = a_gold(bold=True)
            elif "ZWYCIĘSTWO" in line or "Pokonano" in line or "Kradzież życia" in line:
                attr = a_green(bold=True)
            elif "zadaje Ci" in line or "Padłeś" in line or "Zginąłeś" in line:
                attr = a_red()
            elif "KRYTYK" in line or "SILNY CIOS" in line or "ROZPŁATANIE" in line or "ZAMACH" in line:
                attr = a_bold()
            safe_addstr(self.stdscr, log_y + 1 + i, 2, line[: w - 4], attr)

        self.stdscr.refresh()

    # =========================================================================
    # INVENTORY & 6-SLOT EQUIPMENT
    # =========================================================================

    def screen_inventory(self) -> None:
        assert self.player is not None
        p = self.player
        focus = "bag"
        bag_sel = 0
        eq_sel = 0
        status_msg = ""

        while True:
            if not self._check_size():
                continue
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()

            bag_sel = max(0, min(bag_sel, len(p.inventory) - 1)) if p.inventory else 0

            eq_w = 28
            draw_box(
                self.stdscr,
                0,
                0,
                h - 1,
                eq_w,
                "ZAŁOŻONE [Tab]",
                a_plain() if focus == "eq" else a_dim(),
                double=(focus == "eq"),
            )
            for idx, slot in enumerate(SLOTS):
                iid = p.equipped.get(slot)
                lbl = SLOT_NAMES_PL[slot]
                name = ITEMS[iid].name if iid and iid in ITEMS else "— Pusto —"
                is_cur = focus == "eq" and idx == eq_sel
                safe_addstr(self.stdscr, 2 + idx * 2, 2, f"{lbl}:", a_dim())
                attr = a_sel() if is_cur else (
                    item_name_attr(ITEMS[iid]) if iid and iid in ITEMS else a_dim()
                )
                safe_addstr(self.stdscr, 3 + idx * 2, 2, f" {name}"[: eq_w - 4].ljust(eq_w - 4), attr)

            sy = 16
            if sy < h - 6:
                safe_addstr(self.stdscr, sy, 2, f"HP:   {p.hp}/{p.max_hp}", hp_attr(p.hp, p.max_hp, bold=True))
                safe_addstr(self.stdscr, sy + 1, 2, f"ATK:  {p.attack}  DEF: {p.defense}", a_plain())
                safe_addstr(self.stdscr, sy + 2, 2, f"Kryt: {int(p.crit_chance * 100)}% Unik: {int(p.dodge_chance * 100)}%", a_dim())
                safe_addstr(self.stdscr, sy + 3, 2, f"Złoto: {p.gold} G", a_gold(bold=True))

            bag_x = eq_w + 1
            det_w = 34
            bag_w = max(22, w - bag_x - det_w - 1)
            draw_box(
                self.stdscr,
                0,
                bag_x,
                h - 1,
                bag_w,
                f"PLECAK ({len(p.inventory)})",
                a_plain() if focus == "bag" else a_dim(),
                double=(focus == "bag"),
            )
            max_vis = h - 5
            start = max(0, bag_sel - max_vis // 2)
            for idx, entry in enumerate(p.inventory[start : start + max_vis]):
                real_i = start + idx
                it = entry.item
                qty_s = f" x{entry.quantity}" if entry.quantity > 1 else ""
                row = f" {it.name}{qty_s}"
                is_cur = focus == "bag" and real_i == bag_sel
                attr = a_sel() if is_cur else item_name_attr(it)
                safe_addstr(self.stdscr, 2 + idx, bag_x + 2, row[: bag_w - 4].ljust(bag_w - 4), attr)

            if not p.inventory:
                safe_addstr(self.stdscr, 3, bag_x + 3, "(Plecak pusty)", a_dim())

            det_x = bag_x + bag_w + 1
            draw_box(self.stdscr, 0, det_x, h - 1, det_w, "SZCZEGÓŁY", a_dim())
            inspected: Optional[ItemDef] = None
            if focus == "bag" and p.inventory:
                inspected = p.inventory[bag_sel].item
            elif focus == "eq":
                iid = p.equipped.get(SLOTS[eq_sel])
                inspected = ITEMS.get(iid) if iid else None

            if inspected:
                safe_addstr(self.stdscr, 2, det_x + 2, inspected.name[: det_w - 4], item_name_attr(inspected) | curses.A_BOLD)
                ry = 4
                if focus == "bag" and inspected.category == "equipment":
                    ry = draw_comparison_block(self.stdscr, ry, det_x + 2, det_w - 4, h - 5, p, inspected)
                    ry += 1
                for line in item_stat_lines(inspected):
                    if ry >= h - 4:
                        break
                    safe_addstr(self.stdscr, ry, det_x + 2, line[: det_w - 4], a_plain())
                    ry += 1

            if status_msg:
                safe_addstr(self.stdscr, h - 3, det_x + 2, status_msg[: det_w - 4], a_bold())

            bar = " [↑/↓] Wybór  [Tab] Plecak/Sloty  [Enter] Załóż/Użyj/Zdejmij  [Esc/I] Powrót "
            safe_addstr(self.stdscr, h - 1, 0, bar.ljust(w - 1), curses.A_REVERSE)
            self.stdscr.refresh()

            key = self.stdscr.getch()
            if key in (27, ord("i"), ord("I"), ord("q"), ord("Q")):
                return
            if key == 9:
                focus = "eq" if focus == "bag" else "bag"
            elif key in (curses.KEY_UP, ord("w"), ord("W")):
                if focus == "bag" and p.inventory:
                    bag_sel = (bag_sel - 1) % len(p.inventory)
                elif focus == "eq":
                    eq_sel = (eq_sel - 1) % len(SLOTS)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                if focus == "bag" and p.inventory:
                    bag_sel = (bag_sel + 1) % len(p.inventory)
                elif focus == "eq":
                    eq_sel = (eq_sel + 1) % len(SLOTS)
            elif key in (curses.KEY_ENTER, 10, 13):
                if focus == "bag" and p.inventory:
                    it = p.inventory[bag_sel].item
                    if it.category == "equipment":
                        _, status_msg = p.equip_from_inventory(bag_sel)
                    elif it.category == "consumable":
                        _, status_msg = p.use_consumable(bag_sel)
                    else:
                        status_msg = "Materiał do craftingu [C]."
                elif focus == "eq":
                    _, status_msg = p.unequip_slot(SLOTS[eq_sel])

    # =========================================================================
    # CRAFTING & FORGE
    # =========================================================================

    def screen_forge(self, room: RoomNode) -> None:
        assert self.player is not None
        p = self.player
        sel = 0
        while True:
            if not self._check_size():
                continue
            rest_lbl = "Odpocznij przy Ognisku (+45% HP)" if not room.rested else "Ognisko już wygasło na tym piętrze"
            options = ["Otwórz Kuźnię (Crafting)", rest_lbl, "Wyjdź z Kuźni"]
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            bw, bh = 58, 17
            bx, by = (w - bw) // 2, (h - bh) // 2
            draw_box(self.stdscr, by, bx, bh, bw, "KUŹNIA I OGNISKO", a_plain(), double=True)
            for i, line in enumerate(get_sprite("forge")):
                safe_addstr(self.stdscr, by + 2 + i, bx + (bw - len(line)) // 2, line, a_plain())
            for i, opt in enumerate(options):
                attr = a_sel() if i == sel else a_plain()
                safe_addstr(self.stdscr, by + 10 + i, bx + 4, f" ▸ {opt}"[: bw - 8].ljust(bw - 8), attr)
            safe_addstr(self.stdscr, by + bh - 2, bx + 4, f"HP: {p.hp}/{p.max_hp}", hp_attr(p.hp, p.max_hp, bold=True))
            self.stdscr.refresh()
            key = self.stdscr.getch()
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % len(options)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % len(options)
            elif key in (27, ord("q"), ord("Q")):
                return
            elif key in (curses.KEY_ENTER, 10, 13):
                if sel == 0:
                    self.screen_crafting()
                elif sel == 1:
                    if not room.rested:
                        healed = p.heal(int(p.max_hp * 0.45))
                        p.clear_combat_debuffs()
                        room.rested = True
                        self.push_log(f"Odpocząłeś przy ognisku (+{healed} HP).")
                        self.show_event_modal("OGNISKO", "forge", [f"Ciepło ognia przywraca Ci +{healed} HP i usuwa zmęczenie!"])
                else:
                    return

    def screen_crafting(self) -> None:
        assert self.player is not None
        p = self.player
        sel = 0
        status_msg = ""

        while True:
            if not self._check_size():
                continue
            all_ids = list(CRAFTING_RECIPES.keys())
            craftable = [rid for rid in all_ids if p.can_craft(rid)]
            uncraftable = [rid for rid in all_ids if rid not in craftable]
            ordered = craftable + uncraftable
            sel = max(0, min(sel, len(ordered) - 1))

            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            left_w = max(32, w // 2 - 2)
            right_x = left_w + 1
            right_w = max(30, w - right_x)

            draw_box(self.stdscr, 0, 0, h - 1, left_w, f"RECEPTURY ({len(craftable)} gotowych)", a_dim(), double=True)
            max_vis = h - 4
            start = max(0, sel - max_vis // 2)
            for idx, rid in enumerate(ordered[start : start + max_vis]):
                real_i = start + idx
                it = ITEMS[rid]
                can = rid in craftable
                mark = "✓ " if can else "· "
                if real_i == sel:
                    attr = a_sel()
                else:
                    attr = a_bold() if can else a_dim()
                safe_addstr(self.stdscr, 2 + idx, 2, f"{mark}{it.name}"[: left_w - 4].ljust(left_w - 4), attr)

            chosen_id = ordered[sel]
            chosen = ITEMS[chosen_id]
            eq_box_h = 8 if h >= 26 else 0
            det_box_h = (h - 1) - eq_box_h
            draw_box(self.stdscr, 0, right_x, det_box_h, right_w, "KUŹNIA — SZCZEGÓŁY", a_dim(), double=True)
            safe_addstr(self.stdscr, 2, right_x + 2, chosen.name, item_name_attr(chosen) | curses.A_BOLD)
            safe_addstr(self.stdscr, 3, right_x + 2, "Wymagane składniki:", a_bold())
            ry = 4
            for ing_id, req_qty in CRAFTING_RECIPES[chosen_id].items():
                owned = p.item_count(ing_id)
                ok = owned >= req_qty
                attr = a_green(bold=True) if ok else a_red()
                safe_addstr(
                    self.stdscr,
                    ry,
                    right_x + 3,
                    f"• {ITEMS[ing_id].name}: {owned}/{req_qty}",
                    attr,
                )
                ry += 1

            ry += 1
            if chosen.category == "equipment":
                ry = draw_comparison_block(self.stdscr, ry, right_x + 2, right_w - 4, det_box_h - 2, p, chosen)
                ry += 1
            for line in item_stat_lines(chosen):
                if ry >= det_box_h - 2:
                    break
                safe_addstr(self.stdscr, ry, right_x + 2, line[: right_w - 4], a_plain())
                ry += 1

            if status_msg:
                safe_addstr(self.stdscr, det_box_h - 2, right_x + 2, status_msg[: right_w - 4], a_bold())

            if eq_box_h > 0:
                draw_equipped_summary_box(self.stdscr, det_box_h, right_x, eq_box_h, right_w, p, highlight_slot=chosen.slot)

            bar = " [↑/↓] Wybierz recepturę   [Enter] Wykuj przedmiot   [Esc/C] Powrót "
            safe_addstr(self.stdscr, h - 1, 0, bar.ljust(w - 1), curses.A_REVERSE)
            self.stdscr.refresh()

            key = self.stdscr.getch()
            if key in (27, ord("c"), ord("C"), ord("q"), ord("Q")):
                return
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % len(ordered)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % len(ordered)
            elif key in (curses.KEY_ENTER, 10, 13):
                _, status_msg = p.craft(chosen_id)

    # =========================================================================
    # MERCHANT: SHOP + SELL + GOLD ROULETTE
    # =========================================================================

    def screen_merchant(self) -> None:
        assert self.player is not None
        p = self.player
        tab = 0
        sel = 0
        status_msg = "Witaj wędrowcze! Złoto otwiera wszystkie drzwi."

        r_bet = min(50, max(10, p.gold)) if p.gold >= 10 else max(1, p.gold)
        r_color_idx = 0
        r_colors = [
            ("czerwony", "CZERWONY (1-18)  [x2]", a_red(bold=True)),
            ("czarny", "CZARNY   (19-36) [x2]", a_bold()),
            ("zielony", "ZIELONY  (0)     [x14]", a_green(bold=True)),
        ]
        last_wheel_num: Optional[int] = None
        last_wheel_col: str = ""

        while True:
            if not self._check_size():
                continue
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()

            tab_names = ["[1] SKLEP (KUP)", "[2] SPRZEDAJ", "[3] RULETKA O ZŁOTO"]
            draw_box(self.stdscr, 0, 0, 3, w, f"KUPIEC I TAWERNA — ZŁOTO: {p.gold} G", a_dim(), double=True)
            tx = 3
            for i, tname in enumerate(tab_names):
                attr = a_sel() if i == tab else a_plain()
                safe_addstr(self.stdscr, 1, tx, f" {tname} ", attr)
                tx += len(tname) + 4

            body_y = 3
            body_h = h - 4

            if tab == 0:
                catalog = get_shop_catalog(p)
                sel = max(0, min(sel, len(catalog) - 1))
                left_w = max(36, w - 42)
                draw_box(self.stdscr, body_y, 0, body_h, left_w, f"TOWARY (Skala Poz. {p.level})", a_dim())
                max_vis = body_h - 3
                start = max(0, sel - max_vis // 2)
                for idx, (iid, price) in enumerate(catalog[start : start + max_vis]):
                    real_i = start + idx
                    it = ITEMS[iid]
                    owned = it.category == "equipment" and (p.item_count(iid) > 0 or iid in p.equipped.values())
                    tag = " [MASZ]" if owned else f" {price}G"
                    line = f" {it.name:<24}{tag:>10}"
                    if real_i == sel:
                        attr = a_sel()
                    elif owned or p.gold < price:
                        attr = a_dim()
                    else:
                        attr = item_name_attr(it)
                    safe_addstr(self.stdscr, body_y + 1 + idx, 2, line[: left_w - 4].ljust(left_w - 4), attr)

                det_x = left_w + 1
                det_w = w - det_x
                eq_box_h = 8 if body_h >= 20 else 0
                top_h = body_h - eq_box_h
                draw_box(self.stdscr, body_y, det_x, top_h, det_w, "OPIS & PORÓWNANIE", a_dim())
                chosen_id, chosen_price = catalog[sel]
                chosen = ITEMS[chosen_id]
                safe_addstr(self.stdscr, body_y + 1, det_x + 2, chosen.name, item_name_attr(chosen) | curses.A_BOLD)
                safe_addstr(
                    self.stdscr,
                    body_y + 2,
                    det_x + 2,
                    f"Cena: {chosen_price} Gold",
                    a_gold(bold=True) if p.gold >= chosen_price else a_red(),
                )
                ry = body_y + 3
                if chosen.category == "equipment":
                    ry = draw_comparison_block(self.stdscr, ry, det_x + 2, det_w - 4, body_y + top_h - 1, p, chosen)
                for line in item_stat_lines(chosen):
                    if ry >= body_y + top_h - 1:
                        break
                    safe_addstr(self.stdscr, ry, det_x + 2, line[: det_w - 4], a_plain())
                    ry += 1
                if eq_box_h > 0:
                    draw_equipped_summary_box(self.stdscr, body_y + top_h, det_x, eq_box_h, det_w, p, highlight_slot=chosen.slot)

            elif tab == 1:
                sel = max(0, min(sel, len(p.inventory) - 1)) if p.inventory else 0
                left_w = max(36, w - 42)
                draw_box(self.stdscr, body_y, 0, body_h, left_w, "TWÓJ PLECAK (50% wartości)", a_dim())
                max_vis = body_h - 3
                start = max(0, sel - max_vis // 2)
                for idx, entry in enumerate(p.inventory[start : start + max_vis]):
                    real_i = start + idx
                    it = entry.item
                    val = sell_price(it.id)
                    qty_s = f" x{entry.quantity}" if entry.quantity > 1 else ""
                    line = f" {it.name}{qty_s:<5} -> +{val}G"
                    attr = a_sel() if real_i == sel else item_name_attr(it)
                    safe_addstr(self.stdscr, body_y + 1 + idx, 2, line[: left_w - 4].ljust(left_w - 4), attr)
                if not p.inventory:
                    safe_addstr(self.stdscr, body_y + 2, 3, "Nie masz nic na sprzedaż.", a_dim())

                det_x = left_w + 1
                det_w = w - det_x
                eq_box_h = 8 if body_h >= 20 else 0
                top_h = body_h - eq_box_h
                draw_box(self.stdscr, body_y, det_x, top_h, det_w, "SZCZEGÓŁY & PORÓWNANIE", a_dim())
                hl_slot: Optional[str] = None
                if p.inventory:
                    chosen = p.inventory[sel].item
                    hl_slot = chosen.slot
                    safe_addstr(self.stdscr, body_y + 1, det_x + 2, chosen.name, item_name_attr(chosen) | curses.A_BOLD)
                    ry = body_y + 2
                    if chosen.category == "equipment":
                        ry = draw_comparison_block(self.stdscr, ry, det_x + 2, det_w - 4, body_y + top_h - 1, p, chosen)
                    for line in item_stat_lines(chosen):
                        if ry >= body_y + top_h - 1:
                            break
                        safe_addstr(self.stdscr, ry, det_x + 2, line[: det_w - 4], a_plain())
                        ry += 1
                if eq_box_h > 0:
                    draw_equipped_summary_box(self.stdscr, body_y + top_h, det_x, eq_box_h, det_w, p, highlight_slot=hl_slot)

            else:
                draw_box(self.stdscr, body_y, 0, body_h, w, "RULETKA O ZŁOTO", a_dim(), double=True)
                spins_left = max(0, ROULETTE_MAX_SPINS_PER_FLOOR - p.roulette_spins_floor)
                safe_addstr(
                    self.stdscr,
                    body_y + 2,
                    4,
                    f"Zakręcenia na tym piętrze: {p.roulette_spins_floor}/{ROULETTE_MAX_SPINS_PER_FLOOR} (pozostało: {spins_left})",
                    a_plain(),
                )
                bal_attr = a_green(bold=True) if p.roulette_balance >= 0 else a_red(bold=True)
                safe_addstr(self.stdscr, body_y + 3, 4, "Bilans hazardzisty: ", a_dim())
                safe_addstr(self.stdscr, body_y + 3, 24, f"{p.roulette_balance:+} Gold", bal_attr)

                wheel_y = body_y + 5
                draw_box(self.stdscr, wheel_y, 4, 4, w - 8, "KOŁO RULETKI", a_dim())
                if last_wheel_num is not None:
                    if last_wheel_col == "zielony":
                        w_attr = curses.color_pair(P_GREEN_BG) | curses.A_BOLD
                    elif last_wheel_col == "czerwony":
                        w_attr = curses.color_pair(P_RED_BG) | curses.A_BOLD
                    else:
                        w_attr = a_sel()
                    res_str = f"  WYNIK: [ {last_wheel_num:02d} — {last_wheel_col.upper()} ]  "
                    safe_addstr(self.stdscr, wheel_y + 1, max(6, (w - len(res_str)) // 2), res_str, w_attr)
                else:
                    safe_addstr(self.stdscr, wheel_y + 1, 8, "Wybierz kolor i stawkę, potem wciśnij [Enter], aby zakręcić!", a_dim())

                safe_addstr(
                    self.stdscr,
                    body_y + 10,
                    4,
                    f"Stawka: [ {r_bet} Gold ]   (←/→ -/+10, -/+ -/+50, [A] All-In)",
                    a_gold(bold=True),
                )
                for i, (_, label, col_attr) in enumerate(r_colors):
                    attr = a_sel() if i == r_color_idx else col_attr
                    prefix = "► " if i == r_color_idx else "  "
                    safe_addstr(self.stdscr, body_y + 12 + i, 6, f"{prefix}{label:<28}", attr)

            safe_addstr(self.stdscr, h - 2, 2, status_msg[: w - 4], a_bold())
            bar = " [1/2/3 lub Tab] Zakładka   [↑/↓] Wybór   [Enter] Kup/Sprzedaj/Zakręć   [Esc] Wyjdź "
            safe_addstr(self.stdscr, h - 1, 0, bar.ljust(w - 1), curses.A_REVERSE)
            self.stdscr.refresh()

            key = self.stdscr.getch()
            if key in (27, ord("q"), ord("Q")):
                return
            if key == ord("1"):
                tab, sel = 0, 0
            elif key == ord("2"):
                tab, sel = 1, 0
            elif key == ord("3"):
                tab = 2
            elif key == 9:
                tab = (tab + 1) % 3
                sel = 0
            elif tab == 0:
                catalog = get_shop_catalog(p)
                if key in (curses.KEY_UP, ord("w"), ord("W")):
                    sel = (sel - 1) % len(catalog)
                elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                    sel = (sel + 1) % len(catalog)
                elif key in (curses.KEY_ENTER, 10, 13):
                    _, status_msg = buy_item(p, catalog[sel][0])
            elif tab == 1:
                if key in (curses.KEY_UP, ord("w"), ord("W")) and p.inventory:
                    sel = (sel - 1) % len(p.inventory)
                elif key in (curses.KEY_DOWN, ord("s"), ord("S")) and p.inventory:
                    sel = (sel + 1) % len(p.inventory)
                elif key in (curses.KEY_ENTER, 10, 13) and p.inventory:
                    _, status_msg = sell_item(p, sel)
            else:
                if key in (curses.KEY_UP, ord("w"), ord("W")):
                    r_color_idx = (r_color_idx - 1) % len(r_colors)
                elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                    r_color_idx = (r_color_idx + 1) % len(r_colors)
                elif key in (curses.KEY_LEFT, ord("a")):
                    r_bet = max(1, r_bet - 10)
                elif key in (curses.KEY_RIGHT, ord("d")):
                    r_bet = min(max(1, p.gold), r_bet + 10)
                elif key == ord("-"):
                    r_bet = max(1, r_bet - 50)
                elif key in (ord("+"), ord("=")):
                    r_bet = min(max(1, p.gold), r_bet + 50)
                elif key == ord("A"):
                    r_bet = max(1, p.gold)
                elif key in (curses.KEY_ENTER, 10, 13):
                    if p.gold >= r_bet and p.roulette_spins_floor < ROULETTE_MAX_SPINS_PER_FLOOR:
                        for step in range(9):
                            fake_n = self.rng.randint(0, 36)
                            fake_c = "ZIELONY" if fake_n == 0 else ("CZERWONY" if fake_n <= 18 else "CZARNY")
                            spin_txt = f"  LOSOWANIE... [ {fake_n:02d} — {fake_c} ]  "
                            safe_addstr(self.stdscr, body_y + 6, max(6, (w - len(spin_txt)) // 2), spin_txt.ljust(34), a_bold())
                            self.stdscr.refresh()
                            time.sleep(0.05 + step * 0.015)
                    res = spin_roulette(p, r_bet, r_colors[r_color_idx][0], rng=self.rng)
                    status_msg = res.message
                    if res.ok:
                        last_wheel_num = res.number
                        last_wheel_col = res.color
                        if p.gold > 0:
                            r_bet = min(r_bet, p.gold)

    # =========================================================================
    # LEVELING / SKILL POINTS
    # =========================================================================

    def screen_leveling(self) -> None:
        assert self.player is not None
        p = self.player
        opts = [
            ("hp", "Witalność    (+20 Maks. HP i +20 HP)"),
            ("atk", "Siła         (+3 Bazowego Ataku)"),
            ("def", "Wytrzymałość (+2 Bazowej Obrony)"),
            ("luck", "Szczęście    (+2% Krytyka, +3% Złota)"),
        ]
        sel = 0
        msg = ""

        while True:
            if not self._check_size():
                continue
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            bw, bh = 62, 18
            bx, by = (w - bw) // 2, (h - bh) // 2
            draw_box(self.stdscr, by, bx, bh, bw, "ROZWÓJ BOHATERA", a_plain(), double=True)

            safe_addstr(
                self.stdscr,
                by + 2,
                bx + 3,
                f"Poziom: {p.level}   XP: {p.xp}/{p.xp_to_next}   Dostępne punkty: {p.skill_points}",
                a_bold(),
            )
            safe_addstr(
                self.stdscr,
                by + 4,
                bx + 3,
                f"HP: {p.hp}/{p.max_hp} | ATK: {p.attack} | DEF: {p.defense} | Kryt: {int(p.crit_chance * 100)}%",
                a_plain(),
            )
            safe_addstr(
                self.stdscr,
                by + 5,
                bx + 3,
                f"Przydzielono -> HP:{p.hp_points}  ATK:{p.atk_points}  DEF:{p.def_points}  SZCZ:{p.luck_points}",
                a_dim(),
            )

            for i, (_, label) in enumerate(opts):
                attr = a_sel() if i == sel else a_plain()
                safe_addstr(self.stdscr, by + 8 + i, bx + 4, f" ▸ {label:<50}", attr)

            if msg:
                safe_addstr(self.stdscr, by + 13, bx + 3, msg[: bw - 6], a_green(bold=True))
            safe_addstr(self.stdscr, by + bh - 2, bx + 3, "[↑/↓] Wybór   [Enter] Przydziel punkt   [Esc/L] Powrót", a_dim())
            self.stdscr.refresh()

            key = self.stdscr.getch()
            if key in (27, ord("l"), ord("L"), ord("q"), ord("Q")):
                return
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % len(opts)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % len(opts)
            elif key in (curses.KEY_ENTER, 10, 13):
                _, msg = p.allocate_skill(opts[sel][0])

    # =========================================================================
    # SAVE / LOAD & HALL OF FAME & HELP & MODALS
    # =========================================================================

    def screen_save_load(self, mode: str) -> Optional[Tuple[Player, DungeonFloor]]:
        sel = 0
        msg = ""
        while True:
            if not self._check_size():
                continue
            saves = list_saves()
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            bw, bh = 66, 13
            bx, by = (w - bw) // 2, (h - bh) // 2
            title = "ZAPISZ GRĘ (SLOTY 1-3)" if mode == "save" else "WCZYTAJ GRĘ (SLOTY 1-3)"
            draw_box(self.stdscr, by, bx, bh, bw, title, a_plain(), double=True)

            for i in range(3):
                info = saves[i]
                if info:
                    row = f" Slot {i + 1}: {info['name']} | Poz.{info['level']} | Piętro {info['floor']} | {info['gold']}G | {info['saved_at']}"
                else:
                    row = f" Slot {i + 1}: — PUSTY —"
                attr = a_sel() if i == sel else a_plain()
                safe_addstr(self.stdscr, by + 3 + i * 2, bx + 2, row[: bw - 4].ljust(bw - 4), attr)

            if msg:
                safe_addstr(self.stdscr, by + bh - 3, bx + 3, msg, a_green(bold=True))
            safe_addstr(self.stdscr, by + bh - 2, bx + 3, "[↑/↓] Slot   [Enter] Zatwierdź   [Esc] Powrót", a_dim())
            self.stdscr.refresh()

            key = self.stdscr.getch()
            if key in (27, ord("q"), ord("Q")):
                return None
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % 3
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % 3
            elif key in (curses.KEY_ENTER, 10, 13):
                slot = sel + 1
                if mode == "save":
                    assert self.player is not None and self.dungeon is not None
                    save_game(slot, self.player, self.dungeon)
                    msg = f"Zapisano grę na Slocie {slot}!"
                    self.push_log(msg)
                else:
                    loaded = load_game(slot)
                    if loaded:
                        return loaded
                    msg = f"Slot {slot} jest pusty!"

    def screen_hall_of_fame(self) -> None:
        entries = load_hall_of_fame()
        while True:
            if not self._check_size():
                continue
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            draw_box(self.stdscr, 1, 2, h - 2, w - 4, "SALA CHWAŁY — TOP BOHATEROWIE", a_dim(), double=True)
            header = f"{'#':<3} {'Bohater':<16} {'Piętro':<7} {'Poz.':<5} {'Bossy':<6} {'Złoto':<8} {'Ruletka':<10} {'Status'}"
            safe_addstr(self.stdscr, 3, 4, header[: w - 8], a_bold())
            safe_addstr(self.stdscr, 4, 4, "─" * min(len(header) + 6, w - 8), a_dim())

            if not entries:
                safe_addstr(self.stdscr, 6, 4, "Brak wpisów. Zagraj, aby zapisać się w historii lochów!", a_dim())
            else:
                for i, e in enumerate(entries[: h - 9], start=1):
                    rb = int(e.get("roulette_balance", 0))
                    row = (
                        f"{i:<3} {str(e.get('name', '?')):<16} {int(e.get('floor', 1)):<7} "
                        f"{int(e.get('level', 1)):<5} {int(e.get('bosses', 0)):<6} {int(e.get('gold', 0)):<8} "
                        f"{f'{rb:+d}G':<10} {e.get('status', '')}"
                    )
                    attr = a_gold(bold=True) if i == 1 else a_plain()
                    safe_addstr(self.stdscr, 5 + i - 1, 4, row[: w - 8], attr)

            safe_addstr(self.stdscr, h - 3, 4, "[Enter / Esc] Powrót do menu", a_dim())
            self.stdscr.refresh()
            key = self.stdscr.getch()
            if key in (27, 10, 13, curses.KEY_ENTER, ord("q"), ord("Q")):
                return

    def screen_help(self) -> None:
        lines = [
            "STEROWANIE:",
            "  WASD / Strzałki — poruszanie się po lochu",
            "  Enter / Spacja  — interakcja z pokojem / potwierdzenie",
            "  I lub Tab       — Ekwipunek (6 slotów) i Plecak",
            "  C               — Crafting (Kuźnia)",
            "  L               — Przydzielanie punktów umiejętności",
            "  K               — Zapis gry (3 sloty)",
            "  T               — Przełącz tryb kolorów (Motyw / Stałe 256 / Mono)",
            "",
            "WALKA Z WIELOMA PRZECIWNIKAMI:",
            "  ← / → lub Tab   — przełączanie aktywnego celu (► CEL ◄)",
            "  [1] Atak / [2] Silny Cios — uderza wybranego wroga",
            "  [3] Zamach (WSZYSCY)      — atak obszarowy na całą grupę!",
            "",
            "SYMBOLE NA MAPIE:",
            "  @ Ty   E Wróg   $ Skarb   M Kupiec/Ruletka   C Kuźnia",
            "  ? Los  B Boss   W World Boss   > Zejście niżej",
        ]
        self.show_event_modal("POMOC — IT'S NOT THAT EASY", "forge", lines)

    def screen_game_over(self) -> None:
        assert self.player is not None
        p = self.player
        record_hall_of_fame(p, status="Poległy")
        lines = [
            f"Bohater {p.name} poległ na Piętrze {p.floor}...",
            "",
            f"Osiągnięty poziom:    {p.level}",
            f"Pokonani wrogowie:    {p.enemies_slain}",
            f"Pokonane Bossy:       {p.bosses_slain} (World Bossy: {p.world_bosses_slain})",
            f"Zebrane Złoto:        {p.gold} G",
            f"Bilans Ruletki:       {p.roulette_balance:+} G",
            "",
            "Twój wynik zapisano w Sali Chwały!",
        ]
        self.show_event_modal("KONIEC GRY — IT WASN'T THAT EASY", "skull", lines)

    def confirm_dialog(self, question: str) -> bool:
        sel = 0
        while True:
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            bw = min(w - 4, max(46, len(question) + 6))
            bh = 8
            bx, by = (w - bw) // 2, (h - bh) // 2
            draw_box(self.stdscr, by, bx, bh, bw, "POTWIERDZENIE", a_plain(), double=True)
            safe_addstr(self.stdscr, by + 2, bx + 3, question[: bw - 6], a_bold())
            yes_attr = a_sel() if sel == 0 else a_plain()
            no_attr = a_sel() if sel == 1 else a_plain()
            safe_addstr(self.stdscr, by + 5, bx + bw // 2 - 12, " [ TAK ] ", yes_attr)
            safe_addstr(self.stdscr, by + 5, bx + bw // 2 + 3, " [ NIE ] ", no_attr)
            self.stdscr.refresh()
            key = self.stdscr.getch()
            if key in (curses.KEY_LEFT, curses.KEY_RIGHT, ord("a"), ord("d"), 9):
                sel = 1 - sel
            elif key in (ord("t"), ord("T"), ord("y"), ord("Y")):
                return True
            elif key in (ord("n"), ord("N"), 27):
                return False
            elif key in (curses.KEY_ENTER, 10, 13):
                return sel == 0

    def show_event_modal(self, title: str, art_key: str, lines: List[str]) -> None:
        while True:
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            sprite = get_sprite(art_key)
            show_sprite = len(lines) <= 10
            content_h = len(lines) + (len(sprite) + 2 if show_sprite else 0)
            bw = min(w - 4, max(54, max((len(l) for l in lines), default=30) + 6))
            bh = min(h - 2, content_h + 6)
            bx, by = (w - bw) // 2, (h - bh) // 2
            draw_box(self.stdscr, by, bx, bh, bw, title, a_plain(), double=True)
            cy = by + 2
            if show_sprite:
                for sline in sprite:
                    if cy >= by + bh - 3:
                        break
                    safe_addstr(self.stdscr, cy, bx + (bw - len(sline)) // 2, sline, a_plain())
                    cy += 1
                cy += 1
            for line in lines:
                if cy >= by + bh - 2:
                    break
                safe_addstr(self.stdscr, cy, bx + 3, line[: bw - 6], a_plain())
                cy += 1
            safe_addstr(self.stdscr, by + bh - 2, bx + 3, "[Enter / Spacja] Kontynuuj", a_bold())
            self.stdscr.refresh()
            key = self.stdscr.getch()
            if key in (curses.KEY_ENTER, 10, 13, ord(" "), 27):
                return

    def show_choice_modal(
        self, title: str, art_key: str, desc: List[str], choices: List[str]
    ) -> int:
        sel = 0
        while True:
            self.stdscr.erase()
            h, w = self.stdscr.getmaxyx()
            sprite = get_sprite(art_key)
            bw = min(w - 4, 68)
            bh = min(h - 2, len(sprite) + len(desc) + len(choices) + 8)
            bx, by = (w - bw) // 2, (h - bh) // 2
            draw_box(self.stdscr, by, bx, bh, bw, title, a_plain(), double=True)
            cy = by + 2
            for sline in sprite:
                safe_addstr(self.stdscr, cy, bx + (bw - len(sline)) // 2, sline, a_plain())
                cy += 1
            cy += 1
            for dline in desc:
                safe_addstr(self.stdscr, cy, bx + 3, dline[: bw - 6], a_plain())
                cy += 1
            cy += 1
            for i, opt in enumerate(choices):
                attr = a_sel() if i == sel else a_plain()
                safe_addstr(self.stdscr, cy + i, bx + 4, f" ▸ {opt}"[: bw - 8].ljust(bw - 8), attr)
            self.stdscr.refresh()
            key = self.stdscr.getch()
            if key in (curses.KEY_UP, ord("w"), ord("W")):
                sel = (sel - 1) % len(choices)
            elif key in (curses.KEY_DOWN, ord("s"), ord("S")):
                sel = (sel + 1) % len(choices)
            elif key in (curses.KEY_ENTER, 10, 13):
                return sel


def run_app(color_mode: str = "theme") -> None:
    locale.setlocale(locale.LC_ALL, "")
    curses.wrapper(lambda stdscr: TerminalRPGApp(stdscr, color_mode=color_mode).run())
