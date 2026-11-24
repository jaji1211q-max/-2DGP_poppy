import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pico2d import (
    SDL_BUTTON_LEFT,
    SDL_KEYDOWN,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEMOTION,
    SDLK_1,
)

from enemy import ENEMY_SIZE, Enemy
from gameworld import ENEMY_SPAWN_POINTS, PLATFORM_POSITION, GameWorld
from poppy import CANVAS_HEIGHT, CANVAS_WIDTH


class GameWorldTests(unittest.TestCase):
    def test_requires_initialization_before_drawing(self):
        with self.assertRaisesRegex(RuntimeError, "must be initialized"):
            GameWorld().draw()

    def test_initializes_and_delegates_lifecycle_to_player_and_poppy(self):
        event = SimpleNamespace(type=SDL_MOUSEMOTION, x=600, y=300)
        with (
            patch("gameworld.Poppy") as poppy_class,
            patch("gameworld.Player") as player_class,
            patch("gameworld.Platform") as platform_class,
            patch("gameworld.load_image"),
        ):
            world = GameWorld()

            self.assertEqual(world.canvas_size, (CANVAS_WIDTH, CANVAS_HEIGHT))
            world.initialize()
            world.handle_event(event)
            world.update(0.25)
            world.draw()

            poppy = poppy_class.return_value
            player = player_class.return_value
            platform = platform_class.return_value
            poppy_class.assert_called_once_with()
            poppy.update.assert_called_once_with(0.25)
            poppy.draw.assert_called_once_with()
            player_class.assert_called_once_with(poppy)
            player.handle_event.assert_called_once_with(event)
            player.update.assert_called_once_with(0.25)
            player.draw.assert_called_once_with()
            platform_class.assert_called_once_with(*PLATFORM_POSITION)
            platform.update.assert_called_once_with(player)
            platform.draw.assert_called_once_with()

            world.finalize()

        self.assertIsNone(world.poppy)
        self.assertIsNone(world.player)
        self.assertIsNone(world.platform)

    def test_forwards_input_events_to_player(self):
        mouse_event = SimpleNamespace(type=SDL_MOUSEMOTION, x=600, y=300)
        with (
            patch("gameworld.Poppy"),
            patch("gameworld.Player") as player_class,
            patch("gameworld.Platform"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            world.handle_event(mouse_event)

        player_class.return_value.handle_event.assert_called_once_with(
            mouse_event
        )

    def test_player_command_moves_poppy_without_moving_player(self):
        event = SimpleNamespace(
            type=SDL_MOUSEBUTTONDOWN,
            button=SDL_BUTTON_LEFT,
            x=600,
            y=300,
        )
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.Platform"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            player_start = (world.player.x, world.player.y)

            world.handle_event(event)
            world.update(0.1)

        self.assertEqual((world.poppy.x, world.poppy.y), (430.0, 300.0))
        self.assertEqual((world.player.x, world.player.y), player_start)
        self.assertEqual(world.player.state, "command")

    def test_one_key_spawns_an_enemy(self):
        event = SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1)
        with (
            patch("gameworld.Poppy"),
            patch("gameworld.Player"),
            patch("gameworld.Platform"),
            patch("gameworld.Enemy") as enemy_class,
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()

            world.handle_event(event)

        enemy_class.assert_called_once_with(
            *ENEMY_SPAWN_POINTS[0],
            world.poppy,
            world.player,
            world.enemy_image,
        )
        self.assertEqual(len(world.enemies), 1)

    def test_enemy_spawn_points_stay_inside_canvas(self):
        for x, y in ENEMY_SPAWN_POINTS:
            self.assertGreaterEqual(x, ENEMY_SIZE / 2)
            self.assertLessEqual(x, CANVAS_WIDTH - ENEMY_SIZE / 2)
            self.assertGreaterEqual(y, ENEMY_SIZE / 2)
            self.assertLessEqual(y, CANVAS_HEIGHT - ENEMY_SIZE / 2)

    def test_world_removes_enemy_when_it_touches_poppy(self):
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.Platform"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1))
            enemy = world.enemies[0]
            enemy.x = world.poppy.x
            enemy.y = world.poppy.y

            world.update(0.0)

        self.assertEqual(world.enemies, [])

    def test_enemy_reappears_after_player_is_eaten(self):
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.Platform"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            enemy = Enemy(
                world.player.x + 60,
                world.player.y,
                world.poppy,
                world.player,
                Mock(),
            )
            world.enemies.append(enemy)

            world.update(0.0)
            self.assertFalse(enemy.is_visible)
            self.assertTrue(world.player.is_visible)
            eating_position = (enemy.x, enemy.y)
            world.update(1.0)
            world.draw()

        self.assertTrue(world.player.is_eaten)
        self.assertFalse(world.player.is_visible)
        self.assertFalse(enemy.is_eating)
        self.assertTrue(enemy.is_visible)
        self.assertEqual((enemy.x, enemy.y), eating_position)
        self.assertEqual(world.enemies, [enemy])
        enemy.image.draw.assert_called_once_with(
            enemy.x,
            enemy.y,
            ENEMY_SIZE,
            ENEMY_SIZE,
        )

    def test_platform_prints_when_player_steps_on_it(self):
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.load_image"),
            patch("stepping_platform.draw_rectangle"),
            patch("builtins.print") as print_mock,
        ):
            world = GameWorld()
            world.initialize()
            platform = world.platform
            world.player.x, world.player.y = PLATFORM_POSITION

            world.update(0.0)

        print_mock.assert_called_once_with("발판 밟음")
        self.assertTrue(platform.player_is_on)


if __name__ == "__main__":
    unittest.main()
