import unittest

import map_structure


class MapStructureTests(unittest.TestCase):
    def test_map_sections_connect_in_the_reference_layout(self):
        self.assertAlmostEqual(
            map_structure.SEWER_01_WIDTH * map_structure.MAP_SCALE,
            600,
        )
        self.assertAlmostEqual(
            map_structure.SEWER_01_BOTTOM,
            map_structure.SEWER_02_TOP,
        )
        self.assertAlmostEqual(
            map_structure.SEWER_03_VERTICAL_TOP,
            map_structure.SEWER_02_TOP,
        )
        self.assertAlmostEqual(
            map_structure.SEWER_03_HORIZONTAL_TOP,
            map_structure.SEWER_03_VERTICAL_BOTTOM,
        )
        self.assertGreater(map_structure.MAP_WIDTH, 3 * 1200)

    def test_map_has_walkable_surfaces_across_all_background_sections(self):
        platform_groups = (
            (0, map_structure.SEWER_01_BOTTOM, map_structure.SEWER_01_TOP),
            (0, map_structure.SEWER_02_BOTTOM, map_structure.SEWER_02_TOP),
            (
                map_structure.SEWER_03_VERTICAL_X,
                map_structure.SEWER_03_VERTICAL_BOTTOM,
                map_structure.SEWER_03_VERTICAL_TOP,
            ),
            (
                map_structure.SEWER_03_HORIZONTAL_X,
                map_structure.SEWER_03_HORIZONTAL_BOTTOM,
                map_structure.SEWER_03_HORIZONTAL_TOP,
            ),
        )

        for segment_left, segment_bottom, segment_top in platform_groups:
            self.assertTrue(
                any(
                    left < segment_left + 300
                    and right > segment_left
                    and segment_bottom <= surface_y <= segment_top
                    for left, right, surface_y in map_structure.MAP_PLATFORMS
                )
            )

        self.assertTrue(
            any(
                abs(surface_y - map_structure.FLOOR_HEIGHT) < 1e-6
                for _, _, surface_y in map_structure.MAP_PLATFORMS
            )
        )


if __name__ == "__main__":
    unittest.main()
