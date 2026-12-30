#include "enemy.h"

EnemyTemplate enemy_pool[] = {
    {"Goblin", 50, 15, 5},
    {"Ork", 80, 20, 10},
    {"Wilk", 40, 12, 3},
    {"Smok", 150, 30, 20}
};

int enemy_pool_size = sizeof(enemy_pool) / sizeof(enemy_pool[0]);

Enemy create_enemy(const char *name, int hp, int attack, int defense) {
    Enemy e;
    e.name = name;
    e.hp = hp;
    e.attack = attack;
    e.defense = defense;
    return e;
}
