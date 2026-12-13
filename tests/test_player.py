import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (
    SDL_BUTTON_LEFT,
    SDL_KEYDOWN,
    SDL_KEYUP,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEWHEEL,
    SDLK_a,
    SDLK_d,
    SDLK_e,
    SDLK_LEFT,
    SDLK_f,
    SDLK_q,
    SDLK_RIGHT,
    SDLK_SPACE,
)

from core.combat import TrainingTarget, rectangles_overlap
from core.sprites import CHARACTER_SCALE, WORLD_ZOOM
from player.player import (
    FULL_RELOAD_DAMAGE_MULTIPLIER,
    FULL_RELOAD_DURATION,
    SPELL_BOOM,
    SPELL_FULL_RELOAD,
    ATTACK_SPRITE_HEIGHT,
    ATTACK_SPRITE_WIDTH,
    IDLE_SPRITE_HEIGHT,
    IDLE_SPRITE_WIDTH,
    PLAYER_SPRITE_HEIGHT,
    PLAYER_SPRITE_WIDTH,
    CANVAS_WIDTH,
    FLOOR_HEIGHT,
    GUN_MAGAZINE_SIZE,
    GUN_MODE_NORMAL,
    GUN_MODE_POSSESSED,
    GUN_RELOAD_DURATION,
    JEOL_COOLDOWN_DURATION,
    JEOL_AFTERIMAGE_COUNT,
    JEOL_DASH_DISTANCE,
    JEOL_EFFECT_DURATION,
    JEOL_SPEED_LINE_COUNT,
    JEOL_TRAIL_DURATION,
    JUMP_HEIGHT,
    PLAYER_HEIGHT,
    PLAYER_MAX_HEALTH,
    PLAYER_MOVE_SPEED,
    PLAYER_MOVE_SPEED_MULTIPLIER,
    PLAYER_WIDTH,
    Player,
    SWORD_AIR_ATTACK_RADIUS,
    SWORD_ATTACK_DURATION,
    SWORD_COMBO_WINDOW,
    SWORD_ATTACK_HEIGHT,
    SWORD_ATTACK_WIDTH,
    SWORD_FINISHER_HEIGHT,
    SWORD_FINISHER_WIDTH,
    SPIRIT_MAX,
    SPIRIT_START,
    SPELL_JEOL,
    WEAPON_GUN,
    WEAPON_SWORD,
)


class PlayerMovementTests(unittest.TestCase):
    def setUp(self):
        self.player = Player()

    def send_key(self, event_type, key):
        self.player.handle_event(SimpleNamespace(type=event_type, key=key))

    def test_player_size_follows_the_character_scale(self):
        self.assertAlmostEqual(PLAYER_WIDTH, 20 * CHARACTER_SCALE)
        self.assertAlmostEqual(PLAYER_HEIGHT, 45 * CHARACTER_SCALE)

    def test_player_takes_damage_once_until_invulnerability_expires(self):
        self.assertEqual(self.player.health, PLAYER_MAX_HEALTH)

        self.assertTrue(self.player.take_damage(15))
        self.assertEqual(self.player.health, PLAYER_MAX_HEALTH - 15)
        self.assertFalse(self.player.take_damage(10))

        self.player.update(0.6)
        self.assertTrue(self.player.take_damage(10))
        self.assertEqual(self.player.health, PLAYER_MAX_HEALTH - 25)

    def test_horizontal_movement_matches_planned_speed(self):
        self.send_key(SDL_KEYDOWN, SDLK_d)
        self.player.update(1.0)

        expected_speed = CANVAS_WIDTH / 7 * 2.5
        self.assertEqual(PLAYER_MOVE_SPEED_MULTIPLIER, 2.5)
        self.assertAlmostEqual(PLAYER_MOVE_SPEED, expected_speed)
        self.assertAlmostEqual(
            self.player.x,
            CANVAS_WIDTH / 4 + expected_speed,
        )
        self.assertEqual(self.player.facing_direction, 1)

        self.send_key(SDL_KEYUP, SDLK_d)
        self.send_key(SDL_KEYDOWN, SDLK_a)
        self.player.update(0.5)
        self.assertAlmostEqual(
            self.player.x,
            CANVAS_WIDTH / 4 + expected_speed / 2,
        )
        self.assertEqual(self.player.facing_direction, -1)

    def test_arrow_keys_are_supported_and_opposing_input_cancels(self):
        self.send_key(SDL_KEYDOWN, SDLK_RIGHT)
        self.send_key(SDL_KEYDOWN, SDLK_LEFT)
        start_x = self.player.x

        self.player.update(1.0)

        self.assertEqual(self.player.x, start_x)

    def test_horizontal_position_stays_inside_canvas(self):
        self.player.x = PLAYER_WIDTH / 2
        self.send_key(SDL_KEYDOWN, SDLK_a)
        self.player.update(1.0)
        self.assertEqual(self.player.x, PLAYER_WIDTH / 2)

        self.send_key(SDL_KEYUP, SDLK_a)
        self.player.x = CANVAS_WIDTH - PLAYER_WIDTH / 2
        self.send_key(SDL_KEYDOWN, SDLK_d)
        self.player.update(1.0)
        self.assertEqual(
            self.player.x,
            CANVAS_WIDTH - PLAYER_WIDTH / 2,
        )

    def test_allows_exactly_two_jumps_before_landing(self):
        self.assertTrue(self.player.jump())
        self.player.update(0.1)
        self.assertFalse(self.player.is_grounded)
        self.assertTrue(self.player.jump())
        self.assertEqual(self.player.jump_count, 2)
        self.assertFalse(self.player.jump())
        self.assertEqual(self.player.jump_count, 2)

        for _ in range(300):
            self.player.update(1 / 120)
            if self.player.is_grounded:
                break

        self.assertTrue(self.player.is_grounded)
        self.assertEqual(self.player.y, FLOOR_HEIGHT)
        self.assertEqual(self.player.jump_count, 0)
        self.assertTrue(self.player.jump())

    def test_lands_on_a_platform_when_falling_through_its_height(self):
        self.player.x = 100
        self.player.y = 150
        self.player.is_grounded = False
        platforms = [(0, 200, 100)]

        self.player.update(
            0.3,
            platforms=platforms,
            world_top=500,
            world_bottom=0,
        )

        self.assertEqual(self.player.y, 100)
        self.assertTrue(self.player.is_grounded)
        self.assertEqual(self.player.jump_count, 0)

    def test_walks_off_a_platform_and_starts_falling(self):
        self.player.x = 95
        self.player.y = 100
        self.player.ground_y = 100
        self.player.pressed_keys.add(SDLK_d)
        platforms = [(0, 100, 100)]

        self.player.update(
            0.1,
            platforms=platforms,
            world_top=500,
            world_bottom=0,
        )

        self.assertGreater(self.player.x, 100)
        self.assertLess(self.player.y, 100)
        self.assertFalse(self.player.is_grounded)

    def test_jump_apex_matches_three_character_heights(self):
        self.player.jump()
        highest_y = self.player.y

        for _ in range(300):
            self.player.update(1 / 120)
            highest_y = max(highest_y, self.player.y)
            if self.player.is_grounded:
                break

        self.assertAlmostEqual(
            highest_y - FLOOR_HEIGHT,
            JUMP_HEIGHT,
            delta=1.0,
        )
        # Jumps are measured in map units, independent of the character
        # size, so shrinking the character keeps every ledge reachable.
        self.assertEqual(JUMP_HEIGHT, 135)

    def test_space_key_triggers_jump_only_on_key_down(self):
        self.send_key(SDL_KEYDOWN, SDLK_SPACE)
        self.assertEqual(self.player.jump_count, 1)

        self.send_key(SDL_KEYUP, SDLK_SPACE)
        self.assertEqual(self.player.jump_count, 1)

    def test_mouse_wheel_switches_between_sword_and_gun(self):
        self.player.handle_event(
            SimpleNamespace(type=SDL_MOUSEWHEEL, x=0, y=1)
        )
        self.assertEqual(self.player.weapon, WEAPON_GUN)

        self.player.handle_event(
            SimpleNamespace(type=SDL_MOUSEWHEEL, x=0, y=-1)
        )
        self.assertEqual(self.player.weapon, WEAPON_SWORD)

    def test_spirit_starts_at_nine_and_is_capped_at_fifteen(self):
        self.assertEqual((SPIRIT_START, SPIRIT_MAX), (9, 15))
        self.assertEqual(self.player.spirit, SPIRIT_START)
        self.assertEqual(
            self.player.gain_spirit(SPIRIT_MAX),
            SPIRIT_MAX - SPIRIT_START,
        )
        self.assertEqual(self.player.spirit, SPIRIT_MAX)
        self.assertTrue(self.player.spend_spirit())
        self.assertEqual(self.player.spirit, SPIRIT_MAX - 1)

    def test_gun_mode_toggles_only_while_the_gun_is_equipped(self):
        self.assertFalse(self.player.toggle_gun_mode())
        self.assertEqual(self.player.gun_mode, GUN_MODE_NORMAL)

        self.player.switch_weapon()
        self.send_key(SDL_KEYDOWN, SDLK_e)
        self.assertEqual(self.player.gun_mode, GUN_MODE_POSSESSED)
        self.send_key(SDL_KEYDOWN, SDLK_e)
        self.assertEqual(self.player.gun_mode, GUN_MODE_POSSESSED)

        self.send_key(SDL_KEYUP, SDLK_e)
        self.send_key(SDL_KEYDOWN, SDLK_e)
        self.assertEqual(self.player.gun_mode, GUN_MODE_NORMAL)

    def test_possessed_gunshot_spends_spirit_and_ammo(self):
        self.player.switch_weapon()
        self.player.toggle_gun_mode()

        projectile = self.player.create_gun_projectile()

        self.assertTrue(projectile.is_possessed)
        self.assertEqual(self.player.spirit, SPIRIT_START - 1)
        self.assertEqual(self.player.ammo, GUN_MAGAZINE_SIZE - 1)

        self.player.spirit = 0
        ammo_before = self.player.ammo
        self.assertIsNone(self.player.create_gun_projectile())
        self.assertEqual(self.player.ammo, ammo_before)

    def test_jeol_dashes_forward_spends_spirit_and_starts_cooldown(self):
        start = (self.player.x, self.player.y + PLAYER_HEIGHT / 2)

        segment = self.player.start_jeol()

        self.assertEqual(segment, (start, (start[0] + JEOL_DASH_DISTANCE, start[1])))
        self.assertEqual(self.player.x, start[0] + JEOL_DASH_DISTANCE)
        self.assertEqual(self.player.spirit, SPIRIT_START - 1)
        self.assertEqual(
            self.player.jeol_cooldown_remaining,
            JEOL_COOLDOWN_DURATION,
        )
        self.assertIsNone(self.player.start_jeol())

    def test_jeol_dashes_toward_mouse_instead_of_facing_direction(self):
        self.player.facing_direction = -1
        start = (self.player.x, self.player.y + PLAYER_HEIGHT / 2)
        self.player.aim_x = start[0] + 3
        self.player.aim_y = start[1] + 4

        segment = self.player.start_jeol()

        self.assertEqual(segment[1], (start[0] + 216, start[1] + 288))
        self.assertEqual(self.player.facing_direction, -1)

    def test_jeol_does_not_move_or_spend_when_spirit_is_empty(self):
        start_x = self.player.x
        self.player.spirit = 0

        self.assertIsNone(self.player.start_jeol())
        self.assertEqual(self.player.x, start_x)
        self.assertEqual(self.player.jeol_cooldown_remaining, 0)

    def test_jeol_hit_mark_ignores_cooldown(self):
        self.player.jeol_cooldown_remaining = 4.0
        mark_position = (self.player.x - 100, self.player.y + PLAYER_HEIGHT / 2)
        self.player.aim_x, self.player.aim_y = mark_position

        segment = self.player.start_jeol(mark_position)

        self.assertEqual(segment[1][0], PLAYER_WIDTH / 2)
        self.assertTrue(self.player.jeol_mark_hit)
        self.assertEqual(self.player.spirit, SPIRIT_START)
        self.assertEqual(self.player.jeol_cooldown_remaining, 0.0)

    def test_jeol_hit_mark_works_without_spirit(self):
        self.player.spirit = 0
        mark_position = (self.player.x - 100, self.player.y + PLAYER_HEIGHT / 2)
        self.player.aim_x, self.player.aim_y = mark_position

        segment = self.player.start_jeol(mark_position)

        self.assertIsNotNone(segment)
        self.assertEqual(segment[1][0], PLAYER_WIDTH / 2)
        self.assertTrue(self.player.jeol_mark_hit)
        self.assertEqual(self.player.spirit, 0)

    def test_jeol_follows_mouse_instead_of_snapping_to_off_path_mark(self):
        mark_position = (self.player.x + 250, self.player.y + 200)
        self.player.aim_x = self.player.x - 1
        self.player.aim_y = self.player.y + PLAYER_HEIGHT / 2
        start = (self.player.x, self.player.y + PLAYER_HEIGHT / 2)

        segment = self.player.start_jeol(mark_position)

        self.assertEqual(segment[0], start)
        self.assertEqual(segment[1], (PLAYER_WIDTH / 2, start[1]))
        self.assertEqual(self.player.spirit, SPIRIT_START - 1)
        self.assertEqual(
            self.player.jeol_cooldown_remaining,
            JEOL_COOLDOWN_DURATION,
        )

    def test_jeol_uses_map_width_for_dash_boundary(self):
        self.player.x = CANVAS_WIDTH + 100
        self.player.aim_x = CANVAS_WIDTH + 1000
        self.player.aim_y = self.player.y + PLAYER_HEIGHT / 2
        world_width = CANVAS_WIDTH * 3
        start_x = self.player.x

        segment = self.player.start_jeol(world_width=world_width)

        self.assertEqual(segment[1][0], start_x + JEOL_DASH_DISTANCE)

    def test_q_requests_jeol_only_when_the_sword_is_equipped(self):
        self.assertEqual(
            self.player.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q)),
            SPELL_JEOL,
        )
        self.send_key(SDL_KEYUP, SDLK_q)
        self.player.switch_weapon()
        self.assertEqual(
            self.player.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_q)),
            SPELL_BOOM,
        )

    def test_f_requests_full_reload_with_the_gun(self):
        self.player.switch_weapon()
        self.assertEqual(
            self.player.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_f)),
            SPELL_FULL_RELOAD,
        )

    def test_full_reload_refills_and_boosts_the_gun_for_a_while(self):
        self.player.switch_weapon()
        self.player.ammo = 1
        self.player.start_reload()
        spirit = self.player.spirit

        self.assertTrue(self.player.activate_full_reload())
        self.assertEqual(self.player.ammo, GUN_MAGAZINE_SIZE)
        self.assertFalse(self.player.is_reloading)
        self.assertEqual(self.player.spirit, spirit - 1)
        projectile = self.player.create_gun_projectile()
        self.assertEqual(projectile.damage, FULL_RELOAD_DAMAGE_MULTIPLIER)
        # Not again while it is still active.
        self.assertFalse(self.player.activate_full_reload())

        self.player.update(FULL_RELOAD_DURATION)
        self.assertEqual(self.player.create_gun_projectile().damage, 1.0)

    def test_full_reload_needs_a_spirit(self):
        self.player.switch_weapon()
        self.player.spirit = 0
        self.player.ammo = 1
        self.assertFalse(self.player.activate_full_reload())
        self.assertEqual(self.player.ammo, 1)

    def test_ground_sword_attacks_form_a_three_hit_combo(self):
        first = self.player.start_sword_attack()
        self.assertIsNotNone(first)
        self.assertEqual(self.player.combo_index, 1)

        self.player.update(0.2)
        self.player.start_sword_attack()
        self.assertEqual(self.player.combo_index, 2)

        self.player.update(0.2)
        self.player.start_sword_attack()
        self.assertEqual(self.player.combo_index, 3)
        finisher = self.player.sword_attack_bounds
        self.assertEqual(finisher[2] - finisher[0], SWORD_FINISHER_WIDTH)
        self.assertEqual(finisher[3] - finisher[1], SWORD_FINISHER_HEIGHT)
        self.assertGreater(
            finisher[3] - finisher[1],
            finisher[2] - finisher[0],
        )

        self.player.update(SWORD_COMBO_WINDOW)
        self.assertEqual(self.player.combo_index, 0)

    def test_vertical_finisher_reaches_above_a_target(self):
        target = TrainingTarget(self.player.x + 50, self.player.y + 100)
        first = self.player.start_sword_attack()
        self.assertFalse(rectangles_overlap(first, target.bounds))
        self.player.update(0.1)
        second = self.player.start_sword_attack()
        self.assertFalse(rectangles_overlap(second, target.bounds))
        self.player.update(0.1)
        vertical_slash = self.player.start_sword_attack()

        self.assertEqual(vertical_slash[1], self.player.y)
        self.assertTrue(rectangles_overlap(vertical_slash, target.bounds))

    def test_sword_attack_hits_in_the_facing_direction(self):
        self.player.facing_direction = -1

        bounds = self.player.start_sword_attack()

        self.assertLess(bounds[0], self.player.x - PLAYER_WIDTH / 2)
        self.assertEqual(bounds[2], self.player.x - PLAYER_WIDTH / 2)
        self.assertEqual(bounds[1], self.player.y)
        self.assertEqual(bounds[2] - bounds[0], SWORD_ATTACK_WIDTH)
        self.assertEqual(bounds[3] - bounds[1], SWORD_ATTACK_HEIGHT)

    def test_air_sword_attack_can_only_be_used_once_until_landing(self):
        self.player.jump()
        attack_circle = self.player.start_sword_attack()
        self.assertEqual(
            attack_circle,
            (
                self.player.x,
                self.player.y + PLAYER_HEIGHT / 2,
                SWORD_AIR_ATTACK_RADIUS,
            ),
        )
        self.assertIsNone(self.player.sword_attack_bounds)
        self.assertIsNone(self.player.start_sword_attack())

        for _ in range(300):
            self.player.update(1 / 120)
            if self.player.is_grounded:
                break

        self.assertTrue(self.player.is_grounded)
        self.assertFalse(self.player.air_attack_used)
        self.assertIsNotNone(self.player.start_sword_attack())

    def test_gun_projectiles_consume_ammo_and_stop_when_empty(self):
        self.player.switch_weapon()
        self.player.aim_x = self.player.x + 200
        self.player.aim_y = self.player.y + PLAYER_HEIGHT / 2

        for _ in range(GUN_MAGAZINE_SIZE):
            self.assertIsNotNone(self.player.create_gun_projectile())

        self.assertEqual(self.player.ammo, 0)
        self.assertTrue(self.player.is_reloading)
        self.assertIsNone(self.player.create_gun_projectile())
        self.assertEqual(self.player.spirit, SPIRIT_START)

    def test_empty_magazine_automatically_reloads(self):
        self.player.switch_weapon()
        for _ in range(GUN_MAGAZINE_SIZE):
            self.player.create_gun_projectile()

        self.player.update(GUN_RELOAD_DURATION / 2)
        self.assertEqual(self.player.ammo, 0)
        self.assertTrue(self.player.is_reloading)

        self.player.update(GUN_RELOAD_DURATION / 2)
        self.assertEqual(self.player.ammo, GUN_MAGAZINE_SIZE)
        self.assertFalse(self.player.is_reloading)

    def test_reload_refills_the_magazine_after_one_second(self):
        self.player.switch_weapon()
        self.player.ammo = 2

        self.assertTrue(self.player.start_reload())
        self.assertIsNone(self.player.create_gun_projectile())
        self.player.update(GUN_RELOAD_DURATION - 0.01)
        self.assertEqual(self.player.ammo, 2)
        self.player.update(0.02)

        self.assertEqual(self.player.ammo, GUN_MAGAZINE_SIZE)
        self.assertFalse(self.player.is_reloading)

    def test_left_click_requests_current_weapon_attack(self):
        event = SimpleNamespace(
            type=SDL_MOUSEBUTTONDOWN,
            button=SDL_BUTTON_LEFT,
            x=700,
            y=300,
        )

        self.assertEqual(self.player.handle_event(event), WEAPON_SWORD)
        self.player.switch_weapon()
        self.assertEqual(self.player.handle_event(event), WEAPON_GUN)
        # Screen y 300 is 600 px above the bottom; the world is zoomed in.
        self.assertAlmostEqual(self.player.aim_y, 600 / WORLD_ZOOM)

    def test_rejects_negative_delta_time(self):
        with self.assertRaisesRegex(ValueError, "must not be negative"):
            self.player.update(-0.01)

    def test_draws_idle_sprite(self):
        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()

        draw_sprite.assert_called_once()
        arguments = draw_sprite.call_args.args
        self.assertEqual(arguments[:2], ("idle.png", 0))
        self.assertEqual(arguments[2:7], (8, 84, 170, 16, 20))
        self.assertEqual(
            arguments[9:11],
            (IDLE_SPRITE_WIDTH, IDLE_SPRITE_HEIGHT),
        )

    def test_idle_animation_advances_at_half_speed(self):
        self.player.update(0.1)
        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()
        self.assertEqual(draw_sprite.call_args.args[:2], ("idle.png", 0))

        self.player.update(0.1)
        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()
        self.assertEqual(draw_sprite.call_args.args[:2], ("idle.png", 1))

    def test_draws_run_sprite_while_moving_on_the_ground(self):
        self.send_key(SDL_KEYDOWN, SDLK_d)
        self.player.update(0.1)

        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()
            arguments = draw_sprite.call_args.args
            self.assertEqual(arguments[:2], ("run.png", 0))
            self.player.update(0.1)
            self.player.draw()
            arguments = draw_sprite.call_args.args
        self.assertEqual(arguments[:2], ("run.png", 1))
        self.assertEqual(arguments[2:7], (8, 112, 164, 16, 20))
        self.assertEqual(
            arguments[9:11],
            (PLAYER_SPRITE_WIDTH, PLAYER_SPRITE_HEIGHT),
        )

    def test_draws_jump_sprite_while_airborne(self):
        self.player.jump()
        self.player.update(0.2)

        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()

        arguments = draw_sprite.call_args.args
        self.assertEqual(arguments[:2], ("jump.png", 1))
        self.assertEqual(arguments[2:7], (8, 105, 202, 16, 20))
        self.assertEqual(
            arguments[9:11],
            (PLAYER_SPRITE_WIDTH, PLAYER_SPRITE_HEIGHT),
        )

    def test_attack_animation_advances_at_half_speed(self):
        self.player.start_sword_attack()
        self.player.update(SWORD_ATTACK_DURATION / 2)

        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()

        self.assertEqual(draw_sprite.call_args.args[:2], ("attack_1.png", 2))

    def test_basic_attack_animation_is_30_percent_slower(self):
        self.player.start_sword_attack()
        self.player.update(0.14)

        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()

        self.assertEqual(draw_sprite.call_args.args[:2], ("attack_1.png", 1))

    def test_draws_air_sword_attack_sprite(self):
        self.player.jump()
        self.player.start_sword_attack()

        with patch("player.player.draw_sprite") as draw_sprite:
            self.player.draw()

        self.assertEqual(
            draw_sprite.call_args.args[:2],
            ("attack_1.png", 8),
        )
        self.assertEqual(
            draw_sprite.call_args.args[2:7],
            (8, 427, 383, 16, 30),
        )
        self.assertEqual(
            draw_sprite.call_args.args[9:11],
            (ATTACK_SPRITE_WIDTH, ATTACK_SPRITE_HEIGHT),
        )

    def test_ground_combo_uses_two_horizontal_and_one_vertical_sprite_ranges(self):
        attack_frames = []
        with patch("player.player.draw_sprite") as draw_sprite:
            for _ in range(3):
                self.player.start_sword_attack()
                self.player.draw()
                attack_frames.append(draw_sprite.call_args.args[1])

                self.player.update(SWORD_ATTACK_DURATION * 0.85)
                self.player.draw()
                attack_frames.append(draw_sprite.call_args.args[1])

                self.player.update(0.2)

        self.assertEqual(attack_frames, [0, 4, 5, 9, 10, 15])

    def test_jeol_draws_fading_afterimages_and_speed_lines(self):
        self.player.start_jeol()

        with (
            patch("player.player.draw_sprite") as draw_sprite,
            patch("player.player.draw_line") as draw_line,
        ):
            self.player.draw()

        afterimages = [
            call for call in draw_sprite.call_args_list
            if "tint" in call.kwargs
        ]
        self.assertEqual(len(afterimages), JEOL_AFTERIMAGE_COUNT)
        opacities = [call.kwargs["opacity"] for call in afterimages]
        self.assertEqual(opacities, sorted(opacities))
        self.assertGreater(draw_line.call_count, JEOL_SPEED_LINE_COUNT)
        # The player itself is still drawn last, on top of the effect.
        self.assertNotIn("tint", draw_sprite.call_args.kwargs)

    def test_jeol_effect_outlasts_the_hit_and_then_disappears(self):
        self.player.start_jeol()
        self.player.update(JEOL_TRAIL_DURATION + 0.01)
        self.assertIsNone(self.player.jeol_attack_segment)
        self.assertIsNotNone(self.player.jeol_effect)

        self.player.update(JEOL_EFFECT_DURATION)
        self.assertIsNone(self.player.jeol_effect)
        with (
            patch("player.player.draw_sprite") as draw_sprite,
            patch("player.player.draw_line") as draw_line,
        ):
            self.player.draw()
        draw_sprite.assert_called_once()
        draw_line.assert_not_called()

    def test_jeol_afterimages_face_the_dash_direction(self):
        self.player.facing_direction = 1
        self.player.aim_x = self.player.x - 300
        self.player.aim_y = self.player.y + PLAYER_HEIGHT / 2

        self.player.start_jeol()

        self.assertEqual(self.player.facing_direction, 1)
        self.assertTrue(self.player.jeol_effect["flip"])


if __name__ == "__main__":
    unittest.main()
