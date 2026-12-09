from math import pi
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
    SDLK_2,
    SDLK_3,
    SDLK_d,
    SDLK_e,
    SDLK_f,
    SDLK_q,
    SDL_BUTTON_LEFT,
)
from combat import (
    Projectile,
    TARGET_HEIGHT,
    TARGET_HEALTH,
    TrainingTarget,
)
from enemy import (
    ENEMY_MELEE,
    ENEMY_MISSILE_FRAMES,
    ENEMY_RANGED,
    Enemy,
    EnemyMissile,
)
from gameworld import GameWorld
import map_structure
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


def screen_y_for_world_y(world, world_y):
    return CANVAS_HEIGHT - world_y + world.camera_y


class GameWorldTests(unittest.TestCase):
    def test_enemy_animation_advances_at_half_speed(self):
        enemy = Enemy(100, FLOOR_HEIGHT, ENEMY_MELEE)
        player_bounds = (700, FLOOR_HEIGHT, 720, FLOOR_HEIGHT + PLAYER_HEIGHT)

        enemy.update(0.12, 710, player_bounds, CANVAS_WIDTH)
        with (
            patch("enemy.draw_sprite") as draw_sprite,
            patch("enemy.draw_rectangle"),
        ):
            enemy.draw()
        self.assertEqual(draw_sprite.call_args.args[1], 0)

        enemy.update(0.12, 710, player_bounds, CANVAS_WIDTH)
        with (
            patch("enemy.draw_sprite") as draw_sprite,
            patch("enemy.draw_rectangle"),
        ):
            enemy.draw()
        self.assertEqual(draw_sprite.call_args.args[1], 1)

    def test_missile_draws_its_own_frame_region_with_nose_ahead(self):
        missile = EnemyMissile(
            500,
            FLOOR_HEIGHT + PLAYER_HEIGHT / 2,
            300,
            FLOOR_HEIGHT + PLAYER_HEIGHT / 2,
            Enemy(300, FLOOR_HEIGHT, ENEMY_RANGED),
        )

        with patch("enemy.draw_sprite_region") as draw_region:
            missile.draw()

        arguments = draw_region.call_args.args
        left, right = ENEMY_MISSILE_FRAMES[0]
        width = right - left + 1
        self.assertEqual(arguments[:3], ("missile.png", left, 186))
        self.assertEqual(arguments[3], width)
        # Anchor sits near the nose (right side), so the flame trails behind.
        self.assertGreater(arguments[5], width / 2)
        self.assertAlmostEqual(arguments[6], 500)
        self.assertAlmostEqual(arguments[7], FLOOR_HEIGHT + PLAYER_HEIGHT / 2)
        self.assertAlmostEqual(draw_region.call_args.kwargs["angle"], pi)

    def test_missile_frames_do_not_overlap_neighbouring_frames(self):
        for (_, right), (next_left, _) in zip(
            ENEMY_MISSILE_FRAMES,
            ENEMY_MISSILE_FRAMES[1:],
        ):
            self.assertLess(right, next_left)

    def test_missile_sprite_rotates_to_match_its_travel_direction(self):
        missile = EnemyMissile(
            500,
            300,
            300,
            500,
            Enemy(300, FLOOR_HEIGHT, ENEMY_RANGED),
        )

        with patch("enemy.draw_sprite_region") as draw_region:
            missile.draw()

        self.assertAlmostEqual(
            draw_region.call_args.kwargs["angle"],
            3 * pi / 4,
        )

    def test_missile_is_removed_when_it_flies_into_a_wall(self):
        world = GameWorld()
        world.initialize()
        _, region_right, region_bottom, region_top = map_structure.MAP_REGIONS[0]
        y = (region_bottom + region_top) / 2
        missile = EnemyMissile(
            region_right - 5,
            y,
            region_right + 100,
            y,
            world.enemies[1],
        )
        missile.update(0.1)
        world.enemy_projectiles = [missile]

        with patch("gameworld.map_structure.MAP_PLATFORMS", ()):
            world._resolve_enemy_projectile_hits(world.player)

        self.assertEqual(world.enemy_projectiles, [])

    def test_missile_is_removed_when_its_path_crosses_a_platform(self):
        world = GameWorld()
        world.initialize()
        missile = EnemyMissile(
            500,
            140,
            500,
            160,
            world.enemies[1],
        )
        missile.update(0.1)
        world.enemy_projectiles = [missile]

        with patch("gameworld.map_structure.MAP_PLATFORMS", ((450, 550, 150),)):
            world._resolve_enemy_projectile_hits(world.player)

        self.assertEqual(world.enemy_projectiles, [])
        self.assertEqual(world.player.health, 100)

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
            patch("map_structure.draw"),
            patch("gameworld.draw_rectangle") as draw_floor,
            patch("player.draw_sprite") as draw_player,
            patch("combat.draw_rectangle") as draw_combat,
            patch("enemy.draw_sprite"),
            patch("enemy.draw_rectangle"),
            patch("hud.draw_rectangle"),
            patch("hud.draw_circle"),
            patch("hud.draw_line"),
        ):
            world.draw()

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
        self.assertEqual(draw_player.call_count, 1)
        self.assertEqual(draw_combat.call_count, 2)
        world.finalize()
        self.assertIsNone(world.player)

    def test_world_player_lands_on_a_sewer_platform(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.x = 800
        ledge = max(
            (
                platform
                for platform in map_structure.MAP_PLATFORMS
                if platform[0] < player.x < platform[1]
                and FLOOR_HEIGHT < platform[2] < 330
            ),
            key=lambda platform: platform[2],
        )
        player.y = ledge[2] + 30
        player.is_grounded = False

        world.update(0.2)

        self.assertEqual(player.y, ledge[2])
        self.assertTrue(player.is_grounded)
        world.finalize()

    def test_world_starts_player_on_upper_left_sewer01_platform(self):
        world = GameWorld()
        world.initialize()
        player = world.player

        self.assertEqual(player.x, map_structure.PLAYER_START_X)
        self.assertEqual(player.y, map_structure.SEWER_01_PLATFORMS[0][2])
        self.assertEqual(player.ground_y, player.y)
        self.assertTrue(player.is_grounded)
        self.assertGreater(world.camera_y, 0)
        self.assertAlmostEqual(
            player.x - world.camera_x,
            CANVAS_WIDTH / 2,
        )
        self.assertAlmostEqual(
            player.y + PLAYER_HEIGHT / 2 - world.camera_y,
            CANVAS_HEIGHT / 2,
        )
        world.finalize()

    def test_world_keeps_player_centered_and_blocks_map_edge(self):
        world = GameWorld()
        world.initialize()
        self.assertEqual(world.map_width, map_structure.MAP_WIDTH)

        world.player.x = CANVAS_WIDTH / 2 + 1
        world.player.y = FLOOR_HEIGHT
        world.player.ground_y = FLOOR_HEIGHT
        world.player.is_grounded = True
        world.update(0)
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_d))
        world.update(1.0)

        self.assertGreater(world.camera_x, 0)
        self.assertAlmostEqual(
            world.player.x - world.camera_x,
            CANVAS_WIDTH / 2,
        )

        world.player.x = world.map_width - PLAYER_WIDTH
        world.player.y = map_structure.MAP_PLATFORMS[-1][2]
        world.player.ground_y = world.player.y
        world.player.is_grounded = True
        world.update(20.0)
        self.assertEqual(
            world.player.x,
            world.map_width - PLAYER_WIDTH / 2,
        )
        self.assertAlmostEqual(
            world.player.x - world.camera_x,
            CANVAS_WIDTH / 2,
        )
        world.finalize()

    def test_player_cannot_move_outside_the_current_map_section(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.x = 590
        player.y = map_structure.MAP_TOP - 50
        player.is_grounded = False
        player.vertical_velocity = 0

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_d))
        world.update(0.1)

        self.assertEqual(player.x, 590)
        self.assertAlmostEqual(
            player.x - world.camera_x,
            CANVAS_WIDTH / 2,
        )
        world.finalize()

    def test_camera_keeps_player_centered_vertically(self):
        world = GameWorld()
        world.initialize()
        player = world.player

        player.y = map_structure.MAP_TOP - 50
        world._update_camera(player)
        self.assertAlmostEqual(
            player.y + PLAYER_HEIGHT / 2 - world.camera_y,
            CANVAS_HEIGHT / 2,
        )

        player.y = map_structure.MAP_BOTTOM + 400
        world._update_camera(player)
        self.assertAlmostEqual(
            player.y + PLAYER_HEIGHT / 2 - world.camera_y,
            CANVAS_HEIGHT / 2,
        )

    def test_player_cannot_jump_above_the_map(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        player.y = map_structure.MAP_TOP - PLAYER_HEIGHT - 1
        player.is_grounded = False
        player.vertical_velocity = 500

        world.update(0.1)

        self.assertEqual(
            player.y,
            map_structure.MAP_TOP - PLAYER_HEIGHT,
        )
        self.assertEqual(player.vertical_velocity, 0)
        world.finalize()

    def test_world_spawns_one_melee_enemy_and_one_ranged_enemy(self):
        world = GameWorld()
        world.initialize()

        self.assertEqual(
            [enemy.enemy_type for enemy in world.enemies],
            [ENEMY_MELEE, ENEMY_RANGED],
        )
        self.assertEqual(world.player.health, 100)
        world.finalize()

    def test_melee_enemy_telegraphs_before_damaging_player(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        enemy = world.enemies[0]
        enemy.x = player.x + 40
        enemy.attack_cooldown_remaining = 0

        world.update(0)
        self.assertTrue(enemy.is_telegraphing)
        self.assertEqual(player.health, 100)

        world.update(enemy.attack_windup_remaining)

        self.assertEqual(enemy.attack_active_time_remaining, 0.12)
        self.assertEqual(player.health, 100)

        world.update(0)

        self.assertEqual(player.health, 100 - 15)
        world.finalize()

    def test_sword_attack_parries_and_stuns_a_melee_enemy(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        enemy = world.enemies[0]
        enemy.x = player.x + 40
        enemy.attack_cooldown_remaining = 0

        world.update(0)
        world.update(enemy.attack_windup_remaining)
        self.assertGreater(enemy.attack_active_time_remaining, 0)

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=None,
                y=None,
            )
        )

        self.assertTrue(enemy.is_stunned)
        self.assertEqual(enemy.attack_active_time_remaining, 0)
        self.assertEqual(enemy.health, enemy.max_health)
        self.assertEqual(player.health, 100)
        world.update(0.5)
        self.assertEqual(player.health, 100)
        world.finalize()

    def test_ranged_enemy_telegraphs_and_fires_a_missile_toward_player(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        enemy = world.enemies[1]
        enemy.x = player.x + 40
        enemy.y = player.y
        enemy.attack_cooldown_remaining = 0

        world.update(0)
        self.assertTrue(enemy.is_telegraphing)
        self.assertEqual(world.enemy_projectiles, [])

        world.update(enemy.attack_windup_remaining)

        self.assertEqual(len(world.enemy_projectiles), 1)
        self.assertLess(world.enemy_projectiles[0].velocity_x, 0)
        world.update(0.1)
        self.assertEqual(player.health, 90)
        world.finalize()

    def test_player_shot_reflects_a_missile_back_to_its_enemy(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        enemy = world.enemies[1]
        enemy.x = player.x + 200
        enemy.y = player.y
        missile_y = player.y + PLAYER_HEIGHT / 2
        missile = EnemyMissile(
            enemy.x,
            missile_y,
            player.x,
            missile_y,
            enemy,
        )
        incoming_velocity = (missile.velocity_x, missile.velocity_y)
        world.enemy_projectiles = [missile]
        world.projectiles = [
            Projectile(
                player.x + 180,
                missile_y,
                player.x + 250,
                missile_y,
                1,
            )
        ]

        world.update(1 / 60)

        self.assertTrue(missile.is_reflected)
        self.assertEqual(
            (missile.velocity_x, missile.velocity_y),
            (-incoming_velocity[0], -incoming_velocity[1]),
        )
        self.assertEqual(world.projectiles, [])

        world.update(1 / 60)

        self.assertFalse(enemy.is_alive)
        self.assertEqual(player.spirit, SPIRIT_START + 1)
        world.finalize()

    def test_kang_dot_damages_an_enemy(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        enemy = world.enemies[0]
        enemy.x = player.x + 40
        enemy.health = 2

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_f))
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=None,
                y=None,
            )
        )
        self.assertAlmostEqual(enemy.health, 2 - KANG_DAMAGE_MULTIPLIER)
        self.assertEqual(enemy.dot_time_remaining, KANG_DOT_DURATION)

        world.update(1.0)

        self.assertAlmostEqual(
            enemy.health,
            2 - KANG_DAMAGE_MULTIPLIER - KANG_DOT_DAMAGE_PER_SECOND,
        )
        world.finalize()

    def test_air_sword_attack_can_hit_a_nearby_enemy(self):
        world = GameWorld()
        world.initialize()
        player = world.player
        enemy = world.enemies[0]
        enemy.x = player.x + 40
        player.jump()

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=None,
                y=None,
            )
        )

        self.assertEqual(enemy.health, 2)
        world.finalize()

    def test_mouse_aim_tracks_camera_and_dummy_uses_world_position(self):
        world = GameWorld()
        world.initialize()
        mouse_x = 100
        mouse_y = 600

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEMOTION,
                x=mouse_x,
                y=screen_y_for_world_y(world, mouse_y),
            )
        )
        world.player.x = CANVAS_WIDTH + 100
        world.update(0)

        self.assertEqual(
            world.player.aim_x,
            mouse_x + world.camera_x,
        )
        self.assertEqual(world.player.aim_y, mouse_y)
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1))
        self.assertEqual(world.targets[-1].x, mouse_x + world.camera_x)
        self.assertEqual(
            world.targets[-1].y + TARGET_HEIGHT / 2,
            mouse_y,
        )
        world.finalize()

    def test_possessed_shot_uses_mouse_position_in_scrolled_world(self):
        world = GameWorld()
        world.initialize()
        world.targets = []
        world.enemies = []
        player = world.player
        player.x = CANVAS_WIDTH + 300
        world.update(0)
        player.switch_weapon()
        player.toggle_gun_mode()
        screen_mouse_x = 200
        mouse_y = 1000

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=screen_mouse_x,
                y=screen_y_for_world_y(world, mouse_y),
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
            patch("map_structure.draw"),
            patch("gameworld.draw_rectangle") as draw_ui,
            patch("player.draw_sprite"),
            patch("combat.draw_rectangle"),
            patch("enemy.draw_sprite"),
            patch("enemy.draw_rectangle"),
            patch("hud.draw_rectangle") as draw_status,
            patch("hud.draw_circle") as draw_portrait,
            patch("hud.draw_line"),
        ):
            world.draw()

        hud_draws = [
            call.args
            for call in draw_ui.call_args_list
            if call.args[:4] not in (
                (0, 0, CANVAS_WIDTH, FLOOR_HEIGHT),
                (0, 0, CANVAS_WIDTH, CANVAS_HEIGHT),
            )
        ]
        hud_draws += [call.args for call in draw_status.call_args_list]
        self.assertTrue(draw_status.called)
        self.assertTrue(draw_portrait.called)
        for x, y, radius, *_ in (
            call.args for call in draw_portrait.call_args_list
        ):
            self.assertGreaterEqual(x - radius, 20)
            self.assertLessEqual(y + radius, CANVAS_HEIGHT - 20)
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
        screen_mouse_y = 260
        mouse_y = CANVAS_HEIGHT - screen_mouse_y + world.camera_y
        initial_target_count = len(world.targets)

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEMOTION,
                x=mouse_x,
                y=screen_mouse_y,
            )
        )
        keydown = SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_1)
        world.handle_event(keydown)
        world.handle_event(keydown)

        self.assertEqual(len(world.targets), initial_target_count + 1)
        target = world.targets[-1]
        self.assertEqual(target.x, mouse_x + world.camera_x)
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
        target.y = player.y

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
        world.enemies = []
        target.x = player.x + 200
        target.y = player.y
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
                x=int(player.aim_x - world.camera_x),
                y=screen_y_for_world_y(world, player.aim_y),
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
                y=screen_y_for_world_y(world, mark_position[1]),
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
        player.jeol_cooldown_remaining = 0
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEMOTION,
                x=1000,
                y=screen_y_for_world_y(world, mark_position[1]),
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
        mark_position = (player.x + 200, player.y + PLAYER_HEIGHT / 2)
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
                x=int(player.aim_x - world.camera_x),
                y=screen_y_for_world_y(world, player.aim_y),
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
        player.y = FLOOR_HEIGHT
        player.ground_y = FLOOR_HEIGHT
        world.camera_y = 0
        player.set_camera_y(0)
        player.aim_x = player.x + 80
        player.aim_y = FLOOR_HEIGHT

        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=int(player.aim_x - world.camera_x),
                y=screen_y_for_world_y(world, player.aim_y),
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
        target_on_path = TrainingTarget(start_x + 120, player.y)
        target_off_path = TrainingTarget(start_x + 120, player.y + 300)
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
        target = TrainingTarget(player.x + 120, player.y)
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
        target = TrainingTarget(player.x + 40, player.y)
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
            patch("map_structure.draw"),
            patch("gameworld.draw_rectangle") as draw_ui,
            patch("player.draw_sprite"),
            patch("combat.draw_rectangle"),
            patch("enemy.draw_sprite"),
            patch("enemy.draw_rectangle"),
            patch("hud.draw_rectangle"),
            patch("hud.draw_circle"),
            patch("hud.draw_line"),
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
        target = TrainingTarget(player.x + 40, player.y)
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
        world.enemies = []
        target.x = player.x + 200
        target.y = player.y

        world.handle_event(
            SimpleNamespace(type=SDL_MOUSEWHEEL, x=0, y=1)
        )
        self.assertEqual(player.weapon, WEAPON_GUN)
        world.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=int(target.x - world.camera_x),
                y=screen_y_for_world_y(
                    world,
                    target.y + TARGET_HEIGHT / 2,
                ),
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


class EnemySpawnKeyTests(unittest.TestCase):
    def make_world(self):
        world = GameWorld()
        world.initialize()
        return world

    def aim_at(self, world, x, y):
        world.player.aim_x = x
        world.player.aim_y = y

    def test_key_2_spawns_melee_and_key_3_spawns_ranged_on_platform_below(
        self,
    ):
        world = self.make_world()
        left, right, surface_y = map_structure.SEWER_02_PLATFORMS[3]
        middle = (left + right) / 2
        count = len(world.enemies)

        self.aim_at(world, middle, surface_y + 150)
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_2))
        world.handle_event(SimpleNamespace(type=SDL_KEYUP, key=SDLK_2))
        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_3))

        self.assertEqual(len(world.enemies), count + 2)
        melee, ranged = world.enemies[-2:]
        self.assertEqual(melee.enemy_type, ENEMY_MELEE)
        self.assertEqual(ranged.enemy_type, ENEMY_RANGED)
        self.assertEqual(melee.y, surface_y)
        self.assertEqual(melee.x, middle)
        world.finalize()

    def test_holding_the_spawn_key_spawns_only_once(self):
        world = self.make_world()
        count = len(world.enemies)
        keydown = SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_2)

        world.handle_event(keydown)
        world.handle_event(keydown)

        self.assertEqual(len(world.enemies), count + 1)
        world.finalize()

    def test_spawned_melee_enemy_stops_at_its_platform_edge(self):
        world = self.make_world()
        left, right, surface_y = map_structure.SEWER_02_PLATFORMS[3]
        enemy = world.spawn_enemy(ENEMY_MELEE, right - 5, surface_y + 10)
        player_bounds = (right + 500, surface_y, right + 540, surface_y + 90)

        for _ in range(300):
            enemy.update(1 / 60, right + 500, player_bounds, 100000)

        self.assertLessEqual(enemy.x, right)
        self.assertEqual(enemy.y, surface_y)
        world.finalize()

    def test_spawn_keys_also_work_in_the_boss_arena(self):
        world = self.make_world()
        world.start_boss_battle()
        self.aim_at(world, 300, 400)

        world.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_3))
        world.update(1 / 60)

        self.assertTrue(
            any(
                getattr(enemy, "enemy_type", None) == ENEMY_RANGED
                for enemy in world.enemies
            )
        )
        world.finalize()

    def test_enemy_windup_does_not_draw_a_red_box(self):
        enemy = Enemy(300, 100, ENEMY_MELEE)
        enemy.attack_windup_remaining = 0.2
        with patch("enemy.draw_sprite"), patch(
            "enemy.draw_rectangle"
        ) as draw_rectangle:
            enemy.draw(0, 0)

        for call in draw_rectangle.call_args_list:
            self.assertNotEqual(call.args[4:7], (232, 63, 67))


if __name__ == "__main__":
    unittest.main()
