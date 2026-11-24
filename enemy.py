from math import hypot

from player import FRAME_WIDTH as PLAYER_FRAME_WIDTH
from poppy import CHARACTER_SCALE, FRAME_WIDTH as POPPY_FRAME_WIDTH


ENEMY_SIZE = 96
ENEMY_SPEED = 120.0
ENEMY_DISPLAY_SIZE = ENEMY_SIZE * CHARACTER_SCALE
ENEMY_COLLISION_RADIUS = ENEMY_DISPLAY_SIZE * 0.35
PLAYER_COLLISION_RADIUS = PLAYER_FRAME_WIDTH * CHARACTER_SCALE * 0.35
POPPY_COLLISION_RADIUS = POPPY_FRAME_WIDTH * CHARACTER_SCALE / 2


class Enemy:
    def __init__(self, x, y, poppy, player, image):
        self.x = x
        self.y = y
        self.poppy = poppy
        self.player = player
        self.image = image
        self.is_eating = False
        self.is_visible = True

    def update(self, delta_time, is_target_blocked=None):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")
        if self.is_eating:
            if not self.player.is_visible:
                self.is_eating = False
                self.is_visible = True
            return True
        if self._touches_poppy():
            return False

        target = self._get_target()
        if is_target_blocked is not None and is_target_blocked(self, target):
            return True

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

        if not self.player.is_eaten and self._touches_player():
            self.player.eat()
            self.is_eating = True
            self.is_visible = False
            return True

        return not self._touches_poppy()

    def _get_target(self):
        targets = [self.poppy]
        if not self.player.is_eaten:
            targets.append(self.player)
        return min(
            targets,
            key=lambda character: hypot(
                character.x - self.x,
                character.y - self.y,
            ),
        )

    def draw(self):
        if self.is_visible:
            self.image.draw(
                self.x,
                self.y,
                ENEMY_DISPLAY_SIZE,
                ENEMY_DISPLAY_SIZE,
            )

    def _touches_poppy(self):
        distance = hypot(self.poppy.x - self.x, self.poppy.y - self.y)
        collision_distance = ENEMY_COLLISION_RADIUS + POPPY_COLLISION_RADIUS
        return distance <= collision_distance + 1e-9

    def _touches_player(self):
        distance = hypot(self.player.x - self.x, self.player.y - self.y)
        collision_distance = ENEMY_COLLISION_RADIUS + PLAYER_COLLISION_RADIUS
        return distance <= collision_distance + 1e-9
