import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import SDL_KEYDOWN, SDLK_d
from gameworld import GameWorld
from player import PLAYER_MOVE_SPEED


class GameWorldTests(unittest.TestCase):
    def test_world_integrates_player_movement_and_lifecycle(self):
        world = GameWorld()

        self.assertEqual(world.canvas_size, (1200, 900))
        world.initialize()
        start_x = world.player.x
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_d))
        world.update(0.5)
        self.assertAlmostEqual(
            world.player.x,
            start_x + PLAYER_MOVE_SPEED * 0.5,
        )

        with (
            patch("gameworld.draw_rectangle") as draw_floor,
            patch("player.draw_rectangle") as draw_player,
        ):
            world.draw()

        draw_floor.assert_called_once()
        self.assertEqual(draw_player.call_count, 2)
        world.finalize()
        self.assertIsNone(world.player)


if __name__ == "__main__":
    unittest.main()
