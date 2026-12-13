from math import ceil, cos, hypot, pi, sin, sqrt
import random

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
    draw_line,
)

from core.combat import SPIRIT_MARK_SIZE, Projectile, segment_intersects_rectangle
from core.sprites import (
    ANIMATION_SPEED_MULTIPLIER,
    CHARACTER_SCALE,
    HIT_FLASH_DURATION,
    WORLD_ZOOM,
    draw_sprite,
)


CANVAS_WIDTH = 1200
CANVAS_HEIGHT = 900
# The part of the world the camera shows (the screen at WORLD_ZOOM).
VIEW_WIDTH = CANVAS_WIDTH / WORLD_ZOOM
VIEW_HEIGHT = CANVAS_HEIGHT / WORLD_ZOOM
PLAYER_WIDTH = 20 * CHARACTER_SCALE
PLAYER_HEIGHT = 45 * CHARACTER_SCALE
BASE_PLAYER_MOVE_SPEED = CANVAS_WIDTH / 7
PLAYER_MOVE_SPEED_MULTIPLIER = 2.5
PLAYER_MOVE_SPEED = BASE_PLAYER_MOVE_SPEED * PLAYER_MOVE_SPEED_MULTIPLIER
FLOOR_HEIGHT = 80
SPIRIT_MAX = 15
SPIRIT_START = 9
SPIRIT_COST = 1
# 착란: carrying too much 창귀 fills the madness gauge. Above
# MADNESS_SAFE_SPIRIT each extra 창귀 adds MADNESS_RISE_PER_SPIRIT per
# second; at or below it the gauge drains. A full gauge deals instant damage
# and stuns the player, then empties.
MADNESS_MAX = 100.0
MADNESS_SAFE_SPIRIT = 9
MADNESS_RISE_PER_SPIRIT = 4.0
MADNESS_DECAY_PER_SECOND = 15.0
MADNESS_DAMAGE = 15
MADNESS_STUN_DURATION = 1.0
# In map units (not player heights) so ledges stay reachable at any
# CHARACTER_SCALE.
JUMP_HEIGHT = 135
GRAVITY = 1800.0
JUMP_SPEED = sqrt(2 * GRAVITY * JUMP_HEIGHT)
SWORD_ATTACK_WIDTH = 270 * CHARACTER_SCALE
SWORD_ATTACK_HEIGHT = 100 * CHARACTER_SCALE
SWORD_AIR_ATTACK_RADIUS = 173 * CHARACTER_SCALE
SWORD_FINISHER_WIDTH = 165 * CHARACTER_SCALE
SWORD_FINISHER_HEIGHT = 260 * CHARACTER_SCALE
BASIC_ATTACK_SPEED_MULTIPLIER = 0.7
SWORD_ATTACK_DURATION = (
    0.14
    / ANIMATION_SPEED_MULTIPLIER
    / BASIC_ATTACK_SPEED_MULTIPLIER
)
SWORD_COMBO_WINDOW = 0.65
GROUND_ATTACK_SPRITE_FRAMES = ((0, 4), (5, 9), (10, 15))
PLAYER_SPRITE_WIDTH = 96 * CHARACTER_SCALE
PLAYER_SPRITE_HEIGHT = 120 * CHARACTER_SCALE
IDLE_SPRITE_WIDTH = 88 * CHARACTER_SCALE
IDLE_SPRITE_HEIGHT = 117 * CHARACTER_SCALE
ATTACK_SPRITE_WIDTH = 358 * CHARACTER_SCALE
ATTACK_SPRITE_HEIGHT = 276 * CHARACTER_SCALE
JUMP_ANIMATION_DURATION = 2 * JUMP_SPEED / GRAVITY
JUMP_SPRITE_FRAME_COUNT = 14
JEOL_DASH_DISTANCE = 360
JEOL_COOLDOWN_DURATION = 1.0
# The dash path is checked against the map every few pixels so it stops at
# walls instead of passing through them or ending in the background.
JEOL_PATH_STEP = 4.0
JEOL_TRAIL_DURATION = 0.14
# Visual-only dash effect (afterimages, streak, speed lines, arrival burst).
JEOL_EFFECT_DURATION = 0.32
JEOL_AFTERIMAGE_COUNT = 5
JEOL_AFTERIMAGE_TINT = (120, 205, 255)
JEOL_SPEED_LINE_COUNT = 12
JEOL_SPEED_LINE_SPREAD = 38 * CHARACTER_SCALE
JEOL_BURST_LINE_COUNT = 8
JEOL_BURST_RADIUS = 46 * CHARACTER_SCALE
JEOL_STREAK_COLORS = (
    (255, 255, 255),
    (205, 240, 255),
    (205, 240, 255),
    (110, 190, 255),
    (110, 190, 255),
)
JEOL_STREAK_OFFSETS = (0, -1, 1, -2, 2)
KANG_DURATION = 8.0
KANG_DAMAGE_MULTIPLIER = 1.2
KANG_DOT_DURATION = 3.0
KANG_DOT_DAMAGE_PER_SECOND = 0.5
GUN_MAGAZINE_SIZE = 5
GUN_RELOAD_DURATION = 1.0
# 붐: detonates the 창귀 mark left by a possessed shot. Free (the mark
# already cost a 창귀), but needs a mark.
BOOM_RADIUS = 110.0
BOOM_DAMAGE = 2.0
BOOM_EFFECT_DURATION = 0.35
# 풀 리로드: spends a 창귀 to refill the gun at once and power up its shots.
FULL_RELOAD_DURATION = 6.0
FULL_RELOAD_DAMAGE_MULTIPLIER = 1.5
PLAYER_MAX_HEALTH = 100
PLAYER_INVULNERABILITY_DURATION = 0.6
# While invulnerable after a hit the sprite flashes, then blinks.
PLAYER_BLINK_INTERVAL = 0.07
PLAYER_BLINK_OPACITY = 0.35

LEFT_KEYS = (SDLK_a, SDLK_LEFT)
RIGHT_KEYS = (SDLK_d, SDLK_RIGHT)
WEAPON_SWORD = "sword"
WEAPON_GUN = "gun"
GUN_MODE_NORMAL = "normal"
GUN_MODE_POSSESSED = "possessed"
SPELL_JEOL = "jeol"
SPELL_KANG = "kang"
SPELL_BOOM = "boom"
SPELL_FULL_RELOAD = "full_reload"


class Player:
    def __init__(self):
        self.x = CANVAS_WIDTH / 4
        self.y = FLOOR_HEIGHT
        self.ground_y = FLOOR_HEIGHT
        self.vertical_velocity = 0.0
        self.jump_count = 0
        self.is_grounded = True
        self.jump_animation_time = 0.0
        self.facing_direction = 1
        self.pressed_keys = set()
        self.weapon = WEAPON_SWORD
        self.gun_mode = GUN_MODE_NORMAL
        self.spirit = SPIRIT_START
        self.aim_x = CANVAS_WIDTH * 3 / 4
        self.aim_y = FLOOR_HEIGHT + PLAYER_HEIGHT / 2
        self.mouse_x = self.aim_x * WORLD_ZOOM
        self.mouse_y = CANVAS_HEIGHT - self.aim_y * WORLD_ZOOM
        self.camera_x = 0
        self.camera_y = 0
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
        self.jeol_effect = None
        self.kang_time_remaining = 0.0
        self.full_reload_time_remaining = 0.0
        self.ammo = GUN_MAGAZINE_SIZE
        self.is_reloading = False
        self.reload_time_remaining = 0.0
        self.health = PLAYER_MAX_HEALTH
        self.invulnerability_time_remaining = 0.0
        self.madness = 0.0
        self.stun_time_remaining = 0.0
        self.animation_time = 0.0

    @property
    def bounds(self):
        return (
            self.x - PLAYER_WIDTH / 2,
            self.y,
            self.x + PLAYER_WIDTH / 2,
            self.y + PLAYER_HEIGHT,
        )

    def take_damage(self, damage):
        if damage <= 0:
            raise ValueError("damage must be positive")
        if self.health <= 0 or self.invulnerability_time_remaining > 0:
            return False

        self.health = max(0, self.health - damage)
        self.invulnerability_time_remaining = PLAYER_INVULNERABILITY_DURATION
        return True

    @property
    def is_stunned(self):
        return self.stun_time_remaining > 0

    def _update_madness(self, delta_time):
        excess_spirit = self.spirit - MADNESS_SAFE_SPIRIT
        if excess_spirit > 0:
            self.madness += excess_spirit * MADNESS_RISE_PER_SPIRIT * delta_time
        else:
            self.madness -= MADNESS_DECAY_PER_SECOND * delta_time
        self.madness = min(max(self.madness, 0.0), MADNESS_MAX)
        if self.madness >= MADNESS_MAX and self.health > 0:
            self.trigger_madness()

    def trigger_madness(self):
        """착란 상태: instant damage (ignores i-frames) plus a stun."""
        self.madness = 0.0
        self.health = max(0, self.health - MADNESS_DAMAGE)
        self.stun_time_remaining = MADNESS_STUN_DURATION

    def handle_event(self, event, camera_x=0, camera_y=0):
        if self.is_stunned:
            # Keep key state in sync, but ignore every action while stunned.
            if event.type == SDL_KEYDOWN:
                self.pressed_keys.add(event.key)
            elif event.type == SDL_KEYUP:
                self.pressed_keys.discard(event.key)
            elif event.type == SDL_MOUSEMOTION:
                self._set_aim(event.x, event.y, camera_x, camera_y)
            return None
        if event.type == SDL_KEYDOWN:
            was_pressed = event.key in self.pressed_keys
            self.pressed_keys.add(event.key)
            if event.key == SDLK_SPACE:
                self.jump()
            elif event.key == SDLK_r and self.weapon == WEAPON_GUN:
                self.start_reload()
            elif event.key == SDLK_e and not was_pressed:
                self.toggle_gun_mode()
            elif event.key == SDLK_f and not was_pressed:
                # F: 강 with the sword, 풀 리로드 with the gun.
                return (
                    SPELL_KANG
                    if self.weapon == WEAPON_SWORD
                    else SPELL_FULL_RELOAD
                )
            elif event.key == SDLK_q and not was_pressed:
                # Q: 절 with the sword, 붐 with the gun.
                return (
                    SPELL_JEOL if self.weapon == WEAPON_SWORD else SPELL_BOOM
                )
        elif event.type == SDL_KEYUP:
            self.pressed_keys.discard(event.key)
        elif event.type == SDL_MOUSEMOTION:
            self._set_aim(event.x, event.y, camera_x, camera_y)
        elif event.type == SDL_MOUSEWHEEL and (event.x or event.y):
            self.switch_weapon()
        elif (
            event.type == SDL_MOUSEBUTTONDOWN
            and event.button == SDL_BUTTON_LEFT
        ):
            self._set_aim(event.x, event.y, camera_x, camera_y)
            return self.weapon
        return None

    def jump(self):
        if self.jump_count >= 2:
            return False

        self.jump_count += 1
        self.is_grounded = False
        self.vertical_velocity = JUMP_SPEED
        self.jump_animation_time = 0.0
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

    def activate_full_reload(self):
        """풀 리로드: refill the magazine now and boost gun damage."""
        if (
            self.weapon != WEAPON_GUN
            or self.full_reload_time_remaining > 0
        ):
            return False
        if not self.spend_spirit(SPIRIT_COST):
            return False

        self.ammo = GUN_MAGAZINE_SIZE
        self.is_reloading = False
        self.reload_time_remaining = 0.0
        self.full_reload_time_remaining = FULL_RELOAD_DURATION
        return True

    @property
    def gun_damage(self):
        if self.full_reload_time_remaining > 0:
            return FULL_RELOAD_DAMAGE_MULTIPLIER
        return 1.0

    def start_jeol(
        self,
        mark_position=None,
        world_width=CANVAS_WIDTH,
        world_bottom=FLOOR_HEIGHT,
        world_top=CANVAS_HEIGHT,
        map_regions=None,
    ):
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
                world_bottom + PLAYER_HEIGHT / 2,
            ),
            world_top - PLAYER_HEIGHT / 2,
        )
        if map_regions is not None:
            end_x, end_y = self._clip_dash_to_map(
                start,
                (end_x, end_y),
                map_regions,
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
        self._start_jeol_effect(start, end)
        if self.jeol_mark_hit:
            self.jeol_cooldown_remaining = 0.0
        else:
            self.jeol_cooldown_remaining = JEOL_COOLDOWN_DURATION

        self.vertical_velocity = 0.0
        self.is_grounded = self.y == self.ground_y
        if self.is_grounded:
            self.jump_count = 0
        else:
            self.jump_count = max(1, self.jump_count)
        return self.jeol_attack_segment

    def _clip_dash_to_map(self, start, end, map_regions):
        """Return the farthest point of the dash (centre coordinates) the
        player reaches before leaving the map's rooms.

        Rooms form an irregular shape inside the map's bounding box, so a
        dash aimed at the background used to end outside every room, where
        the player could neither move nor fall.
        """
        start_x, start_y = start
        end_x, end_y = end

        def point(progress):
            return (
                start_x + (end_x - start_x) * progress,
                start_y + (end_y - start_y) * progress,
            )

        def inside(progress):
            x, center_y = point(progress)
            return self._is_inside_map(
                x,
                center_y - PLAYER_HEIGHT / 2,
                map_regions,
            )

        if not inside(0.0):
            return end
        steps = max(
            1,
            ceil(hypot(end_x - start_x, end_y - start_y) / JEOL_PATH_STEP),
        )
        reached = 0.0
        for step in range(1, steps + 1):
            progress = step / steps
            if inside(progress):
                reached = progress
                continue
            blocked = progress
            for _ in range(20):
                middle = (reached + blocked) / 2
                if inside(middle):
                    reached = middle
                else:
                    blocked = middle
            break
        return point(reached)

    def _start_jeol_effect(self, start, end):
        length = hypot(end[0] - start[0], end[1] - start[1])
        if length == 0:
            self.jeol_effect = None
            return
        # Afterimages face the dash; the player's own facing is unchanged.
        if end[0] != start[0]:
            flip = end[0] < start[0]
        else:
            flip = self.facing_direction < 0
        rng = random.Random()
        self.jeol_effect = {
            "start": start,
            "end": end,
            "time": 0.0,
            "flip": flip,
            # (position along the path, sideways offset, length) per line
            "speed_lines": [
                (
                    rng.uniform(0.0, 0.95),
                    rng.uniform(
                        -JEOL_SPEED_LINE_SPREAD,
                        JEOL_SPEED_LINE_SPREAD,
                    ),
                    rng.uniform(0.25, 0.6) * length,
                )
                for _ in range(JEOL_SPEED_LINE_COUNT)
            ],
        }

    def _draw_jeol_effect(self, camera_x, camera_y):
        effect = self.jeol_effect
        (start_x, start_y), (end_x, end_y) = effect["start"], effect["end"]
        delta_x = end_x - start_x
        delta_y = end_y - start_y
        length = hypot(delta_x, delta_y)
        unit_x = delta_x / length
        unit_y = delta_y / length
        normal_x = -unit_y
        normal_y = unit_x
        progress = min(effect["time"] / JEOL_EFFECT_DURATION, 1.0)
        fade = 1.0 - progress
        # Ease-out: the tail races to catch up with the player.
        tail = 1.0 - (1.0 - progress) ** 3

        def point(fraction, offset=0.0):
            return (
                start_x + delta_x * fraction + normal_x * offset - camera_x,
                start_y + delta_y * fraction + normal_y * offset - camera_y,
            )

        for index in range(JEOL_AFTERIMAGE_COUNT):
            fraction = index / JEOL_AFTERIMAGE_COUNT
            if fraction < tail:
                continue
            image_x, image_y = point(fraction)
            strength = 0.15 + 0.5 * (index + 1) / JEOL_AFTERIMAGE_COUNT
            draw_sprite(
                "run.png",
                (index * 2) % 8,
                8,
                112,
                164,
                16,
                20,
                image_x,
                image_y - PLAYER_HEIGHT / 2,
                PLAYER_SPRITE_WIDTH,
                PLAYER_SPRITE_HEIGHT,
                flip_x=effect["flip"],
                pivot_x=56,
                opacity=strength * fade,
                tint=JEOL_AFTERIMAGE_TINT,
            )

        for along, offset, line_length in effect["speed_lines"]:
            line_start = max(along, tail)
            line_end = min(1.0, along + line_length / length)
            if line_start >= line_end:
                continue
            draw_line(
                *point(line_start, offset),
                *point(line_end, offset),
                150,
                215,
                255,
            )

        if tail < 1.0:
            for offset, color in zip(JEOL_STREAK_OFFSETS, JEOL_STREAK_COLORS):
                draw_line(*point(tail, offset), *point(1.0, offset), *color)

        if progress < 0.45:
            burst = progress / 0.45
            for index in range(JEOL_BURST_LINE_COUNT):
                angle = 2 * pi * index / JEOL_BURST_LINE_COUNT
                inner = JEOL_BURST_RADIUS * burst * 0.5
                outer = JEOL_BURST_RADIUS * (0.4 + burst)
                draw_line(
                    end_x + cos(angle) * inner - camera_x,
                    end_y + sin(angle) * inner - camera_y,
                    end_x + cos(angle) * outer - camera_x,
                    end_y + sin(angle) * outer - camera_y,
                    225,
                    245,
                    255,
                )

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
            attack_bottom = self.y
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
            damage=self.gun_damage,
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

    def update(
        self,
        delta_time,
        world_width=CANVAS_WIDTH,
        platforms=None,
        world_top=CANVAS_HEIGHT,
        world_bottom=FLOOR_HEIGHT,
        map_regions=None,
    ):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")

        self._update_combat_timers(delta_time)
        self._update_madness(delta_time)
        self.animation_time += delta_time * ANIMATION_SPEED_MULTIPLIER
        horizontal_direction = (
            0 if self.is_stunned else self._get_horizontal_direction()
        )
        if horizontal_direction:
            self.facing_direction = horizontal_direction
        previous_x = self.x
        self.x += horizontal_direction * PLAYER_MOVE_SPEED * delta_time
        self.x = min(
            max(self.x, PLAYER_WIDTH / 2),
            world_width - PLAYER_WIDTH / 2,
        )
        if map_regions is not None and not self._is_inside_map(
            self.x,
            self.y,
            map_regions,
        ):
            self.x = previous_x

        if self.is_grounded and (
            platforms is None or self._has_platform_support(platforms)
        ):
            return
        if self.is_grounded:
            # Walked off a ledge: show the falling half of the jump.
            self.is_grounded = False
            self.vertical_velocity = 0.0
            self.jump_animation_time = JUMP_ANIMATION_DURATION / 2
        if delta_time == 0:
            return

        self.jump_animation_time += delta_time * ANIMATION_SPEED_MULTIPLIER
        previous_y = self.y
        next_y = (
            self.y
            + self.vertical_velocity * delta_time
            - 0.5 * GRAVITY * delta_time**2
        )
        next_vertical_velocity = (
            self.vertical_velocity - GRAVITY * delta_time
        )

        landing_platform = None
        if platforms is not None and next_vertical_velocity < 0:
            landing_platforms = [
                platform
                for platform in platforms
                if previous_y >= platform[2] >= next_y
                and platform[0] < self.x + PLAYER_WIDTH / 2
                and platform[1] > self.x - PLAYER_WIDTH / 2
            ]
            if landing_platforms:
                landing_platform = max(
                    landing_platforms,
                    key=lambda platform: platform[2],
                )

        if landing_platform is not None:
            self._land_on(landing_platform[2])
            return

        if (
            platforms is None
            and next_y <= FLOOR_HEIGHT
            and next_vertical_velocity < 0
        ):
            self._land_on(FLOOR_HEIGHT)
            return

        if (
            platforms is not None
            and next_y <= world_bottom
            and (
                map_regions is None
                or self._is_inside_map(self.x, world_bottom, map_regions)
            )
        ):
            self._land_on(world_bottom)
            return

        if next_y >= world_top - PLAYER_HEIGHT:
            self.y = world_top - PLAYER_HEIGHT
            self.vertical_velocity = 0.0
            return

        if map_regions is not None and not self._is_inside_map(
            self.x,
            next_y,
            map_regions,
        ):
            lower_progress = 0.0
            upper_progress = 1.0
            for _ in range(30):
                progress = (lower_progress + upper_progress) / 2
                candidate_y = self.y + (next_y - self.y) * progress
                if self._is_inside_map(self.x, candidate_y, map_regions):
                    lower_progress = progress
                else:
                    upper_progress = progress
            self.y += (next_y - self.y) * lower_progress
            if next_vertical_velocity < 0:
                self._land_on(self.y)
            else:
                self.vertical_velocity = 0.0
            return

        self.y = next_y
        self.vertical_velocity = next_vertical_velocity

    @staticmethod
    def _is_inside_map(x, y, map_regions):
        return any(
            left <= x <= right and bottom <= y <= top
            for left, right, bottom, top in map_regions
        )

    def _has_platform_support(self, platforms):
        return any(
            abs(platform[2] - self.y) < 1e-6
            and platform[0] < self.x + PLAYER_WIDTH / 2
            and platform[1] > self.x - PLAYER_WIDTH / 2
            for platform in platforms
        )

    def _land_on(self, platform_y):
        self.y = platform_y
        self.ground_y = platform_y
        self.vertical_velocity = 0.0
        self.jump_count = 0
        self.is_grounded = True
        self.air_attack_used = False

    def draw(self, camera_x=0, camera_y=0):
        if self.jeol_effect is not None:
            self._draw_jeol_effect(camera_x, camera_y)
        screen_x = self.x - camera_x
        hurt_style = self._hurt_style()
        is_attacking = (
            self.weapon == WEAPON_SWORD
            and self.sword_attack_time_remaining > 0
        )
        if is_attacking:
            frame_progress = (
                SWORD_ATTACK_DURATION - self.sword_attack_time_remaining
            ) / SWORD_ATTACK_DURATION
            if self.is_grounded:
                first_frame, last_frame = GROUND_ATTACK_SPRITE_FRAMES[
                    self.combo_index - 1
                ]
                frame_count = last_frame - first_frame + 1
                frame = first_frame + min(
                    int(frame_progress * frame_count),
                    frame_count - 1,
                )
            else:
                frame = min(int(frame_progress * 8), 7) + 8
            draw_sprite(
                "attack_1.png",
                frame,
                8,
                427,
                383,
                16,
                30,
                screen_x,
                self.y - camera_y,
                ATTACK_SPRITE_WIDTH,
                ATTACK_SPRITE_HEIGHT,
                flip_x=self.facing_direction < 0,
                **hurt_style,
                pivot_x=80,
            )
        elif not self.is_grounded:
            frame = min(
                int(
                    self.jump_animation_time
                    / JUMP_ANIMATION_DURATION
                    * JUMP_SPRITE_FRAME_COUNT
                ),
                JUMP_SPRITE_FRAME_COUNT - 1,
            )
            draw_sprite(
                "jump.png",
                frame,
                8,
                105,
                202,
                16,
                20,
                screen_x,
                self.y - camera_y,
                PLAYER_SPRITE_WIDTH,
                PLAYER_SPRITE_HEIGHT,
                flip_x=self.facing_direction < 0,
                **hurt_style,
                pivot_x=52.5,
            )
        elif self._get_horizontal_direction():
            frame = int(self.animation_time / 0.08) % 8
            draw_sprite(
                "run.png",
                frame,
                8,
                112,
                164,
                16,
                20,
                screen_x,
                self.y - camera_y,
                PLAYER_SPRITE_WIDTH,
                PLAYER_SPRITE_HEIGHT,
                flip_x=self.facing_direction < 0,
                **hurt_style,
                pivot_x=56,
            )
        else:
            frame = int(self.animation_time / 0.1) % 14
            draw_sprite(
                "idle.png",
                frame,
                8,
                84,
                170,
                16,
                20,
                screen_x,
                self.y - camera_y,
                IDLE_SPRITE_WIDTH,
                IDLE_SPRITE_HEIGHT,
                flip_x=self.facing_direction < 0,
                **hurt_style,
                pivot_x=42,
            )


    def _hurt_style(self):
        """Hit flash right after damage, then blinking until i-frames end."""
        if self.invulnerability_time_remaining <= 0 or self.health <= 0:
            return {}
        since_hit = (
            PLAYER_INVULNERABILITY_DURATION
            - self.invulnerability_time_remaining
        )
        if since_hit < HIT_FLASH_DURATION:
            return {"flash": 1 - since_hit / HIT_FLASH_DURATION}
        if int(since_hit / PLAYER_BLINK_INTERVAL) % 2:
            return {"opacity": PLAYER_BLINK_OPACITY}
        return {}

    def set_camera_x(self, camera_x):
        self.camera_x = camera_x
        self._set_aim(
            self.mouse_x,
            self.mouse_y,
            self.camera_x,
            self.camera_y,
        )

    def set_camera_y(self, camera_y):
        self.camera_y = camera_y
        self._set_aim(
            self.mouse_x,
            self.mouse_y,
            self.camera_x,
            self.camera_y,
        )

    def _set_aim(self, x, y, camera_x=0, camera_y=0):
        if x is None or y is None:
            return
        self.mouse_x = x
        self.mouse_y = y
        # Screen pixels -> world units (the world is drawn at WORLD_ZOOM).
        self.aim_x = x / WORLD_ZOOM + camera_x
        self.aim_y = (CANVAS_HEIGHT - y) / WORLD_ZOOM + camera_y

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
        self.full_reload_time_remaining = max(
            0.0,
            self.full_reload_time_remaining - delta_time,
        )
        self.jeol_trail_time_remaining = max(
            0.0,
            self.jeol_trail_time_remaining - delta_time,
        )
        self.invulnerability_time_remaining = max(
            0.0,
            self.invulnerability_time_remaining - delta_time,
        )
        self.stun_time_remaining = max(
            0.0,
            self.stun_time_remaining - delta_time,
        )
        if self.jeol_trail_time_remaining == 0:
            self.jeol_attack_segment = None
        if self.jeol_effect is not None:
            self.jeol_effect["time"] += delta_time
            if self.jeol_effect["time"] >= JEOL_EFFECT_DURATION:
                self.jeol_effect = None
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
