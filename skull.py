"""Skull boss fight (창귀 보스전 1: 스컬).

Phase 1 - poison and virus:
  * poison floor: a green strip along the floor, can not be parried
  * virus bomb: purple bomb thrown in an arc, circular blast on landing;
    a sword hit (or a gun shot) parries it back into the boss
  * suicide bombers: walk to the player and burst into poison fog unless
    they are killed quickly (killing them refills 창귀)
Phase 2 (half health, after a transformation) - prosthetic ranged combat:
  * poison floor is wider, two charged bombs are thrown at once and faster
  * energy bolt, drill dash (heavy damage) and brain drones (refill 창귀
    when destroyed); bombers keep coming
"""

from math import atan2, ceil, hypot
import random

from pico2d import draw_rectangle

import map_structure
from combat import circle_overlaps_rectangle, rectangles_overlap
from combat import segment_intersects_rectangle
from skull_sprite_data import SKULL_SPRITES
from sprites import (
    CHARACTER_SCALE,
    HIT_FLASH_DURATION,
    draw_sprite,
    draw_translucent_rectangle,
    get_image,
)

# --------------------------------------------------------------------------
# Arena: skull_map.png, measured in image pixels like the sewer maps.
# --------------------------------------------------------------------------
# 0.7 keeps every platform within one jump of the one below it.
ARENA_SCALE = 0.7
ARENA_IMAGE = "skull/skull_map.png"
ARENA_IMAGE_WIDTH = 2172
ARENA_IMAGE_HEIGHT = 724
ARENA_WIDTH = ARENA_IMAGE_WIDTH * ARENA_SCALE
ARENA_HEIGHT = ARENA_IMAGE_HEIGHT * ARENA_SCALE
ARENA_BOTTOM = 0.0
ARENA_TOP = ARENA_BOTTOM + ARENA_HEIGHT
# Inner faces of the walls and ceiling, and the walkway surface.
ARENA_IMAGE_LEFT_WALL = 29
ARENA_IMAGE_RIGHT_WALL = 2145
ARENA_IMAGE_CEILING = 22
ARENA_IMAGE_FLOOR = 597


def _arena_y(image_y):
    return ARENA_BOTTOM + (ARENA_IMAGE_HEIGHT - image_y) * ARENA_SCALE


ARENA_PLATFORMS = tuple(
    (left * ARENA_SCALE, right * ARENA_SCALE, _arena_y(surface_y))
    for left, right, surface_y in (
        (71, 177, 191),  # top left
        (2005, 2101, 180),  # top right
        (670, 901, 300),
        (1286, 1517, 300),
        (275, 404, 325),
        (1778, 1917, 325),
        (30, 153, 346),  # left wall ledge
        (457, 670, 408),
        (928, 1260, 408),  # in front of the tank
        (1517, 1725, 408),
        (ARENA_IMAGE_LEFT_WALL, ARENA_IMAGE_RIGHT_WALL, ARENA_IMAGE_FLOOR),
    )
)
ARENA_FLOOR_Y = ARENA_PLATFORMS[-1][2]
ARENA_REGIONS = (
    (
        ARENA_IMAGE_LEFT_WALL * ARENA_SCALE,
        ARENA_IMAGE_RIGHT_WALL * ARENA_SCALE,
        ARENA_FLOOR_Y,
        _arena_y(ARENA_IMAGE_CEILING),
    ),
)
ARENA_PLAYER_START_X = 140.0
ARENA_BOSS_START_X = ARENA_WIDTH * 0.72

# --------------------------------------------------------------------------
# Boss tuning
# --------------------------------------------------------------------------
BOSS_MAX_HEALTH = 60.0
BOSS_PHASE_TWO_RATIO = 0.5
# The boss is drawn about 1.5x the player's height. The player's idle
# sprite is ~117 px tall at CHARACTER_SCALE 1; the boss's visible body is
# ~291 px of its 301 px frames.
BOSS_SIZE_TO_PLAYER = 1.5
BOSS_SCALE = BOSS_SIZE_TO_PLAYER * 117 * CHARACTER_SCALE / 291
# Hitbox and hand offsets were tuned for a scale of 0.6.
_BOSS_SIZE = BOSS_SCALE / 0.6
BOSS_WIDTH = 70 * _BOSS_SIZE
BOSS_HEIGHT = 170 * _BOSS_SIZE
BOSS_WALK_SPEED = 110.0
BOSS_PREFERRED_DISTANCE = 380.0
BOSS_INTRO_DURATION = 1.5
BOSS_IDLE_DURATION = (1.1, 0.7)  # per phase
BOSS_HAND_OFFSET = (70.0 * _BOSS_SIZE, 110.0 * _BOSS_SIZE)
BOSS_SUMMON_COOLDOWN = 7.0
BOSS_MAX_BOMBERS = 4
BOSS_MAX_DRONES = 2

PHASE_ONE = 1
PHASE_TWO = 2

ACTION_POISON = "poison"
ACTION_BOMB = "bomb"
ACTION_SUMMON = "summon"
ACTION_SHOOT = "shoot"
ACTION_DRILL = "drill"
ACTION_DRONE = "drone"
ACTION_TRANSFORM = "transform"

# action -> (phase 1 animation, phase 2 animation, frame time, trigger frame)
BOSS_ACTIONS = {
    ACTION_POISON: ("boss_poison", "boss_poison2", 0.09, 4),
    ACTION_BOMB: ("boss_throw", "boss_throw2", 0.07, 9),
    ACTION_SUMMON: ("boss_summon", "boss_summon", 0.08, 10),
    ACTION_SHOOT: ("boss_shoot", "boss_shoot", 0.08, 4),
    ACTION_DRONE: ("boss_drone_summon", "boss_drone_summon", 0.1, 7),
    ACTION_TRANSFORM: ("boss_transform", "boss_transform", 0.12, None),
}
PHASE_TWO_BOMB_TRIGGER_FRAME = 6
PHASE_TWO_BOMB_FRAME_TIME = 0.08
PHASE_ONE_PATTERNS = (ACTION_POISON, ACTION_BOMB)
PHASE_TWO_PATTERNS = (
    ACTION_POISON,
    ACTION_BOMB,
    ACTION_SHOOT,
    ACTION_DRILL,
    ACTION_DRONE,
)

# Drill dash
DRILL_WINDUP = 0.6
DRILL_SPEED = 950.0
DRILL_DISTANCE = 760.0
DRILL_RECOVER = 0.45
DRILL_DAMAGE = 28
DRILL_HIT_WIDTH = 120 * _BOSS_SIZE

# Poison floor (green, not parryable)
POISON_LENGTH = (520.0, 900.0)
POISON_GROW_DURATION = 0.45
POISON_DURATION = 2.8
POISON_FADE_DURATION = 0.4
POISON_HEIGHT = 34.0
POISON_DAMAGE = 8
POISON_TEXTURE_SCALE = 0.75
POISON_TILE_OVERLAP = 1.7

# Virus bomb (purple, parryable)
BOMB_RADIUS = 22.0
BOMB_FLIGHT_TIME = (0.95, 0.65)
BOMB_GRAVITY = 1400.0
BOMB_BLAST_RADIUS = (95.0, 85.0)
BOMB_DAMAGE = 15
BOMB_REFLECT_SPEED = 780.0
BOMB_REFLECT_DAMAGE = 5.0
BOMB_SCALE = 0.3
BOMB_SPREAD = 150.0
EXPLOSION_FRAME_TIME = 0.055

# Energy bolt (phase 2)
BOLT_SPEED = 540.0
BOLT_DAMAGE = 10
BOLT_RADIUS = 12.0
BOLT_SCALE = 0.9

# Suicide bomber
BOMBER_HEALTH = 2.0
BOMBER_WIDTH = 34
BOMBER_HEIGHT = 56
BOMBER_SPEED = 120.0
BOMBER_TRIGGER_RANGE = 55.0
BOMBER_LIFETIME = 5.5
BOMBER_FUSE_DURATION = 0.6
BOMBER_SCALE = 0.55
BOMBER_SPAWN_OFFSETS = (70.0, 125.0)

# Poison fog left behind by a bomber that blew up
FOG_RADIUS = 80.0
FOG_DURATION = 3.0
FOG_DAMAGE = 6
FOG_SCALE = 1.3

# Brain drone (phase 2)
DRONE_HEALTH = 2.0
DRONE_WIDTH = 56
DRONE_HEIGHT = 40
DRONE_SPEED = 150.0
DRONE_HOVER_HEIGHT = 170.0
DRONE_SIDE_DISTANCE = 190.0
DRONE_FIRE_INTERVAL = 2.6
DRONE_BOLT_DAMAGE = 6
DRONE_SPIRIT_REWARD = 2
DRONE_SCALE = 0.62
DRONE_SPAWN_OFFSET = (85.0, 150.0)


def _draw(name, frame, x, bottom, scale, flip=False, angle=0.0, flash=0.0):
    filename, count, width, height, pivot = SKULL_SPRITES[name]
    frame = min(max(int(frame), 0), count - 1)
    draw_sprite(
        filename,
        frame,
        count,
        width,
        height,
        0,
        0,
        x,
        bottom,
        width * scale,
        height * scale,
        flip_x=flip,
        pivot_x=pivot,
        angle=angle,
        flash=flash,
    )


def _draw_centered(name, frame, x, y, scale, flip=False, angle=0.0,
                   flash=0.0):
    height = SKULL_SPRITES[name][3]
    _draw(name, frame, x, y - height * scale / 2, scale, flip, angle, flash)


def frame_count(name):
    return SKULL_SPRITES[name][1]


def draw_arena(camera_x=0, camera_y=0):
    image = get_image(ARENA_IMAGE)
    image.draw(
        ARENA_WIDTH / 2 - camera_x,
        ARENA_BOTTOM + ARENA_HEIGHT / 2 - camera_y,
        ARENA_WIDTH,
        ARENA_HEIGHT,
    )


class _Damageable:
    """Health and Kang damage-over-time, matching enemy.Enemy."""

    is_battle_entity = True
    spirit_reward = 1

    def __init__(self, health):
        self.health = health
        self.max_health = health
        self.is_alive = True
        self.dot_damage_per_second = 0.0
        self.dot_time_remaining = 0.0
        self.hit_flash_time = 0.0

    @property
    def hit_flash(self):
        return self.hit_flash_time / HIT_FLASH_DURATION

    def try_parry(self):
        return False

    def can_take_damage(self):
        return self.is_alive

    def take_damage(self, damage):
        if damage <= 0:
            raise ValueError("damage must be positive")
        if not self.can_take_damage():
            return False
        self.health = max(0.0, self.health - damage)
        self.hit_flash_time = HIT_FLASH_DURATION
        if self.health == 0:
            self.is_alive = False
            self.on_defeated()
        return not self.is_alive

    def on_defeated(self):
        pass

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
        defeated = False
        if self.can_take_damage():
            # Ticks every frame; it must not retrigger the hit flash.
            flash_time = self.hit_flash_time
            defeated = self.take_damage(self.dot_damage_per_second * elapsed)
            self.hit_flash_time = flash_time
        self.dot_time_remaining = max(0.0, self.dot_time_remaining - elapsed)
        if defeated or self.dot_time_remaining == 0:
            self.dot_damage_per_second = 0.0
        return defeated

    def update(self, *args, **kwargs):
        # Battle entities are driven by SkullBattle, not the enemy loop.
        return None, False


# --------------------------------------------------------------------------
# Hazards and projectiles
# --------------------------------------------------------------------------
class PoisonFloor:
    """Green poison strip spreading along the floor. Not parryable."""

    def __init__(self, origin_x, floor_y, direction, length):
        self.origin_x = origin_x
        self.floor_y = floor_y
        self.direction = 1 if direction >= 0 else -1
        self.length = length
        self.time = 0.0
        self.is_active = True

    @property
    def lifetime(self):
        return POISON_GROW_DURATION + POISON_DURATION + POISON_FADE_DURATION

    @property
    def current_length(self):
        return self.length * min(1.0, self.time / POISON_GROW_DURATION)

    @property
    def bounds(self):
        end_x = self.origin_x + self.direction * self.current_length
        return (
            max(0.0, min(self.origin_x, end_x)),
            self.floor_y,
            min(ARENA_WIDTH, max(self.origin_x, end_x)),
            self.floor_y + POISON_HEIGHT,
        )

    def update(self, delta_time):
        self.time += delta_time
        if self.time >= self.lifetime:
            self.is_active = False

    def hits(self, player_bounds):
        fading = self.time > POISON_GROW_DURATION + POISON_DURATION
        return (
            self.is_active
            and not fading
            and rectangles_overlap(self.bounds, player_bounds)
        )

    def draw(self, camera_x, camera_y):
        left, bottom, right, _ = self.bounds
        length = right - left
        if length <= 1:
            return
        _, _, texture_width, _, _ = SKULL_SPRITES["poison_floor"]
        tile_width = texture_width * POISON_TEXTURE_SCALE * 0.6
        tiles = max(1, ceil(length / tile_width))
        drawn_width = length / tiles
        frame = int(self.time / 0.15) % 2
        height = SKULL_SPRITES["poison_floor"][3] * POISON_TEXTURE_SCALE
        filename, count, width, cell_height, _ = SKULL_SPRITES["poison_floor"]
        for index in range(tiles):
            draw_sprite(
                filename,
                (frame + index) % count,
                count,
                width,
                cell_height,
                0,
                0,
                left + drawn_width * (index + 0.5) - camera_x,
                bottom - 10 - camera_y,
                drawn_width * POISON_TILE_OVERLAP,
                height,
            )


class PoisonFog:
    """Green cloud left by a bomber that exploded."""

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.time = 0.0
        self.is_active = True

    def update(self, delta_time):
        self.time += delta_time
        if self.time >= FOG_DURATION:
            self.is_active = False

    def hits(self, player_bounds):
        return self.is_active and circle_overlaps_rectangle(
            (self.x, self.y + FOG_RADIUS * 0.4, FOG_RADIUS),
            player_bounds,
        )

    def draw(self, camera_x, camera_y):
        count = frame_count("bomber_explode")
        progress = self.time / FOG_DURATION
        frame = (
            int(self.time / 0.1)
            if self.time < 0.3
            else 3 + int((progress - 0.1) / 0.9 * (count - 3))
        )
        _draw("bomber_explode", frame, self.x - camera_x,
              self.y - 8 - camera_y, FOG_SCALE)


class VirusBomb:
    """Purple bomb thrown in an arc. Parryable: it flies back at the boss."""

    def __init__(self, x, y, target_x, target_y, flight_time, charged=False):
        self.x = x
        self.y = y
        self.previous_x = x
        self.previous_y = y
        self.velocity_x = (target_x - x) / flight_time
        self.velocity_y = (
            (target_y - y) + 0.5 * BOMB_GRAVITY * flight_time**2
        ) / flight_time
        self.charged = charged
        self.is_reflected = False
        self.is_active = True
        self.time = 0.0

    @property
    def blast_radius(self):
        return BOMB_BLAST_RADIUS[1 if self.charged else 0]

    @property
    def bounds(self):
        return (
            self.x - BOMB_RADIUS,
            self.y - BOMB_RADIUS,
            self.x + BOMB_RADIUS,
            self.y + BOMB_RADIUS,
        )

    def reflect(self, boss):
        if self.is_reflected or not self.is_active:
            return False
        self.is_reflected = True
        target_x, target_y = boss.center
        distance = hypot(target_x - self.x, target_y - self.y) or 1.0
        self.velocity_x = (target_x - self.x) / distance * BOMB_REFLECT_SPEED
        self.velocity_y = (target_y - self.y) / distance * BOMB_REFLECT_SPEED
        return True

    def update(self, delta_time):
        self.time += delta_time
        self.previous_x = self.x
        self.previous_y = self.y
        if not self.is_reflected:
            self.velocity_y -= BOMB_GRAVITY * delta_time
        self.x += self.velocity_x * delta_time
        self.y += self.velocity_y * delta_time

    def has_landed(self, platforms):
        if self.is_reflected or self.velocity_y > 0:
            return False
        for left, right, surface_y in platforms:
            if (
                left <= self.x <= right
                and self.previous_y >= surface_y >= self.y - BOMB_RADIUS
            ):
                self.y = surface_y + BOMB_RADIUS
                return True
        return self.y <= ARENA_BOTTOM

    def is_outside(self):
        return not (
            -100 <= self.x <= ARENA_WIDTH + 100
            and ARENA_BOTTOM - 100 <= self.y <= ARENA_TOP + 400
        )

    def draw(self, camera_x, camera_y):
        name = "virus_bomb_charged" if self.charged else "virus_bomb"
        frame = int(self.time / 0.06) % frame_count(name)
        _draw_centered(name, frame, self.x - camera_x, self.y - camera_y,
                       BOMB_SCALE)


class Bolt:
    """Straight energy shot (boss phase 2 and drones). Not parryable."""

    def __init__(self, x, y, target_x, target_y, damage, scale=BOLT_SCALE):
        distance = hypot(target_x - x, target_y - y) or 1.0
        self.x = x
        self.y = y
        self.velocity_x = (target_x - x) / distance * BOLT_SPEED
        self.velocity_y = (target_y - y) / distance * BOLT_SPEED
        self.damage = damage
        self.scale = scale
        self.is_active = True

    def update(self, delta_time):
        self.x += self.velocity_x * delta_time
        self.y += self.velocity_y * delta_time
        if not (
            0 <= self.x <= ARENA_WIDTH and ARENA_BOTTOM <= self.y <= ARENA_TOP
        ):
            self.is_active = False

    def hits(self, player_bounds):
        return self.is_active and circle_overlaps_rectangle(
            (self.x, self.y, BOLT_RADIUS * self.scale / BOLT_SCALE),
            player_bounds,
        )

    def draw(self, camera_x, camera_y):
        _draw_centered(
            "boss_bolt",
            0,
            self.x - camera_x,
            self.y - camera_y,
            self.scale,
            angle=atan2(self.velocity_y, self.velocity_x),
        )


class Effect:
    """One-shot animation (explosions, parry flashes, drone wrecks)."""

    def __init__(self, name, x, y, scale, frame_time, centered=True):
        self.name = name
        self.x = x
        self.y = y
        self.scale = scale
        self.frame_time = frame_time
        self.centered = centered
        self.time = 0.0
        self.is_active = True

    def update(self, delta_time):
        self.time += delta_time
        if self.time >= self.frame_time * frame_count(self.name):
            self.is_active = False

    def draw(self, camera_x, camera_y):
        frame = int(self.time / self.frame_time)
        if self.centered:
            _draw_centered(self.name, frame, self.x - camera_x,
                           self.y - camera_y, self.scale)
        else:
            _draw(self.name, frame, self.x - camera_x, self.y - camera_y,
                  self.scale)


# --------------------------------------------------------------------------
# Minions
# --------------------------------------------------------------------------
class Bomber(_Damageable):
    """Suicide bomber: walks to the player and bursts into poison fog."""

    def __init__(self, x, floor_y):
        super().__init__(BOMBER_HEALTH)
        self.x = x
        self.y = floor_y
        self.age = 0.0
        self.fuse_remaining = None
        self.facing_direction = -1
        self.has_exploded = False

    @property
    def bounds(self):
        return (
            self.x - BOMBER_WIDTH / 2,
            self.y,
            self.x + BOMBER_WIDTH / 2,
            self.y + BOMBER_HEIGHT,
        )

    def step(self, delta_time, player):
        """Advance; returns True on the frame the bomber explodes."""
        if not self.is_alive:
            return False
        self.age += delta_time
        if self.fuse_remaining is not None:
            self.fuse_remaining -= delta_time
            if self.fuse_remaining <= 0:
                self.is_alive = False
                self.has_exploded = True
                return True
            return False

        direction_x = player.x - self.x
        if direction_x:
            self.facing_direction = 1 if direction_x > 0 else -1
        if abs(direction_x) > BOMBER_TRIGGER_RANGE / 2:
            self.x += self.facing_direction * BOMBER_SPEED * delta_time
            self.x = min(max(self.x, BOMBER_WIDTH), ARENA_WIDTH - BOMBER_WIDTH)
        close = (
            abs(player.x - self.x) <= BOMBER_TRIGGER_RANGE
            and abs(player.y - self.y) <= 90
        )
        if close or self.age >= BOMBER_LIFETIME:
            self.fuse_remaining = BOMBER_FUSE_DURATION
        return False

    def draw(self, camera_x=0, camera_y=0):
        if not self.is_alive:
            return
        flip = self.facing_direction < 0
        if self.fuse_remaining is not None:
            progress = 1 - self.fuse_remaining / BOMBER_FUSE_DURATION
            frame = int(progress * frame_count("bomber_fuse"))
            _draw("bomber_fuse", frame, self.x - camera_x,
                  self.y - camera_y, BOMBER_SCALE, flip,
                  flash=self.hit_flash)
        else:
            frame = int(self.age / 0.1) % frame_count("bomber_walk")
            _draw("bomber_walk", frame, self.x - camera_x,
                  self.y - camera_y, BOMBER_SCALE, flip,
                  flash=self.hit_flash)
        _draw_health(self, camera_x, camera_y)


class Drone(_Damageable):
    """Drone carrying a human brain. Destroying it refills 창귀."""

    spirit_reward = DRONE_SPIRIT_REWARD

    def __init__(self, x, y, side):
        super().__init__(DRONE_HEALTH)
        self.x = x
        self.y = y
        self.side = side
        self.time = 0.0
        self.fire_cooldown = DRONE_FIRE_INTERVAL * 0.6

    @property
    def bounds(self):
        return (
            self.x - DRONE_WIDTH / 2,
            self.y - DRONE_HEIGHT / 2,
            self.x + DRONE_WIDTH / 2,
            self.y + DRONE_HEIGHT / 2,
        )

    def step(self, delta_time, player):
        """Advance; returns a Bolt when the drone fires."""
        if not self.is_alive:
            return None
        self.time += delta_time
        target_x = min(
            max(player.x + self.side * DRONE_SIDE_DISTANCE, 40),
            ARENA_WIDTH - 40,
        )
        target_y = min(
            max(player.y + DRONE_HOVER_HEIGHT, ARENA_FLOOR_Y + 120),
            ARENA_TOP - 40,
        )
        distance = hypot(target_x - self.x, target_y - self.y)
        if distance > 1:
            move = min(distance, DRONE_SPEED * delta_time)
            self.x += (target_x - self.x) / distance * move
            self.y += (target_y - self.y) / distance * move
        self.fire_cooldown -= delta_time
        if self.fire_cooldown <= 0:
            self.fire_cooldown = DRONE_FIRE_INTERVAL
            left, bottom, right, top = player.bounds
            return Bolt(
                self.x,
                self.y - DRONE_HEIGHT / 2,
                (left + right) / 2,
                (bottom + top) / 2,
                DRONE_BOLT_DAMAGE,
                scale=0.6,
            )
        return None

    def draw(self, camera_x=0, camera_y=0):
        if not self.is_alive:
            return
        frame = int(self.time / 0.09) % frame_count("drone_hover")
        _draw_centered("drone_hover", frame, self.x - camera_x,
                       self.y - camera_y, DRONE_SCALE,
                       flash=self.hit_flash)
        _draw_health(self, camera_x, camera_y)


def _draw_health(entity, camera_x, camera_y):
    left, _, right, top = entity.bounds
    width = (right - left) * entity.health / entity.max_health
    draw_rectangle(
        left - camera_x,
        top + 6 - camera_y,
        left - camera_x + width,
        top + 11 - camera_y,
        226,
        213,
        111,
        filled=True,
    )


# --------------------------------------------------------------------------
# Boss
# --------------------------------------------------------------------------
class SkullBoss(_Damageable):
    def __init__(self, x, floor_y, rng=None):
        super().__init__(BOSS_MAX_HEALTH)
        self.x = x
        self.y = floor_y
        self.rng = rng or random.Random()
        self.phase = PHASE_ONE
        self.facing_direction = -1
        self.action = None
        self.action_time = 0.0
        self.action_triggered = False
        self.idle_remaining = BOSS_INTRO_DURATION
        self.summon_cooldown = 2.5
        self.animation_time = 0.0
        self.is_walking = False
        self.last_pattern = None
        # drill state
        self.drill_stage = None
        self.drill_travelled = 0.0
        self.drill_has_hit = False

    @property
    def bounds(self):
        return (
            self.x - BOSS_WIDTH / 2,
            self.y,
            self.x + BOSS_WIDTH / 2,
            self.y + BOSS_HEIGHT,
        )

    @property
    def center(self):
        return self.x, self.y + BOSS_HEIGHT / 2

    @property
    def hand_position(self):
        return (
            self.x + self.facing_direction * BOSS_HAND_OFFSET[0],
            self.y + BOSS_HAND_OFFSET[1],
        )

    @property
    def is_transforming(self):
        return self.action == ACTION_TRANSFORM

    @property
    def is_dashing(self):
        return self.action == ACTION_DRILL and self.drill_stage == "dash"

    def can_take_damage(self):
        return self.is_alive and not self.is_transforming

    def _action_animation(self):
        if self.action == ACTION_DRILL:
            return "boss_drill"
        phase_one_name, phase_two_name, _, _ = BOSS_ACTIONS[self.action]
        return phase_two_name if self.phase == PHASE_TWO else phase_one_name

    def _action_frame_time(self):
        if self.action == ACTION_BOMB and self.phase == PHASE_TWO:
            return PHASE_TWO_BOMB_FRAME_TIME
        return BOSS_ACTIONS[self.action][2]

    def _action_trigger_frame(self):
        if self.action == ACTION_BOMB and self.phase == PHASE_TWO:
            return PHASE_TWO_BOMB_TRIGGER_FRAME
        return BOSS_ACTIONS[self.action][3]

    def start_action(self, action):
        self.action = action
        self.action_time = 0.0
        self.action_triggered = False
        self.is_walking = False
        if action == ACTION_SUMMON:
            self.summon_cooldown = BOSS_SUMMON_COOLDOWN
        if action == ACTION_DRILL:
            self.drill_stage = "windup"
            self.drill_travelled = 0.0
            self.drill_has_hit = False

    def _choose_action(self, bomber_count, drone_count):
        if (
            self.phase == PHASE_ONE
            and self.health <= self.max_health * BOSS_PHASE_TWO_RATIO
        ):
            return ACTION_TRANSFORM
        if self.summon_cooldown <= 0 and bomber_count < BOSS_MAX_BOMBERS:
            return ACTION_SUMMON
        patterns = list(
            PHASE_TWO_PATTERNS if self.phase == PHASE_TWO
            else PHASE_ONE_PATTERNS
        )
        if drone_count >= BOSS_MAX_DRONES and ACTION_DRONE in patterns:
            patterns.remove(ACTION_DRONE)
        if len(patterns) > 1 and self.last_pattern in patterns:
            patterns.remove(self.last_pattern)
        choice = self.rng.choice(patterns)
        self.last_pattern = choice
        return choice

    def step(self, delta_time, player, bomber_count=0, drone_count=0):
        """Advance the boss. Returns the list of things it spawned:
        (kind, data) tuples handled by SkullBattle."""
        spawned = []
        if not self.is_alive:
            return spawned
        self.animation_time += delta_time
        self.summon_cooldown -= delta_time

        if self.action is None:
            self.facing_direction = 1 if player.x >= self.x else -1
            distance = abs(player.x - self.x)
            self.is_walking = False
            if distance > BOSS_PREFERRED_DISTANCE + 40:
                self._walk(self.facing_direction, delta_time)
            elif distance < BOSS_PREFERRED_DISTANCE - 140:
                self._walk(-self.facing_direction, delta_time)
            self.idle_remaining -= delta_time
            if self.idle_remaining <= 0:
                self.start_action(
                    self._choose_action(bomber_count, drone_count)
                )
            return spawned

        if self.action == ACTION_DRILL:
            return self._step_drill(delta_time, player)

        self.action_time += delta_time
        frame_time = self._action_frame_time()
        trigger = self._action_trigger_frame()
        if (
            trigger is not None
            and not self.action_triggered
            and self.action_time >= trigger * frame_time
        ):
            self.action_triggered = True
            spawned.extend(self._trigger_action(player))
        duration = frame_time * frame_count(self._action_animation())
        if self.action_time >= duration:
            if self.action == ACTION_TRANSFORM:
                self.phase = PHASE_TWO
            self._finish_action()
        return spawned

    def _walk(self, direction, delta_time):
        self.is_walking = True
        self.x += direction * BOSS_WALK_SPEED * delta_time
        self.x = min(max(self.x, BOSS_WIDTH), ARENA_WIDTH - BOSS_WIDTH)

    def _finish_action(self):
        self.action = None
        self.drill_stage = None
        self.idle_remaining = BOSS_IDLE_DURATION[self.phase - 1]

    def _trigger_action(self, player):
        left, bottom, right, top = player.bounds
        player_center = ((left + right) / 2, (bottom + top) / 2)
        hand_x, hand_y = self.hand_position
        phase_index = self.phase - 1
        if self.action == ACTION_POISON:
            return [(
                "floor",
                PoisonFloor(
                    self.x,
                    self.y,
                    self.facing_direction,
                    POISON_LENGTH[phase_index],
                ),
            )]
        if self.action == ACTION_BOMB:
            if self.phase == PHASE_ONE:
                targets = [player.x]
            else:
                targets = [
                    player.x - BOMB_SPREAD / 2,
                    player.x + BOMB_SPREAD / 2,
                ]
            return [
                (
                    "bomb",
                    VirusBomb(
                        hand_x,
                        hand_y,
                        target_x,
                        player.y + BOMB_RADIUS,
                        BOMB_FLIGHT_TIME[phase_index],
                        charged=self.phase == PHASE_TWO,
                    ),
                )
                for target_x in targets
            ]
        if self.action == ACTION_SUMMON:
            return [
                ("bomber", Bomber(self.x + self.facing_direction * offset,
                                  self.y))
                for offset in BOMBER_SPAWN_OFFSETS
            ]
        if self.action == ACTION_SHOOT:
            return [(
                "bolt",
                Bolt(hand_x, hand_y, player_center[0], player_center[1],
                     BOLT_DAMAGE),
            )]
        if self.action == ACTION_DRONE:
            return [(
                "drone",
                Drone(
                    self.x + self.facing_direction * DRONE_SPAWN_OFFSET[0],
                    self.y + DRONE_SPAWN_OFFSET[1],
                    self.facing_direction,
                ),
            )]
        return []

    def _step_drill(self, delta_time, player):
        self.action_time += delta_time
        if self.drill_stage == "windup":
            if self.action_time >= DRILL_WINDUP:
                self.drill_stage = "dash"
                self.action_time = 0.0
        elif self.drill_stage == "dash":
            move = DRILL_SPEED * delta_time
            previous_x = self.x
            self.x += self.facing_direction * move
            self.x = min(max(self.x, BOSS_WIDTH), ARENA_WIDTH - BOSS_WIDTH)
            self.drill_travelled += abs(self.x - previous_x)
            if not self.drill_has_hit and rectangles_overlap(
                self.drill_bounds, player.bounds
            ):
                self.drill_has_hit = True
                return [("hit", DRILL_DAMAGE)]
            blocked = abs(self.x - previous_x) < move * 0.5
            if self.drill_travelled >= DRILL_DISTANCE or blocked:
                self.drill_stage = "recover"
                self.action_time = 0.0
        elif self.action_time >= DRILL_RECOVER:
            self._finish_action()
        return []

    @property
    def drill_bounds(self):
        left, bottom, right, top = self.bounds
        if self.facing_direction > 0:
            return left, bottom, right + DRILL_HIT_WIDTH / 2, top - 40
        return left - DRILL_HIT_WIDTH / 2, bottom, right, top - 40

    def _current_frame(self):
        if self.action is None:
            name = "boss_walk" if self.is_walking else "boss_idle"
            return name, int(self.animation_time / 0.1) % frame_count(name)
        if self.action == ACTION_DRILL:
            if self.drill_stage == "windup":
                return "boss_drill", int(
                    self.action_time / DRILL_WINDUP * 3
                )
            if self.drill_stage == "dash":
                return "boss_drill", 3 + int(self.action_time / 0.07) % 3
            return "boss_drill", 6 + int(
                self.action_time / DRILL_RECOVER * 3
            )
        name = self._action_animation()
        return name, int(self.action_time / self._action_frame_time())

    def draw(self, camera_x=0, camera_y=0):
        if not self.is_alive:
            return
        name, frame = self._current_frame()
        _draw(name, frame, self.x - camera_x, self.y - camera_y, BOSS_SCALE,
              flip=self.facing_direction < 0, flash=self.hit_flash)
        if self.action == ACTION_DRILL and self.drill_stage == "windup":
            left, bottom, right, top = self.bounds
            draw_translucent_rectangle(
                left - camera_x,
                bottom - camera_y,
                right - camera_x,
                top - camera_y,
                232,
                63,
                67,
                90,
            )


# --------------------------------------------------------------------------
# Battle: owns the boss, minions, projectiles and hazards
# --------------------------------------------------------------------------
class SkullBattle:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.boss = SkullBoss(ARENA_BOSS_START_X, ARENA_FLOOR_Y, self.rng)
        self.bombers = []
        self.drones = []
        self.bombs = []
        self.bolts = []
        self.floors = []
        self.fogs = []
        self.effects = []
        # Ordinary enemies dropped into the arena with the debug spawn keys.
        self.extra_enemies = []
        self.is_cleared = False

    @property
    def enemies(self):
        """Everything the player can damage (fed to GameWorld.enemies)."""
        entities = [self.boss] if self.boss.is_alive else []
        entities.extend(b for b in self.bombers if b.is_alive)
        entities.extend(d for d in self.drones if d.is_alive)
        self.extra_enemies = [e for e in self.extra_enemies if e.is_alive]
        entities.extend(self.extra_enemies)
        return entities

    def update(self, delta_time, player, damage_enemy):
        """damage_enemy(enemy, damage) applies player-sourced damage."""
        for kind, data in self.boss.step(
            delta_time,
            player,
            bomber_count=sum(1 for b in self.bombers if b.is_alive),
            drone_count=sum(1 for d in self.drones if d.is_alive),
        ):
            self._spawn(kind, data, player)

        for bomber in self.bombers:
            if bomber.step(delta_time, player):
                self.fogs.append(PoisonFog(bomber.x, bomber.y))
        for drone in self.drones:
            bolt = drone.step(delta_time, player)
            if bolt is not None:
                self.bolts.append(bolt)
        self._collect_dead_minions()

        for bomb in self.bombs:
            self._update_bomb(bomb, delta_time, player, damage_enemy)
        for bolt in self.bolts:
            bolt.update(delta_time)
            if bolt.hits(player.bounds):
                player.take_damage(bolt.damage)
                bolt.is_active = False
        for hazard in self.floors + self.fogs:
            hazard.update(delta_time)
            if hazard.hits(player.bounds):
                player.take_damage(
                    POISON_DAMAGE if isinstance(hazard, PoisonFloor)
                    else FOG_DAMAGE
                )
        for effect in self.effects:
            effect.update(delta_time)

        self.bombs = [b for b in self.bombs if b.is_active]
        self.bolts = [b for b in self.bolts if b.is_active]
        self.floors = [f for f in self.floors if f.is_active]
        self.fogs = [f for f in self.fogs if f.is_active]
        self.effects = [e for e in self.effects if e.is_active]
        self.bombers = [b for b in self.bombers if b.is_alive]
        self.drones = [d for d in self.drones if d.is_alive]

        if not self.boss.is_alive and not self.is_cleared:
            self._clear()

    def _spawn(self, kind, data, player):
        if kind == "floor":
            self.floors.append(data)
        elif kind == "bomb":
            self.bombs.append(data)
        elif kind == "bolt":
            self.bolts.append(data)
        elif kind == "bomber":
            self.bombers.append(data)
        elif kind == "drone":
            self.drones.append(data)
        elif kind == "hit":
            player.take_damage(data)

    def _collect_dead_minions(self):
        for drone in self.drones:
            if not drone.is_alive:
                self.effects.append(
                    Effect("drone_death", drone.x, drone.y, DRONE_SCALE, 0.1)
                )

    def _update_bomb(self, bomb, delta_time, player, damage_enemy):
        bomb.update(delta_time)
        if bomb.is_reflected:
            if self.boss.is_alive and segment_intersects_rectangle(
                (bomb.previous_x, bomb.previous_y),
                (bomb.x, bomb.y),
                self.boss.bounds,
            ):
                self._explode(bomb, player, harmful=False)
                if self.boss.can_take_damage():
                    damage_enemy(self.boss, BOMB_REFLECT_DAMAGE)
            elif bomb.is_outside():
                bomb.is_active = False
            return
        if rectangles_overlap(bomb.bounds, player.bounds) or bomb.has_landed(
            ARENA_PLATFORMS
        ):
            self._explode(bomb, player, harmful=True)
        elif bomb.is_outside():
            bomb.is_active = False

    def _explode(self, bomb, player, harmful):
        bomb.is_active = False
        radius = bomb.blast_radius
        if harmful and circle_overlaps_rectangle(
            (bomb.x, bomb.y, radius), player.bounds
        ):
            player.take_damage(BOMB_DAMAGE)
        # Lift ground blasts so the burst sits on the floor, not inside it.
        effect_y = bomb.y if bomb.is_reflected else bomb.y + radius * 0.45
        self.effects.append(
            Effect("virus_explosion", bomb.x, effect_y,
                   radius * 2 / 140, EXPLOSION_FRAME_TIME)
        )

    # --- parry -----------------------------------------------------------
    def parry_with_sword(self, attack_bounds, attack_circle=None):
        """Sword hit on a flying virus bomb sends it back at the boss."""
        parried = False
        for bomb in self.bombs:
            if bomb.is_reflected:
                continue
            if attack_circle is not None:
                hit = circle_overlaps_rectangle(attack_circle, bomb.bounds)
            else:
                hit = rectangles_overlap(attack_bounds, bomb.bounds)
            if hit and bomb.reflect(self.boss):
                self._parry_flash(bomb)
                parried = True
        return parried

    def parry_with_shot(self, start, end):
        """Gun shot through a flying virus bomb also parries it."""
        for bomb in self.bombs:
            if bomb.is_reflected:
                continue
            if segment_intersects_rectangle(start, end, bomb.bounds):
                if bomb.reflect(self.boss):
                    self._parry_flash(bomb)
                    return True
        return False

    def _parry_flash(self, bomb):
        self.effects.append(
            Effect("virus_bomb_parry", bomb.x, bomb.y, 0.45, 0.05)
        )

    def _clear(self):
        self.is_cleared = True
        x, y = self.boss.center
        self.effects.append(Effect("virus_explosion", x, y, 2.2, 0.08))
        for bomber in self.bombers:
            bomber.is_alive = False
        for drone in self.drones:
            drone.is_alive = False
            self.effects.append(
                Effect("drone_death", drone.x, drone.y, DRONE_SCALE, 0.1)
            )
        self.bombers.clear()
        self.drones.clear()
        self.bombs.clear()
        self.bolts.clear()
        self.floors.clear()
        self.fogs.clear()

    # --- drawing ---------------------------------------------------------
    def draw_ground(self, camera_x, camera_y):
        for floor in self.floors:
            floor.draw(camera_x, camera_y)

    def draw_air(self, camera_x, camera_y):
        for fog in self.fogs:
            fog.draw(camera_x, camera_y)
        for bomb in self.bombs:
            bomb.draw(camera_x, camera_y)
        for bolt in self.bolts:
            bolt.draw(camera_x, camera_y)
        for effect in self.effects:
            effect.draw(camera_x, camera_y)

    def draw_hud(self, canvas_width, canvas_height):
        if not self.boss.is_alive:
            return
        width = canvas_width * 0.5
        left = (canvas_width - width) / 2
        bottom = canvas_height - 40
        draw_rectangle(left - 3, bottom - 3, left + width + 3, bottom + 17,
                       20, 20, 24, filled=True)
        ratio = self.boss.health / self.boss.max_health
        color = (
            (122, 214, 92) if self.boss.phase == PHASE_ONE
            else (176, 92, 226)
        )
        if ratio > 0:
            draw_rectangle(left, bottom, left + width * ratio, bottom + 14,
                           *color, filled=True)
        threshold_x = left + width * BOSS_PHASE_TWO_RATIO
        draw_rectangle(threshold_x - 1, bottom, threshold_x + 1, bottom + 14,
                       240, 240, 240, filled=True)


# Kept for callers that want the stage's end position (boss gate).
BOSS_GATE_X = map_structure.MAP_WIDTH - 80
BOSS_GATE_BOTTOM = map_structure.SEWER_03_HORIZONTAL_BOTTOM
BOSS_GATE_TOP = map_structure.SEWER_03_HORIZONTAL_TOP
