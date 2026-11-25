from math import hypot

from pico2d import draw_rectangle


TARGET_WIDTH = 52
TARGET_HEIGHT = 72
TARGET_HEALTH = 3
PROJECTILE_SIZE = 10
PROJECTILE_SPEED = 900.0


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


class TrainingTarget:
    def __init__(self, x, floor_y):
        self.x = x
        self.y = floor_y
        self.health = TARGET_HEALTH
        self.max_health = TARGET_HEALTH
        self.is_alive = True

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

    def draw(self):
        if not self.is_alive:
            return

        left, bottom, right, top = self.bounds
        draw_rectangle(
            left,
            bottom,
            right,
            top,
            175,
            66,
            72,
            filled=True,
        )
        health_width = TARGET_WIDTH * self.health / self.max_health
        draw_rectangle(
            left,
            top + 8,
            left + health_width,
            top + 14,
            226,
            213,
            111,
            filled=True,
        )


class Projectile:
    def __init__(self, x, y, target_x, target_y, facing_direction):
        direction_x = target_x - x
        direction_y = target_y - y
        distance = hypot(direction_x, direction_y)
        if distance == 0:
            direction_x = facing_direction
            direction_y = 0
            distance = 1

        self.x = x
        self.y = y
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
        self.x += self.velocity_x * delta_time
        self.y += self.velocity_y * delta_time

    def is_outside(self, width, height):
        half_size = PROJECTILE_SIZE / 2
        return (
            self.x + half_size < 0
            or self.x - half_size > width
            or self.y + half_size < 0
            or self.y - half_size > height
        )

    def draw(self):
        half_size = PROJECTILE_SIZE / 2
        draw_rectangle(
            self.x - half_size,
            self.y - half_size,
            self.x + half_size,
            self.y + half_size,
            244,
            218,
            112,
            filled=True,
        )
