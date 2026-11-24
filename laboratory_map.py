from math import hypot
from pico2d import draw_circle, draw_line, draw_rectangle

from enemy import ENEMY_DISPLAY_SIZE
from player import DISPLAY_FRAME_HEIGHT as PLAYER_DISPLAY_HEIGHT
from player import DISPLAY_FRAME_WIDTH as PLAYER_DISPLAY_WIDTH
from poppy import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    DISPLAY_FRAME_HEIGHT as POPPY_DISPLAY_HEIGHT,
    DISPLAY_FRAME_WIDTH as POPPY_DISPLAY_WIDTH,
)


MAP_WALL_MARGIN = 34
DIVIDER_X = CANVAS_WIDTH / 2
DIVIDER_WIDTH = 44
DOOR_CENTER_Y = CANVAS_HEIGHT / 2
DOOR_HEIGHT = 220
DOOR_LEFT = DIVIDER_X - DIVIDER_WIDTH / 2
DOOR_RIGHT = DIVIDER_X + DIVIDER_WIDTH / 2
DOOR_BOTTOM = DOOR_CENTER_Y - DOOR_HEIGHT / 2
DOOR_TOP = DOOR_CENTER_Y + DOOR_HEIGHT / 2

PLAYER_START_POSITION = (110, 125)
POPPY_START_POSITION = (330, DOOR_CENTER_Y)
ENEMY_START_POSITION = (1050, 750)
EXIT_POSITION = (1090, 110)
PRESSURE_PLATE_POSITIONS = ((250, 740), (800, 740))
EXIT_RADIUS = 70


class LaboratoryMap:
    def __init__(self, image):
        self.image = image
        self.door_is_open = False
        self.stage_is_complete = False

    def update(self, player, poppy, platforms):
        for platform in platforms:
            platform.update(player, poppy)
        self.door_is_open = any(platform.is_raised for platform in platforms)

        if self.door_is_open and not self.stage_is_complete:
            player_reached_exit = (
                player.is_visible
                and hypot(
                    player.x - EXIT_POSITION[0],
                    player.y - EXIT_POSITION[1],
                )
                <= EXIT_RADIUS
            )
            poppy_reached_exit = (
                hypot(
                    poppy.x - EXIT_POSITION[0],
                    poppy.y - EXIT_POSITION[1],
                )
                <= EXIT_RADIUS
            )
            if player_reached_exit or poppy_reached_exit:
                self.stage_is_complete = True
                print("스테이지 완료")

    def is_path_blocked(self, character, target):
        source_x = character.x
        target_x = target.x
        if (source_x - DIVIDER_X) * (target_x - DIVIDER_X) >= 0:
            return False

        crossing_fraction = (DIVIDER_X - source_x) / (
            target_x - source_x
        )
        crossing_y = character.y + (
            target.y - character.y
        ) * crossing_fraction
        half_height = self._character_half_size(character)[1]
        door_clearance = DOOR_HEIGHT / 2 - half_height
        return not (
            self.door_is_open
            and door_clearance >= 0
            and abs(crossing_y - DOOR_CENTER_Y) <= door_clearance
        )

    def constrain_character(self, character, previous_position):
        if not getattr(character, "is_visible", True):
            return

        half_width, half_height = self._character_half_size(character)
        character.x = min(
            max(character.x, MAP_WALL_MARGIN + half_width),
            CANVAS_WIDTH - MAP_WALL_MARGIN - half_width,
        )
        character.y = min(
            max(character.y, MAP_WALL_MARGIN + half_height),
            CANVAS_HEIGHT - MAP_WALL_MARGIN - half_height,
        )

        overlaps_divider = (
            character.x + half_width > DOOR_LEFT
            and character.x - half_width < DOOR_RIGHT
        )
        door_clearance = DOOR_HEIGHT / 2 - half_height
        fits_doorway = (
            self.door_is_open
            and door_clearance >= 0
            and abs(character.y - DOOR_CENTER_Y) <= door_clearance
        )
        if overlaps_divider and not fits_doorway:
            previous_x = previous_position[0]
            if previous_x < DIVIDER_X:
                character.x = DOOR_LEFT - half_width
            else:
                character.x = DOOR_RIGHT + half_width

    def draw(self):
        self.image.draw(
            CANVAS_WIDTH / 2,
            CANVAS_HEIGHT / 2,
            CANVAS_WIDTH,
            CANVAS_HEIGHT,
        )
        self._draw_door()
        self._draw_exit_status()

    @staticmethod
    def _character_half_size(character):
        if hasattr(character, "is_eaten"):
            return (
                PLAYER_DISPLAY_WIDTH / 2,
                PLAYER_DISPLAY_HEIGHT / 2,
            )
        if hasattr(character, "is_eating"):
            half_size = ENEMY_DISPLAY_SIZE / 2
            return half_size, half_size
        return POPPY_DISPLAY_WIDTH / 2, POPPY_DISPLAY_HEIGHT / 2

    def _draw_door(self):
        if self.door_is_open:
            draw_rectangle(
                DOOR_LEFT,
                DOOR_BOTTOM,
                DOOR_RIGHT,
                DOOR_TOP,
                69,
                111,
                91,
            )
            draw_line(
                DIVIDER_X,
                DOOR_BOTTOM + 20,
                DIVIDER_X,
                DOOR_TOP - 20,
                128,
                183,
                137,
            )
            return

        draw_rectangle(
            DOOR_LEFT,
            DOOR_BOTTOM,
            DOOR_RIGHT,
            DOOR_TOP,
            49,
            31,
            32,
            filled=True,
        )
        draw_rectangle(
            DOOR_LEFT + 5,
            DOOR_BOTTOM + 6,
            DOOR_RIGHT - 5,
            DOOR_TOP - 6,
            89,
            74,
            69,
        )
        for y in range(int(DOOR_BOTTOM + 18), int(DOOR_TOP), 28):
            draw_line(
                DOOR_LEFT + 8,
                y,
                DOOR_RIGHT - 8,
                y,
                130,
                102,
                88,
            )
        draw_circle(
            DIVIDER_X,
            DOOR_TOP - 18,
            6,
            219,
            36,
            28,
            filled=True,
        )

    def _draw_exit_status(self):
        color = (53, 166, 112) if self.door_is_open else (163, 48, 42)
        draw_rectangle(
            EXIT_POSITION[0] - 42,
            EXIT_POSITION[1] - 30,
            EXIT_POSITION[0] + 42,
            EXIT_POSITION[1] + 30,
            *color,
        )
