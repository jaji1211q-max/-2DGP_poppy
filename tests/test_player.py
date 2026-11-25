import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (
    SDL_KEYDOWN,
    SDL_KEYUP,
    SDLK_a,
    SDLK_d,
    SDLK_LEFT,
    SDLK_RIGHT,
    SDLK_SPACE,
)

from player import (
    CANVAS_WIDTH,
    FLOOR_HEIGHT,
    JUMP_HEIGHT,
    PLAYER_HEIGHT,
    PLAYER_MOVE_SPEED,
    PLAYER_MOVE_SPEED_MULTIPLIER,
    PLAYER_WIDTH,
    Player,
)


class PlayerMovementTests(unittest.TestCase):
    def setUp(self):
        self.player = Player()

    def send_key(self, event_type, key):
        self.player.handle_event(SimpleNamespace(type=event_type, key=key))

    def test_horizontal_movement_matches_planned_speed(self):
        self.send_key(SDL_KEYDOWN, SDLK_d)
        self.player.update(1.0)

        expected_speed = CANVAS_WIDTH / 7 * 2.5
        self.assertEqual(PLAYER_MOVE_SPEED_MULTIPLIER, 2.5)
        self.assertAlmostEqual(PLAYER_MOVE_SPEED, expected_speed)
        self.assertAlmostEqual(
            self.player.x,
            CANVAS_WIDTH / 4 + expected_speed,
        )
        self.assertEqual(self.player.facing_direction, 1)

        self.send_key(SDL_KEYUP, SDLK_d)
        self.send_key(SDL_KEYDOWN, SDLK_a)
        self.player.update(0.5)
        self.assertAlmostEqual(
            self.player.x,
            CANVAS_WIDTH / 4 + expected_speed / 2,
        )
        self.assertEqual(self.player.facing_direction, -1)

    def test_arrow_keys_are_supported_and_opposing_input_cancels(self):
        self.send_key(SDL_KEYDOWN, SDLK_RIGHT)
        self.send_key(SDL_KEYDOWN, SDLK_LEFT)
        start_x = self.player.x

        self.player.update(1.0)

        self.assertEqual(self.player.x, start_x)

    def test_horizontal_position_stays_inside_canvas(self):
        self.player.x = PLAYER_WIDTH / 2
        self.send_key(SDL_KEYDOWN, SDLK_a)
        self.player.update(1.0)
        self.assertEqual(self.player.x, PLAYER_WIDTH / 2)

        self.send_key(SDL_KEYUP, SDLK_a)
        self.player.x = CANVAS_WIDTH - PLAYER_WIDTH / 2
        self.send_key(SDL_KEYDOWN, SDLK_d)
        self.player.update(1.0)
        self.assertEqual(
            self.player.x,
            CANVAS_WIDTH - PLAYER_WIDTH / 2,
        )

    def test_allows_exactly_two_jumps_before_landing(self):
        self.assertTrue(self.player.jump())
        self.player.update(0.1)
        self.assertFalse(self.player.is_grounded)
        self.assertTrue(self.player.jump())
        self.assertEqual(self.player.jump_count, 2)
        self.assertFalse(self.player.jump())
        self.assertEqual(self.player.jump_count, 2)

        for _ in range(300):
            self.player.update(1 / 120)
            if self.player.is_grounded:
                break

        self.assertTrue(self.player.is_grounded)
        self.assertEqual(self.player.y, FLOOR_HEIGHT)
        self.assertEqual(self.player.jump_count, 0)
        self.assertTrue(self.player.jump())

    def test_jump_apex_matches_three_character_heights(self):
        self.player.jump()
        highest_y = self.player.y

        for _ in range(300):
            self.player.update(1 / 120)
            highest_y = max(highest_y, self.player.y)
            if self.player.is_grounded:
                break

        self.assertAlmostEqual(
            highest_y - FLOOR_HEIGHT,
            JUMP_HEIGHT,
            delta=1.0,
        )
        self.assertEqual(JUMP_HEIGHT, PLAYER_HEIGHT * 3)

    def test_space_key_triggers_jump_only_on_key_down(self):
        self.send_key(SDL_KEYDOWN, SDLK_SPACE)
        self.assertEqual(self.player.jump_count, 1)

        self.send_key(SDL_KEYUP, SDLK_SPACE)
        self.assertEqual(self.player.jump_count, 1)

    def test_rejects_negative_delta_time(self):
        with self.assertRaisesRegex(ValueError, "must not be negative"):
            self.player.update(-0.01)

    def test_draws_player_as_rectangles_without_loading_art(self):
        with patch("player.draw_rectangle") as draw_rectangle:
            self.player.draw()

        draw_rectangle.assert_any_call(
            self.player.x - PLAYER_WIDTH / 2,
            FLOOR_HEIGHT,
            self.player.x + PLAYER_WIDTH / 2,
            FLOOR_HEIGHT + PLAYER_HEIGHT,
            72,
            180,
            218,
            filled=True,
        )
        self.assertEqual(draw_rectangle.call_count, 2)


if __name__ == "__main__":
    unittest.main()
