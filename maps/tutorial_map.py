"""Tutorial room: a plain background with a floor and a few platforms.

Exposes the same names as map_structure (MAP_WIDTH, MAP_PLATFORMS, ...),
so the world can use either one as its stage.
"""

from pico2d import draw_rectangle

FLOOR_HEIGHT = 80
MAP_WIDTH = 2400
MAP_BOTTOM = FLOOR_HEIGHT
MAP_TOP = FLOOR_HEIGHT + 760

# (left, right, surface_y). The second platform is too high for one jump,
# so reaching it needs a double jump (or the first platform as a step).
MAP_PLATFORMS = (
    (420, 600, FLOOR_HEIGHT + 110),
    (680, 880, FLOOR_HEIGHT + 230),
    (1250, 1450, FLOOR_HEIGHT + 120),
    (1650, 1850, FLOOR_HEIGHT + 200),
    (0, MAP_WIDTH, FLOOR_HEIGHT),
)
MAP_REGIONS = ((0, MAP_WIDTH, MAP_BOTTOM, MAP_TOP),)
# The camera may show the ground below the floor, so the player is not
# drawn at the very bottom of the screen behind the HUD.
GROUND_DEPTH = 200
CAMERA_BOUNDS = (0, MAP_WIDTH, MAP_BOTTOM - GROUND_DEPTH, MAP_TOP)

PLAYER_START_X = 160
PLAYER_START_Y = FLOOR_HEIGHT
# The platform the jump step asks the player to reach.
HIGH_PLATFORM = MAP_PLATFORMS[1]

ROOM_COLOR = (24, 34, 38)
GRID_COLOR = (30, 42, 47)
GRID_SPACING = 80
GROUND_COLOR = (44, 52, 58)
PLATFORM_COLOR = (70, 78, 86)
EDGE_COLOR = (150, 158, 166)
PLATFORM_THICKNESS = 14


def draw(camera_x=0, camera_y=0):
    left, right, bottom, top = MAP_REGIONS[0]
    draw_rectangle(left - camera_x, bottom - camera_y, right - camera_x,
                   top - camera_y, *ROOM_COLOR, filled=True)
    # A faint grid so movement reads against the flat background.
    x = left + GRID_SPACING
    while x < right:
        draw_rectangle(x - camera_x, bottom - camera_y, x + 1 - camera_x,
                       top - camera_y, *GRID_COLOR, filled=True)
        x += GRID_SPACING
    y = bottom + GRID_SPACING
    while y < top:
        draw_rectangle(left - camera_x, y - camera_y, right - camera_x,
                       y + 1 - camera_y, *GRID_COLOR, filled=True)
        y += GRID_SPACING

    for platform_left, platform_right, surface_y in MAP_PLATFORMS:
        is_ground = surface_y == FLOOR_HEIGHT
        depth = GROUND_DEPTH if is_ground else PLATFORM_THICKNESS
        draw_rectangle(
            platform_left - camera_x,
            surface_y - depth - camera_y,
            platform_right - camera_x,
            surface_y - camera_y,
            *(GROUND_COLOR if is_ground else PLATFORM_COLOR),
            filled=True,
        )
        draw_rectangle(
            platform_left - camera_x,
            surface_y - 2 - camera_y,
            platform_right - camera_x,
            surface_y - camera_y,
            *EDGE_COLOR,
            filled=True,
        )
