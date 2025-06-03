#ifndef ENEMY_H
#define ENEMY_H

typedef struct {
    const char *name;
    int max_hp;
    int attack;
    int defense;
} EnemyTemplate;

typedef struct {
    const char *name;
    int hp;
    int attack;
    int defense;
} Enemy;

extern EnemyTemplate enemy_pool[];  // tylko deklaracja extern!
extern int enemy_pool_size;

Enemy create_enemy(const char *name, int hp, int attack, int defense);

#endif
