import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (
    SDL_KEYDOWN,
    SDL_KEYUP,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEMOTION,
    SDL_MOUSEWHEEL,
    SDLK_1,
    SDLK_d,
    SDLK_e,
    SDLK_f,
    SDLK_q,
    SDL_BUTTON_LEFT,
)
from combat import TARGET_HEIGHT, TARGET_HEALTH, TrainingTarget
from gameworld import GameWorld
from player import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    JEOL_DASH_DISTANCE,
    FLOOR_HEIGHT,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    PLAYER_MOVE_SPEED,
    JEOL_COOLDOWN_DURATION,
    KANG_DAMAGE_MULTIPLIER,
    KANG_DOT_DAMAGE_PER_SECOND,
    KANG_DOT_DURATION,
    KANG_DURATION,
    SPIRIT_START,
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
        world.player.jeol_cooldown_remaining = JEOL_COOLDOWN_DURATION / 2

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
        self.assertEqual(draw_floor.call_count, 14)
        cooldown_fills = [
            call.args
            for call in draw_floor.call_args_list
            if call.args[4:7] == (168, 222, 255)
        ]
        self.assertEqual(len(cooldown_fills), 1)
        self.assertAlmostEqual(
            cooldown_fills[0][2] - cooldown_fills[0][0],
            50,
        )
        self.assertLess(cooldown_fills[0][0], CANVAS_WIDTH / 2)
        self.assertGreater(cooldown_fills[0][1], CANVAS_HEIGHT / 2)
        self.assertEqual(draw_player.call_count, 2)
        self.assertEqual(draw_combat.call_count, 2)
        world.finalize()
        self.assertIsNone(world.player)

    def test_world_scrolls_with_player_and_stops_at_map_end(self):
        world = GameWorld()
        world.initialize()
        self.assertEqual(world.map_width, CANVAS_WIDTH * 3)

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_d))
        world.update(1.0)

        self.assertGreater(world.camera_x, 0)
        self.assertAlmostEqual(
            world.player.x - world.camera_x,
            CANVAS_WIDTH / 2,
        )

        world.update(20.0)
        self.assertEqual(
            world.player.x,
            world.map_width - PLAYER_WIDTH / 2,
        )
        self.assertEqual(world.camera_x, world.map_width - CANVAS_WIDTH)
        self.assertLess(world.player.x - world.camera_x, CANVAS_WIDTH)
        world.finalize()

    def test_mouse_aim_tracks_camera_and_dummy_uses_world_position(self):
        world = GameWorld()
        world.initialize()
        mouse_x = 100
        mouse_y = 300

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEMOTION,
                x=mouse_x,
                y=CANVAS_HEIGHT - mouse_y,
            )
        )
        world.player.x = CANVAS_WIDTH + 100
        world.update(0)

        self.assertEqual(
            world.player.aim_x,
            mouse_x + world.camera_x,
        )
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1))
        self.assertEqual(world.targets[-1].x, mouse_x + world.camera_x)
        world.finalize()

    def test_possessed_shot_uses_mouse_position_in_scrolled_world(self):
        world = GameWorld()
        world.initialize()
        world.targets = []
        player = world.player
        player.x = CANVAS_WIDTH + 300
        world.update(0)
        player.switch_weapon()
        player.toggle_gun_mode()
        screen_mouse_x = 200
        mouse_y = FLOOR_HEIGHT + 100

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=screen_mouse_x,
                y=CANVAS_HEIGHT - mouse_y,
            )
        )
        for _ in range(60):
            world.update(1 / 60)
            if world.spirit_mark is not None:
                break

        self.assertEqual(
            world.spirit_mark,
            (screen_mouse_x + world.camera_x, mouse_y),
        )
        world.finalize()

    def test_all_hud_elements_are_grouped_in_the_upper_left(self):
        world = GameWorld()
        world.initialize()
        world.player.switch_weapon()

        with (
            patch("gameworld.draw_rectangle") as draw_ui,
            patch("player.draw_rectangle"),
            patch("combat.draw_rectangle"),
        ):
            world.draw()

        hud_draws = [
            call.args
            for call in draw_ui.call_args_list
            if call.args[:4] != (0, 0, CANVAS_WIDTH, FLOOR_HEIGHT)
        ]
        self.assertTrue(hud_draws)
        for left, bottom, right, top, *_ in hud_draws:
            self.assertGreaterEqual(left, 20)
            self.assertGreaterEqual(bottom, CANVAS_HEIGHT / 2)
            self.assertLess(right, CANVAS_WIDTH / 2)
            self.assertLessEqual(top, CANVAS_HEIGHT - 20)

        world.finalize()

    def test_one_adds_training_dummy_at_mouse_position_once_per_press(self):
        world = GameWorld()
        world.initialize()
        mouse_x = 420
        mouse_y = 260
        initial_target_count = len(world.targets)

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEMOTION,
                x=mouse_x,
                y=CANVAS_HEIGHT - mouse_y,
            )
        )
        keydown = SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1)
        world.handle_event(keydown)
        world.handle_event(keydown)

        self.assertEqual(len(world.targets), initial_target_count + 1)
        target = world.targets[-1]
        self.assertEqual(target.x, mouse_x)
        self.assertEqual(target.y + TARGET_HEIGHT / 2, mouse_y)

        world.handle_event(SimpleNamespace(type=SDL_KEYUP, key=SDLK_1))
        world.handle_event(keydown)
        self.assertEqual(len(world.targets), initial_target_count + 2)
        world.finalize()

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

    def test_possessed_shot_marks_impact_and_jeol_uses_mark_without_cooldown(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        target = world.targets[0]
        target.x = player.x + 200
        target.y = FLOOR_HEIGHT
        player.aim_x = target.x
        player.aim_y = target.y + TARGET_HEIGHT / 2
        previous_mark = (20, 20)
        world.spirit_mark = previous_mark

        world.handle_event(SimpleNamespace(type=SDL_MOUSEWHEEL, x=0, y=1))
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_e))
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=int(player.aim_x),
                y=int(CANVAS_HEIGHT - player.aim_y),
            )
        )
        self.assertEqual(player.spirit, SPIRIT_START - 1)
        self.assertTrue(world.projectiles[0].is_possessed)

        for _ in range(30):
            world.update(1 / 60)
            if world.spirit_mark != previous_mark:
                break

        self.assertIsNotNone(world.spirit_mark)
        self.assertNotEqual(world.spirit_mark, previous_mark)
        self.assertEqual(world.spirit_mark, (player.aim_x, player.aim_y))
        self.assertEqual(target.health, TARGET_HEALTH - 1)
        self.assertEqual(world.projectiles, [])

        world.handle_event(SimpleNamespace(type=SDL_MOUSEWHEEL, x=0, y=-1))
        mark_position = world.spirit_mark
        player.jeol_cooldown_remaining = 5.0
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q))

        self.assertEqual(player.x, player.jeol_attack_segment[1][0])
        self.assertNotEqual(player.x, mark_position[0])
        self.assertIsNone(world.spirit_mark)
        self.assertEqual(target.health, TARGET_HEALTH - 2)
        self.assertEqual(player.spirit, SPIRIT_START - 1)
        self.assertEqual(player.jeol_cooldown_remaining, 0.0)
        world.finalize()

    def test_jeol_follows_mouse_when_mark_is_off_path(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.x = 700
        world.update(0)
        mark_position = (950, player.y + PLAYER_HEIGHT / 2)
        world.spirit_mark = mark_position
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEMOTION,
                x=100,
                y=CANVAS_HEIGHT - mark_position[1],
            )
        )

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q))

        self.assertEqual(
            (player.x, player.y + PLAYER_HEIGHT / 2),
            (700 - JEOL_DASH_DISTANCE, mark_position[1]),
        )
        self.assertEqual(world.spirit_mark, mark_position)
        self.assertEqual(player.spirit, SPIRIT_START - 1)

        world.handle_event(SimpleNamespace(type=SDL_KEYUP, key=SDLK_q))
        world.update(JEOL_COOLDOWN_DURATION)
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEMOTION,
                x=1000,
                y=CANVAS_HEIGHT - mark_position[1],
            )
        )
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q))

        self.assertEqual(
            (player.x, player.y + PLAYER_HEIGHT / 2),
            (700, mark_position[1]),
        )
        self.assertEqual(world.spirit_mark, mark_position)
        self.assertEqual(player.jeol_cooldown_remaining, JEOL_COOLDOWN_DURATION)
        world.finalize()

    def test_jeol_hits_mark_without_spirit(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        mark_position = (500, player.y + PLAYER_HEIGHT / 2)
        world.spirit_mark = mark_position
        player.spirit = 0
        start_x = player.x

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q))

        self.assertEqual(
            (player.x, player.y + PLAYER_HEIGHT / 2),
            (start_x + JEOL_DASH_DISTANCE, mark_position[1]),
        )
        self.assertIsNone(world.spirit_mark)
        self.assertEqual(player.spirit, 0)
        self.assertEqual(player.jeol_cooldown_remaining, 0)
        world.finalize()

    def test_possessed_shot_stops_exactly_at_aimed_screen_edge(self):
        world = GameWorld()
        world.initialize()
        world.targets = []
        player = world.player
        player.switch_weapon()
        player.toggle_gun_mode()
        player.aim_x = CANVAS_WIDTH
        player.aim_y = player.y + PLAYER_HEIGHT / 2

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=int(player.aim_x),
                y=int(CANVAS_HEIGHT - player.aim_y),
            )
        )
        for _ in range(120):
            world.update(1 / 60)
            if world.spirit_mark is not None:
                break

        self.assertEqual(
            world.spirit_mark,
            (player.aim_x, player.aim_y),
        )
        self.assertEqual(world.projectiles, [])
        world.finalize()

    def test_possessed_shot_stops_exactly_at_aimed_floor_position(self):
        world = GameWorld()
        world.initialize()
        world.targets = []
        player = world.player
        player.switch_weapon()
        player.toggle_gun_mode()
        player.aim_x = player.x + 80
        player.aim_y = FLOOR_HEIGHT

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=int(player.aim_x),
                y=int(CANVAS_HEIGHT - player.aim_y),
            )
        )
        for _ in range(120):
            world.update(1 / 60)
            if world.spirit_mark is not None:
                break

        self.assertEqual(world.spirit_mark, (player.aim_x, FLOOR_HEIGHT))
        self.assertGreater(world.spirit_mark[0], player.x)
        self.assertEqual(world.projectiles, [])
        world.finalize()

    def test_jeol_hits_only_targets_along_its_dash_and_sword_kills_restore_spirit(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.spirit = 4
        start_x = player.x
        target_on_path = TrainingTarget(start_x + 120, FLOOR_HEIGHT)
        target_off_path = TrainingTarget(start_x + 120, FLOOR_HEIGHT + 300)
        target_on_path.health = 1
        world.targets = [target_on_path, target_off_path]

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q))

        self.assertEqual(player.x, start_x + JEOL_DASH_DISTANCE)
        self.assertFalse(target_on_path.is_alive)
        self.assertEqual(target_off_path.health, TARGET_HEALTH)
        self.assertEqual(player.spirit, 4)
        self.assertEqual(player.jeol_cooldown_remaining, 0)
        world.finalize()

    def test_jeol_hit_without_kill_keeps_cooldown(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        target = TrainingTarget(player.x + 120, FLOOR_HEIGHT)
        target.health = 2
        world.targets = [target]

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q))

        self.assertEqual(target.health, 1)
        self.assertEqual(
            player.jeol_cooldown_remaining,
            JEOL_COOLDOWN_DURATION,
        )
        world.finalize()

    def test_kang_activates_once_and_enhances_sword_with_damage_over_time(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        target = TrainingTarget(player.x + 40, FLOOR_HEIGHT)
        world.targets = [target]
        initial_spirit = player.spirit

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_f))

        self.assertEqual(player.spirit, initial_spirit - 1)
        self.assertEqual(player.kang_time_remaining, KANG_DURATION)

        world.handle_event(SimpleNamespace(type=SDL_KEYUP, key=SDLK_f))
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_f))
        self.assertEqual(player.spirit, initial_spirit - 1)
        self.assertEqual(player.kang_time_remaining, KANG_DURATION)

        with (
            patch("gameworld.draw_rectangle") as draw_ui,
            patch("player.draw_rectangle"),
            patch("combat.draw_rectangle"),
        ):
            world.draw()

        kang_fills = [
            call.args
            for call in draw_ui.call_args_list
            if call.args[4:7] == (94, 196, 132)
        ]
        self.assertEqual(len(kang_fills), 1)
        self.assertEqual(kang_fills[0][2] - kang_fills[0][0], 100)

        world.update(KANG_DURATION - 0.5)
        self.assertAlmostEqual(player.kang_time_remaining, 0.5)
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=None,
                y=None,
            )
        )

        self.assertAlmostEqual(
            target.health,
            TARGET_HEALTH * 1.0 - KANG_DAMAGE_MULTIPLIER,
        )
        self.assertEqual(target.dot_time_remaining, KANG_DOT_DURATION)
        self.assertEqual(target.dot_damage_per_second, KANG_DOT_DAMAGE_PER_SECOND)

        world.update(1.0)
        self.assertAlmostEqual(
            target.health,
            TARGET_HEALTH - KANG_DAMAGE_MULTIPLIER - KANG_DOT_DAMAGE_PER_SECOND,
        )
        self.assertEqual(player.kang_time_remaining, 0)
        world.update(KANG_DOT_DURATION - 1)
        self.assertAlmostEqual(target.health, 0.3)
        self.assertEqual(target.dot_time_remaining, 0)
        world.update(1.0)
        self.assertAlmostEqual(target.health, 0.3)
        world.finalize()

    def test_kang_requires_sword_and_spirit(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.spirit = 0

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_f))
        self.assertEqual(player.kang_time_remaining, 0)

        world.handle_event(SimpleNamespace(type=SDL_MOUSEWHEEL, x=0, y=1))
        world.handle_event(SimpleNamespace(type=SDL_KEYUP, key=SDLK_f))
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_f))
        self.assertEqual(player.kang_time_remaining, 0)

        world.finalize()

    def test_kang_dot_kill_restores_spirit(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.spirit = 2
        target = TrainingTarget(player.x + 40, FLOOR_HEIGHT)
        target.health = 1.5
        world.targets = [target]

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_f))
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=None,
                y=None,
            )
        )

        self.assertAlmostEqual(target.health, 0.3)
        self.assertEqual(player.spirit, 1)

        world.update(1.0)

        self.assertFalse(target.is_alive)
        self.assertEqual(player.spirit, 2)
        self.assertEqual(target.dot_damage_per_second, 0)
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
