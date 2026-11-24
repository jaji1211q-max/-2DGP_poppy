import unittest
from types import SimpleNamespace
from unittest.mock import patch

from stepping_platform import PLATFORM_HEIGHT, PLATFORM_WIDTH, Platform


class SteppingPlatformTests(unittest.TestCase):
    def setUp(self):
        self.platform = Platform(400, 300)
        self.player = SimpleNamespace(x=200, y=300, is_visible=True)

    def test_prints_once_when_player_enters_platform(self):
        self.player.x = 400
        with patch("builtins.print") as print_mock:
            stepped_on = self.platform.update(self.player)
            stayed_on = self.platform.update(self.player)

        print_mock.assert_called_once_with("발판 밟음")
        self.assertTrue(stepped_on)
        self.assertFalse(stayed_on)
        self.assertTrue(self.platform.is_activated)

    def test_prints_again_after_player_leaves_and_reenters(self):
        self.player.x = 400
        with patch("builtins.print") as print_mock:
            self.platform.update(self.player)
            self.player.x = 200
            self.platform.update(self.player)
            self.player.x = 400
            self.platform.update(self.player)

        self.assertEqual(print_mock.call_count, 2)

    def test_poppy_can_raise_the_platform(self):
        self.player.x = 100
        poppy = SimpleNamespace(x=400, y=300)

        with patch("builtins.print") as print_mock:
            raised = self.platform.update(self.player, poppy)

        self.assertTrue(raised)
        self.assertTrue(self.platform.poppy_is_on)
        self.assertTrue(self.platform.is_raised)
        print_mock.assert_called_once_with("발판 밟음")

    def test_hidden_player_does_not_activate_platform(self):
        self.player.x = 400
        self.player.is_visible = False
        with patch("builtins.print") as print_mock:
            self.platform.update(self.player)

        print_mock.assert_not_called()
        self.assertFalse(self.platform.player_is_on)

    def test_draws_three_layers_of_platform(self):
        with patch("stepping_platform.draw_rectangle") as draw_rectangle:
            self.platform.draw()

        self.assertEqual(draw_rectangle.call_count, 3)
        draw_rectangle.assert_any_call(
            400 - PLATFORM_WIDTH / 2,
            300 - PLATFORM_HEIGHT / 2,
            400 + PLATFORM_WIDTH / 2,
            300 + PLATFORM_HEIGHT / 2,
            24,
            21,
            22,
            filled=True,
        )


if __name__ == "__main__":
    unittest.main()
