#include <stdio.h>
#include "player.h"

void init_player(Player *p) {
    printf("Podaj imię postaci: ");
    scanf("%s", p->name);
    p->hp = 100;
    p->max_hp = 100;
    p->attack = 20;
    p->defense = 10;
}
