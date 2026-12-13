from math import hypot

from pico2d import draw_rectangle

from core.sprites import CHARACTER_SCALE


TARGET_WIDTH = 52 * CHARACTER_SCALE
TARGET_HEIGHT = 72 * CHARACTER_SCALE
TARGET_HEALTH = 3
PROJECTILE_SIZE = 10 * CHARACTER_SCALE
PROJECTILE_SPEED = 900.0
SPIRIT_MARK_SIZE = 24 * CHARACTER_SCALE


def rectangles_overlap(first, second):
    return (
        first[0] < second[2]
        and first[2] > second[0]
        and first[1] < second[3]
        and first[3] > second[1]
    )


def circle_overlaps_rectangle(circle, rectangle):
    center_x, center_y, radius = circle
    left, bottom, right, top = rectangle
    closest_x = min(max(center_x, left), right)
    closest_y = min(max(center_y, bottom), top)
    distance_x = center_x - closest_x
    distance_y = center_y - closest_y
    return distance_x**2 + distance_y**2 <= radius**2


def segment_intersects_rectangle(start, end, rectangle):
    start_x, start_y = start
    end_x, end_y = end
    left, bottom, right, top = rectangle
    delta_x = end_x - start_x
    delta_y = end_y - start_y

    def axis_interval(origin, delta, minimum, maximum):
        if delta == 0:
            if minimum <= origin <= maximum:
                return 0.0, 1.0
            return None

        first = (minimum - origin) / delta
        second = (maximum - origin) / delta
        return min(first, second), max(first, second)

    x_interval = axis_interval(start_x, delta_x, left, right)
    y_interval = axis_interval(start_y, delta_y, bottom, top)
    if x_interval is None or y_interval is None:
        return False

    entry = max(0.0, x_interval[0], y_interval[0])
    exit = min(1.0, x_interval[1], y_interval[1])
    return entry <= exit


class TrainingTarget:
    def __init__(self, x, floor_y):
        self.x = x
        self.y = floor_y
        self.health = TARGET_HEALTH
        self.max_health = TARGET_HEALTH
        self.is_alive = True
        self.dot_damage_per_second = 0.0
        self.dot_time_remaining = 0.0

    @property
    def bounds(self):
        return (
            self.x - TARGET_WIDTH / 2,
            self.y,
            self.x + TARGET_WIDTH / 2,
            self.y + TARGET_HEIGHT,
        )

    def take_damage(self, damage):
        if damage <= 0:
            raise ValueError("damage must be positive")
        if not self.is_alive:
            return False

        self.health = max(0, self.health - damage)
        self.is_alive = self.health > 0
        return not self.is_alive

    def apply_damage_over_time(self, damage_per_second, duration):
        if damage_per_second <= 0 or duration <= 0:
            raise ValueError("damage and duration must be positive")
        if not self.is_alive:
            return False

        self.dot_damage_per_second = damage_per_second
        self.dot_time_remaining = duration
        return True

    def update(self, delta_time):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")
        if not self.is_alive or self.dot_time_remaining <= 0:
            return False

        elapsed = min(delta_time, self.dot_time_remaining)
        if elapsed <= 0:
            return False

        target_defeated = self.take_damage(
            self.dot_damage_per_second * elapsed
        )
        self.dot_time_remaining = max(
            0.0,
            self.dot_time_remaining - elapsed,
        )
        if target_defeated or self.dot_time_remaining == 0:
            self.dot_damage_per_second = 0.0
        return target_defeated

    def draw(self, camera_x=0, camera_y=0):
        if not self.is_alive:
            return

        left, bottom, right, top = self.bounds
        draw_rectangle(
            left - camera_x,
            bottom - camera_y,
            right - camera_x,
            top - camera_y,
            175,
            66,
            72,
            filled=True,
        )
        health_width = TARGET_WIDTH * self.health / self.max_health
        draw_rectangle(
            left - camera_x,
            top - camera_y + 8,
            left - camera_x + health_width,
            top - camera_y + 14,
            226,
            213,
            111,
            filled=True,
        )


class Projectile:
    def __init__(
        self,
        x,
        y,
        target_x,
        target_y,
        facing_direction,
        is_possessed=False,
        damage=1.0,
    ):
        direction_x = target_x - x
        direction_y = target_y - y
        distance = hypot(direction_x, direction_y)
        if distance == 0:
            direction_x = facing_direction
            direction_y = 0
            distance = 1

        self.x = x
        self.y = y
        self.target_x = target_x
        self.target_y = target_y
        self.is_possessed = is_possessed
        self.damage = damage
        self.has_reached_target = is_possessed and distance == 0
        self.has_hit_target = False
        self.velocity_x = direction_x * PROJECTILE_SPEED / distance
        self.velocity_y = direction_y * PROJECTILE_SPEED / distance

    @property
    def bounds(self):
        half_size = PROJECTILE_SIZE / 2
        return (
            self.x - half_size,
            self.y - half_size,
            self.x + half_size,
            self.y + half_size,
        )

    def update(self, delta_time):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")
        if self.is_possessed:
            if self.has_reached_target:
                return

            remaining_distance = hypot(
                self.target_x - self.x,
                self.target_y - self.y,
            )
            travel_distance = PROJECTILE_SPEED * delta_time
            if remaining_distance <= travel_distance:
                self.x = self.target_x
                self.y = self.target_y
                self.has_reached_target = True
                return

        self.x += self.velocity_x * delta_time
        self.y += self.velocity_y * delta_time

    def is_outside(self, width, height, bottom=0):
        half_size = PROJECTILE_SIZE / 2
        return (
            self.x + half_size < 0
            or self.x - half_size > width
            or self.y + half_size < bottom
            or self.y - half_size > height
        )

    def draw(self, camera_x=0, camera_y=0):
        half_size = PROJECTILE_SIZE / 2
        color = (
            (166, 112, 224)
            if self.is_possessed
            else (244, 218, 112)
        )
        draw_rectangle(
            self.x - camera_x - half_size,
            self.y - camera_y - half_size,
            self.x - camera_x + half_size,
            self.y - camera_y + half_size,
            *color,
            filled=True,
        )
