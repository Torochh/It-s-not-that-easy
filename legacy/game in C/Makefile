CC=gcc
CFLAGS=-Wall -Wextra -std=c11
OBJS=main.o player.o enemy.o

gra: $(OBJS)
	$(CC) $(CFLAGS) -o gra $(OBJS)

main.o: main.c player.h enemy.h
player.o: player.c player.h
enemy.o: enemy.c enemy.h

clean:
	rm -f *.o gra
