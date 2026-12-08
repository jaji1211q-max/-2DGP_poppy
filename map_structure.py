from pathlib import Path

from pico2d import load_image


CANVAS_WIDTH = 1200
FLOOR_HEIGHT = 80
SEWER_01_WIDTH = 268
MAP_SCALE = (CANVAS_WIDTH / 2) / SEWER_01_WIDTH

SEWER_02_WIDTH = 1171 * MAP_SCALE
SEWER_02_HEIGHT = 203 * MAP_SCALE
SEWER_02_BOTTOM = FLOOR_HEIGHT - (203 - 175) * MAP_SCALE
SEWER_02_TOP = SEWER_02_BOTTOM + SEWER_02_HEIGHT

SEWER_01_HEIGHT = 411 * MAP_SCALE
SEWER_01_BOTTOM = SEWER_02_TOP
SEWER_01_TOP = SEWER_01_BOTTOM + SEWER_01_HEIGHT

SEWER_03_VERTICAL_WIDTH = 203 * MAP_SCALE
SEWER_03_VERTICAL_HEIGHT = 456 * MAP_SCALE
SEWER_03_VERTICAL_X = SEWER_02_WIDTH
SEWER_03_VERTICAL_TOP = SEWER_02_TOP
SEWER_03_VERTICAL_BOTTOM = SEWER_03_VERTICAL_TOP - SEWER_03_VERTICAL_HEIGHT

SEWER_03_HORIZONTAL_WIDTH = 630 * MAP_SCALE
SEWER_03_HORIZONTAL_HEIGHT = 192 * MAP_SCALE
SEWER_03_HORIZONTAL_X = SEWER_03_VERTICAL_X
SEWER_03_HORIZONTAL_TOP = SEWER_03_VERTICAL_BOTTOM
SEWER_03_HORIZONTAL_BOTTOM = (
    SEWER_03_HORIZONTAL_TOP - SEWER_03_HORIZONTAL_HEIGHT
)

MAP_WIDTH = SEWER_03_HORIZONTAL_X + SEWER_03_HORIZONTAL_WIDTH
MAP_BOTTOM = SEWER_03_HORIZONTAL_BOTTOM
MAP_TOP = SEWER_01_TOP

_ASSET_DIRECTORY = Path(__file__).resolve().parent / "assets"
_IMAGES = {}


def _platforms(image_x, image_bottom, image_height, ledges):
    return tuple(
        (
            image_x + left * MAP_SCALE,
            image_x + right * MAP_SCALE,
            image_bottom + (image_height - surface_y) * MAP_SCALE,
        )
        for left, right, surface_y in ledges
    )


SEWER_01_PLATFORMS = _platforms(
    0,
    SEWER_01_BOTTOM,
    411,
    (
        (16, 145, 137),
        (119, 264, 220),
        (16, 145, 292),
        (149, 265, 358),
    ),
)
SEWER_02_PLATFORMS = _platforms(
    0,
    SEWER_02_BOTTOM,
    203,
    (
        (0, 82, 70),
        (100, 211, 20),
        (0, 103, 130),
        (300, 495, 111),
        (440, 557, 158),
        (578, 664, 99),
        (640, 758, 137),
        (719, 861, 59),
        (942, 1012, 98),
        (1080, 1171, 97),
        (0, 1171, 175),
    ),
)
SEWER_03_VERTICAL_PLATFORMS = _platforms(
    SEWER_03_VERTICAL_X,
    SEWER_03_VERTICAL_BOTTOM,
    456,
    (
        (0, 106, 108),
        (87, 201, 99),
        (113, 203, 185),
        (49, 154, 257),
        (97, 203, 365),
    ),
)
SEWER_03_HORIZONTAL_PLATFORMS = _platforms(
    SEWER_03_HORIZONTAL_X,
    SEWER_03_HORIZONTAL_BOTTOM,
    192,
    (
        (44, 159, 96),
        (121, 320, 125),
        (535, 630, 113),
        (0, 630, 175),
    ),
)

MAP_PLATFORMS = (
    SEWER_01_PLATFORMS
    + SEWER_02_PLATFORMS
    + SEWER_03_VERTICAL_PLATFORMS
    + SEWER_03_HORIZONTAL_PLATFORMS
)

PLAYER_START_X = 100
PLAYER_START_Y = SEWER_01_PLATFORMS[0][2]
MELEE_ENEMY_START_X = 280
MELEE_ENEMY_START_Y = PLAYER_START_Y
RANGED_ENEMY_START_X = 1100
RANGED_ENEMY_START_Y = max(
    surface_y
    for left, right, surface_y in MAP_PLATFORMS
    if left <= RANGED_ENEMY_START_X <= right
)
TRAINING_TARGET_START_X = 800
TRAINING_TARGET_START_Y = max(
    surface_y
    for left, right, surface_y in MAP_PLATFORMS
    if left <= TRAINING_TARGET_START_X <= right
)

_BACKGROUND_SEGMENTS = (
    ("sewer_01.png", 0, SEWER_01_BOTTOM, 268, 411),
    ("sewer_02.png", 0, SEWER_02_BOTTOM, 1171, 203),
    (
        "sewer_03_vertical.png",
        SEWER_03_VERTICAL_X,
        SEWER_03_VERTICAL_BOTTOM,
        203,
        456,
    ),
    (
        "sewer_03_horizontal.png",
        SEWER_03_HORIZONTAL_X,
        SEWER_03_HORIZONTAL_BOTTOM,
        630,
        192,
    ),
)

MAP_REGIONS = tuple(
    (
        x,
        x + width * MAP_SCALE,
        bottom,
        bottom + height * MAP_SCALE,
    )
    for _, x, bottom, width, height in _BACKGROUND_SEGMENTS
)


def draw(camera_x=0, camera_y=0):
    for filename, x, bottom, width, height in _BACKGROUND_SEGMENTS:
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
