from math import hypot

from poppy import FRAME_WIDTH


ENEMY_SIZE = 96
ENEMY_SPEED = 120.0
ENEMY_COLLISION_RADIUS = ENEMY_SIZE * 0.35
POPPY_COLLISION_RADIUS = FRAME_WIDTH / 2


class Enemy:
    def __init__(self, x, y, poppy, player, image):
        self.x = x
        self.y = y
        self.poppy = poppy
        self.player = player
        self.image = image

    def update(self, delta_time):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")
        if self._touches_poppy():
            return False

        target = min(
            (self.poppy, self.player),
            key=lambda character: hypot(
                character.x - self.x,
                character.y - self.y,
            ),
        )
        direction_x = target.x - self.x
        direction_y = target.y - self.y
        distance_to_target = hypot(direction_x, direction_y)
        distance = ENEMY_SPEED * delta_time

        if distance_to_target <= distance:
            self.x = target.x
            self.y = target.y
        elif distance_to_target > 0:
            self.x += direction_x * distance / distance_to_target
            self.y += direction_y * distance / distance_to_target

        return not self._touches_poppy()

    def draw(self):
        self.image.draw(self.x, self.y, ENEMY_SIZE, ENEMY_SIZE)

    def _touches_poppy(self):
        distance = hypot(self.poppy.x - self.x, self.poppy.y - self.y)
        collision_distance = ENEMY_COLLISION_RADIUS + POPPY_COLLISION_RADIUS
        return distance <= collision_distance + 1e-9
