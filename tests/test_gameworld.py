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

from enemy import ENEMY_DISPLAY_SIZE, ENEMY_SIZE, Enemy
from gameworld import (
    ENEMY_SPAWN_POINTS,
    PLATFORM_POSITION,
    GameWorld,
)
from laboratory_map import (
    ENEMY_START_POSITION,
    PLAYER_START_POSITION,
    POPPY_START_POSITION,
    PRESSURE_PLATE_POSITIONS,
)
from player import FRAME_HEIGHT as PLAYER_FRAME_HEIGHT
from player import FRAME_WIDTH as PLAYER_FRAME_WIDTH
from player import DISPLAY_FRAME_HEIGHT as PLAYER_DISPLAY_HEIGHT
from player import DISPLAY_FRAME_WIDTH as PLAYER_DISPLAY_WIDTH
from poppy import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    CHARACTER_SCALE,
    DISPLAY_FRAME_HEIGHT as POPPY_DISPLAY_HEIGHT,
    DISPLAY_FRAME_WIDTH as POPPY_DISPLAY_WIDTH,
    FRAME_HEIGHT as POPPY_FRAME_HEIGHT,
    FRAME_WIDTH as POPPY_FRAME_WIDTH,
)


class GameWorldTests(unittest.TestCase):
    def test_requires_initialization_before_drawing(self):
        with self.assertRaisesRegex(RuntimeError, "must be initialized"):
            GameWorld().draw()

    def test_canvas_is_fifty_percent_larger(self):
        self.assertEqual(GameWorld.canvas_size, (1200, 900))

    def test_character_draw_sizes_are_thirty_percent_smaller(self):
        self.assertEqual(CHARACTER_SCALE, 0.7)
        self.assertAlmostEqual(ENEMY_DISPLAY_SIZE, ENEMY_SIZE * 0.7)
        self.assertAlmostEqual(
            PLAYER_DISPLAY_WIDTH,
            PLAYER_FRAME_WIDTH * 0.7,
        )
        self.assertAlmostEqual(
            PLAYER_DISPLAY_HEIGHT,
            PLAYER_FRAME_HEIGHT * 0.7,
        )
        self.assertAlmostEqual(
            POPPY_DISPLAY_WIDTH,
            POPPY_FRAME_WIDTH * 0.7,
        )
        self.assertAlmostEqual(
            POPPY_DISPLAY_HEIGHT,
            POPPY_FRAME_HEIGHT * 0.7,
        )

    def test_initializes_and_delegates_lifecycle_to_player_and_poppy(self):
        event = SimpleNamespace(type=SDL_MOUSEMOTION, x=600, y=300)
        with (
            patch("gameworld.Poppy") as poppy_class,
            patch("gameworld.Player") as player_class,
            patch("gameworld.Platform") as platform_class,
            patch("gameworld.LaboratoryMap") as map_class,
            patch("gameworld.Enemy") as enemy_class,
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
            level_map = map_class.return_value
            poppy_class.assert_called_once_with()
            poppy.update.assert_called_once_with(0.25)
            poppy.draw.assert_called_once_with()
            player_class.assert_called_once_with(poppy)
            player.handle_event.assert_called_once_with(event)
            player.update.assert_called_once_with(0.25)
            player.draw.assert_called_once_with()
            self.assertEqual(platform_class.call_count, 2)
            platform_class.assert_any_call(*PLATFORM_POSITION)
            self.assertEqual(len(world.platforms), 2)
            level_map.update.assert_called_once_with(
                player,
                poppy,
                world.platforms,
            )
            level_map.draw.assert_called_once_with()
            self.assertEqual(platform.draw.call_count, 2)
            enemy_class.assert_called_once_with(
                *ENEMY_START_POSITION,
                poppy,
                player,
                world.enemy_image,
            )

            world.finalize()

        self.assertIsNone(world.poppy)
        self.assertIsNone(world.player)
        self.assertIsNone(world.platform)
        self.assertIsNone(world.level_map)

    def test_forwards_input_events_to_player(self):
        mouse_event = SimpleNamespace(type=SDL_MOUSEMOTION, x=600, y=300)
        with (
            patch("gameworld.Poppy"),
            patch("gameworld.Player") as player_class,
            patch("gameworld.Platform"),
            patch("gameworld.LaboratoryMap"),
            patch("gameworld.Enemy"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            world.handle_event(mouse_event)

        player_class.return_value.handle_event.assert_called_once_with(
            mouse_event
        )

    def test_initializes_the_stage_layout_and_default_enemy(self):
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()

        self.assertEqual(
            (world.player.x, world.player.y),
            PLAYER_START_POSITION,
        )
        self.assertEqual(
            (world.poppy.x, world.poppy.y),
            POPPY_START_POSITION,
        )
        self.assertEqual(
            [(platform.x, platform.y) for platform in world.platforms],
            list(PRESSURE_PLATE_POSITIONS),
        )
        self.assertEqual(len(world.enemies), 1)
        self.assertEqual(
            (world.enemies[0].x, world.enemies[0].y),
            ENEMY_START_POSITION,
        )

    def test_enemy_stays_in_its_room_when_the_door_is_closed(self):
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            enemy = world.enemies[0]
            start = (enemy.x, enemy.y)

            world.update(1.0)

        self.assertEqual((enemy.x, enemy.y), start)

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
            patch("gameworld.LaboratoryMap"),
            patch("gameworld.Enemy"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            player_start = (world.player.x, world.player.y)
            poppy_start = (world.poppy.x, world.poppy.y)

            world.handle_event(event)
            world.update(0.1)

        direction_x = 600 - poppy_start[0]
        direction_y = 600 - poppy_start[1]
        direction_length = (direction_x**2 + direction_y**2) ** 0.5
        expected_position = (
            poppy_start[0] + direction_x * 30 / direction_length,
            poppy_start[1] + direction_y * 30 / direction_length,
        )
        self.assertAlmostEqual(world.poppy.x, expected_position[0])
        self.assertAlmostEqual(world.poppy.y, expected_position[1])
        self.assertEqual((world.player.x, world.player.y), player_start)
        self.assertEqual(world.player.state, "command")

    def test_one_key_spawns_an_enemy(self):
        event = SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1)
        with (
            patch("gameworld.Poppy"),
            patch("gameworld.Player"),
            patch("gameworld.Platform"),
            patch("gameworld.LaboratoryMap"),
            patch("gameworld.Enemy") as enemy_class,
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()

            world.handle_event(event)

        enemy_class.assert_any_call(
            *ENEMY_SPAWN_POINTS[0],
            world.poppy,
            world.player,
            world.enemy_image,
        )
        self.assertEqual(len(world.enemies), 2)

    def test_enemy_spawn_points_stay_inside_canvas(self):
        for x, y in ENEMY_SPAWN_POINTS:
            self.assertGreaterEqual(x, ENEMY_DISPLAY_SIZE / 2)
            self.assertLessEqual(x, CANVAS_WIDTH - ENEMY_DISPLAY_SIZE / 2)
            self.assertGreaterEqual(y, ENEMY_DISPLAY_SIZE / 2)
            self.assertLessEqual(y, CANVAS_HEIGHT - ENEMY_DISPLAY_SIZE / 2)

    def test_world_removes_enemy_when_it_touches_poppy(self):
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.load_image"),
        ):
            world = GameWorld()
            world.initialize()
            world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1))
            enemy = world.enemies[-1]
            enemy.x = world.poppy.x
            enemy.y = world.poppy.y

            world.update(0.0)

        self.assertNotIn(enemy, world.enemies)

    def test_enemy_reappears_after_player_is_eaten(self):
        with (
            patch("poppy.load_image"),
            patch("player.load_image"),
            patch("gameworld.load_image"),
            patch("laboratory_map.draw_rectangle"),
            patch("laboratory_map.draw_line"),
            patch("laboratory_map.draw_circle"),
            patch("stepping_platform.draw_rectangle"),
        ):
            world = GameWorld()
            world.initialize()
            world.enemies.clear()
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
            ENEMY_DISPLAY_SIZE,
            ENEMY_DISPLAY_SIZE,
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
        self.assertTrue(world.level_map.door_is_open)


if __name__ == "__main__":
    unittest.main()
