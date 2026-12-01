from math import hypot, sqrt

from pico2d import (
    SDL_BUTTON_LEFT,
    SDL_KEYDOWN,
    SDL_KEYUP,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEMOTION,
    SDL_MOUSEWHEEL,
    SDLK_a,
    SDLK_d,
    SDLK_e,
    SDLK_f,
    SDLK_LEFT,
    SDLK_q,
    SDLK_RIGHT,
    SDLK_r,
    SDLK_SPACE,
    draw_circle,
    draw_line,
    draw_rectangle,
)

from combat import SPIRIT_MARK_SIZE, Projectile, segment_intersects_rectangle


CANVAS_WIDTH = 1200
CANVAS_HEIGHT = 900
PLAYER_WIDTH = 20
PLAYER_HEIGHT = 45
BASE_PLAYER_MOVE_SPEED = CANVAS_WIDTH / 7
PLAYER_MOVE_SPEED_MULTIPLIER = 2.5
PLAYER_MOVE_SPEED = BASE_PLAYER_MOVE_SPEED * PLAYER_MOVE_SPEED_MULTIPLIER
FLOOR_HEIGHT = 80
SPIRIT_MAX = 5
SPIRIT_START = 3
SPIRIT_COST = 1
JUMP_HEIGHT = PLAYER_HEIGHT * 3
GRAVITY = 1800.0
JUMP_SPEED = sqrt(2 * GRAVITY * JUMP_HEIGHT)
SWORD_ATTACK_WIDTH = 72
SWORD_ATTACK_HEIGHT = 48
SWORD_AIR_ATTACK_RADIUS = 144
SWORD_FINISHER_WIDTH = 56
SWORD_FINISHER_HEIGHT = 132
SWORD_ATTACK_DURATION = 0.14
SWORD_COMBO_WINDOW = 0.65
JEOL_DASH_DISTANCE = 360
JEOL_COOLDOWN_DURATION = 1.0
JEOL_TRAIL_DURATION = 0.14
KANG_DURATION = 8.0
KANG_DAMAGE_MULTIPLIER = 1.2
KANG_DOT_DURATION = 3.0
KANG_DOT_DAMAGE_PER_SECOND = 0.5
GUN_MAGAZINE_SIZE = 5
GUN_RELOAD_DURATION = 1.0

LEFT_KEYS = (SDLK_a, SDLK_LEFT)
RIGHT_KEYS = (SDLK_d, SDLK_RIGHT)
WEAPON_SWORD = "sword"
WEAPON_GUN = "gun"
GUN_MODE_NORMAL = "normal"
GUN_MODE_POSSESSED = "possessed"
SPELL_JEOL = "jeol"
SPELL_KANG = "kang"


class Player:
    def __init__(self):
        self.x = CANVAS_WIDTH / 4
        self.y = FLOOR_HEIGHT
        self.vertical_velocity = 0.0
        self.jump_count = 0
        self.is_grounded = True
        self.facing_direction = 1
        self.pressed_keys = set()
        self.weapon = WEAPON_SWORD
        self.gun_mode = GUN_MODE_NORMAL
        self.spirit = SPIRIT_START
        self.aim_x = CANVAS_WIDTH * 3 / 4
        self.aim_y = FLOOR_HEIGHT + PLAYER_HEIGHT / 2
        self.mouse_x = self.aim_x
        self.mouse_y = CANVAS_HEIGHT - self.aim_y
        self.combo_index = 0
        self.combo_time_remaining = 0.0
        self.sword_attack_bounds = None
        self.sword_attack_circle = None
        self.sword_attack_time_remaining = 0.0
        self.air_attack_used = False
        self.jeol_cooldown_remaining = 0.0
        self.jeol_mark_hit = False
        self.jeol_attack_segment = None
        self.jeol_trail_time_remaining = 0.0
        self.kang_time_remaining = 0.0
        self.ammo = GUN_MAGAZINE_SIZE
        self.is_reloading = False
        self.reload_time_remaining = 0.0

    def handle_event(self, event, camera_x=0):
        if event.type == SDL_KEYDOWN:
            was_pressed = event.key in self.pressed_keys
            self.pressed_keys.add(event.key)
            if event.key == SDLK_SPACE:
                self.jump()
            elif event.key == SDLK_r and self.weapon == WEAPON_GUN:
                self.start_reload()
            elif event.key == SDLK_e and not was_pressed:
                self.toggle_gun_mode()
            elif (
                event.key == SDLK_f
                and not was_pressed
                and self.weapon == WEAPON_SWORD
            ):
                return SPELL_KANG
            elif (
                event.key == SDLK_q
                and not was_pressed
                and self.weapon == WEAPON_SWORD
            ):
                return SPELL_JEOL
        elif event.type == SDL_KEYUP:
            self.pressed_keys.discard(event.key)
        elif event.type == SDL_MOUSEMOTION:
            self._set_aim(event.x, event.y, camera_x)
        elif event.type == SDL_MOUSEWHEEL and (event.x or event.y):
            self.switch_weapon()
        elif (
            event.type == SDL_MOUSEBUTTONDOWN
            and event.button == SDL_BUTTON_LEFT
        ):
            self._set_aim(event.x, event.y, camera_x)
            return self.weapon
        return None

    def jump(self):
        if self.jump_count >= 2:
            return False

        self.jump_count += 1
        self.is_grounded = False
        self.vertical_velocity = JUMP_SPEED
        return True

    def switch_weapon(self):
        self.weapon = (
            WEAPON_GUN if self.weapon == WEAPON_SWORD else WEAPON_SWORD
        )

    def toggle_gun_mode(self):
        if self.weapon != WEAPON_GUN:
            return False
        self.gun_mode = (
            GUN_MODE_NORMAL
            if self.gun_mode == GUN_MODE_POSSESSED
            else GUN_MODE_POSSESSED
        )
        return True

    def gain_spirit(self, amount=1):
        if amount <= 0:
            raise ValueError("amount must be positive")
        previous_spirit = self.spirit
        self.spirit = min(SPIRIT_MAX, self.spirit + amount)
        return self.spirit - previous_spirit

    def spend_spirit(self, amount=SPIRIT_COST):
        if amount <= 0:
            raise ValueError("amount must be positive")
        if self.spirit < amount:
            return False
        self.spirit -= amount
        return True

    def activate_kang(self):
        if self.weapon != WEAPON_SWORD or self.kang_time_remaining > 0:
            return False
        if not self.spend_spirit(SPIRIT_COST):
            return False

        self.kang_time_remaining = KANG_DURATION
        return True

    def start_jeol(self, mark_position=None, world_width=CANVAS_WIDTH):
        self.jeol_mark_hit = False
        if self.weapon != WEAPON_SWORD:
            return None

        start = (self.x, self.y + PLAYER_HEIGHT / 2)
        direction_x = self.aim_x - start[0]
        direction_y = self.aim_y - start[1]
        direction_length = hypot(direction_x, direction_y)
        if direction_length == 0:
            direction_x = self.facing_direction
            direction_y = 0
            direction_length = 1
        end_x = min(
            max(
                start[0]
                + direction_x * JEOL_DASH_DISTANCE / direction_length,
                PLAYER_WIDTH / 2,
            ),
            world_width - PLAYER_WIDTH / 2,
        )
        end_y = min(
            max(
                start[1]
                + direction_y * JEOL_DASH_DISTANCE / direction_length,
                FLOOR_HEIGHT + PLAYER_HEIGHT / 2,
            ),
            CANVAS_HEIGHT - PLAYER_HEIGHT / 2,
        )

        if mark_position is not None:
            mark_x, mark_y = mark_position
            mark_half_size = SPIRIT_MARK_SIZE / 2
            mark_bounds = (
                mark_x - mark_half_size - PLAYER_WIDTH / 2,
                mark_y - mark_half_size - PLAYER_HEIGHT / 2,
                mark_x + mark_half_size + PLAYER_WIDTH / 2,
                mark_y + mark_half_size + PLAYER_HEIGHT / 2,
            )
            self.jeol_mark_hit = segment_intersects_rectangle(
                start,
                (end_x, end_y),
                mark_bounds,
            )

        if self.jeol_cooldown_remaining > 0 and not self.jeol_mark_hit:
            return None
        if not self.jeol_mark_hit and not self.spend_spirit(SPIRIT_COST):
            return None

        end = (end_x, end_y)
        self.x = end_x
        self.y = end_y - PLAYER_HEIGHT / 2
        self.jeol_attack_segment = (start, end)
        self.jeol_trail_time_remaining = JEOL_TRAIL_DURATION
        if self.jeol_mark_hit:
            self.jeol_cooldown_remaining = 0.0
        else:
            self.jeol_cooldown_remaining = JEOL_COOLDOWN_DURATION

        self.vertical_velocity = 0.0
        self.is_grounded = self.y <= FLOOR_HEIGHT
        if self.is_grounded:
            self.y = FLOOR_HEIGHT
            self.jump_count = 0
        else:
            self.jump_count = max(1, self.jump_count)
        return self.jeol_attack_segment

    def start_sword_attack(self):
        if self.weapon != WEAPON_SWORD:
            return None
        is_air_attack = not self.is_grounded
        if is_air_attack:
            if self.air_attack_used:
                return None
            self.air_attack_used = True
            self.sword_attack_circle = (
                self.x,
                self.y + PLAYER_HEIGHT / 2,
                SWORD_AIR_ATTACK_RADIUS,
            )
            self.sword_attack_bounds = None
            self.sword_attack_time_remaining = SWORD_ATTACK_DURATION
            return self.sword_attack_circle
        else:
            if self.combo_time_remaining > 0 and self.combo_index < 3:
                self.combo_index += 1
            else:
                self.combo_index = 1
            self.combo_time_remaining = SWORD_COMBO_WINDOW
            self.sword_attack_circle = None

        if not is_air_attack and self.combo_index == 3:
            attack_width = SWORD_FINISHER_WIDTH
            attack_bottom = self.y
            attack_top = attack_bottom + SWORD_FINISHER_HEIGHT
            attack_center_x = self.x + self.facing_direction * (
                PLAYER_WIDTH / 2 + attack_width / 2 - 2
            )
            attack_left = attack_center_x - attack_width / 2
            attack_right = attack_center_x + attack_width / 2
        else:
            attack_bottom = self.y + (PLAYER_HEIGHT - SWORD_ATTACK_HEIGHT) / 2
            attack_top = attack_bottom + SWORD_ATTACK_HEIGHT
            if self.facing_direction > 0:
                attack_left = self.x + PLAYER_WIDTH / 2
                attack_right = attack_left + SWORD_ATTACK_WIDTH
            else:
                attack_right = self.x - PLAYER_WIDTH / 2
                attack_left = attack_right - SWORD_ATTACK_WIDTH

        self.sword_attack_bounds = (
            attack_left,
            attack_bottom,
            attack_right,
            attack_top,
        )
        self.sword_attack_time_remaining = SWORD_ATTACK_DURATION
        return self.sword_attack_bounds

    def create_gun_projectile(self):
        if self.weapon != WEAPON_GUN or self.is_reloading or self.ammo <= 0:
            return None

        is_possessed = self.gun_mode == GUN_MODE_POSSESSED
        if is_possessed and not self.spend_spirit(SPIRIT_COST):
            return None

        self.ammo -= 1
        projectile = Projectile(
            self.x,
            self.y + PLAYER_HEIGHT / 2,
            self.aim_x,
            self.aim_y,
            self.facing_direction,
            is_possessed=is_possessed,
        )
        if self.ammo == 0:
            self.start_reload()
        return projectile

    def start_reload(self):
        if (
            self.weapon != WEAPON_GUN
            or self.is_reloading
            or self.ammo == GUN_MAGAZINE_SIZE
        ):
            return False

        self.is_reloading = True
        self.reload_time_remaining = GUN_RELOAD_DURATION
        return True

    def update(self, delta_time, world_width=CANVAS_WIDTH):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")

        self._update_combat_timers(delta_time)
        horizontal_direction = self._get_horizontal_direction()
        if horizontal_direction:
            self.facing_direction = horizontal_direction
        self.x += horizontal_direction * PLAYER_MOVE_SPEED * delta_time
        self.x = min(
            max(self.x, PLAYER_WIDTH / 2),
            world_width - PLAYER_WIDTH / 2,
        )

        if self.is_grounded or delta_time == 0:
            return

        next_y = (
            self.y
            + self.vertical_velocity * delta_time
            - 0.5 * GRAVITY * delta_time**2
        )
        next_vertical_velocity = (
            self.vertical_velocity - GRAVITY * delta_time
        )

        if next_y <= FLOOR_HEIGHT and next_vertical_velocity < 0:
            self.y = FLOOR_HEIGHT
            self.vertical_velocity = 0.0
            self.jump_count = 0
            self.is_grounded = True
            self.air_attack_used = False
            return

        max_y = CANVAS_HEIGHT - PLAYER_HEIGHT
        if next_y >= max_y:
            self.y = max_y
            self.vertical_velocity = 0.0
        else:
            self.y = next_y
            self.vertical_velocity = next_vertical_velocity

    def draw(self, camera_x=0):
        if self.is_grounded:
            color = (72, 180, 218)
        elif self.jump_count == 1:
            color = (245, 190, 64)
        else:
            color = (230, 82, 92)

        screen_x = self.x - camera_x
        left = screen_x - PLAYER_WIDTH / 2
        bottom = self.y
        right = screen_x + PLAYER_WIDTH / 2
        top = self.y + PLAYER_HEIGHT
        draw_rectangle(left, bottom, right, top, *color, filled=True)

        marker_left = right - 8 if self.facing_direction > 0 else left
        marker_right = right if self.facing_direction > 0 else left + 8
        marker_color = (
            (220, 184, 92)
            if self.weapon == WEAPON_SWORD
            else (42, 48, 56)
        )
        draw_rectangle(
            marker_left,
            bottom + PLAYER_HEIGHT * 0.7,
            marker_right,
            bottom + PLAYER_HEIGHT * 0.85,
            *marker_color,
            filled=True,
        )
        if self.sword_attack_bounds is not None:
            left, bottom, right, top = self.sword_attack_bounds
            draw_rectangle(
                left - camera_x,
                bottom,
                right - camera_x,
                top,
                246,
                119,
                68,
            )
        if self.sword_attack_circle is not None:
            center_x, center_y, radius = self.sword_attack_circle
            draw_circle(
                center_x - camera_x,
                center_y,
                radius,
                246,
                119,
                68,
                a=160,
                filled=True,
            )
        if self.jeol_attack_segment is not None:
            draw_line(
                self.jeol_attack_segment[0][0] - camera_x,
                self.jeol_attack_segment[0][1],
                self.jeol_attack_segment[1][0] - camera_x,
                self.jeol_attack_segment[1][1],
                168,
                222,
                255,
            )

    def set_camera_x(self, camera_x):
        self._set_aim(self.mouse_x, self.mouse_y, camera_x)

    def _set_aim(self, x, y, camera_x=0):
        if x is None or y is None:
            return
        self.mouse_x = x
        self.mouse_y = y
        self.aim_x = x + camera_x
        self.aim_y = CANVAS_HEIGHT - y

    def _update_combat_timers(self, delta_time):
        self.combo_time_remaining = max(
            0.0,
            self.combo_time_remaining - delta_time,
        )
        if self.combo_time_remaining == 0:
            self.combo_index = 0

        self.sword_attack_time_remaining = max(
            0.0,
            self.sword_attack_time_remaining - delta_time,
        )
        self.jeol_cooldown_remaining = max(
            0.0,
            self.jeol_cooldown_remaining - delta_time,
        )
        self.kang_time_remaining = max(
            0.0,
            self.kang_time_remaining - delta_time,
        )
        self.jeol_trail_time_remaining = max(
            0.0,
            self.jeol_trail_time_remaining - delta_time,
        )
        if self.jeol_trail_time_remaining == 0:
            self.jeol_attack_segment = None
        if self.sword_attack_time_remaining == 0:
            self.sword_attack_bounds = None
            self.sword_attack_circle = None

        if self.is_reloading:
            self.reload_time_remaining -= delta_time
            if self.reload_time_remaining <= 1e-9:
                self.ammo = GUN_MAGAZINE_SIZE
                self.is_reloading = False
                self.reload_time_remaining = 0.0

    def _get_horizontal_direction(self):
        moving_left = any(key in self.pressed_keys for key in LEFT_KEYS)
        moving_right = any(key in self.pressed_keys for key in RIGHT_KEYS)
        return int(moving_right) - int(moving_left)
