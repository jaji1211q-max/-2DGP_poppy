import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (
    SDL_KEYDOWN,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEWHEEL,
    SDLK_d,
    SDL_BUTTON_LEFT,
)
from combat import TARGET_HEIGHT, TARGET_HEALTH, TrainingTarget
from gameworld import GameWorld
from player import (
    FLOOR_HEIGHT,
    PLAYER_HEIGHT,
    PLAYER_MOVE_SPEED,
    WEAPON_GUN,
)


class GameWorldTests(unittest.TestCase):
    def test_world_integrates_player_movement_and_lifecycle(self):
        world = GameWorld()

        self.assertEqual(world.canvas_size, (1200, 900))
        world.initialize()
        start_x = world.player.x
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_d))
        world.update(0.5)
        self.assertAlmostEqual(
            world.player.x,
            start_x + PLAYER_MOVE_SPEED * 0.5,
        )

        with (
            patch("gameworld.draw_rectangle") as draw_floor,
            patch("player.draw_rectangle") as draw_player,
            patch("combat.draw_rectangle") as draw_combat,
        ):
            world.draw()

        draw_floor.assert_any_call(
            0,
            0,
            1200,
            FLOOR_HEIGHT,
            58,
            63,
            70,
            filled=True,
        )
        self.assertEqual(draw_floor.call_count, 6)
        self.assertEqual(draw_player.call_count, 2)
        self.assertEqual(draw_combat.call_count, 2)
        world.finalize()
        self.assertIsNone(world.player)

    def test_sword_attack_damages_the_front_training_target(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        target = world.targets[0]
        target.x = player.x + 70
        target.y = FLOOR_HEIGHT

        event = SimpleNamespace(
            type=SDL_MOUSEBUTTONDOWN,
            button=SDL_BUTTON_LEFT,
            x=None,
            y=None,
        )
        for _ in range(3):
            world.handle_event(event)

        self.assertEqual(target.health, 0)
        self.assertFalse(target.is_alive)
        world.finalize()

    def test_air_sword_attack_hits_all_directions_but_not_outside_its_circle(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.jump()

        center_x = player.x
        center_y = player.y + PLAYER_HEIGHT / 2
        target_offset = 60
        half_target_height = TARGET_HEIGHT / 2
        world.targets = [
            TrainingTarget(center_x + target_offset, center_y - half_target_height),
            TrainingTarget(center_x - target_offset, center_y - half_target_height),
            TrainingTarget(center_x, center_y + target_offset - half_target_height),
            TrainingTarget(center_x, center_y - target_offset - half_target_height),
            TrainingTarget(center_x + 120, center_y - half_target_height),
            TrainingTarget(center_x + 230, center_y - half_target_height),
        ]

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=None,
                y=None,
            )
        )

        self.assertEqual(
            [target.health for target in world.targets],
            [TARGET_HEALTH - 1] * 5 + [TARGET_HEALTH],
        )
        world.finalize()

    def test_gun_click_fires_and_projectile_damages_aimed_target(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        target = world.targets[0]
        target.x = player.x + 200
        target.y = FLOOR_HEIGHT

        world.handle_event(
            SimpleNamespace(type=SDL_MOUSEWHEEL, x=0, y=1)
        )
        self.assertEqual(player.weapon, WEAPON_GUN)
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=int(target.x),
                y=int(900 - (target.y + 36)),
            )
        )
        self.assertEqual(player.ammo, 4)

        for _ in range(30):
            world.update(1 / 60)
            if target.health < TARGET_HEALTH:
                break

        self.assertEqual(target.health, TARGET_HEALTH - 1)
        self.assertEqual(world.projectiles, [])
        world.finalize()


if __name__ == "__main__":
    unittest.main()
