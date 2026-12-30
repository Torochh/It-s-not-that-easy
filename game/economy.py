"""Shop, selling, Gold Roulette, Treasure rooms, and Mystery / 8-Ball events."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

from game.data import (
    EIGHT_BALL_RESPONSES,
    ITEMS,
    MYTHIC_DROP_IDS,
    SHOP_ITEM_IDS,
)
from game.models import Player, scaled_shop_price


ROULETTE_MAX_SPINS_PER_FLOOR = 10


def get_shop_catalog(player: Player) -> List[Tuple[str, int]]:
    """Returns list of (item_id, scaled_price) sorted by category and tier."""
    cat_order = {"consumable": 0, "equipment": 1, "material": 2}
    ids = sorted(
        SHOP_ITEM_IDS,
        key=lambda iid: (cat_order.get(ITEMS[iid].category, 9), ITEMS[iid].tier, ITEMS[iid].price),
    )
    return [(iid, scaled_shop_price(ITEMS[iid].price, player.level)) for iid in ids]


def buy_item(player: Player, item_id: str) -> Tuple[bool, str]:
    if item_id not in ITEMS or not ITEMS[item_id].shop:
        return False, "Brak takiego towaru w sklepie."
    item = ITEMS[item_id]
    price = scaled_shop_price(item.price, player.level)
    if player.gold < price:
        return False, f"Za mało złota! Potrzebujesz {price} Gold."
    if item.category == "equipment":
        already_owned = player.item_count(item_id) > 0 or item_id in player.equipped.values()
        if already_owned:
            return False, f"Już posiadasz {item.name}!"
    player.gold -= price
    player.add_item(item_id, 1)
    return True, f"Kupiono {item.name} za {price} Gold."


def sell_price(item_id: str) -> int:
    item = ITEMS[item_id]
    return max(5, item.price // 2)


def sell_item(player: Player, inv_index: int) -> Tuple[bool, str]:
    if not (0 <= inv_index < len(player.inventory)):
        return False, "Brak wybranego przedmiotu."
    entry = player.inventory[inv_index]
    item = entry.item
    val = sell_price(item.id)
    entry.quantity -= 1
    if entry.quantity <= 0:
        player.inventory.pop(inv_index)
    player.gold += val
    return True, f"Sprzedano {item.name} za +{val} Gold."


@dataclass
class RouletteResult:
    ok: bool
    message: str
    number: int = 0
    color: str = ""  # czerwony, czarny, zielony
    won: bool = False
    delta_gold: int = 0


def spin_roulette(
    player: Player,
    bet: int,
    chosen_color: str,
    rng: Optional[random.Random] = None,
) -> RouletteResult:
    """Gold Roulette adapted from dc_bot /ruletka_gold."""
    if chosen_color not in ("czerwony", "czarny", "zielony"):
        return RouletteResult(False, "Nieprawidłowy kolor!")
    if player.roulette_spins_floor >= ROULETTE_MAX_SPINS_PER_FLOOR:
        return RouletteResult(
            False,
            f"Limit {ROULETTE_MAX_SPINS_PER_FLOOR} zakręceń na to piętro wykorzystany! Zejdź głębiej.",
        )
    if bet <= 0:
        return RouletteResult(False, "Stawka musi być większa od 0!")
    if player.gold < bet:
        return RouletteResult(False, f"Nie stać Cię! Masz {player.gold} Gold.")

    r = rng or random.Random()
    player.roulette_spins_floor += 1
    num = r.randint(0, 36)
    if num == 0:
        color = "zielony"
    elif 1 <= num <= 18:
        color = "czerwony"
    else:
        color = "czarny"

    if chosen_color == color:
        mult = 14 if color == "zielony" else 2
        payout = bet * mult
        profit = payout - bet
        player.gold += profit
        player.roulette_balance += profit
        return RouletteResult(
            ok=True,
            message=f"WYGRANA! Wypadło {num} ({color})! Zyskujesz +{profit} Gold (wypłata {payout})!",
            number=num,
            color=color,
            won=True,
            delta_gold=profit,
        )

    player.gold -= bet
    player.roulette_balance -= bet
    return RouletteResult(
        ok=True,
        message=f"PRZEGRANA! Wypadło {num} ({color}). Tracisz -{bet} Gold.",
        number=num,
        color=color,
        won=False,
        delta_gold=-bet,
    )


def open_treasure_room(
    player: Player, rng: Optional[random.Random] = None
) -> Tuple[str, List[str]]:
    """Resolve opening a treasure chest room. Returns (title, lines)."""
    r = rng or random.Random()
    base_gold = r.randint(45, 95) + player.floor * 35
    gained_gold = player.gain_gold(base_gold)
    lines = [f"Otwierasz masywną skrzynię i znajdujesz +{gained_gold} Złota!"]

    # Bonus item roll
    roll = r.random()
    if roll < 0.06 and player.floor >= 2 and MYTHIC_DROP_IDS:
        item_id = r.choice(MYTHIC_DROP_IDS)
        player.add_item(item_id, 1)
        lines.append(f"NIESAMOWITE! W podwójnym dnie lśni MITYK: {ITEMS[item_id].name}!")
    elif roll < 0.45:
        pool = [
            iid
            for iid, it in ITEMS.items()
            if it.category == "consumable" and it.tier <= min(3, player.floor + 1)
        ]
        item_id = r.choice(pool)
        qty = r.randint(1, 2)
        player.add_item(item_id, qty)
        lines.append(f"Dodatkowo zdobywasz: {ITEMS[item_id].name} x{qty}!")
    else:
        pool = [iid for iid, it in ITEMS.items() if it.category == "material" and it.rarity in ("common", "uncommon")]
        item_id = r.choice(pool)
        qty = r.randint(2, 3)
        player.add_item(item_id, qty)
        lines.append(f"Wewnątrz były materiały kowalskie: {ITEMS[item_id].name} x{qty}!")

    return "SKARBIEC LOCHÓW", lines


@dataclass
class MysteryOutcome:
    title: str
    art_key: str
    lines: List[str]
    trigger_ambush: bool = False


def consult_eight_ball(
    player: Player, rng: Optional[random.Random] = None
) -> MysteryOutcome:
    """Magic 8-Ball Shrine from dc_bot /magic8ball with RPG blessing/curse."""
    r = rng or random.Random()
    cat = r.choice(["tak", "moze", "nie"])
    answer = r.choice(EIGHT_BALL_RESPONSES[cat])
    lines = [
        f'Mistyczna Kula 8-Ball przemawia: "{answer}"',
        "",
    ]
    if cat == "tak":
        bonus_gold = player.gain_gold(40 + player.floor * 25)
        healed = player.heal(int(player.max_hp * 0.45))
        lines.append(f"Zielona aura otacza Cię: +{healed} HP oraz +{bonus_gold} Złota!")
        return MysteryOutcome("KAPLICZKA KULI 8-BALL [TAK]", "eightball", lines)
    if cat == "moze":
        player.add_item("potion_attack", 1)
        player.add_item("iron_ingot", 2)
        lines.append("Złoty pył materializuje: Mikstura Ataku x1 oraz Sztabka Żelaza x2.")
        return MysteryOutcome("KAPLICZKA KULI 8-BALL [MOŻE]", "eightball", lines)

    # "nie" -> mild curse / ambush warning
    dmg = max(5, int(player.max_hp * 0.12))
    player.hp = max(1, player.hp - dmg)
    lines.append(f"Czerwona iskra rani Cię za -{dmg} HP... ale kula zostawia 1x Antidotum.")
    player.add_item("antidote", 1)
    return MysteryOutcome("KAPLICZKA KULI 8-BALL [NIE]", "eightball", lines)


def resolve_mystery_event(
    player: Player, choice: int, event_kind: str, rng: Optional[random.Random] = None
) -> MysteryOutcome:
    """Resolve interactive choice in a '?' Mystery room."""
    r = rng or random.Random()
    if event_kind == "eightball":
        if choice == 0:
            return consult_eight_ball(player, r)
        return MysteryOutcome(
            "KAPLICZKA KULI 8-BALL",
            "eightball",
            ["Omijasz zagadkową kulę i ruszasz dalej."],
        )

    if event_kind == "blood_altar":
        if choice == 0:
            cost = max(10, int(player.max_hp * 0.22))
            if player.hp <= cost:
                return MysteryOutcome(
                    "OŁTARZ KRWI",
                    "demon",
                    ["Masz za mało HP, by złożyć krwawą ofiarę!"],
                )
            player.hp -= cost
            player.base_atk += 2
            return MysteryOutcome(
                "OŁTARZ KRWI",
                "demon",
                [
                    f"Składasz ofiarę z -{cost} HP.",
                    "Mroczna energia na stałe wzmacnia Twoją broń: +2 Bazowego Ataku!",
                ],
            )
        return MysteryOutcome("OŁTARZ KRWI", "demon", ["Zostawiasz ołtarz w spokoju."])

    # "giga_pech" / Bandit Ambush from dc_bot
    if choice == 0:
        ransom = max(15, int(player.gold * 0.20))
        if player.gold >= ransom:
            player.gold -= ransom
            return MysteryOutcome(
                "NAPAD W CIEMNOŚCI",
                "goblin",
                [f"Rzucasz bandytom {ransom} Złota i bezpiecznie odchodzisz."],
            )
        return MysteryOutcome(
            "NAPAD W CIEMNOŚCI",
            "goblin",
            ["Nie masz złota! Bandyci rzucają się do ataku!"],
            trigger_ambush=True,
        )
    if choice == 1:
        return MysteryOutcome(
            "NAPAD W CIEMNOŚCI",
            "goblin",
            ["Dobywasz broni i stajesz do walki z rabusiami!"],
            trigger_ambush=True,
        )
    # choice == 2: test luck (classic dc_bot GIGA PECH vs JACKPOT)
    if r.random() < 0.55:
        gold = player.gain_gold(60 + player.floor * 30)
        return MysteryOutcome(
            "SPRYTNY MANEWR!",
            "chest",
            [f"Przechytrzasz zasadzkę i zgarniasz łup rabusiów: +{gold} Złota!"],
        )
    lost_hp = max(8, int(player.hp * 0.30))
    lost_gold = int(player.gold * 0.25)
    player.hp = max(1, player.hp - lost_hp)
    player.gold -= lost_gold
    return MysteryOutcome(
        "GIGA PECH!",
        "skull",
        [
            "Pułapka zadziałała!",
            f"Tracisz -{lost_hp} HP oraz -{lost_gold} Złota...",
        ],
    )
