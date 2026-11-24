import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from laboratory_map import (
    DOOR_LEFT,
    DOOR_RIGHT,
    EXIT_POSITION,
    PLAYER_START_POSITION,
    POPPY_START_POSITION,
    PRESSURE_PLATE_POSITIONS,
    LaboratoryMap,
)
from poppy import DISPLAY_FRAME_WIDTH
from stepping_platform import Platform


class LaboratoryMapTests(unittest.TestCase):
    def setUp(self):
        self.level_map = LaboratoryMap(Mock())
        self.player = SimpleNamespace(
            x=PLAYER_START_POSITION[0],
            y=PLAYER_START_POSITION[1],
            is_visible=True,
            is_eaten=False,
        )
        self.poppy = SimpleNamespace(
            x=POPPY_START_POSITION[0],
            y=POPPY_START_POSITION[1],
            is_moving=False,
        )

    def test_either_pressure_plate_opens_the_central_door(self):
        plates = [
            Platform(*position) for position in PRESSURE_PLATE_POSITIONS
        ]
        self.player.x, self.player.y = PRESSURE_PLATE_POSITIONS[1]

        with patch("builtins.print"):
            self.level_map.update(self.player, self.poppy, plates)

        self.assertTrue(plates[1].is_activated)
        self.assertTrue(self.level_map.door_is_open)

    def test_poppy_can_raise_a_plate_and_hold_the_door_open(self):
        plates = [
            Platform(*position) for position in PRESSURE_PLATE_POSITIONS
        ]
        self.poppy.x, self.poppy.y = PRESSURE_PLATE_POSITIONS[0]

        with patch("builtins.print"):
            self.level_map.update(self.player, self.poppy, plates)

        self.assertTrue(plates[0].poppy_is_on)
        self.assertTrue(plates[0].is_raised)
        self.assertTrue(self.level_map.door_is_open)

        self.poppy.x, self.poppy.y = POPPY_START_POSITION
        self.level_map.update(self.player, self.poppy, plates)
        self.assertFalse(plates[0].is_raised)
        self.assertFalse(self.level_map.door_is_open)

    def test_enemy_path_across_the_divider_is_blocked_by_closed_door(self):
        enemy = SimpleNamespace(x=800, y=450, is_eating=True)
        target = SimpleNamespace(x=400, y=450)

        self.assertTrue(self.level_map.is_path_blocked(enemy, target))

        self.level_map.door_is_open = True
        self.assertFalse(self.level_map.is_path_blocked(enemy, target))

        target.y = 750
        self.assertTrue(self.level_map.is_path_blocked(enemy, target))

    def test_closed_door_blocks_crossing_the_divider(self):
        self.poppy.x = DOOR_RIGHT + 20
        self.poppy.y = 450
        previous_position = (DOOR_LEFT - 20, self.poppy.y)

        self.level_map.constrain_character(self.poppy, previous_position)

        self.assertEqual(
            self.poppy.x,
            DOOR_LEFT - DISPLAY_FRAME_WIDTH / 2,
        )

    def test_open_door_allows_crossing_only_through_the_passage(self):
        self.level_map.door_is_open = True
        self.poppy.x = DOOR_RIGHT + 20
        self.poppy.y = 450
        self.level_map.constrain_character(
            self.poppy,
            (DOOR_LEFT - 20, 450),
        )
        self.assertEqual(self.poppy.x, DOOR_RIGHT + 20)

        self.poppy.x = DOOR_RIGHT + 20
        self.poppy.y = 700
        self.level_map.constrain_character(
            self.poppy,
            (DOOR_LEFT - 20, 700),
        )
        self.assertEqual(
            self.poppy.x,
            DOOR_LEFT - DISPLAY_FRAME_WIDTH / 2,
        )

    def test_reaching_exit_after_opening_door_completes_stage_once(self):
        self.level_map.door_is_open = True
        self.player.x, self.player.y = EXIT_POSITION
        plate = Platform(*PRESSURE_PLATE_POSITIONS[0])
        plate.is_raised = True
        plate.is_activated = True
        self.poppy.x, self.poppy.y = PRESSURE_PLATE_POSITIONS[0]

        with patch("builtins.print") as print_mock:
            self.level_map.update(self.player, self.poppy, [plate])
            self.level_map.update(self.player, self.poppy, [plate])

        print_mock.assert_called_once_with("스테이지 완료")
        self.assertTrue(self.level_map.stage_is_complete)

    def test_drawing_renders_background_and_dynamic_door(self):
        with (
            patch("laboratory_map.draw_rectangle") as rectangle,
            patch("laboratory_map.draw_line"),
            patch("laboratory_map.draw_circle"),
        ):
            self.level_map.draw()

        self.level_map.image.draw.assert_called_once_with(600, 450, 1200, 900)
        self.assertGreater(rectangle.call_count, 0)


if __name__ == "__main__":
    unittest.main()
