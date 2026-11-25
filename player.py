from math import sqrt

from pico2d import (
    SDL_KEYDOWN,
    SDL_KEYUP,
    SDLK_a,
    SDLK_d,
    SDLK_LEFT,
    SDLK_RIGHT,
    SDLK_SPACE,
    draw_rectangle,
)


CANVAS_WIDTH = 1200
CANVAS_HEIGHT = 900
PLAYER_WIDTH = 40
PLAYER_HEIGHT = 90
BASE_PLAYER_MOVE_SPEED = CANVAS_WIDTH / 7
PLAYER_MOVE_SPEED_MULTIPLIER = 2.5
PLAYER_MOVE_SPEED = BASE_PLAYER_MOVE_SPEED * PLAYER_MOVE_SPEED_MULTIPLIER
FLOOR_HEIGHT = 80
JUMP_HEIGHT = PLAYER_HEIGHT * 3
GRAVITY = 1800.0
JUMP_SPEED = sqrt(2 * GRAVITY * JUMP_HEIGHT)

LEFT_KEYS = (SDLK_a, SDLK_LEFT)
RIGHT_KEYS = (SDLK_d, SDLK_RIGHT)


class Player:
    def __init__(self):
        self.x = CANVAS_WIDTH / 4
        self.y = FLOOR_HEIGHT
        self.vertical_velocity = 0.0
        self.jump_count = 0
        self.is_grounded = True
        self.facing_direction = 1
        self.pressed_keys = set()

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN:
            self.pressed_keys.add(event.key)
            if event.key == SDLK_SPACE:
                self.jump()
        elif event.type == SDL_KEYUP:
            self.pressed_keys.discard(event.key)

    def jump(self):
        if self.jump_count >= 2:
            return False

        self.jump_count += 1
        self.is_grounded = False
        self.vertical_velocity = JUMP_SPEED
        return True

    def update(self, delta_time):
        if delta_time < 0:
            raise ValueError("delta_time must not be negative")

        horizontal_direction = self._get_horizontal_direction()
        if horizontal_direction:
            self.facing_direction = horizontal_direction
        self.x += horizontal_direction * PLAYER_MOVE_SPEED * delta_time
        self.x = min(
            max(self.x, PLAYER_WIDTH / 2),
            CANVAS_WIDTH - PLAYER_WIDTH / 2,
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
            return

        max_y = CANVAS_HEIGHT - PLAYER_HEIGHT
        if next_y >= max_y:
            self.y = max_y
            self.vertical_velocity = 0.0
        else:
            self.y = next_y
            self.vertical_velocity = next_vertical_velocity

    def draw(self):
        if self.is_grounded:
            color = (72, 180, 218)
        elif self.jump_count == 1:
            color = (245, 190, 64)
        else:
            color = (230, 82, 92)

        left = self.x - PLAYER_WIDTH / 2
        bottom = self.y
        right = self.x + PLAYER_WIDTH / 2
        top = self.y + PLAYER_HEIGHT
        draw_rectangle(left, bottom, right, top, *color, filled=True)

        marker_left = right - 8 if self.facing_direction > 0 else left
        marker_right = right if self.facing_direction > 0 else left + 8
        draw_rectangle(
            marker_left,
            bottom + PLAYER_HEIGHT * 0.7,
            marker_right,
            bottom + PLAYER_HEIGHT * 0.85,
            20,
            25,
            31,
            filled=True,
        )

    def _get_horizontal_direction(self):
        moving_left = any(key in self.pressed_keys for key in LEFT_KEYS)
        moving_right = any(key in self.pressed_keys for key in RIGHT_KEYS)
        return int(moving_right) - int(moving_left)
