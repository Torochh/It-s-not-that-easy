#to do : zerowanie sansy na merchan i treashure, opisy itemow 
import pygame
import random
pygame.init()

screen_width =1920
screen_height = 1080

screen = pygame.display.set_mode((screen_width, screen_height))
pygame.display.set_caption("It's not that easy")

game_state = "exploring"
current_room = None

BLACK = (0, 0, 0,)
WHITE = (255, 255, 255)
class Player:
	def __init__(self, x, y, width, height, speed):
		self.x = x
		self.y = y
		self.hp = 100
		self.max_hp = 100
		self.attack = 10
		self.base_attack = 10
		self.max_attack= 99
		self.defense = 5
		self.base_defense = 5
		self.max_defense = 10
		self.inventory = ["Bleeding Axe","Leather Armor", "Rusted Dagger","Potion of Heal","Potion of Armor","Potion of Atack"]
		self.inventory_open = False
		self.width = width
		self.height = height
		self.speed = speed
		self.selected_item_index = 0
		self.player_image = pygame.image.load("player.png")
		self.player_image = pygame.transform.scale(self.player_image, (100, 100))
		self.equipped_weapon = None
		self.equipped_armor = None
		self.status_effects = {}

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

		screen.fill((50, 50, 50))  # Szare tło ekwipunku
		font = pygame.font.Font(None, 36)

		inv_rect = pygame.Rect(200, 100, 600, 400)
		pygame.draw.rect(screen, (50, 50, 50), inv_rect)
		pygame.draw.rect(screen, (200, 200, 200), inv_rect, 5)

		text = font.render("INVENTORY", True, (255, 255, 255))
		screen.blit(text, (inv_rect.x + 20, inv_rect.y + 20))

		# Statystyki gracza
		stats = [
			f"HP: {self.hp}",
			f"Attack: {self.attack}",
			f"Defense: {self.defense}",
			f" Weapon: {self.equipped_weapon if self.equipped_weapon else 'None'}",
			f" Armor: {self.equipped_armor if self.equipped_armor else 'None'}"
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


		# Przedmioty w ekwipunku
		for i in range(start_index, end_index):
			color =  (255, 255, 255) if i != self.selected_item_index else (255,255,0)
			item_text = font.render(f"{self.inventory[i]}" if i == self.selected_item_index else self.inventory[i], True, color)
			screen.blit(item_text, (inv_rect.x + 20, y_offset))
			y_offset += 40

		if start_index > 0:
			screen.blit(font.render("⬆️", True, (255, 255, 255)), (inv_rect.x + 280, inv_rect.y + 40))
		if end_index < len(self.inventory):
			screen.blit(font.render("⬇️", True, (255, 255, 255)), (inv_rect.x + 280, inv_rect.y + 260))

		pygame.display.flip()

	def use_item(self, index):
		"""Używanie przedmiotów z ekwipunku."""
		if len(self.inventory) == 0:
			return  # Jeśli ekwipunek jest pusty, nic nie robimy

		item = self.inventory[index]

		weapons = {"Rusted Dagger": 1, "Fire Sword": 5, "Greatsword": 7, "Bleeding Axe": 6}
		armors = {"Leather Armor": 3, "Iron Armor": 5}

		cure_effects = {
			"Antidote": "poison",
			"Bandage": "bleed",
			"Holy Water": "burn"
		}
		if item in cure_effects:
			effect = cure_effects[item]
			if effect in self.status_effects:
				del self.status_effects[effect]
				print(f"✅ Cured {effect}!")
			else:
				print(f"❌ No {effect} to cure!")
			self.inventory.pop(index)
			return

		if item == self.equipped_weapon:
			print(f"❌ Zdjęto broń: {item}")
			self.equipped_weapon = None
			self.attack = self.base_attack
			return
		elif item == self.equipped_armor:
			print(f"❌ Zdjęto zbroję: {item}")
			self.equipped_armor = None
			self.defense = self.base_defense
			return

		if item in weapons:
			self.equipped_weapon = item
			self.attack = self.base_attack + weapons[item]
		elif item in armors:
			self.equipped_armor = item
			self.defense = self.base_defense + armors[item]
		else:
			print("nie moze byc zalozony")

		if item == "Potion of Heal":
			self.hp = min(self.max_hp, self.hp + random.randint(1,50))  # Leczenie do max HP
			print(f"Użyto {item}. HP: {self.hp}/{self.max_hp}")
			self.inventory.pop(index)  # Usunięcie użytej mikstury
		if item == "Potion of Armor":
			self.defense = min(self.max_defense, self.defense + random.randint(1,5))  # Leczenie do max HP
			print(f"Użyto {item}. HP: {self.defense}/{self.max_defense}")
			self.inventory.pop(index)  # Usunięcie użytej mikstury
		if item == "Potion of Atack":
			self.attack = min(self.max_attack, self.attack + random.randint(1,20))  # Leczenie do max HP
			print(f"Użyto {item}. HP: {self.attack}/{self.max_attack}")
			self.inventory.pop(index)  # Usunięcie użytej mikstury

		# Poprawienie indeksu, jeśli usunięto ostatni przedmiot
		if self.selected_item_index >= len(self.inventory):
			self.selected_item_index = max(0, len(self.inventory) - 1)

	def apply_status_effect(self, effect, turns):
		"""Dodaje efekt statusowy na określoną liczbę tur."""
		if effect in self.status_effects:
			print(f"❌ {effect} już działa! Nie można nałożyć ponownie.")
			return

		self.status_effects[effect] = turns
		print(f"🔥 Otrzymałeś efekt: {effect} na {turns} tur!")

	def process_status_effects(self):
		"""Przetwarza efekty statusowe na początku tury."""
		effects_to_remove = []
		for effect, turns in list(self.status_effects.items()):
			if effect == "bleed":
				self.hp -= 3  # 🩸 Krwawienie zabiera 3 HP na turę
			elif effect == "poison":
				self.hp -= 2  # ☠️ Trucizna zabiera 2 HP na turę
			elif effect == "burn":
				self.hp -= 5  # 🔥 Podpalenie zabiera 5 HP na turę

			print(f"⚠️ Efekt {effect} – HP: {self.hp}/{self.max_hp}")

			# Zmniejszamy czas trwania efektu
			self.status_effects[effect] = turns - 1

			if self.status_effects[effect] <= 0:
				effects_to_remove.append(effect)

		# Usuwamy zakończone efekty
		for effect in effects_to_remove:
			del self.status_effects[effect]
			print(f"✅ Efekt {effect} zakończył się!")

	def draw(self, screen):
		screen.blit(self.player_image, (player.x, player.y))  # Rysowanie sprite'a

player = Player(x=screen_width//2, y=screen_height//2, width=50, height=50, speed=2)


class Enemy:
	def __init__(self, x, y, enemy_type):
		self.x = x
		self.y = y
		self.width = 40
		self.height = 40
		self.status_effects = {}

		# Definiujemy typy przeciwników
		enemy_stats = {
			"Slime": {"hp": 15, "attack": 2, "loot": ["Slime Goo","Concentrated Slime Goo","Slime Core"]},
			"Goblin": {"hp": 20, "attack": 4, "loot": ["Rusted Dagger","Potion of Heal","Goblin Core"]},
			"Skeleton": {"hp": 25, "attack": 6, "loot": ["Bone","Old Bow","Skeleton Core"]}
		}
		self.resistances = {
			"Slime": {"burn": True},      # Slimes resist fire
			"Skeleton": {"bleed": True},  # Skeletons resist bleed
			"Goblin": {}                  # Goblins have no resistances
		}.get(enemy_type, {})
		self.type = enemy_type
		self.hp = enemy_stats[enemy_type]["hp"]
		self.max_hp = self.hp
		self.attack = enemy_stats[enemy_type]["attack"]
		self.loot_table = enemy_stats[enemy_type]["loot"]

	def drop_loot(self):
		if self.loot_table:
			return random.choice(self.loot_table)  # 🎲 Losowy przedmiot z listy lootów
		return None
	def apply_status_effect(self, effect, turns):
		if self.resistances.get(effect, False):
			print(f"{self.type} resistes {effect}")
			return False
		if effect in self.status_effects:
			print(f"❌ {effect} już działa! Nie można nałożyć ponownie.")
			return

		self.status_effects[effect] = turns
		print(f"🔥 {self.type} otrzymał efekt: {effect} na {turns} tur!")

	def process_status_effects(self):
		effects_to_remove = []

	# Process each effect's damage
		for effect, turns in list(self.status_effects.items()):  # Use list() to avoid dict size change during iteration
		# Apply damage based on effect type
			if effect == "bleed":
				self.hp -= 3
			elif effect == "poison":
				self.hp -= 2
			elif effect == "burn":
				self.hp -= 5

		# Debug print (optional)
			print(f"⚠️ {getattr(self, 'type', 'Player')} takes {effect} damage! Remaining turns: {turns}")

		# Decrement turns and mark for removal if expired
			self.status_effects[effect] = turns - 1
			if self.status_effects[effect] <= 0:
				effects_to_remove.append(effect)

	# Remove expired effects
		for effect in effects_to_remove:
			del self.status_effects[effect]
			print(f"✅ {effect} wore off!")

	def draw_health_bar(self, screen, is_selected=False):
		"""Rysuje pasek zdrowia nad przeciwnikiem."""
		bar_width = 50
		bar_height = 5
		health_ratio = self.hp / self.max_hp  # 🔥 Obliczamy procent HP
		bar_color = (255, 0, 0) if health_ratio < 0.3 else (255, 255, 0) if health_ratio < 0.6 else (0, 255, 0)

		# **Rysowanie paska HP**
		pygame.draw.rect(screen, (50, 50, 50), (self.x, self.y - 10, bar_width, bar_height))  # Tło paska
		pygame.draw.rect(screen, bar_color, (self.x, self.y - 10, bar_width * health_ratio, bar_height))  # Pasek HP

		# **Wyświetlanie wartości HP**
		font = pygame.font.Font(None, 20)
		hp_text = font.render(f"{self.hp}/{self.max_hp}", True, (255, 255, 255))
		screen.blit(hp_text, (self.x, self.y - 25))

		if is_selected:
			overlay_color = (255, 255, 255, 100)  # **Biały, półprzezroczysty**
			overlay_surface = pygame.Surface((self.width + 10, self.height + 10), pygame.SRCALPHA)
			pygame.draw.rect(overlay_surface, overlay_color, (0, 0, self.width + 10, self.height + 10), 3)
			screen.blit(overlay_surface, (self.x - 5, self.y - 5))

	def draw(self, screen):
		"""Rysowanie przeciwnika jako prostokąt (na razie tymczasowo)"""
		pygame.draw.rect(screen, (255, 0, 0), (self.x, self.y, self.width, self.height))

	def is_alive(self):
		return self.hp > 0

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
		self.game_state = "exploring"  # Możliwe stany: "exploring", "fighting"
		self.current_enemies = []  # Lista przeciwników w bieżącej walce
		self.turn = "player"  # Kto ma turę: "player" lub "enemies"
		self.player_defending = False  # Czy gracz się broni?
		self.battle_options = ["Atak", "Obrona", "Ekwipunek", "Ucieczka"]
		self.selected_option = 0  # Aktualnie wybrana opcja
		self.battle_message = ""
		self.selected_enemy = 0

	def start_battle(self, enemies):
		"""Rozpoczyna walkę z podaną listą przeciwników."""
		self.current_enemies = enemies
		self.game_state = "fighting"
		self.turn = "player"
		self.set_battle_message("⚔️ Rozpoczyna się walka!")

	def draw_battle_ui(self, screen,player):
		font = pygame.font.Font(None, 36)

    # UI walki
		ui_rect = pygame.Rect(50, 800, 600, 200)
		pygame.draw.rect(screen, (50, 50, 50), ui_rect)
		pygame.draw.rect(screen, (200, 200, 200), ui_rect, 5)

		text = font.render("Wybierz akcję:", True, (255, 255, 255))
		screen.blit(text, (ui_rect.x + 20, ui_rect.y + 20))

		effect_y = 150
		font = pygame.font.Font(None, 24)
		for effect, turns in player.status_effects.items():
			text = font.render(f"{effect.upper()} ({turns})", True, (255, 50, 50))
			screen.blit(text, (50, effect_y))
			effect_y += 25
    # Statystyki gracza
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

    # Opcje walki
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
		"""Ustawia wiadomość w UI walki."""
		self.battle_message = message


	def draw_battle_message(self, screen):
		"""Rysuje wiadomość w UI."""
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
		while waiting :
			screen.fill((0,0,0))

			for enemy in self.current_enemies:
				enemy.draw(screen)

			self.draw_battle_ui(screen, player)
			self.draw_battle_message(screen)

			pygame.display.flip()

			for event in pygame.event.get():
				if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
					waiting = False

	def handle_battle_input(self, event, player):
		"""Obsługa wyboru akcji przez gracza."""
		if event.type == pygame.KEYDOWN:
			if event.key == pygame.K_UP:
				self.selected_option = (self.selected_option - 1) % len(self.battle_options)
			elif event.key == pygame.K_DOWN:
				self.selected_option = (self.selected_option + 1) % len(self.battle_options)
			elif event.key == pygame.K_LEFT:  # 🔥 Przełączanie przeciwnika w lewo
				self.selected_enemy = (self.selected_enemy - 1) % len(self.current_enemies)
			elif event.key == pygame.K_RIGHT:  # 🔥 Przełączanie przeciwnika w prawo
				self.selected_enemy = (self.selected_enemy + 1) % len(self.current_enemies)
			elif event.key == pygame.K_RETURN:
				self.execute_action(player)

	def execute_action(self, player):
		"""Wykonuje wybraną akcję."""
		selected_action = self.battle_options[self.selected_option]

		if selected_action == "Atak":
			target = self.current_enemies[self.selected_enemy]
			target.hp -= player.attack
			self.set_battle_message(f"Zadałeś {player.attack} dmg {target.type}!")
			self.wait_for_message_skip()

			# **Sprawdzamy, czy przeciwnik przeżył**
			if target.is_alive():
				# **Nakładanie efektów tylko, jeśli przeciwnik nadal żyje**
				if player.equipped_weapon == "Fire Sword" and "burn" not in target.status_effects:
					target.apply_status_effect("burn", 2)
				elif player.equipped_weapon == "Poison Dagger" and "poison" not in target.status_effects:
					target.apply_status_effect("poison", 2)
				elif player.equipped_weapon == "Bleeding Axe" and "bleed" not in target.status_effects:
					target.apply_status_effect("bleed", 2)
			else:
				# **Jeśli przeciwnik padł, usuwamy go i dodajemy loot**
				loot = target.drop_loot()
				self.current_enemies.remove(target)

				if loot:
					player.inventory.append(loot)
					self.set_battle_message(f"🎁 Znalazłeś: {loot}!")
					self.wait_for_message_skip()

				# **Przesunięcie wyboru przeciwnika na innego**
				if self.current_enemies:
					self.selected_enemy = max(0, self.selected_enemy - 1)

			# **Sprawdzamy, czy to był ostatni przeciwnik**
			if not self.current_enemies:
				self.set_battle_message("🏆 Pokonałeś wszystkich przeciwników!")
				self.wait_for_message_skip()

				self.game_state = "exploring"
				player.x, player.y = 960, 540
				mapa.clear_enemy_room()  # 🔥 Resetujemy pokój
				mapa.reset_map()
				return

			# **Przekazujemy turę przeciwnikom**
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
				self.game_state = "exploring"
			else:
				self.set_battle_message("🚫 Nie udało się uciec!")
			self.turn = "enemies"

	def enemy_turn(self, player):
		"""Przeciwnicy atakują gracza w swojej turze."""
		if not self.current_enemies:
			return

		for enemy in self.current_enemies:
			damage = enemy.attack // 2 if self.player_defending else enemy.attack
			player.hp -= damage
			self.set_battle_message(f"⚔️ {enemy.type} zadaje {damage} dmg!")

			if random.random() < 0.2:
				possible_effects = { 
					"Slime" : "poison",
					"Skeleton": "bleed",
				}
				effect = possible_effects.get(enemy.type)
				if effect:
					player.apply_status_effect(effect, turns=2)
					self.set_battle_message(f"☠️ {enemy.type} applies {effect}!")

		self.player_defending = False

		if player.hp <= 0:
			self.set_battle_message("Przegrales!")
			pygame.time.delay(3000)
			pygame.quit()
			exit()

		self.turn = "player"


class Map:
	def __init__(self, room_width, room_height):
		self.rooms = []
		self.room_width = room_width
		self.room_height = room_height
		self.enemies = []
		self.enemy_rooms_cleared = 0
		self.generate_map()

	def generate_map(self):
		self.rooms = []
		self.enemies = []
		has_treasure = False
		has_merchant = False

		positions = [
		(screen_width // 4 - self.room_width // 2, screen_height // 3 - self.room_height // 2),  # Pokój 1 (lewa strona)
		(3 * screen_width // 4 - self.room_width // 2, screen_height // 3 - self.room_height // 2),  # Pokój 2 (prawa strona)
		(screen_width // 4 - self.room_width // 2, 2 * screen_height // 3 - self.room_height // 2),  # Pokój 3 (dolna część)
		(3 * screen_width // 4 - self.room_width // 2, 2 * screen_height // 3 - self.room_height // 2)]  # Pokój 4 (górna część)

		for pos in positions:
			x, y = pos
			room_type = random.choice(['enemy', 'empty'])

			# 🔥 Jeśli mamy już "treasure", nie możemy go wylosować ponownie
			if room_type == 'treasure' and has_treasure:
				room_type = 'enemy'  # Zamieniamy na przeciwników
			elif room_type == 'merchant' and has_merchant:
				room_type = 'enemy'  # Zamieniamy na przeciwników

			# ✅ Jeśli teraz losujemy "treasure" lub "merchant", ustawiamy flagę
			if room_type == 'treasure':
				has_treasure = True
			elif room_type == 'merchant':
				has_merchant = True

			room = Room(x, y, self.room_width, self.room_height, room_type)
			self.enter_room(room)
			self.rooms.append(room)

			# Tworzenie przeciwników w pokoju "enemy"
			if room.room_type == "enemy":
				num_enemies = 1#random.randint(1, 4)
				for _ in range(num_enemies):
					enemy_type = random.choice(["Slime", "Goblin", "Skeleton"])
					enemy_x = x + random.randint(20, self.room_width - 60)
					enemy_y = y + random.randint(20, self.room_height - 60)
					self.enemies.append(Enemy(enemy_x, enemy_y, enemy_type))

		# 🔥 Pokój craftingowy na górze
		center_x = (screen_width - self.room_width) // 2
		center_y = 50
		self.rooms.append(Room(center_x, center_y, self.room_width, self.room_height, 'crafting'))

	def player_in_room(self, room):
		return(room.x < player.x < room.x + room.width and
			room.y < player.y < room.y + room.height)

	def reset_map(self):
		for room in self.rooms:
			if room.room_type == 'crafting' and self.player_in_room(room):
				return
		self.rooms = []
		self.generate_map()
		player.x, player.y = screen_width // 2, screen_height // 2  # 🔥 Przenosimy gracza na środek
		battle_system.game_state = "exploring"  # 🔥 Resetujemy tryb gry

	def enter_room(self, room):
		if room.room_type in ['treasure','merchant']:
			self.enemy_rooms_cleared = 0

		treasure_chance = min(20 + self.enemy_rooms_cleared * 10, 100)
		merchant_chance = min(10 + self.enemy_rooms_cleared * 5, 100)

		if self.enemy_rooms_cleared > 0 and room.room_type == "empty":  # 🔥 Zmieniamy tylko puste pokoje!
			if random.randint(1, 100) <= treasure_chance and not any(r.room_type == "treasure" for r in self.rooms):
				room.room_type = "treasure"
			elif random.randint(1, 100) <= merchant_chance and not any(r.room_type == "merchant" for r in self.rooms):
				room.room_type = "merchant"

	def draw(self, screen):
		for room in self.rooms:
			room.draw(screen)

	def clear_enemy_room(self):

		self.enemy_rooms_cleared += 1


mapa = Map(room_width=100, room_height=100)


running = True
battle_system = BattleSystem()
can_toggle_inventory = True

while running:
	for event in pygame.event.get():
		if event.type == pygame.QUIT:
			running = False

		# Obsługa ekwipunku (blokujemy podwójne otwarcie)
		if event.type == pygame.KEYDOWN:
			if event.key == pygame.K_TAB and can_toggle_inventory:
				player.toggle_inventory()
				can_toggle_inventory = False  # 🔥 Blokada, żeby nie spamować TAB-em

		elif event.type == pygame.KEYUP and event.key == pygame.K_TAB:
			can_toggle_inventory = True  # 🔓 Odblokowanie TAB po puszczeniu klawisza

		# ✅ Obsługa poruszania się po ekwipunku
		if player.inventory_open:
			player.draw_inventory(screen)
			pygame.display.flip()

			while player.inventory_open:  # 🔥 Blokujemy grę, dopóki ekwipunek jest otwarty
				for event in pygame.event.get():
					if event.type == pygame.KEYDOWN:
						if event.key == pygame.K_UP:
							player.selected_item_index = (player.selected_item_index - 1) % len(player.inventory)  # ⬆️
						elif event.key == pygame.K_DOWN:
							player.selected_item_index = (player.selected_item_index + 1) % len(player.inventory)  # ⬇️
						elif event.key == pygame.K_RETURN:  # Użycie przedmiotu
							player.use_item(player.selected_item_index)
							if battle_system.game_state == "fighting":
								battle_system.turn = "enemies"  # 🔥 W walce użycie przedmiotu kończy turę
							player.inventory_open = False  # Zamykamy ekwipunek po użyciu przedmiotu
						elif event.key == pygame.K_TAB or event.key == pygame.K_ESCAPE:
							player.inventory_open = False  # Zamknięcie ekwipunku

					player.draw_inventory(screen)  # 🔥 Aktualizujemy wyświetlanie ekwipunku po każdej zmianie
					pygame.display.flip()

			pygame.time.delay(100)  # 🔥 Małe opóźnienie, żeby uniknąć podwójnego wykrycia klawiszy
			continue  # ✅ Blokujemy resztę kodu, dopóki ekwipunek jest otwarty

		# Obsługa wiadomości w UI walki (znikają po Enterze)
		if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
			battle_system.battle_message = ""

		# Obsługa walki
		if battle_system.game_state == "fighting":
			battle_system.handle_battle_input(event, player)

		if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
			# Możemy wyjść z pokoju, jeśli NIE jest to pokój 'enemy'
			if current_room and battle_system.game_state != "fighting":
				print(f"🚪 Wychodzisz z pokoju {current_room.room_type}")
				mapa.reset_map()
				player.x, player.y = screen_width // 2, screen_height // 2  # 🔥 Przenosimy gracza na środek
				battle_system.game_state = "exploring"  # 🔥 Resetujemy tryb gry
			else:
				print("🚫 Nie można opuścić pokoju enemy bez walki!")

	# Rysowanie ekranu
	screen.fill((0, 0, 0))

	# Tryb walki
	if battle_system.game_state == "fighting":
		if battle_system.turn == "player":
			player.process_status_effects()

		screen.fill((0,0,0))
		for enemy in battle_system.current_enemies:
			enemy.draw(screen)
		battle_system.draw_battle_ui(screen, player)
		battle_system.draw_battle_message(screen)
		pygame.display.flip()

		if battle_system.turn == "enemies":
			battle_system.enemy_turn(player)

	# Eksploracja świata
	elif battle_system.game_state == "exploring":
		keys = pygame.key.get_pressed()
		player.move(keys)

		for room in mapa.rooms:
			if room.check_collision(player):
				print("Wejście do pokoju!")

				if room.room_type == "enemy":
					print("⚔️ Rozpoczyna się walka!")

					enemies_in_room = [enemy for enemy in mapa.enemies if room.x <= enemy.x <= room.x + room.width]

					if enemies_in_room:
						battle_system.start_battle(enemies_in_room)
						battle_system.game_state = "fighting"
					else:
						print("❌ Błąd: Brak przeciwników w pokoju enemy!")

				else:
					battle_system.game_state = "inside_room"
					current_room = room

		mapa.draw(screen)
		player.draw(screen)

	pygame.display.flip()

