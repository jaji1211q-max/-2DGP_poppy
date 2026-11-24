import unittest
from unittest.mock import Mock

from enemy import (
    ENEMY_COLLISION_RADIUS,
    ENEMY_DISPLAY_SIZE,
    ENEMY_SIZE,
    ENEMY_SPEED,
    POPPY_COLLISION_RADIUS,
    Enemy,
)


class EnemyTests(unittest.TestCase):
    def setUp(self):
        self.poppy = Mock(x=500.0, y=300.0)
        self.player = Mock(x=200.0, y=300.0)
        self.player.is_eaten = False
        self.player.is_visible = True
        self.player.eat = Mock()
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

    def test_stays_still_when_a_wall_blocks_its_target(self):
        self.enemy.x = 800.0
        self.enemy.y = 450.0
        self.poppy.x = 300.0
        self.poppy.y = 450.0
        self.player.is_eaten = True
        start = (self.enemy.x, self.enemy.y)

        self.enemy.update(1.0, lambda enemy, target: True)

        self.assertEqual((self.enemy.x, self.enemy.y), start)

    def test_stops_at_target_without_overshooting(self):
        self.enemy.x = self.poppy.x - 150
        self.enemy.y = 300.0
        self.enemy.update(2.0)

        self.assertEqual(
            (self.enemy.x, self.enemy.y),
            (self.poppy.x, self.poppy.y),
        )

    def test_disappears_when_it_touches_poppy(self):
        self.enemy.x = (
            self.poppy.x + ENEMY_COLLISION_RADIUS + POPPY_COLLISION_RADIUS
        )
        self.enemy.y = self.poppy.y

        self.assertFalse(self.enemy.update(0.0))

    def test_disappears_while_eating_then_reappears_at_the_same_position(self):
        self.enemy.x = self.player.x
        self.enemy.y = self.player.y

        self.assertTrue(self.enemy.update(0.0))
        self.assertTrue(self.enemy.is_eating)
        self.assertFalse(self.enemy.is_visible)
        self.player.eat.assert_called_once_with()

        eating_position = (self.enemy.x, self.enemy.y)
        self.assertTrue(self.enemy.update(1.0))
        self.assertFalse(self.enemy.is_visible)
        self.assertEqual((self.enemy.x, self.enemy.y), eating_position)

        self.player.is_visible = False
        self.assertTrue(self.enemy.update(0.0))
        self.assertFalse(self.enemy.is_eating)
        self.assertTrue(self.enemy.is_visible)
        self.assertEqual((self.enemy.x, self.enemy.y), eating_position)

    def test_ignores_player_after_they_have_been_eaten(self):
        self.player.is_eaten = True
        self.enemy.update(0.5)

        self.assertAlmostEqual(self.enemy.x, 350 + ENEMY_SPEED * 0.5)
        self.player.eat.assert_not_called()

    def test_rejects_negative_delta_time(self):
        with self.assertRaises(ValueError):
            self.enemy.update(-0.1)

    def test_draws_the_enemy_sprite_at_game_size(self):
        self.enemy.draw()

        self.image.draw.assert_called_once_with(
            350.0,
            300.0,
            ENEMY_DISPLAY_SIZE,
            ENEMY_DISPLAY_SIZE,
        )

    def test_does_not_draw_while_hidden(self):
        self.enemy.is_visible = False

        self.enemy.draw()

        self.image.draw.assert_not_called()


if __name__ == "__main__":
    unittest.main()
