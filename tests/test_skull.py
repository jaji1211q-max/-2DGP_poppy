import random
import unittest
from unittest.mock import patch

import maps.map_structure as map_structure
import enemies.skull as skull
from core.gameworld import BOSS_TRANSITION_DURATION, GameWorld
from player.player import PLAYER_HEIGHT, Player, SPIRIT_MAX
from enemies.skull import (
    ACTION_BOMB,
    ACTION_DRILL,
    ACTION_POISON,
    ACTION_SUMMON,
    ACTION_TRANSFORM,
    ARENA_FLOOR_Y,
    BOMB_REFLECT_DAMAGE,
    BOSS_MAX_HEALTH,
    DRILL_DAMAGE,
    PHASE_ONE,
    PHASE_TWO,
    POISON_LENGTH,
    Bomber,
    Drone,
    PoisonFloor,
    SkullBattle,
    VirusBomb,
)


def arena_player(x=300.0):
    player = Player()
    player.x = x
    player.y = ARENA_FLOOR_Y
    player.ground_y = ARENA_FLOOR_Y
    return player


def run(battle, player, seconds, step=1 / 60, damage_enemy=None):
    damage_enemy = damage_enemy or (
        lambda enemy, damage: enemy.take_damage(damage)
    )
    for _ in range(int(seconds / step)):
        battle.update(step, player, damage_enemy)


def run_action(battle, player, action, seconds=3.0):
    battle.boss.start_action(action)
    run(battle, player, seconds)


class SkullBattleTests(unittest.TestCase):
    def setUp(self):
        self.battle = SkullBattle(random.Random(1))
        self.player = arena_player(self.battle.boss.x - 300)

    def test_poison_floor_hurts_grounded_player_but_not_jumping_one(self):
        floor = PoisonFloor(500, ARENA_FLOOR_Y, -1, POISON_LENGTH[0])
        floor.update(1.0)
        grounded = arena_player(400)
        jumping = arena_player(400)
        jumping.y = ARENA_FLOOR_Y + PLAYER_HEIGHT * 2

        self.assertTrue(floor.hits(grounded.bounds))
        self.assertFalse(floor.hits(jumping.bounds))

    def test_poison_floor_spreads_toward_the_player_and_is_wider_in_phase_two(
        self,
    ):
        boss = self.battle.boss
        run_action(self.battle, self.player, ACTION_POISON, seconds=0.5)
        floor = self.battle.floors[0]
        self.assertEqual(floor.direction, -1)
        self.assertEqual(floor.length, POISON_LENGTH[0])

        self.battle.floors.clear()
        boss.phase = PHASE_TWO
        run_action(self.battle, self.player, ACTION_POISON, seconds=0.6)
        self.assertEqual(self.battle.floors[0].length, POISON_LENGTH[1])

    def test_poison_floor_can_not_be_parried(self):
        run_action(self.battle, self.player, ACTION_POISON, seconds=1.0)
        everywhere = (-10000, -10000, 10000, 10000)

        self.assertFalse(self.battle.parry_with_sword(everywhere))
        self.assertEqual(len(self.battle.floors), 1)

    def test_phase_one_throws_one_bomb_and_phase_two_throws_two_faster(self):
        boss = self.battle.boss
        run_action(self.battle, self.player, ACTION_BOMB, seconds=0.7)
        self.assertEqual(len(self.battle.bombs), 1)
        self.assertFalse(self.battle.bombs[0].charged)
        slow_speed = abs(self.battle.bombs[0].velocity_x)

        self.battle.bombs.clear()
        boss.phase = PHASE_TWO
        run_action(self.battle, self.player, ACTION_BOMB, seconds=0.5)
        self.assertEqual(len(self.battle.bombs), 2)
        self.assertTrue(all(b.charged for b in self.battle.bombs))
        fast_speed = max(abs(b.velocity_x) for b in self.battle.bombs)
        self.assertGreater(fast_speed, slow_speed)

    def test_virus_bomb_explodes_on_the_player(self):
        bomb = VirusBomb(
            self.player.x + 200,
            300,
            self.player.x,
            ARENA_FLOOR_Y + 20,
            0.8,
        )
        self.battle.bombs = [bomb]
        self.battle.boss.idle_remaining = 99

        # Only the floor, so the lob cannot land on a platform on its way.
        with patch("enemies.skull.ARENA_PLATFORMS", skull.ARENA_PLATFORMS[-1:]):
            run(self.battle, self.player, 1.2)

        self.assertEqual(self.battle.bombs, [])
        self.assertLess(self.player.health, 100)

    def test_sword_parry_sends_virus_bomb_back_into_the_boss(self):
        boss = self.battle.boss
        boss.idle_remaining = 99
        bomb = VirusBomb(
            self.player.x + 40,
            self.player.y + 40,
            self.player.x,
            ARENA_FLOOR_Y,
            0.8,
        )
        self.battle.bombs = [bomb]

        parried = self.battle.parry_with_sword(
            (self.player.x, self.player.y, self.player.x + 120,
             self.player.y + 100)
        )
        run(self.battle, self.player, 1.5)

        self.assertTrue(parried)
        self.assertEqual(boss.health, BOSS_MAX_HEALTH - BOMB_REFLECT_DAMAGE)
        self.assertEqual(self.player.health, 100)

    def test_gun_shot_also_parries_a_virus_bomb(self):
        bomb = VirusBomb(500, 200, 300, ARENA_FLOOR_Y, 0.8)
        self.battle.bombs = [bomb]

        self.assertTrue(self.battle.parry_with_shot((400, 200), (600, 200)))
        self.assertTrue(bomb.is_reflected)

    def test_bombers_burst_into_poison_fog_when_left_alive(self):
        run_action(self.battle, self.player, ACTION_SUMMON, seconds=1.2)
        self.assertEqual(len(self.battle.bombers), 2)
        self.battle.boss.idle_remaining = 99

        run(self.battle, self.player, 8.0)

        self.assertEqual(self.battle.bombers, [])
        self.assertLess(self.player.health, 100)

    def test_killing_a_bomber_quickly_prevents_the_fog(self):
        bomber = Bomber(self.player.x + 400, ARENA_FLOOR_Y)
        self.battle.bombers = [bomber]
        self.battle.boss.idle_remaining = 99

        bomber.take_damage(bomber.health)
        run(self.battle, self.player, 0.5)

        self.assertEqual(self.battle.bombers, [])
        self.assertEqual(self.battle.fogs, [])

    def test_boss_transforms_into_phase_two_at_half_health(self):
        boss = self.battle.boss
        boss.take_damage(BOSS_MAX_HEALTH / 2)
        boss.idle_remaining = 0

        run(self.battle, self.player, 0.1)
        self.assertEqual(boss.action, ACTION_TRANSFORM)
        self.assertFalse(boss.take_damage(5))  # invulnerable while changing

        run(self.battle, self.player, 1.5)
        self.assertEqual(boss.phase, PHASE_TWO)

    def test_drill_dash_hits_hard(self):
        boss = self.battle.boss
        boss.phase = PHASE_TWO
        boss.facing_direction = -1

        run_action(self.battle, self.player, ACTION_DRILL, seconds=1.5)

        self.assertEqual(self.player.health, 100 - DRILL_DAMAGE)

    def test_phase_two_summons_drones_that_shoot(self):
        boss = self.battle.boss
        boss.phase = PHASE_TWO
        run_action(self.battle, self.player, skull.ACTION_DRONE, seconds=0.9)
        self.assertEqual(len(self.battle.drones), 1)
        boss.idle_remaining = 99

        run(self.battle, self.player, 4.0)

        self.assertLess(self.player.health, 100)

    def test_phase_one_never_uses_phase_two_patterns(self):
        boss = self.battle.boss
        seen = {boss._choose_action(0, 0) for _ in range(50)}
        self.assertEqual(boss.phase, PHASE_ONE)
        self.assertTrue(seen <= {ACTION_POISON, ACTION_BOMB, ACTION_SUMMON})


class SkullWorldTests(unittest.TestCase):
    def make_world(self):
        world = GameWorld()
        world.initialize()
        world.battle_rng = random.Random(2)
        return world

    def test_reaching_the_end_of_the_map_switches_to_the_boss_arena(self):
        world = self.make_world()
        player = world.player
        player.x = map_structure.MAP_WIDTH - 10
        player.y = map_structure.SEWER_03_PLATFORMS[-1][2]
        player.ground_y = player.y

        world.update(1 / 60)
        self.assertIsNotNone(world.transition_time)
        self.assertIsNone(world.battle)

        for _ in range(int(BOSS_TRANSITION_DURATION * 60) + 2):
            world.update(1 / 60)

        self.assertIsNone(world.transition_time)
        self.assertIsNotNone(world.battle)
        self.assertIn(world.battle.boss, world.enemies)
        self.assertEqual(world.map_width, skull.ARENA_WIDTH)
        self.assertEqual(player.x, skull.ARENA_PLAYER_START_X)

    def test_killing_a_drone_refills_more_spirit(self):
        world = self.make_world()
        world.start_boss_battle()
        drone = Drone(300, 300, 1)
        world.battle.drones.append(drone)
        world.player.spirit = 0

        world._damage_enemy(world.player, drone, drone.health)

        self.assertEqual(world.player.spirit, min(SPIRIT_MAX, 2))

    def test_sword_hits_the_boss(self):
        world = self.make_world()
        world.start_boss_battle()
        boss = world.battle.boss
        world.player.x = boss.x - 60
        world.player.facing_direction = 1

        with patch("core.gameworld.circle_overlaps_rectangle", return_value=True):
            world._resolve_sword_attack(world.player)

        self.assertLess(boss.health, BOSS_MAX_HEALTH)


if __name__ == "__main__":
    unittest.main()
