import unittest

import maps.map_structure as map_structure


def room_contains(room, x, y):
    left, right, bottom, top = room
    return left <= x <= right and bottom <= y <= top


class MapStructureTests(unittest.TestCase):
    def test_sections_are_laid_left_to_right_on_one_floor(self):
        scale = map_structure.MAP_SCALE
        self.assertAlmostEqual(
            map_structure.SEWER_02_X,
            map_structure.SEWER_01_IMAGE_WIDTH * scale,
        )
        self.assertAlmostEqual(
            map_structure.SEWER_03_X,
            map_structure.SEWER_02_X
            + map_structure.SEWER_02_IMAGE_WIDTH * scale,
        )
        # sewer_01's floor, sewer_02's floor and the top of sewer_03's
        # entry wall are all at FLOOR_HEIGHT.
        for platforms in (
            map_structure.SEWER_01_PLATFORMS,
            map_structure.SEWER_02_PLATFORMS,
        ):
            self.assertAlmostEqual(
                platforms[-1][2], map_structure.FLOOR_HEIGHT
            )
        self.assertTrue(
            any(
                abs(surface_y - map_structure.FLOOR_HEIGHT) < 1e-6
                and left <= map_structure.SEWER_03_X <= right
                for left, right, surface_y in map_structure.SEWER_03_PLATFORMS
            )
        )
        self.assertGreater(map_structure.MAP_WIDTH, 3 * 1200)

    def test_rooms_connect_into_one_walkable_path(self):
        floor = map_structure.FLOOR_HEIGHT + 1
        # Walk along the floor from sewer_01 into sewer_03's entry.
        x = map_structure.PLAYER_START_X
        while x < map_structure.SEWER_03_X + 10:
            self.assertTrue(
                any(
                    room_contains(room, x, floor)
                    for room in map_structure.MAP_REGIONS
                ),
                x,
            )
            x += 5
        # sewer_03's shaft drops into the last corridor.
        bottom = map_structure.SEWER_03_PLATFORMS[-1][2] + 1
        self.assertTrue(
            any(
                room_contains(room, map_structure.MAP_WIDTH - 5, bottom)
                for room in map_structure.MAP_REGIONS
            )
        )

    def test_every_platform_lies_inside_a_room(self):
        for left, right, surface_y in map_structure.MAP_PLATFORMS:
            middle = (left + right) / 2
            self.assertTrue(
                any(
                    room_contains(room, middle, surface_y + 1)
                    for room in map_structure.MAP_REGIONS
                ),
                (left, right, surface_y),
            )

    def test_start_and_spawn_points_stand_on_platforms(self):
        points = [(map_structure.PLAYER_START_X, map_structure.PLAYER_START_Y)]
        points += [(x, y) for _, x, y in map_structure.ENEMY_SPAWNS]
        for x, y in points:
            self.assertIn(
                True,
                [
                    left <= x <= right and abs(surface_y - y) < 1e-6
                    for left, right, surface_y in map_structure.MAP_PLATFORMS
                ],
            )

    def test_enemies_are_spread_over_all_three_sections(self):
        xs = [x for _, x, _ in map_structure.ENEMY_SPAWNS]
        for left, right in (
            (0, map_structure.SEWER_02_X),
            (map_structure.SEWER_02_X, map_structure.SEWER_03_X),
            (map_structure.SEWER_03_X, map_structure.MAP_WIDTH),
        ):
            self.assertGreaterEqual(
                sum(left <= x < right for x in xs), 3, (left, right)
            )


if __name__ == "__main__":
    unittest.main()
