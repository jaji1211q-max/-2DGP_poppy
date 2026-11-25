import unittest

from gameworld import GameWorld


class GameWorldTests(unittest.TestCase):
    def test_world_provides_the_framework_lifecycle(self):
        world = GameWorld()

        self.assertEqual(world.canvas_size, (1200, 900))
        world.initialize()
        world.handle_event(None)
        world.update(1 / 60)
        world.draw()
        world.finalize()


if __name__ == "__main__":
    unittest.main()
