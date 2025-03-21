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
		self.width = width
		self.height = height
		self.speed = speed
		self.color = WHITE

	def move(self, keys):
		if keys[pygame.K_w]:
			self.y -= self.speed
		if keys[pygame.K_s]:
			self.y += self.speed
		if keys[pygame.K_a]:
			self.x -= self.speed
		if keys[pygame.K_d]:
			self.x += self.speed

	def draw(self, screen):
		pygame.draw.rect(screen, self.color, (self.x, self.y, self.width, self.height))

player = Player(x=screen_width//2, y=screen_height//2, width=50, height=50, speed=2)


class Room:
	def __init__(self, x, y, width, height, room_type='empty'):
		self.x = x
		self.y = y
		self.width = width
		self.height = height
		self.room_type = room_type

	def draw(self, screen):
		color = (0, 255, 0)  # Domyślny kolor dla pokoju
		if self.room_type == 'enemy':
			color = (255, 0, 0)  # Pokój z przeciwnikami
		elif self.room_type == 'treasure':
			color = (255, 255, 0)  # Pokój ze skarbem
		elif self.room_type == 'merchant':
			color = (0, 0, 255)  # Pokój z kupcem
		elif self.room_type == 'crafting':
			color = (150, 75, 0)  # Pokój z craftingiem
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


class Map:
	def __init__(self, room_width, room_height):
		self.rooms = []
		self.room_width = room_width
		self.room_height = room_height
		self.enemy_rooms_cleared = 0
		self.generate_map()

	def generate_map(self):

		positions = [
		(screen_width // 4 - self.room_width // 2, screen_height // 3 - self.room_height // 2),  # Pokój 1 (lewa strona)
		(3 * screen_width // 4 - self.room_width // 2, screen_height // 3 - self.room_height // 2),  # Pokój 2 (prawa strona)
		(screen_width // 4 - self.room_width // 2, 2 * screen_height // 3 - self.room_height // 2),  # Pokój 3 (dolna część)
		(3 * screen_width // 4 - self.room_width // 2, 2 * screen_height // 3 - self.room_height // 2)]  # Pokój 4 (górna część)

        # Dodanie pokoi na podstawie tych pozycji
		for pos in positions:
			x, y = pos
			room_type = random.choice(['enemy','empty'])  # Losowy typ pokoju
			self.rooms.append(Room(x, y, self.room_width, self.room_height, room_type))

        # Piąty pokój na górze ekranu (pokój z craftingiem, kupcem itp.)
		center_x = (screen_width - self.room_width) // 2
		center_y = 50  # Ustawienie pokoju na górze ekranu
		self.rooms.append(Room(center_x, center_y, self.room_width, self.room_height, 'crafting'))


		treasure_chance = min(20 + self.enemy_rooms_cleared * 10, 100)
		merchant_chance = min(10 + self.enemy_rooms_cleared * 5, 100)

		if self.enemy_rooms_cleared > 0:
			if random.randint(1, 100) <= treasure_chance:
				room_type = 'treasure'
			elif random.randint(1,100) <= merchant_chance:
				room_type = 'merchant'
			else :
				room_type = random.choice(['enemy','empty'])
		else:
			room_type = 'enemy'



	def draw(self, screen):
		for room in self.rooms:
			room.draw(screen)

	def clear_enemy_room(self):
		self.enemy_rooms_cleared += 1


mapa = Map(room_width=100, room_height=100)

running = True
df_position = (960, 540)

while running:
	for event in pygame.event.get():
		if event.type == pygame.QUIT:
			running = False

		if game_state == "inside_room" and event.type == pygame.KEYDOWN:
			if event.key == pygame.K_ESCAPE:
				print("Wychodzenie z pokoju...")
				game_state = "exploring"
				player.x, player.y = df_position

	keys = pygame.key.get_pressed()

	if game_state == "inside_room":
		screen.fill((150, 0, 0))
		pygame.display.flip()
		continue

	if game_state == "exploring":
		player.move(keys)

		for room in mapa.rooms:
			if room.check_collision(player):
				print("Wejście do pokoju!")
				game_state = "inside_room"
				current_room = room

		screen.fill(BLACK)
		mapa.draw(screen)
		player.draw(screen)
		pygame.display.flip()


	screen.fill((BLACK))
	player.draw(screen)

	mapa.draw(screen)

	pygame.display.flip()


pygame.quit()
