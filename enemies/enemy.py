from math import atan2, hypot

from core.combat import rectangles_overlap
from pico2d import draw_rectangle
from core.sprites import (
    ANIMATION_SPEED_MULTIPLIER,
    CHARACTER_SCALE,
    HIT_FLASH_DURATION,
    draw_sprite,
    draw_sprite_region,
)


ENEMY_RANGED = "ranged"
ENEMY_MELEE = "melee"
ENEMY_WIDTH = 36 * CHARACTER_SCALE
ENEMY_HEIGHT = 50 * CHARACTER_SCALE
ENEMY_HEALTH = 3
ENEMY_SPRITE_WIDTH = 265 * CHARACTER_SCALE
ENEMY_SPRITE_HEIGHT = 99 * CHARACTER_SCALE
ENEMY_MOVE_SPEED = 150.0
ENEMY_ATTACK_RANGE = 58 * CHARACTER_SCALE
ENEMY_WINDUP_DURATION = 0.65
ENEMY_MELEE_COOLDOWN = 1.1
ENEMY_RANGED_COOLDOWN = 1.8
ENEMY_MELEE_DAMAGE = 15
ENEMY_MISSILE_DAMAGE = 10
ENEMY_STUN_DURATION = 1.2
ENEMY_MISSILE_SPEED = 300.0
ENEMY_MISSILE_SIZE = 12 * CHARACTER_SCALE
# missile.png frames are not on an even grid: each (left, right) is the real
# horizontal extent of one flying frame in the top row, nose on the right.
# Slicing at fixed 310px steps pulled the next frame's flame in front of the
# nose, so every frame is cut out with its own bounds instead.
ENEMY_MISSILE_FRAMES = (
    (89, 225),
    (305, 482),
    (553, 757),
    (829, 1053),
    (1125, 1392),
    (1465, 1753),
    (1826, 2115),
)
ENEMY_MISSILE_FRAME_COUNT = len(ENEMY_MISSILE_FRAMES)
ENEMY_MISSILE_SOURCE_TOP = 186
ENEMY_MISSILE_SOURCE_HEIGHT = 64
# Source pixels behind the nose that sit on the missile's hit position.
ENEMY_MISSILE_NOSE_OFFSET = 30
ENEMY_MISSILE_DRAW_SCALE = 120 / 310 * CHARACTER_SCALE


class EnemyMissile:
    def __init__(self, x, y, target_x, target_y, source_enemy):
        direction_x = target_x - x
        direction_y = target_y - y
        distance = hypot(direction_x, direction_y)
        if distance == 0:
            direction_x = 1
            distance = 1

        self.x = x
        self.y = y
        self.previous_x = x
        self.previous_y = y
        self.source_enemy = source_enemy
        self.is_reflected = False
        self.velocity_x = direction_x * ENEMY_MISSILE_SPEED / distance
        self.velocity_y = direction_y * ENEMY_MISSILE_SPEED / distance
        self.animation_time = 0.0

    @property
    def bounds(self):
        half_size = ENEMY_MISSILE_SIZE / 2
        return (
            self.x - half_size,
            self.y - half_size,
            self.x + half_size,
            self.y + half_size,
        )

    def update(self, delta_time):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")
        self.previous_x = self.x
        self.previous_y = self.y
        self.x += self.velocity_x * delta_time
        self.y += self.velocity_y * delta_time
        self.animation_time += delta_time

    def reflect(self):
        self.is_reflected = True
        self.velocity_x = -self.velocity_x
        self.velocity_y = -self.velocity_y
        self.previous_x = self.x
        self.previous_y = self.y

    def is_outside(self, world_width, world_height, world_bottom=0):
        half_size = ENEMY_MISSILE_SIZE / 2
        return (
            self.x + half_size < 0
            or self.x - half_size > world_width
            or self.y + half_size < world_bottom
            or self.y - half_size > world_height
        )

    def is_outside_regions(self, map_regions):
        """True when the missile has left every walkable map region,
        i.e. it has flown into a wall."""
        return not any(
            left <= self.x <= right and bottom <= self.y <= top
            for left, right, bottom, top in map_regions
        )

    def draw(self, camera_x=0, camera_y=0):
        frame = int(self.animation_time * 11) % ENEMY_MISSILE_FRAME_COUNT
        left, right = ENEMY_MISSILE_FRAMES[frame]
        width = right - left + 1
        draw_sprite_region(
            "missile.png",
            left,
            ENEMY_MISSILE_SOURCE_TOP,
            width,
            ENEMY_MISSILE_SOURCE_HEIGHT,
            width - ENEMY_MISSILE_NOSE_OFFSET,
            self.x - camera_x,
            self.y - camera_y,
            ENEMY_MISSILE_DRAW_SCALE,
            angle=atan2(self.velocity_y, self.velocity_x),
        )


class Enemy:
    def __init__(self, x, floor_y, enemy_type):
        if enemy_type not in (ENEMY_RANGED, ENEMY_MELEE):
            raise ValueError("enemy_type must be ranged or melee")

        self.x = x
        self.y = floor_y
        self.enemy_type = enemy_type
        self.health = ENEMY_HEALTH
        self.max_health = ENEMY_HEALTH
        self.is_alive = True
        self.facing_direction = -1
        self.attack_windup_remaining = 0.0
        self.attack_cooldown_remaining = 0.35
        self.attack_bounds = None
        self.attack_active_time_remaining = 0.0
        self.dot_damage_per_second = 0.0
        self.dot_time_remaining = 0.0
        self.stun_time_remaining = 0.0
        self.has_hit_player = False
        self.animation_time = 0.0
        self.hit_flash_time = 0.0
        # (left, right) of the platform the enemy stands on, so walking
        # enemies stop at the edge instead of stepping into the air.
        self.walk_range = None

    @property
    def bounds(self):
        return (
            self.x - ENEMY_WIDTH / 2,
            self.y,
            self.x + ENEMY_WIDTH / 2,
            self.y + ENEMY_HEIGHT,
        )

    @property
    def is_telegraphing(self):
        return self.attack_windup_remaining > 0

    @property
    def is_stunned(self):
        return self.stun_time_remaining > 0

    def try_parry(self):
        if (
            not self.is_alive
            or self.enemy_type != ENEMY_MELEE
            or self.attack_active_time_remaining <= 0
        ):
            return False

        self.attack_active_time_remaining = 0.0
        self.attack_bounds = None
        self.stun_time_remaining = ENEMY_STUN_DURATION
        return True

    def take_damage(self, damage):
        if damage <= 0:
            raise ValueError("damage must be positive")
        if not self.is_alive:
            return False

        self.health = max(0, self.health - damage)
        self.is_alive = self.health > 0
        self.hit_flash_time = HIT_FLASH_DURATION
        return not self.is_alive

    def apply_damage_over_time(self, damage_per_second, duration):
        if damage_per_second <= 0 or duration <= 0:
            raise ValueError("damage and duration must be positive")
        if not self.is_alive:
            return False

        self.dot_damage_per_second = damage_per_second
        self.dot_time_remaining = duration
        return True

    def update_damage_over_time(self, delta_time):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")
        if not self.is_alive or self.dot_time_remaining <= 0:
            return False

        elapsed = min(delta_time, self.dot_time_remaining)
        if elapsed <= 0:
            return False

        # Damage over time ticks every frame; it must not retrigger the flash.
        flash_time = self.hit_flash_time
        enemy_defeated = self.take_damage(
            self.dot_damage_per_second * elapsed
        )
        self.hit_flash_time = flash_time
        self.dot_time_remaining = max(0.0, self.dot_time_remaining - elapsed)
        if enemy_defeated or self.dot_time_remaining == 0:
            self.dot_damage_per_second = 0.0
        return enemy_defeated

    def update(self, delta_time, player_x, player_bounds, world_width):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")
        if not self.is_alive:
            return None, False

        self.animation_time += delta_time * ANIMATION_SPEED_MULTIPLIER
        self.attack_cooldown_remaining = max(
            0.0,
            self.attack_cooldown_remaining - delta_time,
        )
        if self.is_stunned:
            self.stun_time_remaining = max(
                0.0,
                self.stun_time_remaining - delta_time,
            )
            return None, False

        if self.attack_active_time_remaining > 0:
            did_hit = (
                not self.has_hit_player
                and self.attack_bounds is not None
                and rectangles_overlap(self.attack_bounds, player_bounds)
            )
            if did_hit:
                self.has_hit_player = True
            self.attack_active_time_remaining = max(
                0.0,
                self.attack_active_time_remaining - delta_time,
            )
            if self.attack_active_time_remaining == 0:
                self.attack_bounds = None
            return None, did_hit

        if self.is_telegraphing:
            self.attack_windup_remaining = max(
                0.0,
                self.attack_windup_remaining - delta_time,
            )
            if self.attack_windup_remaining > 0:
                return None, False
            return self._finish_attack(player_x, player_bounds)

        direction_x = player_x - self.x
        if direction_x:
            self.facing_direction = 1 if direction_x > 0 else -1

        distance_x = abs(direction_x)
        if self.enemy_type == ENEMY_MELEE and distance_x > ENEMY_ATTACK_RANGE:
            self.x += (
                self.facing_direction
                * ENEMY_MOVE_SPEED
                * delta_time
            )
            self.x = min(
                max(self.x, ENEMY_WIDTH / 2),
                world_width - ENEMY_WIDTH / 2,
            )
            if self.walk_range is not None:
                walk_left, walk_right = self.walk_range
                self.x = min(max(self.x, walk_left), walk_right)
            distance_x = abs(player_x - self.x)

        can_attack = (
            self.enemy_type == ENEMY_RANGED
            or distance_x <= ENEMY_ATTACK_RANGE
        )
        if can_attack and self.attack_cooldown_remaining == 0:
            self.attack_windup_remaining = ENEMY_WINDUP_DURATION
            if self.enemy_type == ENEMY_MELEE:
                self.attack_bounds = self._get_melee_attack_bounds()
        return None, False

    def _finish_attack(self, player_x, player_bounds):
        if self.enemy_type == ENEMY_RANGED:
            missile = EnemyMissile(
                self.x,
                self.y + ENEMY_HEIGHT / 2,
                player_x,
                (player_bounds[1] + player_bounds[3]) / 2,
                self,
            )
            self.attack_cooldown_remaining = ENEMY_RANGED_COOLDOWN
            return missile, False

        self.attack_active_time_remaining = 0.12
        self.has_hit_player = False
        self.attack_cooldown_remaining = ENEMY_MELEE_COOLDOWN
        return None, False

    def _get_melee_attack_bounds(self):
        left, bottom, right, top = self.bounds
        if self.facing_direction > 0:
            return left, bottom, right + ENEMY_ATTACK_RANGE, top
        return left - ENEMY_ATTACK_RANGE, bottom, right, top

    def draw(self, camera_x=0, camera_y=0):
        if not self.is_alive:
            return

        left, bottom, _, top = self.bounds
        bottom -= camera_y
        top -= camera_y
        frame = (
            0
            if self.is_telegraphing or self.is_stunned
            else int(self.animation_time / 0.12) % 4
        )
        draw_sprite(
            "enemy_1.png",
            frame,
            8,
            530,
            240,
            18,
            25,
            self.x - camera_x,
            bottom,
            ENEMY_SPRITE_WIDTH,
            ENEMY_SPRITE_HEIGHT,
            flip_x=self.facing_direction < 0,
            pivot_x=100,
            flash=self.hit_flash_time / HIT_FLASH_DURATION,
        )
        if self.attack_active_time_remaining > 0 and self.attack_bounds:
            (
                attack_left,
                attack_bottom,
                attack_right,
                attack_top,
            ) = self.attack_bounds
            draw_rectangle(
                attack_left - camera_x,
                attack_bottom - camera_y,
                attack_right - camera_x,
                attack_top - camera_y,
                246,
                119,
                68,
            )

        health_width = ENEMY_WIDTH * self.health / self.max_health
        draw_rectangle(
            left - camera_x,
            top + 6,
            left - camera_x + health_width,
            top + 11,
            226,
            213,
            111,
            filled=True,
        )
