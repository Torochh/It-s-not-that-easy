import pygame
import random
pygame.init()

screen_width =1920
screen_height = 1080

screen = pygame.display.set_mode((screen_width, screen_height))
pygame.display.set_caption("It's not that easy")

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


class room:
	def __init__(self, x, y, width, height):
		self.x = x
		self.y = y
		self.width = width
		self.height = height
		self.room_type = random.choice(['empty','enemy','treasure'])

	def draw(self, screen):
		color = (100, 100, 100) if self.room_type == 'empty' else (255, 0, 0) if self.room_type == 'enemy' else (0, 255, 0)
		pygame.draw.rect(screen, color, (self.x, self.y, self.width, self.height))


	def check_collision(self, player):

		if (self.x < player.x + player.width and
			self.x + self.width > player.x and
			self.y < player.y + player.height and
			self.y + self.height > player.y):
			return True
		return False


class Map:
	def __init__(self, num_rooms, room_width, room_height):
		self.rooms = []
		self.num_rooms = num_rooms
		self.room_width = room_width
		self.room_height = room_height
		self.generate_map()

	def generate_map(self):
		for i in range(self.num_rooms):
			x = random.randint(0, screen_width - self.room_width)
			y = random.randint(0, screen_height - self.room_height)
			self.rooms.append(room(x, y, self.room_width, self.room_height))

	def draw(self, screen):
		for room in self.rooms:
			room.draw(screen)

mapa = Map(num_rooms=5, room_width=100, room_height=100)

running = True
while running:
	for event in pygame.event.get():
		if event.type == pygame.QUIT:
			running = False

	for room in mapa.rooms:
		if room.check_collision(player):
#			print("Wejscie do pokoju")
			room.room_type = 'enemy'


	keys = pygame.key.get_pressed()

	player.move(keys)

	screen.fill((BLACK))
	player.draw(screen)

	mapa.draw(screen)

	pygame.display.flip()


pygame.quit()
