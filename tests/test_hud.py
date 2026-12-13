import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import SDL_KEYDOWN, SDLK_SPACE, SDLK_d

import core.hud as hud
from player.player import (
    MADNESS_DAMAGE,
    MADNESS_MAX,
    MADNESS_RISE_PER_SPIRIT,
    MADNESS_SAFE_SPIRIT,
    MADNESS_STUN_DURATION,
    PLAYER_MAX_HEALTH,
    SPIRIT_MAX,
    Player,
)


class MadnessTest(unittest.TestCase):
    def test_gauge_stays_empty_at_or_below_the_safe_spirit_count(self):
        player = Player()
        player.spirit = MADNESS_SAFE_SPIRIT

        player.update(5.0)

        self.assertEqual(player.madness, 0)

    def test_each_spirit_above_the_safe_count_raises_the_gauge(self):
        player = Player()
        player.spirit = MADNESS_SAFE_SPIRIT + 2

        player.update(1.0)

        self.assertAlmostEqual(player.madness, 2 * MADNESS_RISE_PER_SPIRIT)

    def test_gauge_drains_after_spending_spirit(self):
        player = Player()
        player.madness = 50.0
        player.spirit = MADNESS_SAFE_SPIRIT

        player.update(1.0)

        self.assertLess(player.madness, 50.0)

    def test_full_gauge_damages_stuns_and_resets(self):
        player = Player()
        player.spirit = SPIRIT_MAX
        player.madness = MADNESS_MAX - 0.1
        player.invulnerability_time_remaining = 1.0

        player.update(0.1)

        self.assertEqual(player.madness, 0)
        self.assertEqual(player.health, PLAYER_MAX_HEALTH - MADNESS_DAMAGE)
        self.assertTrue(player.is_stunned)

    def test_stunned_player_cannot_move_or_jump_until_it_wears_off(self):
        player = Player()
        player.trigger_madness()
        start_x = player.x

        player.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_SPACE))
        player.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_d))
        player.update(MADNESS_STUN_DURATION / 2)

        self.assertEqual(player.x, start_x)
        self.assertEqual(player.jump_count, 0)

        player.update(MADNESS_STUN_DURATION)
        self.assertFalse(player.is_stunned)
        player.update(0.1)
        self.assertGreater(player.x, start_x)


class PlayerStatusHudTest(unittest.TestCase):
    def _draw(self, player):
        with (
            patch("core.hud.draw_rectangle") as draw_rectangle,
            patch("core.hud.draw_circle") as draw_circle,
            patch("core.hud.draw_line") as draw_line,
        ):
            hud.draw_hud(player, show_cursor=False)
        return draw_rectangle, draw_circle, draw_line

    def _fills(self, draw_rectangle, color):
        return [
            call.args
            for call in draw_rectangle.call_args_list
            if call.args[4:7] == color and call.kwargs.get("filled")
        ]

    def test_skull_rises_with_spirit_and_is_full_when_madness_starts(self):
        self.assertEqual(hud.skull_emergence(0), 0)
        self.assertLess(hud.skull_emergence(1), hud.skull_emergence(2))
        self.assertEqual(hud.skull_emergence(MADNESS_SAFE_SPIRIT + 1), 1)
        self.assertEqual(hud.skull_emergence(SPIRIT_MAX), 1)

    def test_no_skull_is_drawn_without_spirit(self):
        player = Player()
        player.spirit = 0

        draw_rectangle, _, _ = self._draw(player)

        self.assertFalse(self._fills(draw_rectangle, hud.BONE_COLOR))

    def test_skull_stays_inside_the_portrait(self):
        player = Player()
        for spirit in range(1, SPIRIT_MAX + 1):
            player.spirit = spirit
            draw_rectangle, _, _ = self._draw(player)
            bones = self._fills(draw_rectangle, hud.BONE_COLOR)
            self.assertTrue(bones)
            for left, bottom, right, top, *_ in bones:
                self.assertGreaterEqual(bottom, hud.PORTRAIT_BOTTOM)
                self.assertGreaterEqual(
                    left,
                    hud.PORTRAIT_CENTER_X - hud.PORTRAIT_RADIUS,
                )
                self.assertLessEqual(
                    right,
                    hud.PORTRAIT_CENTER_X + hud.PORTRAIT_RADIUS,
                )

    def test_bars_fill_with_health_and_madness(self):
        player = Player()
        player.health = PLAYER_MAX_HEALTH / 2
        player.madness = MADNESS_MAX / 4

        draw_rectangle, draw_circle, draw_line = self._draw(player)

        health = self._fills(draw_rectangle, hud.HEALTH_COLOR)
        madness = self._fills(draw_rectangle, hud.MADNESS_COLOR)
        self.assertEqual(len(health), 1)
        self.assertEqual(len(madness), 1)
        self.assertAlmostEqual(health[0][2] - health[0][0], hud.BAR_WIDTH / 2)
        self.assertAlmostEqual(
            madness[0][2] - madness[0][0],
            hud.BAR_WIDTH / 4,
        )
        self.assertGreater(madness[0][1], health[0][3])
        self.assertTrue(draw_circle.called)
        for call in draw_line.call_args_list:
            self.assertLessEqual(call.args[2], health[0][2])

    def test_empty_bars_draw_no_fill_or_hatching(self):
        player = Player()
        player.health = 0

        draw_rectangle, _, draw_line = self._draw(player)

        self.assertFalse(self._fills(draw_rectangle, hud.HEALTH_COLOR))
        self.assertFalse(self._fills(draw_rectangle, hud.MADNESS_COLOR))
        self.assertFalse(draw_line.called)


if __name__ == "__main__":
    unittest.main()
