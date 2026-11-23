import unittest
from unittest.mock import Mock

from enemy import (
    ENEMY_COLLISION_RADIUS,
    ENEMY_SIZE,
    ENEMY_SPEED,
    POPPY_COLLISION_RADIUS,
    Enemy,
)


class EnemyTests(unittest.TestCase):
    def setUp(self):
        self.poppy = Mock(x=500.0, y=300.0)
        self.player = Mock(x=200.0, y=300.0)
        self.image = Mock()
        self.enemy = Enemy(350.0, 300.0, self.poppy, self.player, self.image)

    def test_follows_the_nearest_character(self):
        self.enemy.update(0.5)

        self.assertAlmostEqual(self.enemy.x, 350 + ENEMY_SPEED * 0.5)
        self.assertAlmostEqual(self.enemy.y, 300.0)

    def test_switches_to_player_when_player_is_nearer(self):
        self.player.x = 100.0
        self.enemy.x = 230.0
        self.enemy.update(0.5)

        self.assertAlmostEqual(self.enemy.x, 170.0)
        self.assertAlmostEqual(self.enemy.y, 300.0)

    def test_stops_at_target_without_overshooting(self):
        self.enemy.x = self.player.x + 10
        self.enemy.y = 300.0
        self.enemy.update(1.0)

        self.assertEqual(
            (self.enemy.x, self.enemy.y),
            (self.player.x, self.player.y),
        )

    def test_disappears_when_it_touches_poppy(self):
        self.enemy.x = (
            self.poppy.x + ENEMY_COLLISION_RADIUS + POPPY_COLLISION_RADIUS
        )
        self.enemy.y = self.poppy.y

        self.assertFalse(self.enemy.update(0.0))

    def test_stays_alive_when_it_touches_only_the_player(self):
        self.enemy.x = self.player.x
        self.enemy.y = self.player.y

        self.assertTrue(self.enemy.update(0.0))

    def test_rejects_negative_delta_time(self):
        with self.assertRaises(ValueError):
            self.enemy.update(-0.1)

    def test_draws_the_enemy_sprite_at_game_size(self):
        self.enemy.draw()

        self.image.draw.assert_called_once_with(
            350.0,
            300.0,
            ENEMY_SIZE,
            ENEMY_SIZE,
        )


if __name__ == "__main__":
    unittest.main()
