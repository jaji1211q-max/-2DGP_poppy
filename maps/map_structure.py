from pathlib import Path

from pico2d import load_image

from enemies.enemy import ENEMY_MELEE, ENEMY_RANGED


# The sewer stage is three hand-drawn images laid side by side:
#   large_sewer_01  tall start shaft with a corridor opening on its right
#   large_sewer_02  long horizontal corridor
#   large_sewer_03  shaft dropping down into the last corridor (boss gate)
# Everything below is measured in image pixels and converted to world
# units with MAP_SCALE, exactly like the previous map: rectangular rooms are
# the walls/ceilings (the player must stay inside their union) and ledges are
# one-way platforms (left, right, surface_y).
CANVAS_WIDTH = 1200
FLOOR_HEIGHT = 80
MAP_SCALE = (CANVAS_WIDTH / 2) / 268

SEWER_01_IMAGE_WIDTH = 298
SEWER_01_IMAGE_HEIGHT = 454
SEWER_01_FLOOR_SURFACE = 443
SEWER_02_IMAGE_WIDTH = 1152
SEWER_02_IMAGE_HEIGHT = 247
SEWER_02_FLOOR_SURFACE = 237
SEWER_03_IMAGE_WIDTH = 680
SEWER_03_IMAGE_HEIGHT = 470
# Top of the wall under sewer_03's left opening: level with sewer_02's floor.
SEWER_03_ENTRY_SURFACE = 236


def _bottom_for(image_height, image_y, world_y):
    """World y of an image's bottom edge so that ``image_y`` lands on
    ``world_y``."""
    return world_y - (image_height - image_y) * MAP_SCALE


# sewer_02's floor is the reference floor; 01 and 03 line up with it.
SEWER_01_X = 0
SEWER_01_BOTTOM = _bottom_for(
    SEWER_01_IMAGE_HEIGHT, SEWER_01_FLOOR_SURFACE, FLOOR_HEIGHT
)
SEWER_02_X = SEWER_01_X + SEWER_01_IMAGE_WIDTH * MAP_SCALE
SEWER_02_BOTTOM = _bottom_for(
    SEWER_02_IMAGE_HEIGHT, SEWER_02_FLOOR_SURFACE, FLOOR_HEIGHT
)
SEWER_03_X = SEWER_02_X + SEWER_02_IMAGE_WIDTH * MAP_SCALE
SEWER_03_BOTTOM = _bottom_for(
    SEWER_03_IMAGE_HEIGHT, SEWER_03_ENTRY_SURFACE, FLOOR_HEIGHT
)

_SEGMENTS = (
    # filename, world x, world bottom, image width, image height
    (
        "large_sewer_01.png",
        SEWER_01_X,
        SEWER_01_BOTTOM,
        SEWER_01_IMAGE_WIDTH,
        SEWER_01_IMAGE_HEIGHT,
    ),
    (
        "large_sewer_02.png",
        SEWER_02_X,
        SEWER_02_BOTTOM,
        SEWER_02_IMAGE_WIDTH,
        SEWER_02_IMAGE_HEIGHT,
    ),
    (
        "large_sewer_03.png",
        SEWER_03_X,
        SEWER_03_BOTTOM,
        SEWER_03_IMAGE_WIDTH,
        SEWER_03_IMAGE_HEIGHT,
    ),
)


def _rooms(image_x, image_bottom, image_height, rooms):
    """Image-pixel rooms (left, right, top_y, bottom_y) -> world
    (left, right, bottom, top)."""
    return tuple(
        (
            image_x + left * MAP_SCALE,
            image_x + right * MAP_SCALE,
            image_bottom + (image_height - bottom_y) * MAP_SCALE,
            image_bottom + (image_height - top_y) * MAP_SCALE,
        )
        for left, right, top_y, bottom_y in rooms
    )


def _platforms(image_x, image_bottom, image_height, ledges):
    return tuple(
        (
            image_x + left * MAP_SCALE,
            image_x + right * MAP_SCALE,
            image_bottom + (image_height - surface_y) * MAP_SCALE,
        )
        for left, right, surface_y in ledges
    )


SEWER_01_REGIONS = _rooms(
    SEWER_01_X,
    SEWER_01_BOTTOM,
    SEWER_01_IMAGE_HEIGHT,
    (
        (12, 182, 12, SEWER_01_FLOOR_SURFACE),  # start shaft
        (182, 298, 181, SEWER_01_FLOOR_SURFACE),  # corridor to sewer_02
    ),
)
SEWER_02_REGIONS = _rooms(
    SEWER_02_X,
    SEWER_02_BOTTOM,
    SEWER_02_IMAGE_HEIGHT,
    ((0, SEWER_02_IMAGE_WIDTH, 11, SEWER_02_FLOOR_SURFACE),),
)
SEWER_03_REGIONS = _rooms(
    SEWER_03_X,
    SEWER_03_BOTTOM,
    SEWER_03_IMAGE_HEIGHT,
    (
        (0, 217, 10, SEWER_03_ENTRY_SURFACE),  # opening from sewer_02
        (6, 217, 10, 459),  # drop shaft
        (217, 669, 280, 459),  # last corridor
    ),
)

SEWER_01_PLATFORMS = _platforms(
    SEWER_01_X,
    SEWER_01_BOTTOM,
    SEWER_01_IMAGE_HEIGHT,
    (
        (12, 96, 95),
        (106, 168, 152),
        (12, 81, 206),
        (117, 191, 280),
        (58, 130, 397),
        (181, 264, 397),
        (12, 298, SEWER_01_FLOOR_SURFACE),
    ),
)
SEWER_02_PLATFORMS = _platforms(
    SEWER_02_X,
    SEWER_02_BOTTOM,
    SEWER_02_IMAGE_HEIGHT,
    (
        (42, 110, 163),
        (474, 547, 222),
        (536, 604, 153),
        (704, 773, 102),
        (905, 980, 181),
        (975, 1043, 117),
        (1057, 1149, 200),
        (0, SEWER_02_IMAGE_WIDTH, SEWER_02_FLOOR_SURFACE),
    ),
)
SEWER_03_PLATFORMS = _platforms(
    SEWER_03_X,
    SEWER_03_BOTTOM,
    SEWER_03_IMAGE_HEIGHT,
    (
        (0, 76, 98),
        (140, 216, 162),
        (74, 140, 205),
        (0, 6, SEWER_03_ENTRY_SURFACE),
        (9, 76, 331),
        (225, 296, 351),
        (581, 649, 351),
        (126, 202, 408),
        (48, 76, 432),
        (294, 401, 432),
        (589, 659, 432),
        (0, 669, 459),
    ),
)

MAP_REGIONS = SEWER_01_REGIONS + SEWER_02_REGIONS + SEWER_03_REGIONS
MAP_PLATFORMS = SEWER_01_PLATFORMS + SEWER_02_PLATFORMS + SEWER_03_PLATFORMS

# The last corridor of sewer_03 leads to the boss arena.
SEWER_03_HORIZONTAL_X = SEWER_03_REGIONS[2][0]
SEWER_03_HORIZONTAL_BOTTOM = SEWER_03_REGIONS[2][2]
SEWER_03_HORIZONTAL_TOP = SEWER_03_REGIONS[2][3]

MAP_WIDTH = max(right for left, right, bottom, top in MAP_REGIONS)
MAP_BOTTOM = min(bottom for left, right, bottom, top in MAP_REGIONS)
MAP_TOP = max(top for left, right, bottom, top in MAP_REGIONS)


def _surface_under(x, y=None):
    """Highest platform under x (below y, if given)."""
    return max(
        surface_y
        for left, right, surface_y in MAP_PLATFORMS
        if left <= x <= right and (y is None or surface_y <= y)
    )


PLAYER_START_X = 100
PLAYER_START_Y = SEWER_01_PLATFORMS[0][2]


def _on(platforms, index, fraction=0.5):
    """A point on a platform: ``fraction`` of the way from its left end."""
    left, right, surface_y = platforms[index]
    return left + (right - left) * fraction, surface_y


# Enemies placed through the stage: (type, x, platform surface y).
ENEMY_SPAWNS = tuple(
    (enemy_type, *_on(platforms, index, fraction))
    for enemy_type, platforms, index, fraction in (
        # sewer_01: start shaft and the corridor out of it
        (ENEMY_MELEE, SEWER_01_PLATFORMS, 1, 0.5),
        (ENEMY_RANGED, SEWER_01_PLATFORMS, 3, 0.5),
        (ENEMY_MELEE, SEWER_01_PLATFORMS, 5, 0.5),
        (ENEMY_MELEE, SEWER_01_PLATFORMS, 6, 0.85),
        # sewer_02: long corridor
        (ENEMY_MELEE, SEWER_02_PLATFORMS, 7, 0.2),
        (ENEMY_RANGED, SEWER_02_PLATFORMS, 2, 0.5),
        (ENEMY_RANGED, SEWER_02_PLATFORMS, 3, 0.5),
        (ENEMY_MELEE, SEWER_02_PLATFORMS, 7, 0.5),
        (ENEMY_RANGED, SEWER_02_PLATFORMS, 5, 0.5),
        (ENEMY_MELEE, SEWER_02_PLATFORMS, 7, 0.75),
        (ENEMY_RANGED, SEWER_02_PLATFORMS, 6, 0.5),
        # sewer_03: drop shaft and the last corridor
        (ENEMY_RANGED, SEWER_03_PLATFORMS, 1, 0.5),
        (ENEMY_RANGED, SEWER_03_PLATFORMS, 4, 0.5),
        (ENEMY_MELEE, SEWER_03_PLATFORMS, 11, 0.15),
        (ENEMY_RANGED, SEWER_03_PLATFORMS, 5, 0.5),
        (ENEMY_MELEE, SEWER_03_PLATFORMS, 11, 0.55),
        (ENEMY_RANGED, SEWER_03_PLATFORMS, 6, 0.5),
        (ENEMY_MELEE, SEWER_03_PLATFORMS, 11, 0.8),
    )
)

_ASSET_DIRECTORY = Path(__file__).resolve().parent.parent / "assets"
_IMAGES = {}


def draw(camera_x=0, camera_y=0):
    for filename, x, bottom, width, height in _SEGMENTS:
        image = _IMAGES.get(filename)
        if image is None:
            image = load_image(str(_ASSET_DIRECTORY / filename))
            _IMAGES[filename] = image
        image.draw(
            (x + width * MAP_SCALE / 2) - camera_x,
            (bottom + height * MAP_SCALE / 2) - camera_y,
            width * MAP_SCALE,
            height * MAP_SCALE,
        )
