"""Game-feel behaviour: camera easing, hit-stop, shake, flashes, HP trail."""

import unittest
from types import SimpleNamespace

from pico2d import SDL_KEYDOWN, SDL_MOUSEMOTION, SDLK_d

import maps.map_structure as map_structure
import enemies.skull as skull

import core.hud as hud
from enemies.enemy import ENEMY_MELEE
from core.game import DEATH_TIME_SCALE, GAME_OVER_FADE_DURATION, Game
from core.gameworld import (
    CAMERA_AIR_MARGIN,
    CAMERA_LOOK_AHEAD,
    FEEDBACK_HIT,
    FEEDBACK_KILL,
    FEEDBACK_PLAYER_HURT,
    GameWorld,
)
from core.sprites import WORLD_ZOOM
from player.player import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    FLOOR_HEIGHT,
    IDLE_SPRITE_HEIGHT,
    PLAYER_SPRITE_HEIGHT,
    VIEW_HEIGHT,
    VIEW_WIDTH,
    JUMP_ANIMATION_DURATION,
    MADNESS_MAX,
    PLAYER_INVULNERABILITY_DURATION,
    PLAYER_MAX_HEALTH,
    SPIRIT_MAX,
    Player,
)
from core.sprites import HIT_FLASH_DURATION


def started_world():
    world = GameWorld()
    world.initialize()
    world.targets = []
    world.enemies = []
    return world


def world_in_corridor(x=1300):
    """Player in the long corridor room, far from its left/right walls."""
    world = started_world()
    player = world.player
    player.x = x
    player.y = player.ground_y = FLOOR_HEIGHT
    player.is_grounded = True
    world.refresh_camera()
    return world


def world_in_tall_room(y=500):
    """Player in the tall start room, far from its floor and ceiling."""
    world = started_world()
    player = world.player
    player.x = 300
    player.y = player.ground_y = y
    player.is_grounded = True
    world.refresh_camera()
    return world


class CameraTest(unittest.TestCase):
    def test_camera_eases_instead_of_snapping(self):
        world = world_in_corridor()
        player = world.player
        start_camera_x = world.camera_x
        player.x += 400

        world._update_camera(player, 1 / 60)
        first_step = world.camera_x - start_camera_x
        self.assertGreater(first_step, 0)
        self.assertLess(first_step, 400 / 2)

        for _ in range(180):
            world._update_camera(player, 1 / 60)
        self.assertAlmostEqual(
            player.x - world.camera_x,
            VIEW_WIDTH / 2 - CAMERA_LOOK_AHEAD,
            delta=1,
        )

    def test_look_ahead_swings_when_turning(self):
        world = world_in_corridor()
        world.player.facing_direction = -1
        for _ in range(240):
            world._update_camera(world.player, 1 / 60)

        self.assertAlmostEqual(
            world.player.x - world.camera_x,
            VIEW_WIDTH / 2 + CAMERA_LOOK_AHEAD,
            delta=1,
        )

    def test_view_never_leaves_the_room(self):
        # The last corridor is shorter than the view and ends in a wall.
        left, right, bottom, top = map_structure.SEWER_03_REGIONS[2]
        world = started_world()
        player = world.player
        player.x = right - 30
        player.y = player.ground_y = map_structure.SEWER_03_PLATFORMS[-1][2]
        player.is_grounded = True

        for _ in range(240):
            world._update_camera(player, 1 / 60)

        self.assertAlmostEqual(world.camera_x, right - VIEW_WIDTH, places=3)
        self.assertAlmostEqual(
            world.camera_y,
            (bottom + top) / 2 - VIEW_HEIGHT / 2,
            places=3,
        )

    def test_small_jumps_do_not_move_the_camera_vertically(self):
        world = world_in_tall_room()
        player = world.player
        resting_camera_y = world.camera_y
        player.y += CAMERA_AIR_MARGIN - 10
        player.is_grounded = False

        world._update_camera(player, 1 / 60)

        self.assertEqual(world.camera_y, resting_camera_y)

    def test_high_jumps_and_falls_are_followed(self):
        world = world_in_tall_room()
        player = world.player
        resting_camera_y = world.camera_y
        player.is_grounded = False

        player.y += CAMERA_AIR_MARGIN + 100
        world._update_camera(player, 1 / 60)
        self.assertGreater(world.camera_y, resting_camera_y)

        player.y -= CAMERA_AIR_MARGIN + 300
        for _ in range(60):
            world._update_camera(player, 1 / 60)
        self.assertLess(world.camera_y, resting_camera_y)


class ScaleTest(unittest.TestCase):
    def test_characters_are_small_against_the_screen(self):
        on_screen_height = PLAYER_SPRITE_HEIGHT * WORLD_ZOOM
        self.assertLess(on_screen_height, CANVAS_HEIGHT * 0.2)

    def test_boss_is_about_one_and_a_half_times_the_player(self):
        player_height = IDLE_SPRITE_HEIGHT
        boss_height = 291 * skull.BOSS_SCALE
        self.assertAlmostEqual(boss_height / player_height, 1.5, delta=0.05)

    def test_mouse_maps_to_world_through_the_zoom(self):
        world = world_in_corridor()
        world.player.handle_event(
            SimpleNamespace(type=SDL_MOUSEMOTION, x=600, y=450),
            world.camera_x,
            world.camera_y,
        )

        self.assertAlmostEqual(
            world.player.aim_x,
            world.camera_x + VIEW_WIDTH / 2,
        )
        self.assertAlmostEqual(
            world.player.aim_y,
            world.camera_y + VIEW_HEIGHT / 2,
        )

    def test_hud_fades_when_the_player_is_behind_it(self):
        player = Player()
        left, bottom, right, top = hud.hud_bounds()
        behind = (left + 10, bottom + 10, left + 40, bottom + 60)
        for _ in range(60):
            hud.update_hud(player, 1 / 60, behind)
        self.assertAlmostEqual(hud.hud_opacity(), hud.HUD_HIDDEN_OPACITY,
                               delta=0.01)

        clear = (right + 50, top + 50, right + 80, top + 100)
        for _ in range(60):
            hud.update_hud(player, 1 / 60, clear)
        self.assertAlmostEqual(hud.hud_opacity(), 1.0, delta=0.01)


class HitFeelTest(unittest.TestCase):
    def test_sword_hit_requests_hitstop_and_shake(self):
        world = started_world()
        player = world.player
        enemy = world.spawn_enemy(ENEMY_MELEE, player.x + 60, player.y + 10)
        enemy.health = 10

        world._resolve_sword_attack(player)

        self.assertEqual(world.take_hitstop(), FEEDBACK_HIT[0])
        self.assertEqual(world.take_hitstop(), 0)
        self.assertGreater(world.shake_time_remaining, 0)
        self.assertEqual(enemy.hit_flash_time, HIT_FLASH_DURATION)

    def test_kill_gives_a_longer_hitstop(self):
        world = started_world()
        player = world.player
        enemy = world.spawn_enemy(ENEMY_MELEE, player.x + 60, player.y + 10)
        enemy.health = 0.5

        world._resolve_sword_attack(player)

        self.assertEqual(world.take_hitstop(), FEEDBACK_KILL[0])

    def test_damage_over_time_does_not_keep_flashing(self):
        world = started_world()
        player = world.player
        enemy = world.spawn_enemy(ENEMY_MELEE, player.x + 300, player.y + 10)
        enemy.health = 10
        enemy.apply_damage_over_time(1.0, 2.0)

        enemy.update_damage_over_time(0.5)

        self.assertEqual(enemy.hit_flash_time, 0)

    def test_player_hurt_shakes_the_screen(self):
        world = started_world()
        player = world.player
        # A full 착란 gauge damages the player during this update.
        player.spirit = SPIRIT_MAX
        player.madness = MADNESS_MAX - 0.01

        world.update(1 / 60)

        self.assertLess(player.health, PLAYER_MAX_HEALTH)
        self.assertEqual(world.take_hitstop(), FEEDBACK_PLAYER_HURT[0])
        self.assertGreater(world.shake_time_remaining, 0)

    def test_shake_stays_in_whole_pixels_and_fades(self):
        world = started_world()
        world.add_feedback(FEEDBACK_HIT)
        x, y = world.render_camera()
        self.assertEqual((x, y), (round(x), round(y)))

        world.update_effects(FEEDBACK_HIT[2])
        self.assertEqual(
            world.render_camera(),
            (round(world.camera_x), round(world.camera_y)),
        )


class GameTimeTest(unittest.TestCase):
    def setUp(self):
        self.game = Game(save_path="unused-save.json")
        self.game.initialize()
        self.game.start_new_game()
        self.player = self.game.world.player
        self.game.world.targets = []
        self.game.world.enemies = []

    def tearDown(self):
        self.game.finalize()

    def test_hitstop_freezes_the_world_then_resumes(self):
        self.game.world.handle_event(
            SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_d)
        )
        self.game.world.add_feedback((0.1, 0.0, 0.0))
        start_x = self.player.x

        self.game.update(0.05)
        self.assertEqual(self.player.x, start_x)

        self.game.update(0.1)
        self.assertGreater(self.player.x, start_x)

    def test_world_runs_in_slow_motion_while_dying(self):
        self.player.health = 0
        self.game.update(0.0)
        self.player.kang_time_remaining = 5.0

        self.game.update(0.4)

        self.assertAlmostEqual(
            self.player.kang_time_remaining,
            5.0 - 0.4 * DEATH_TIME_SCALE,
        )
        self.game.update(GAME_OVER_FADE_DURATION)
        frozen = self.player.kang_time_remaining
        self.game.update(1.0)
        self.assertEqual(self.player.kang_time_remaining, frozen)


class PlayerFeelTest(unittest.TestCase):
    def test_walking_off_a_ledge_shows_falling_frames(self):
        player = Player()
        player.y = player.ground_y = 400
        player.jump_animation_time = 0.0

        player.update(1 / 60, platforms=[])

        self.assertFalse(player.is_grounded)
        self.assertGreaterEqual(
            player.jump_animation_time,
            JUMP_ANIMATION_DURATION / 2,
        )

    def test_hurt_player_flashes_then_blinks(self):
        player = Player()
        player.take_damage(5)
        self.assertIn("flash", player._hurt_style())

        player.invulnerability_time_remaining = (
            PLAYER_INVULNERABILITY_DURATION - 3 * 0.07 - 0.01
        )
        self.assertEqual(set(player._hurt_style()), {"opacity"})

        player.invulnerability_time_remaining = 0
        self.assertEqual(player._hurt_style(), {})


class HealthTrailTest(unittest.TestCase):
    def test_lost_health_lingers_then_drains(self):
        player = Player()
        hud.update_hud(player, 0)
        player.health -= 30

        hud.update_hud(player, 0.1)
        self.assertEqual(hud._health_trail.value_for(player), 100)

        hud.update_hud(player, hud.HEALTH_TRAIL_HOLD)
        for _ in range(120):
            hud.update_hud(player, 1 / 60)
        self.assertEqual(hud._health_trail.value_for(player), 70)

    def test_healing_resets_the_trail(self):
        player = Player()
        hud.update_hud(player, 0)
        player.health = 50
        hud.update_hud(player, 0.1)
        player.health = 90
        hud.update_hud(player, 0.1)

        self.assertEqual(hud._health_trail.value_for(player), 90)


if __name__ == "__main__":
    unittest.main()
