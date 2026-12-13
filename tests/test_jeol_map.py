"""절 dashes must stay inside the map's rooms (no getting stuck in walls)."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from pico2d import SDL_KEYDOWN, SDLK_a

import maps.map_structure as map_structure
import core.savegame as savegame
from core.gameworld import GameWorld
from player.player import JEOL_DASH_DISTANCE, PLAYER_HEIGHT, Player

# The start room is the upper-left shaft; empty background lies to its
# right above the corridor that leads into sewer_02.
START_ROOM = map_structure.MAP_REGIONS[0]
CORRIDOR = map_structure.SEWER_02_REGIONS[0]


def inside_map(world, player):
    return Player._is_inside_map(player.x, player.y, world.map_regions)


class JeolMapTest(unittest.TestCase):
    def setUp(self):
        self.world = GameWorld()
        self.world.initialize()
        self.world.enemies = []
        self.world.targets = []
        self.player = self.world.player

    def tearDown(self):
        self.world.finalize()

    def dash(self, aim_x, aim_y):
        self.player.aim_x = aim_x
        self.player.aim_y = aim_y
        return self.world._resolve_jeol(self.player)

    def test_dash_into_the_background_stops_at_the_room_wall(self):
        self.player.x = START_ROOM[1] - 200
        start_y = self.player.y

        self.dash(self.player.x + 500, start_y + PLAYER_HEIGHT / 2)

        self.assertTrue(inside_map(self.world, self.player))
        self.assertAlmostEqual(self.player.x, START_ROOM[1], places=3)
        self.assertEqual(self.player.jeol_attack_segment[1][0], self.player.x)

    def test_player_can_move_and_fall_after_dashing_at_a_wall(self):
        self.player.x = START_ROOM[1] - 200
        self.dash(self.player.x + 500, self.player.y + 200)

        self.world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_a))
        start_x = self.player.x
        for _ in range(60):
            self.world.update(1 / 60)

        self.assertLess(self.player.x, start_x)
        self.assertTrue(inside_map(self.world, self.player))

    def test_dash_inside_a_room_keeps_its_full_distance(self):
        self.player.x = CORRIDOR[0] + 100
        self.player.y = self.player.ground_y = map_structure.FLOOR_HEIGHT
        start_x = self.player.x

        self.dash(start_x + 1000, self.player.y + PLAYER_HEIGHT / 2)

        self.assertAlmostEqual(self.player.x, start_x + JEOL_DASH_DISTANCE)

    def test_dash_can_cross_into_a_connected_room(self):
        # sewer_01's lower corridor opens into sewer_02 on its right.
        self.player.x = CORRIDOR[0] - 60
        self.player.y = self.player.ground_y = map_structure.FLOOR_HEIGHT
        start_x = self.player.x

        self.dash(start_x + 1000, self.player.y + PLAYER_HEIGHT / 2)

        self.assertAlmostEqual(self.player.x, start_x + JEOL_DASH_DISTANCE)
        self.assertGreater(self.player.x, CORRIDOR[0])
        self.assertTrue(inside_map(self.world, self.player))

    def test_out_of_map_save_position_falls_back_to_the_start(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            data = savegame.snapshot(self.world)
            data["player"]["x"] = START_ROOM[1] + 160
            data["player"]["y"] = START_ROOM[2] + 600
            path.write_text(json.dumps(data), encoding="utf-8")

            savegame.apply_save(self.world, savegame.load_save(path))

        self.assertEqual(self.world.player.x, map_structure.PLAYER_START_X)
        self.assertTrue(inside_map(self.world, self.world.player))


if __name__ == "__main__":
    unittest.main()
