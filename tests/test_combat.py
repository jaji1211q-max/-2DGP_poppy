import unittest

from core.combat import (
    PROJECTILE_SPEED,
    TARGET_HEALTH,
    Projectile,
    TrainingTarget,
    circle_overlaps_rectangle,
    rectangles_overlap,
    segment_intersects_rectangle,
)


class CombatTests(unittest.TestCase):
    def test_training_target_takes_damage_and_is_removed_at_zero_health(self):
        target = TrainingTarget(300, 80)

        self.assertFalse(target.take_damage(1))
        self.assertEqual(target.health, TARGET_HEALTH - 1)
        self.assertFalse(target.take_damage(1))
        self.assertTrue(target.take_damage(1))
        self.assertEqual(target.health, 0)
        self.assertFalse(target.is_alive)
        self.assertFalse(target.take_damage(1))

    def test_rejects_non_positive_damage(self):
        target = TrainingTarget(300, 80)

        with self.assertRaisesRegex(ValueError, "must be positive"):
            target.take_damage(0)

    def test_projectile_moves_toward_aim_at_constant_speed(self):
        projectile = Projectile(0, 0, 1, 0, 1)
        projectile.update(0.25)

        self.assertAlmostEqual(projectile.x, PROJECTILE_SPEED * 0.25)
        self.assertEqual(projectile.y, 0)

    def test_projectile_rejects_negative_delta_time(self):
        projectile = Projectile(0, 0, 1, 0, 1)

        with self.assertRaisesRegex(ValueError, "must not be negative"):
            projectile.update(-0.1)

    def test_rectangle_overlap_requires_intersecting_area(self):
        self.assertTrue(rectangles_overlap((0, 0, 10, 10), (9, 9, 20, 20)))
        self.assertFalse(rectangles_overlap((0, 0, 10, 10), (10, 0, 20, 10)))

    def test_circle_overlap_checks_nearest_rectangle_point(self):
        circle = (0, 0, 10)

        self.assertTrue(circle_overlaps_rectangle(circle, (9, -2, 15, 2)))
        self.assertTrue(circle_overlaps_rectangle(circle, (10, 0, 14, 4)))
        self.assertFalse(circle_overlaps_rectangle(circle, (11, 11, 14, 14)))

    def test_segment_intersection_finds_targets_crossed_by_a_dash(self):
        bounds = (40, 40, 60, 60)

        self.assertTrue(segment_intersects_rectangle((0, 50), (100, 50), bounds))
        self.assertTrue(segment_intersects_rectangle((50, 0), (50, 100), bounds))
        self.assertFalse(segment_intersects_rectangle((0, 30), (100, 30), bounds))


if __name__ == "__main__":
    unittest.main()
