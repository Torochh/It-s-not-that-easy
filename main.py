import pygame
import random

pygame.init()

# Ustawienia ekranu
screen_width = 1920
screen_height = 1080
screen = pygame.display.set_mode((screen_width, screen_height))
pygame.display.set_caption("It's not that easy")

# Globalny stan gry: "exploring", "fighting", "leveling", "inside_room"
game_state = "exploring"

# Globalna zmienna do obsługi pokoju (dla stanu inside_room)
current_room = None

# Kolory
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

# Opisy przedmiotów, receptury i właściwości pozostają bez zmian...
ITEM_DESCRIPTIONS = {
    "Bleeding Axe": "Topór, który powoduje krwawienie.\nZadaje dodatkowe obrażenia przez kolejne tury.",
    "Leather Armor": "Skórzana zbroja,\nzapewniająca podstawową ochronę.",
    "Rusted Dagger": "Zardzewiały sztylet o niskiej sile ataku,\nale bardzo szybki.",
    "Potion of Heal": "Mikstura lecznicza,\nprzywracająca część Twojego zdrowia.",
    "Potion of Armor": "Mikstura zwiększająca ochronę,\nna krótki czas podnosząca obronę.",
    "Potion of Atack": "Mikstura zwiększająca siłę ataku,\npozwalająca zadać większe obrażenia.",
    "Water Flask": "Flask with Water",
    "Slime Core": "Core of Slime",
    "Cyklop's Core": "Core of Cyklop",
    "Rat's Core": "Core of Rat",
    "Ghost Core": "Core of Ghost",
    "Sucubus Core": "Core of Sucubus",
    "Fire Elemental Core": "Core of Fire Elemental",
    "Ice Elemental Core": "Core of Ice Elemental",
    "Vial of Blood": "Vial with Blood",
    "Iron Armor": "Iron Armor, stron but \nnot that strong",
    "Poison Dagger": "Fast and can apply poison",
    "Greatsword": "Heavy and strong",
    "Dragon Scale": "Rare and very usefull to create armor",
    "Dragon Claw": "Rare and very usefull to create weapon",
    "Golem Core": {"stackable": True},
    "Demon Lord's Horn": {"stackable": True},
    "Demon Lord's Heart": {"stackable": True},
}
CRAFTING_RECIPES = {
    "Iron Armor": {"Iron Ingot": 3, "Leather Armor": 1},
    "Dragon Armor": {"Dragon Scale": 1, "Iron Armor": 1},
    "Poison Dagger": {"Sucubus Core": 1, "Vial of Blood": 2, "Rusted Dagger": 1},
    "Greatsword": {"Iron Ingot": 5, "Bone": 2},
    "Potion of Heal": {"Slime Core": 1, "Water Flask": 1},
    "Potion of Atack": {"Sucubus Core": 1, "Water Flask": 1},
    "Potion of Defense": {"Cysklop's Core": 1, "Water Flask": 1},
    "Fire Sword" : {"Fire Elemental Core": 1, "Old Sword": 1},
    "Ice Bow" : {"Ice Elemental Core": 1, "Old Bow": 1},
    "Dragon Scythe": {"Dragon Claw": 1, "Iron Ingot": 3},
    "Old Sword": {"Bone": 2, "Iron Ingot" : 2},
    "Rusted Dagger": {"Bone": 1, "Iron Ingot": 1},

}
ITEM_PROPERTIES = {
    "Bleeding Axe": {"stackable": False},
    "Leather Armor": {"stackable": False},
    "Rusted Dagger": {"stackable": False},
    "Potion of Heal": {"stackable": True},
    "Potion of Armor": {"stackable": True},
    "Potion of Atack": {"stackable": True},
    "Water Flask": {"stackable": True},
    "Slime Core": {"stackable": True},
    "Cyklop's Core": {"stackable": True},
    "Rat's Core": {"stackable": True},
    "Ghost Core": {"stackable": True},
    "Sucubus Core": {"stackable": True},
    "Fire Elemental Core": {"stackable" : True},
    "Ice Elemental Core": {"stackable" : True},
    "Vial of Blood": {"stackable": True},
    "Iron Armor": {"stackable": False},
    "Poison Dagger": {"stackable": False},
    "Greatsword": {"stackable": False},
    "Demon's Cloak": {"stackable": False},
    "Dragon Scale": {"stackable": True},
    "Dragon Claw": {"stackable": True},
    "Golem Core": {"stackable": True},
    "Demon Core":{"stackable": True},
    "Demon Lord's Horn": {"stackable": True},
    "Demon Lord's Heart": {"stackable": True},


}

# Opcje przy poziomowaniu
leveling_options = ["Increase HP", "Increase Attack", "Increase Defense", "Exit"]
leveling_selected_index = 0

# === GLOBALNA LISTA BOSSÓW ===
BOSS_LIST = [
    {
        "name": "Dragon",
        "base_hp": 200,
        "base_attack": 25,
        "loot_table": {"Dragon Scale": 50, "Dragon Claw": 30, "Treasure": 20},
        "base_loot_chance": 100
    },
    {
        "name": "Golem",
        "base_hp": 250,
        "base_attack": 20,
        "loot_table": {"Golem Core": 50, "Rock": 50},
        "base_loot_chance": 100
    },
    {
        "name": "Demon Lord",
        "base_hp": 220,
        "base_attack": 15,
        "loot_table": {"Demon Horn": 50, "Demon Heart": 50},
        "base_loot_chance": 100
    }
]


# === Klasy ===

class Item:
    def __init__(self, name, quantity=1, stackable=True):
        self.name = name
        self.quantity = quantity
        self.stackable = ITEM_PROPERTIES.get(name, {}).get("stackable", True)

    def add(self, count=1):
        if self.stackable:
            self.quantity += count
        else:
            self.quantity = 1

    def remove(self, count=1):
        if self.stackable:
            self.quantity -= count
            if self.quantity < 0:
                self.quantity = 0
        else:
            self.quantity = 0

    def __str__(self):
        if self.stackable and self.quantity > 1:
            return f"{self.name} (x{self.quantity})"
        return self.name


class Player:
    def __init__(self, x, y, width, height, speed):
        # Pozycja i ruch
        self.x = x
        self.y = y
        self.speed = speed
        self.width = width
        self.height = height

        # Statystyki walki
        self.hp = 100
        self.max_hp = 100
        self.attack = 10
        self.base_attack = 1000
        self.max_attack =99
        self.defense = 5
        self.base_defense = 5
        self.max_defense = 10
        self.stunned = False

        # Atrybuty levelowania
        self.level = 1
        self.experience = 0
        self.experience_to_next = 100
        self.skill_points = 0
        self.hp_allocated = 0
        self.attack_allocated = 0
        self.defense_allocated = 0

        # Ekwipunek – lista obiektów Item
        self.inventory = [
            Item("Bleeding Axe", 1),
            Item("Leather Armor", 1),
            Item("Rusted Dagger", 1),
            Item("Potion of Heal", 3),
            Item("Potion of Armor", 1),
            Item("Potion of Atack", 1),
            Item("Water Flask", 1),
            Item("Slime Core", 2),
            Item("Sucubus Core", 1),
            Item("Vial of Blood", 2)
        ]
        self.inventory_open = False
        self.selected_item_index = 0

        # Atrybuty craftingu
        self.crafting_open = False
        self.crafting_selected_index = 0

        # Obraz postaci – upewnij się, że "player.png" znajduje się w folderze projektu
        self.player_image = pygame.image.load(r'/home/Torochh/Magazyn/git/GitHub/It-s-not-that-easy/player.png' \
        '')
        self.player_image = pygame.transform.scale(self.player_image, (100, 100))
        self.equipped_weapon = None
        self.equipped_armor = None
        self.status_effects = {}
        self.effects_processed = False

    def gain_experience(self, xp):
        self.experience += xp
        print(f"Zdobyto {xp} XP!")
        while self.experience >= self.experience_to_next:
            self.experience -= self.experience_to_next
            self.level_up()

    def level_up(self):
        self.level += 1
        self.skill_points += 2
        print(f"Awans! Poziom {self.level}.\nMasz {self.skill_points} punktów umiejętności.")
        self.experience_to_next = int(100 * (1.2 ** self.level))

    def allocate_skill_point(self, stat, points=1):
        if self.skill_points < points:
            print("Brak wystarczających punktów umiejętności!")
            return
        self.skill_points -= points
        if stat.lower() == "hp":
            self.max_hp += 10 * points
            self.hp += 10 * points
            self.hp_allocated += points
        elif stat.lower() == "attack":
            self.base_attack += 1 * points
            self.attack_allocated += points
        elif stat.lower() == "defense":
            self.base_defense += 1 * points
            self.defense_allocated += points
        print(f"Przydzielono {points} punkt(y) do {stat}.")

    def draw_leveling_ui(self, screen, selected_index):
        overlay = pygame.Surface((screen_width, screen_height))
        overlay.set_alpha(200)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))

        panel_rect = pygame.Rect(500, 300, 600, 400)
        pygame.draw.rect(screen, (50, 50, 50), panel_rect)
        pygame.draw.rect(screen, (200, 200, 200), panel_rect, 5)

        font_title = pygame.font.Font(None, 48)
        title = font_title.render("Allocate Skill Points", True, WHITE)
        screen.blit(title, (panel_rect.x + 20, panel_rect.y + 20))

        font_small = pygame.font.Font(None, 36)

        level_text = font_small.render(f"Level: {player.level}", True, WHITE)
        screen.blit(level_text, (panel_rect.x + 20, panel_rect.y + 70))

        available_text = font_small.render(f"Available Points: {player.skill_points}", True, WHITE)
        screen.blit(available_text, (panel_rect.x + 20, panel_rect.y + 110))

        hp_allocated_text = font_small.render(f"HP Points: {player.hp_allocated}", True, WHITE)
        screen.blit(hp_allocated_text, (panel_rect.x + 20, panel_rect.y + 150))

        attack_allocated_text = font_small.render(f"Attack Points: {player.attack_allocated}", True, WHITE)
        screen.blit(attack_allocated_text, (panel_rect.x + 20, panel_rect.y + 190))

        defense_allocated_text = font_small.render(f"Defense Points: {player.defense_allocated}", True, WHITE)
        screen.blit(defense_allocated_text, (panel_rect.x + 20, panel_rect.y + 230))

        hp_text = font_small.render(f"HP: {player.hp}/{player.max_hp}", True, WHITE)
        screen.blit(hp_text, (panel_rect.x + 20, panel_rect.y + 270))

        attack_text = font_small.render(f"Attack: {player.base_attack}", True, WHITE)
        screen.blit(attack_text, (panel_rect.x + 20, panel_rect.y + 310))

        defense_text = font_small.render(f"Defense: {player.base_defense}", True, WHITE)
        screen.blit(defense_text, (panel_rect.x + 20, panel_rect.y + 350))

        options = leveling_options
        start_y = panel_rect.y + 150
        for i, option in enumerate(options):
            color = (255, 255, 0) if i == selected_index else WHITE
            option_text = font_small.render(option, True, color)
            screen.blit(option_text, (panel_rect.x + 350, start_y + i * 40))
        # Flip wykonywany jest w głównej pętli


    def add_item(self, new_item):
        if new_item.stackable:
            for item in self.inventory:
                if item.name == new_item.name:
                    item.add(new_item.quantity)
                    return
        self.inventory.append(new_item)

    def move(self, keys):
        if keys[pygame.K_w]:
            self.y -= self.speed
        if keys[pygame.K_s]:
            self.y += self.speed
        if keys[pygame.K_a]:
            self.x -= self.speed
        if keys[pygame.K_d]:
            self.x += self.speed

    def toggle_inventory(self):
        self.inventory_open = not self.inventory_open

    def draw_inventory(self, screen):
        inv_rect = pygame.Rect(200, 100, 600, 500)
        screen.fill((50, 50, 50))
        font = pygame.font.Font(None, 36)
        pygame.draw.rect(screen, (50, 50, 50), inv_rect)
        pygame.draw.rect(screen, (200, 200, 200), inv_rect, 5)

        text = font.render("INVENTORY", True, (255, 255, 255))
        screen.blit(text, (inv_rect.x + 20, inv_rect.y + 20))

        stats = [
            f"Level: {self.level}",
            f"XP: {self.experience}/{self.experience_to_next}",
            f"Skill Points: {self.skill_points}",
            f"HP: {self.hp}/{self.max_hp}",
            f"Attack: {self.attack}",
            f"Defense: {self.defense}",
            f"Weapon: {self.equipped_weapon if self.equipped_weapon else 'None'}",
            f"Armor: {self.equipped_armor if self.equipped_armor else 'None'}"
        ]
        y_offset = inv_rect.y + 50
        for stat in stats:
            stat_text = font.render(stat, True, (255, 255, 255))
            screen.blit(stat_text, (inv_rect.x + 20, y_offset))
            y_offset += 30

        y_offset += 20
        max_visible_items = 5
        start_index = max(0, self.selected_item_index - (max_visible_items // 2))
        end_index = min(len(self.inventory), start_index + max_visible_items)

        for i in range(start_index, end_index):
            color = (255, 255, 255) if i != self.selected_item_index else (255, 255, 0)
            item_text = font.render(str(self.inventory[i]), True, color)
            screen.blit(item_text, (inv_rect.x + 20, y_offset))
            y_offset += 40

        if start_index > 0:
            screen.blit(font.render("⬆️", True, (255, 255, 255)), (inv_rect.x + 280, inv_rect.y + 40))
        if end_index < len(self.inventory):
            screen.blit(font.render("⬇️", True, (255, 255, 255)), (inv_rect.x + 280, inv_rect.y + 460))

        description_rect = pygame.Rect(inv_rect.right + 20, inv_rect.y, 300, 400)
        pygame.draw.rect(screen, (30, 30, 30), description_rect)
        pygame.draw.rect(screen, (200, 200, 200), description_rect, 3)

        if self.inventory:
            selected_item = self.inventory[self.selected_item_index]
            description = ITEM_DESCRIPTIONS.get(selected_item.name, "Brak opisu")
            font_desc = pygame.font.Font(None, 24)
            lines = description.split("\n")
            y_line = description_rect.y + 10
            for line in lines:
                desc_text = font_desc.render(line, True, WHITE)
                screen.blit(desc_text, (description_rect.x + 10, y_line))
                y_line += font_desc.get_linesize() + 5

        pygame.display.flip()

    def use_item(self, index):
        if len(self.inventory) == 0 or index < 0 or index >= len(self.inventory):
            return
        item = self.inventory[index]

        weapons = {"Old Bow": 2, "Old Sword": 2,"Rusted Dagger": 1, "Fire Sword": 5, "Greatsword": 7, "Bleeding Axe": 8, "Cyklop's Club": 8,
                   "Poison Dagger": 4, "Ice Bow": 6,"Dragon Scythe": 12}
        armors = {"Leather Armor": 3, "Iron Armor": 5,"Demon's Cloak": 6,"Dragon Armor": 15}

        if item.name in ["Potion of Heal", "Potion of Armor", "Potion of Atack"]:
            if item.name == "Potion of Heal":
                self.hp = min(self.max_hp, self.hp + random.randint(1, 50))
                print(f"Użyto {item.name}. HP: {self.hp}/{self.max_hp}")
            elif item.name == "Potion of Armor":
                self.defense = min(self.max_defense, self.defense + random.randint(1, 5))
                print(f"Użyto {item.name}. Obrona: {self.defense}/{self.max_defense}")
            elif item.name == "Potion of Atack":
                self.attack = min(self.max_attack, self.attack + random.randint(1, 20))
                print(f"Użyto {item.name}. Atak: {self.attack}/{self.max_attack}")
            item.remove(1)
            if item.quantity <= 0:
                self.inventory.pop(index)
            if self.selected_item_index >= len(self.inventory):
                self.selected_item_index = max(0, len(self.inventory) - 1)
            return

        if item.name in weapons:
            if self.equipped_weapon == item.name:
                print(f"Unequipped {item.name}")
                self.add_item(Item(self.equipped_weapon, 1, stackable=False))
                self.equipped_weapon = None
                self.attack = self.base_attack
                self.inventory.pop(index)
                if self.selected_item_index >= len(self.inventory):
                    self.selected_item_index = max(0, len(self.inventory) - 1)
                return
            else:
                if self.equipped_weapon is not None:
                    self.add_item(Item(self.equipped_weapon, 1, stackable=False))
                self.equipped_weapon = item.name
                self.attack = self.base_attack + weapons[item.name]
                print(f"Equipped {item.name} as weapon.")
        elif item.name in armors:
            if self.equipped_armor == item.name:
                print(f"Unequipped {item.name}")
                self.add_item(Item(self.equipped_armor, 1, stackable=False))
                self.equipped_armor = None
                self.defense = self.base_defense
                self.inventory.pop(index)
                if self.selected_item_index >= len(self.inventory):
                    self.selected_item_index = max(0, len(self.inventory) - 1)
                return
            else:
                if self.equipped_armor is not None:
                    self.add_item(Item(self.equipped_armor, 1, stackable=False))
                self.equipped_armor = item.name
                self.defense = self.base_defense + armors[item.name]
                print(f"Equipped {item.name} as armor.")
        else:
            print("Nie można założyć tego przedmiotu.")
            return

        self.inventory.pop(index)
        if self.selected_item_index >= len(self.inventory):
            self.selected_item_index = max(0, len(self.inventory) - 1)

    def craft_item(self, selected_recipe):
        if selected_recipe not in CRAFTING_RECIPES:
            print("Niepoprawny przepis")
            return
        required_items = CRAFTING_RECIPES[selected_recipe]
        for ingredient, amount in required_items.items():
            if sum(inv_item.quantity for inv_item in self.inventory if inv_item.name == ingredient) < amount:
                print("Brak wymaganych składników")
                return
        for ingredient, amount in required_items.items():
            for _ in range(amount):
                for inv_item in self.inventory:
                    if inv_item.name == ingredient:
                        self.inventory.remove(inv_item)
                        break
        self.add_item(Item(selected_recipe, 1))
        print(f"Stworzono {selected_recipe}")

    def draw_crafting_ui(self, screen):
        # Rysowanie półprzezroczystego tła
        overlay = pygame.Surface((screen_width, screen_height))
        overlay.set_alpha(200)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))

        # Panel główny craftingu
        panel_rect = pygame.Rect(500, 300, 600, 400)
        pygame.draw.rect(screen, (50, 50, 50), panel_rect)
        pygame.draw.rect(screen, (200, 200, 200), panel_rect, 5)

        # Tytuł panelu
        font_title = pygame.font.Font(None, 48)
        title = font_title.render("Crafting Menu", True, WHITE)
        screen.blit(title, (panel_rect.x + 20, panel_rect.y + 20))

        font_small = pygame.font.Font(None, 36)
        start_y = panel_rect.y + 80

        # Przygotowanie listy receptur:
        all_recipes = list(CRAFTING_RECIPES.keys())
        craftable_list = []
        not_craftable_list = []
        for recipe in all_recipes:
            # Sprawdzenie, czy gracz ma wszystkie wymagane składniki:
            can_craft = all(
                sum(item.quantity for item in self.inventory if item.name == req_item) >= amount
                for req_item, amount in CRAFTING_RECIPES[recipe].items()
            )
            if can_craft:
                craftable_list.append(recipe)
            else:
                not_craftable_list.append(recipe)
        sorted_recipes = craftable_list + not_craftable_list

        # Jeśli zaznaczony indeks jest poza zakresem – resetujemy
        if self.crafting_selected_index >= len(sorted_recipes):
            self.crafting_selected_index = 0

        # Ustalamy maksymalną liczbę widocznych receptur (podobnie jak w ekwipunku)
        max_visible_recipes = 5
        start_index = max(0, self.crafting_selected_index - (max_visible_recipes // 2))
        end_index = min(len(sorted_recipes), start_index + max_visible_recipes)

        # Lewy panel – przewijana lista receptur:
        for idx, recipe in enumerate(sorted_recipes[start_index:end_index]):
            actual_index = idx + start_index
            can_craft = (recipe in craftable_list)
            if actual_index == self.crafting_selected_index:
                color = (255, 255, 0) if can_craft else (100, 100, 100)
            else:
                color = (255, 255, 255) if can_craft else (128, 128, 128)

            recipe_text = font_small.render(recipe, True, color)
            # Pozycjonujemy listę z odstępem 40 pikseli między wpisami.
            screen.blit(recipe_text, (panel_rect.x + 40, start_y + idx * 40))

        # Rysujemy strzałki przewijania, jeśli lista nie mieści się w panelu
        arrow_font = pygame.font.Font(None, 36)
        if start_index > 0:
            arrow_up = arrow_font.render("⬆️", True, WHITE)
            screen.blit(arrow_up, (panel_rect.x + 10, start_y))
        if end_index < len(sorted_recipes):
            arrow_down = arrow_font.render("⬇️", True, WHITE)
            screen.blit(arrow_down, (panel_rect.x + 10, start_y + (max_visible_recipes - 1) * 40))

        # Prawy panel – szczegóły wybranej receptury:
        selected_recipe = sorted_recipes[self.crafting_selected_index]
        details_title = font_small.render("Wymagane składniki:", True, WHITE)
        screen.blit(details_title, (panel_rect.x + 320, start_y))

        y_offset = start_y + 40
        for req_item, amount in CRAFTING_RECIPES[selected_recipe].items():
            owned = sum(item.quantity for item in self.inventory if item.name == req_item)
            # Jeśli ilość posiadanych składników >= wymaganej – zielony, inaczej czerwony.
            req_color = (0, 255, 0) if owned >= amount else (255, 50, 50)
            ingredient_text = font_small.render(f"{req_item}: {owned}/{amount}", True, req_color)
            screen.blit(ingredient_text, (panel_rect.x + 320, y_offset))
            y_offset += 30

        pygame.display.flip()

    def get_craftable_items(self):
        craftable = []
        for recipe, required_items in CRAFTING_RECIPES.items():
            can_craft = all(
                sum(item.quantity for item in self.inventory if item.name == req_item) >= amount
                for req_item, amount in required_items.items()
            )
            if can_craft:
                craftable.append(recipe)
        return craftable

    def apply_status_effect(self, effect, turns):
        if effect in self.status_effects:
            print(f"❌ {effect} już działa! Nie można nałożyć ponownie.")
            return
        self.status_effects[effect] = (turns, False)
        print(f"🔥 Otrzymałeś efekt: {effect} na {turns} tur!")

    def process_status_effects(self):
        if self.effects_processed:
            return
        effects_to_remove = []
        for effect, (turns, ready) in list(self.status_effects.items()):
            if not ready:
                self.status_effects[effect] = (turns, True)
                continue
            if effect == "bleed":
                self.hp -= 3
            elif effect == "poison":
                self.hp -= 2
            elif effect == "burn":
                self.hp -= 5
            elif effect == 'fear':
                battle_system.set_battle_message("Strach paralizuje cie!")
                self.status_effects['fear'] = (1, True)
                self.stunned = True

            print(f"⚠️ Efekt {effect} – HP: {self.hp}/{self.max_hp}")
            new_turns = turns - 1
            if new_turns <= 0:
                effects_to_remove.append(effect)
            else:
                self.status_effects[effect] = (new_turns, True)
        for effect in effects_to_remove:
            del self.status_effects[effect]
            print(f"✅ Efekt {effect} zakończył się!")
        self.effects_processed = True


class Enemy:
    def __init__(self, x, y, enemy_type, difficulty_scale):
        self.x = x
        self.y = y
        self.width = 40
        self.height = 40
        self.status_effects = {}
        enemy_stats = {
            "Slime": {
                "base_hp": 15, "base_attack": 2,
                "base_loot_chance": 50,
                "loot_table": {
                    "Slime Goo": 40,
                    "Water Flask": 30,
                    "Slime Core": 30
                }
            },
            "Goblin": {
                "base_hp": 20, "base_attack": 4,
                "base_loot_chance": 70,
                "loot_table": {
                    "Rusted Dagger": 40,
                    "Water Flask": 30,
                    "Goblin Core": 30,
                }
            },
            "Skeleton": {
                "base_hp": 25, "base_attack": 6,
                "base_loot_chance": 60,
                "loot_table": {
                    "Bone": 50,
                    "Old Bow": 30,
                    "Skeleton Core": 20
                }
            },
            "Skeleton Warrior": {
                "base_hp": 30, "base_attack": 7,
                "base_loot_chance": 60,
                "loot_table": {
                    "Bone": 30,
                    "Iron Ingot": 20,
                    "Old Sword": 30,
                    "Skeleton Core": 20
                }
            },
            "Cyklop": {
                "base_hp": 60, "base_attack": 2,
                "base_loot_chance": 50,
                "loot_table": {
                    "Iron Ingot": 30,
                    "Bone": 30,
                    "Cyklop's Club": 10,
                    "Skeleton Core": 30
                }
            },
            "Sucubus": {
                "base_hp": 45, "base_attack": 6,
                "base_loot_chance": 50,
                "loot_table": {
                    "Iron Ingot": 25,
                    "Part of Wing": 25,
                    "Vial of blood": 30,
                    "Sucubus Core": 20
                }
            },
            "Rat": {
                "base_hp": 10, "base_attack": 2,
                "base_loot_chance": 50,
                "loot_table": {
                    "Iron Ingot": 25,
                    "Rat's Tail": 25,
                    "Water Flask": 30,
                    "Rat's Core": 20
                }
            },
            "Fire Elemental": {
                "base_hp": 50, "base_attack": 6,
                "base_loot_chance": 50,
                "loot_table": {
                    "Iron Ingot": 50,
                    "Fire Elemental Core": 50
                }
            },
            "Ice Elemental": {
                "base_hp": 50, "base_attack": 6,
                "base_loot_chance": 50,
                "loot_table": {
                    "Iron Ingot": 50,
                    "Ice Elemental Core": 50
                }
            },
            "Ghost": {
                "base_hp": 20, "base_attack": 5,
                "base_loot_chance": 30,
                "loot_table": {
                    "Iron Ingot": 20,
                    "Ghost's Tear": 40,
                    "Ghost Core": 40
                }
            },
            "Demon": {
                "base_hp": 25, "base_attack": 5,
                "base_loot_chance": 50,
                "loot_table": {
                    "Demon Core": 50,
                    "Demon's Cloak": 10,
                }
            },
        }
        self.resistances = {
            "Slime": {"burn": True},
            "Skeleton": {"bleed": True},
            "Goblin": {},
            "Cyklop": {},
            "Sucubus": {"bleed": True},
            "Demon": {"bleed": True},
            "Ghost": {"bleed": True},
            "Rat's": {"poison": True},
            "Fire Elemental": {"burn": True}
        }.get(enemy_type, {})
        self.type = enemy_type
        self.hp = enemy_stats[enemy_type]["base_hp"] + (difficulty_scale * 2)
        self.max_hp = self.hp
        self.attack = enemy_stats[enemy_type]["base_attack"] + (difficulty_scale)
        self.loot_table = enemy_stats[enemy_type]["loot_table"]
        self.base_loot_chance = enemy_stats[enemy_type].get("base_loot_chance", 100)

    def drop_loot(self):
        if random.randint(1, 100) > self.base_loot_chance:
            return None
        total_weight = sum(self.loot_table.values())
        roll = random.randint(1, total_weight)
        cumulative = 0
        for item, chance in self.loot_table.items():
            cumulative += chance
            if roll <= cumulative:
                return item
        return None

    def apply_status_effect(self, effect, turns):
        if self.resistances.get(effect, False):
            print(f"{self.type} resists {effect}")
            return False
        if effect in self.status_effects:
            print(f"❌ {effect} już działa! Nie można nałożyć ponownie.")
            return
        self.status_effects[effect] = (turns, False)
        print(f"🔥 {self.type} otrzymał efekt: {effect} na {turns} tur!")

    def process_status_effects(self):
        effects_to_remove = []
        for effect, (turns, ready) in list(self.status_effects.items()):
            if not ready:
                self.status_effects[effect] = (turns, True)
                continue
            if effect == "bleed":
                self.hp -= 3
            elif effect == "poison":
                self.hp -= 2
            elif effect == "burn":
                self.hp -= 5
            print(f"⚠️ {self.type} takes {effect} damage! Remaining turns: {turns}")
            new_turns = turns - 1
            if new_turns <= 0:
                effects_to_remove.append(effect)
            else:
                self.status_effects[effect] = (new_turns, True)
        for effect in effects_to_remove:
            del self.status_effects[effect]
            print(f"✅ {effect} wore off!")

    def draw_health_bar(self, screen, is_selected=False):
        bar_width = self.width
        bar_height = 5
        health_ratio = self.hp / self.max_hp
        bar_x = self.x
        bar_y = self.y + self.height + 20
        pygame.draw.rect(screen, (50, 50, 50), (bar_x, bar_y, bar_width, bar_height))
        if health_ratio < 0.3:
            bar_color = (255, 0, 0)
        elif health_ratio < 0.6:
            bar_color = (255, 255, 0)
        else:
            bar_color = (0, 255, 0)
        pygame.draw.rect(screen, bar_color, (bar_x, bar_y, bar_width * health_ratio, bar_height))
        font = pygame.font.Font(None, 20)
        hp_text = font.render(f"{self.hp}/{self.max_hp}", True, (255, 255, 255))
        screen.blit(hp_text, (bar_x, bar_y - 20))
        if is_selected:
            overlay_color = (255, 255, 255, 100)
            overlay_surface = pygame.Surface((self.width + 10, self.height + 10), pygame.SRCALPHA)
            pygame.draw.rect(overlay_surface, overlay_color, (0, 0, self.width + 10, self.height + 10), 3)
            screen.blit(overlay_surface, (self.x - 5, self.y - 5))

    def draw(self, screen):
        pygame.draw.rect(screen, (255, 0, 0), (self.x, self.y, self.width, self.height))
        font = pygame.font.Font(None, 24)
        name_text = font.render(self.type, True, (255, 255, 255))
        name_rect = name_text.get_rect(center=(self.x + self.width // 2, self.y - 10))
        screen.blit(name_text, name_rect)
        self.draw_health_bar(screen)
        self.draw_status_effects(screen)

    def draw_status_effects(self, screen):
        if self.status_effects:
            font = pygame.font.Font(None, 20)
            x_position = self.x + self.width + 5
            y_position = self.y
            for effect, (turns, ready) in self.status_effects.items():
                effect_text = font.render(f"{effect} ({turns})", True, (255, 255, 255))
                screen.blit(effect_text, (x_position, y_position))
                y_position += effect_text.get_height() + 2

    def is_alive(self):
        return self.hp > 0


# === NOWA KLASA BOSS ===
class Boss(Enemy):
    def __init__(self, x, y, boss_data, difficulty_scale):
        self.x = x
        self.y = y
        self.width = 120  # większy rozmiar dla bossów
        self.height = 120
        self.status_effects = {}
        self.type = boss_data["name"]
        # Skalowanie – boss otrzymuje dodatkowe HP i atak w zależności od pokonanych pokojów
        self.hp = boss_data["base_hp"] + difficulty_scale * 10
        self.max_hp = self.hp
        self.attack = boss_data["base_attack"] + difficulty_scale * 2
        self.loot_table = boss_data["loot_table"]
        self.base_loot_chance = boss_data.get("base_loot_chance", 100)
        self.resistances = boss_data.get("resistances", {})

    # Możesz tu dodać dodatkowe metody lub modyfikować zachowanie bossa


class Room:
    def __init__(self, x, y, width, height, room_type='empty'):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.room_type = room_type

    def draw(self, screen):
        color = (0, 255, 0)
        if self.room_type == 'enemy':
            color = (255, 0, 0)
        elif self.room_type == 'treasure':
            color = (255, 255, 0)
        elif self.room_type == 'merchant':
            color = (0, 0, 255)
        elif self.room_type == 'crafting':
            color = (150, 75, 0)
        elif self.room_type == 'boss':
            color = (128, 0, 128)  # przykładowy kolor pokoju bossa
        elif self.room_type == 'empty':
            color = (100, 100, 100)
        pygame.draw.rect(screen, color, (self.x, self.y, self.width, self.height))

    def check_collision(self, player):
        if (self.x < player.x + player.width and
                self.x + self.width > player.x and
                self.y < player.y + player.height and
                self.y + self.height > player.y):
            return True
        return False


class BattleSystem:
    def __init__(self):
        self.current_enemies = []
        self.turn = "player"
        self.player_defending = False
        self.battle_options = ["Atak", "Obrona", "Ekwipunek", "Ucieczka"]
        self.selected_option = 0
        self.battle_message = ""
        self.selected_enemy = 0

    def start_battle(self, enemies):
        self.current_enemies = enemies
        global game_state
        game_state = "fighting"
        self.turn = "player"
        self.set_battle_message("⚔️ Rozpoczyna się walka!")

    def draw_battle_ui(self, screen, player):
        font = pygame.font.Font(None, 36)
        ui_rect = pygame.Rect(50, 800, 600, 200)
        pygame.draw.rect(screen, (50, 50, 50), ui_rect)
        pygame.draw.rect(screen, (200, 200, 200), ui_rect, 5)
        text = font.render("Wybierz akcję:", True, (255, 255, 255))
        screen.blit(text, (ui_rect.x + 20, ui_rect.y + 20))

        effect_y = 150
        font_small = pygame.font.Font(None, 24)
        for effect, (turns, ready) in player.status_effects.items():
            effect_text = font_small.render(f"{effect.upper()} ({turns})", True, (255, 50, 50))
            screen.blit(effect_text, (50, effect_y))
            effect_y += 25

        stats = [
            f"HP: {player.hp}/{player.max_hp}",
            f"Atak: {player.attack}",
            f"Obrona: {player.defense}",
        ]
        y_offset = 50
        for stat in stats:
            stat_text = font.render(stat, True, (255, 255, 255))
            screen.blit(stat_text, (50, y_offset))
            y_offset += 40

        y_offset = ui_rect.y + 60
        for i, option in enumerate(self.battle_options):
            color = (255, 255, 255) if i != self.selected_option else (255, 255, 0)
            option_text = font.render(f"> {option}" if i == self.selected_option else option, True, color)
            screen.blit(option_text, (ui_rect.x + 20, y_offset))
            y_offset += 40

        for enemy in self.current_enemies:
            enemy.draw_health_bar(screen)
        for i, enemy in enumerate(self.current_enemies):
            enemy.draw_health_bar(screen, is_selected=(i == self.selected_enemy))

    def set_battle_message(self, message):
        self.battle_message = message

    def draw_battle_message(self, screen):
        if self.battle_message:
            font = pygame.font.Font(None, 36)
            text = font.render(self.battle_message, True, (255, 255, 255))
            screen.blit(text, (50, 700))
            pygame.display.flip()
            waiting_for_input = True
            while waiting_for_input:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                        waiting_for_input = False
                        self.battle_message = ""

    def wait_for_message_skip(self):
        waiting = True
        while waiting:
            screen.fill((0, 0, 0))
            for enemy in self.current_enemies:
                enemy.draw(screen)
            self.draw_battle_ui(screen, player)
            self.draw_battle_message(screen)
            pygame.display.flip()
            for event in pygame.event.get():
                if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    waiting = False

    def handle_battle_input(self, event, player):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.selected_option = (self.selected_option - 1) % len(self.battle_options)
            elif event.key == pygame.K_DOWN:
                self.selected_option = (self.selected_option + 1) % len(self.battle_options)
            elif event.key == pygame.K_LEFT:
                self.selected_enemy = (self.selected_enemy - 1) % len(self.current_enemies)
            elif event.key == pygame.K_RIGHT:
                self.selected_enemy = (self.selected_enemy + 1) % len(self.current_enemies)
            elif event.key == pygame.K_RETURN:
                self.execute_action(player)

    def execute_action(self, player):
        selected_action = self.battle_options[self.selected_option]
        if player.stunned:
            self.set_battle_message("Masz Stuna xd")
            player.stunned = False
            self.turn = "enemies"
            return

        if selected_action == "Atak":
            target = self.current_enemies[self.selected_enemy]
            target.hp -= player.attack
            self.set_battle_message(f"Zadałeś {player.attack} dmg {target.type}!")
            self.wait_for_message_skip()
            if target.is_alive():
                if player.equipped_weapon in ("Fire Sword","Dragon Scythe") and "burn" not in target.status_effects:
                    target.apply_status_effect("burn", 2)
                elif player.equipped_weapon == "Poison Dagger" and "poison" not in target.status_effects:
                    target.apply_status_effect("poison", 2)
                elif player.equipped_weapon == "Bleeding Axe" and "bleed" not in target.status_effects:
                    target.apply_status_effect("bleed", 2)
            else:
                xp_gained = random.randint(20, 50)
                player.gain_experience(xp_gained)
                loot = target.drop_loot()
                self.current_enemies.remove(target)
                if loot:
                    player.add_item(Item(loot, 1, stackable=True))
                    self.set_battle_message(f"🎁 Znalazłeś: {loot}!")
                    self.wait_for_message_skip()
                if self.current_enemies:
                    self.selected_enemy = max(0, self.selected_enemy - 1)
            if not self.current_enemies:
                self.set_battle_message("🏆 Pokonałeś wszystkich przeciwników!")
                self.wait_for_message_skip()
                global game_state
                game_state = "exploring"
                player.x, player.y = screen_width // 2, screen_height // 2
                mapa.clear_enemy_room()
                mapa.reset_map()
                return
            self.turn = "enemies"

        elif selected_action == "Obrona":
            self.player_defending = True
            self.set_battle_message("🛡️ Przygotowujesz się do obrony!")
            self.turn = "enemies"

        elif selected_action == "Ekwipunek":
            player.inventory_open = True
            self.set_battle_message("📦 Otworzono ekwipunek")
            self.turn = "player"

        elif selected_action == "Ucieczka":
            if random.random() < 0.6:
                self.set_battle_message("🏃 Uciekłeś z walki!")
                player.x, player.y = screen_width // 2, screen_height // 2
                game_state = "exploring"
            else:
                self.set_battle_message("🚫 Nie udało się uciec!")
            self.turn = "enemies"

    def enemy_turn(self, player):
        for enemy in self.current_enemies[:]:
            enemy.process_status_effects()
            if not enemy.is_alive():
                self.current_enemies.remove(enemy)
                self.set_battle_message(f"⚰️ {enemy.type} zginął z powodu efektu statusowego!")
                self.wait_for_message_skip()
        if not self.current_enemies:
            self.set_battle_message("🏆 Pokonałeś wszystkich przeciwników!")
            self.wait_for_message_skip()
            global game_state
            game_state = "exploring"
            player.x, player.y = screen_width // 2, screen_height // 2
            mapa.clear_enemy_room()
            mapa.reset_map()
            return
        for enemy in self.current_enemies:
            damage = enemy.attack // 2 if self.player_defending else enemy.attack
            player.hp -= damage
            self.set_battle_message(f"⚔️ {enemy.type} zadaje {damage} dmg!")
            if random.random() < 0.2:
                possible_effects = {"Slime": "poison", "Skeleton": "bleed", "Rat": "poison", "Ghost": "fear","Demon": "fear","Fire Elemental": "burn"}
                effect = possible_effects.get(enemy.type)
                if effect:
                    player.apply_status_effect(effect, turns=3)
                    self.set_battle_message(f"☠️ {enemy.type} nakłada {effect}!")
        self.player_defending = False
        if player.hp <= 0:
            self.set_battle_message("Przegrałeś!")
            pygame.time.delay(3000)
            pygame.quit()
            exit()
        self.turn = "player"
        player.effects_processed = False


class Map:
    def __init__(self, room_width, room_height):
        self.rooms = []
        self.room_width = room_width
        self.room_height = room_height
        self.enemies = []
        self.enemy_rooms_cleared = 0
        self.cleared_enemy_rooms = 0
        self.has_treasure_spawned = False
        self.has_merchant_spawned = False
        self.generate_map()

    def generate_map(self):
        self.rooms = []
        self.enemies = []
        # Jeśli gracz pokonał wielokrotność 10 pokojów z przeciwnikami, generujemy pokój bossa zamiast 4 normalnych
        if self.cleared_enemy_rooms != 0 and self.cleared_enemy_rooms % 10 == 0:
            center_x = (screen_width - self.room_width) // 2
            center_y = ((screen_height - self.room_height) // 2) - 200
            boss_room = Room(center_x, center_y, self.room_width, self.room_height, "boss")
            self.rooms.append(boss_room)
            return

        has_treasure = False
        has_merchant = False
        positions = [
            (screen_width // 4 - self.room_width // 2, screen_height // 3 - self.room_height // 2),
            (3 * screen_width // 4 - self.room_width // 2, screen_height // 3 - self.room_height // 2),
            (screen_width // 4 - self.room_width // 2, 2 * screen_height // 3 - self.room_height // 2),
            (3 * screen_width // 4 - self.room_width // 2, 2 * screen_height // 3 - self.room_height // 2)
        ]
        for pos in positions:
            x, y = pos
            room_type = random.choice(['enemy', 'empty'])
            if room_type == 'treasure' and has_treasure:
                room_type = 'enemy'
            elif room_type == 'merchant' and has_merchant:
                room_type = 'enemy'
            if room_type == 'treasure':
                has_treasure = True
            elif room_type == 'merchant':
                has_merchant = True
            room = Room(x, y, self.room_width, self.room_height, room_type)
            self.enter_room(room)
            self.rooms.append(room)
            if room.room_type == "enemy":
                num_enemies = 1
                for _ in range(num_enemies):
                    enemy_type = random.choice(["Slime", "Goblin", "Skeleton","Skeleton Warrior", "Rat", "Sucubus", "Cyklop", "Ghost","Fire Elemental","Ice Elemental","Demon"])
                    enemy_x = x + random.randint(20, self.room_width - 60)
                    enemy_y = y + random.randint(20, self.room_height - 60)
                    difficulty_scale = self.cleared_enemy_rooms
                    self.enemies.append(Enemy(enemy_x, enemy_y, enemy_type, difficulty_scale))
        center_x = (screen_width - self.room_width) // 2
        center_y = 50
        self.rooms.append(Room(center_x, center_y, self.room_width, self.room_height, 'crafting'))

    def player_in_room(self, room):
        return (room.x < player.x < room.x + room.width and
                room.y < player.y < room.y + room.height)

    def reset_map(self):
        for room in self.rooms:
            if room.room_type == 'crafting' and self.player_in_room(room):
                return
        self.rooms = []
        self.generate_map()
        player.x, player.y = screen_width // 2, screen_height // 2
        global game_state
        game_state = "exploring"
        self.has_merchant_spawned = False
        self.has_treasure_spawned = False
        self.enemy_rooms_cleared = 0

    def enter_room(self, room):
        if room.room_type in ['treasure', 'merchant']:
            self.enemy_rooms_cleared = 0
        treasure_chance = min(5 + self.enemy_rooms_cleared * 2, 100)
        merchant_chance = min(5 + self.enemy_rooms_cleared * 2, 100)
        if self.enemy_rooms_cleared > 0 and room.room_type == "empty":
            if random.randint(1, 100) <= treasure_chance and not self.has_treasure_spawned:
                room.room_type = "treasure"
                self.has_treasure_spawned = True
            elif random.randint(1, 100) <= merchant_chance and not self.has_merchant_spawned:
                room.room_type = "merchant"
                self.has_merchant_spawned = True

    def draw(self, screen):
        for room in self.rooms:
            room.draw(screen)

    def clear_enemy_room(self):
        self.enemy_rooms_cleared += 1
        self.cleared_enemy_rooms += 1


# Inicjalizacja podstawowych obiektów
player = Player(x=screen_width // 2, y=screen_height // 2, width=50, height=50, speed=2)
battle_system = BattleSystem()
mapa = Map(room_width=100, room_height=100)
can_toggle_inventory = True

# === Główna pętla gry ===

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        # Obsługa ekranu levelowania
        if game_state == "leveling":
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    leveling_selected_index = (leveling_selected_index - 1) % len(leveling_options)
                elif event.key == pygame.K_DOWN:
                    leveling_selected_index = (leveling_selected_index + 1) % len(leveling_options)
                elif event.key == pygame.K_RETURN:
                    selected_option = leveling_options[leveling_selected_index]
                    if selected_option == "Exit":
                        game_state = "exploring"
                    else:
                        if player.skill_points > 0:
                            if selected_option == "Increase HP":
                                player.allocate_skill_point("hp")
                            elif selected_option == "Increase Attack":
                                player.allocate_skill_point("attack")
                            elif selected_option == "Increase Defense":
                                player.allocate_skill_point("defense")
                elif event.key == pygame.K_ESCAPE:
                    game_state = "exploring"
            continue

        # Dla stanów exploring, fighting, inside_room:
        if game_state in ["exploring", "fighting", "inside_room"]:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_l and player.skill_points > 0:
                    game_state = "leveling"
                    leveling_selected_index = 0
                if event.key == pygame.K_TAB and can_toggle_inventory:
                    player.toggle_inventory()
                    can_toggle_inventory = False
            elif event.type == pygame.KEYUP and event.key == pygame.K_TAB:
                can_toggle_inventory = True

        # Obsługa ekranu ekwipunku
        if player.inventory_open:
            player.draw_inventory(screen)
            pygame.display.flip()
            while player.inventory_open:
                for event in pygame.event.get():
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_UP:
                            player.selected_item_index = (player.selected_item_index - 1) % len(player.inventory)
                        elif event.key == pygame.K_DOWN:
                            player.selected_item_index = (player.selected_item_index + 1) % len(player.inventory)
                        elif event.key == pygame.K_RETURN:
                            player.use_item(player.selected_item_index)
                            if game_state == "fighting":
                                battle_system.turn = "enemies"
                            player.inventory_open = False
                        elif event.key in [pygame.K_TAB, pygame.K_ESCAPE]:
                            player.inventory_open = False
                    player.draw_inventory(screen)
                    pygame.display.flip()
            pygame.time.delay(100)
            continue

        # Obsługa craftingu
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_c:
                player.crafting_open = not player.crafting_open
                player.crafting_selected_index = 0

        # Obsługa craftingu – zmodyfikowana logika
        if player.crafting_open and event.type == pygame.KEYDOWN:
            all_recipes = list(CRAFTING_RECIPES.keys())
            craftable_list = []
            not_craftable_list = []
            for recipe in all_recipes:
                can_craft = all(
                    sum(item.quantity for item in player.inventory if item.name == req_item) >= amount
                    for req_item, amount in CRAFTING_RECIPES[recipe].items()
                )
                if can_craft:
                    craftable_list.append(recipe)
                else:
                    not_craftable_list.append(recipe)
            sorted_recipes = craftable_list + not_craftable_list

            if event.key == pygame.K_UP:
                player.crafting_selected_index = (player.crafting_selected_index - 1) % len(sorted_recipes)
            elif event.key == pygame.K_DOWN:
                player.crafting_selected_index = (player.crafting_selected_index + 1) % len(sorted_recipes)
            elif event.key == pygame.K_RETURN:
                selected_recipe = sorted_recipes[player.crafting_selected_index]
                if selected_recipe in craftable_list:
                    player.craft_item(selected_recipe)
                else:
                    print("Brak wymaganych składników do zrobienia tego przedmiotu!")
            elif event.key == pygame.K_ESCAPE:
                player.crafting_open = False

        # Obsługa trybu walki
        if game_state == "fighting":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                battle_system.battle_message = ""
            battle_system.handle_battle_input(event, player)

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if game_state == "inside_room" and current_room:
                print(f"🚪 Wychodzisz z pokoju {current_room.room_type}")
                mapa.reset_map()
                player.x, player.y = screen_width // 2, screen_height // 2
                game_state = "exploring"
            else:
                print("🚫 Nie można opuścić pokoju enemy bez walki!")

    # === Rysowanie (rendering) ===

    if game_state == "leveling":
        player.draw_leveling_ui(screen,leveling_selected_index)
        pygame.display.flip()
        continue

    screen.fill((0, 0, 0))
    if game_state == "fighting":
        if battle_system.turn == "player":
            player.process_status_effects()
        if battle_system.turn == "enemies":
            battle_system.enemy_turn(player)
        screen.fill((0, 0, 0))
        for enemy in battle_system.current_enemies:
            enemy.draw(screen)
        battle_system.draw_battle_ui(screen, player)
        battle_system.draw_battle_message(screen)
    elif game_state == "exploring":
        keys = pygame.key.get_pressed()
        player.move(keys)
        if player.crafting_open:
            player.draw_crafting_ui(screen)
            pygame.display.flip()
            continue
        # Sprawdzamy, czy gracz wszedł do pokoju
        for room in mapa.rooms:
            if room.check_collision(player):
                print("Wejście do pokoju!")
                if room.room_type == "enemy":
                    print("⚔️ Rozpoczyna się walka!")
                    enemies_in_room = [enemy for enemy in mapa.enemies if room.x <= enemy.x <= room.x + room.width]
                    if enemies_in_room:
                        battle_system.start_battle(enemies_in_room)
                    else:
                        print("❌ Błąd: Brak przeciwników w pokoju enemy!")
                elif room.room_type == "boss":
                    print("⚔️ Wejście do pokoju bossa!")
                    # Losujemy bossa z puli, skalując jego statystyki na podstawie pokonanych pokojów
                    boss_data = random.choice(BOSS_LIST)
                    difficulty_scale = mapa.cleared_enemy_rooms
                    boss_x = room.x + room.width // 2 - 60
                    boss_y = room.y + room.height // 2 - 60
                    boss_enemy = Boss(boss_x, boss_y, boss_data, difficulty_scale)
                    battle_system.start_battle([boss_enemy])
                else:
                    game_state = "inside_room"
                    current_room = room
        mapa.draw(screen)
        screen.blit(player.player_image, (player.x, player.y))
        font_counter = pygame.font.Font(None, 36)
        counter_text = font_counter.render(f"Pokonane pokoje z przeciwnikami : {mapa.cleared_enemy_rooms}", True,
                                           (255, 255, 255))
        screen.blit(counter_text, (20, 20))

    pygame.display.flip()

pygame.quit()
