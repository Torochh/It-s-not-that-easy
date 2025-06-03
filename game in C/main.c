#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "player.h"
#include "enemy.h"

void battle(Player *p, Enemy *e) {
    printf("Rozpoczynasz walkę z %s!\n", e->name);
    while (p->hp > 0 && e->hp > 0) {
        printf("\n[Twoje HP: %d] [HP przeciwnika: %d]\n", p->hp, e->hp);
        printf("1. Atakuj\n2. Nic nie rób\nWybór: ");
        int choice;
        scanf("%d", &choice);

        if (choice == 1) {
            int dmg = p->attack - e->defense;
            if (dmg < 0) dmg = 0;
            e->hp -= dmg;
            printf("Zadałeś %d obrażeń!\n", dmg);
        }

        if (e->hp > 0) {
            int dmg = e->attack - p->defense;
            if (dmg < 0) dmg = 0;
            p->hp -= dmg;
            printf("%s zadał ci %d obrażeń!\n", e->name, dmg);
        }
    }

    if (p->hp <= 0) {
        printf("\nZginąłeś!\n");
    } else {
        printf("\nPokonałeś %s!\n", e->name);
    }
}

int main() {
    srand(time(NULL));

    Player player;
    init_player(&player);

    int idx = rand() % enemy_pool_size;
    Enemy random_enemy = create_enemy(
        enemy_pool[idx].name,
        enemy_pool[idx].max_hp,
        enemy_pool[idx].attack,
        enemy_pool[idx].defense
    );

    battle(&player, &random_enemy);

    return 0;
}
