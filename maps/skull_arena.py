"""Skull boss arena: skull_map.png and its measured collision."""

from core.sprites import get_image

# skull_map.png, measured in image pixels like the sewer maps.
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


def draw(camera_x=0, camera_y=0):
    image = get_image(ARENA_IMAGE)
    image.draw(
        ARENA_WIDTH / 2 - camera_x,
        ARENA_BOTTOM + ARENA_HEIGHT / 2 - camera_y,
        ARENA_WIDTH,
        ARENA_HEIGHT,
    )
