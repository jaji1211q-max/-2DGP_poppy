import unittest
from unittest.mock import Mock, patch

from core.sprites import draw_sprite


class SpriteTests(unittest.TestCase):
    def test_draws_a_flipped_frame_from_the_second_row(self):
        image = Mock()
        image.h = 766

        with (
            patch("core.sprites._IMAGES", {}),
            patch("core.sprites.load_image", return_value=image) as load_image,
        ):
            draw_sprite(
                "attack_1.png",
                8,
                8,
                427,
                383,
                16,
                30,
                100,
                80,
                358,
                276,
                flip_x=True,
                pivot_x=80,
                angle=0.5,
            )

        load_image.assert_called_once()
        draw_args = image.clip_composite_draw.call_args.args
        self.assertEqual(draw_args[:6], (0, 30, 427, 337, 0.5, "h"))
        self.assertAlmostEqual(draw_args[6], 100 - 133.5 * 358 / 427)
        self.assertEqual(draw_args[7:], (218, 358, 276))


if __name__ == "__main__":
    unittest.main()
