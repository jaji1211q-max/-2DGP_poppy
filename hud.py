"""Player HUD: 창귀 portrait, 착란 gauge and HP bar (기획서 그림 14).

A round portrait holds a skull that rises from the bottom as the player
carries more 창귀; once it is fully visible the thin red 착란 gauge above the
HP bar starts filling. The HP bar below is hatched with diagonal strokes.
"""

from pico2d import draw_circle, draw_line, draw_rectangle

from player import (
    CANVAS_HEIGHT,
    MADNESS_MAX,
    MADNESS_SAFE_SPIRIT,
    PLAYER_MAX_HEALTH,
)

HUD_MARGIN = 20
PORTRAIT_RADIUS = 34
PORTRAIT_CENTER_X = HUD_MARGIN + PORTRAIT_RADIUS
PORTRAIT_CENTER_Y = CANVAS_HEIGHT - HUD_MARGIN - PORTRAIT_RADIUS
PORTRAIT_BOTTOM = PORTRAIT_CENTER_Y - PORTRAIT_RADIUS
PORTRAIT_INNER_RADIUS = PORTRAIT_RADIUS - 3

# Both bars start just inside the portrait's right edge, as in the sketch.
BAR_LEFT = PORTRAIT_CENTER_X + PORTRAIT_RADIUS - 2
BAR_WIDTH = 200
MADNESS_BAR_HEIGHT = 7
MADNESS_BAR_BOTTOM = PORTRAIT_CENTER_Y + 5
HEALTH_BAR_HEIGHT = 18
HEALTH_BAR_TOP = PORTRAIT_CENTER_Y - 1
HEALTH_BAR_BOTTOM = HEALTH_BAR_TOP - HEALTH_BAR_HEIGHT
HATCH_SPACING = 12
HATCH_SLANT = 9

FRAME_COLOR = (232, 232, 232)
PORTRAIT_BACKGROUND = (24, 26, 32)
BAR_BACKGROUND = (40, 43, 50)
BONE_COLOR = (226, 220, 204)
SOCKET_COLOR = (24, 26, 32)
MADNESS_COLOR = (226, 38, 44)
HEALTH_COLOR = (196, 72, 78)
HATCH_COLOR = (70, 18, 24)
MADNESS_SHAKE_RATIO = 0.75

# '#' bone, 'o' eye socket, 'n' nose, '.' empty. Row 0 is the top.
SKULL_PIXELS = (
    "..#######..",
    ".#########.",
    "###########",
    "##ooo#ooo##",
    "##ooo#ooo##",
    "##ooo#ooo##",
    "#####n#####",
    ".####n####.",
    "..#######..",
    "..#.#.#.#..",
    "..#######..",
)
SKULL_CELL = 4
SKULL_WIDTH = len(SKULL_PIXELS[0]) * SKULL_CELL
SKULL_HEIGHT = len(SKULL_PIXELS) * SKULL_CELL
# Fully risen, the skull sits a little below the portrait's centre.
SKULL_REST_BOTTOM = PORTRAIT_CENTER_Y - SKULL_HEIGHT / 2 - 3
SKULL_HIDDEN_BOTTOM = PORTRAIT_BOTTOM - SKULL_HEIGHT


def skull_emergence(spirit):
    """0 = hidden below the frame, 1 = fully risen (when 착란 starts)."""
    return min(max(spirit / (MADNESS_SAFE_SPIRIT + 1), 0.0), 1.0)


def _eye_color(madness_ratio):
    return tuple(
        round(socket + (glow - socket) * madness_ratio)
        for socket, glow in zip(SOCKET_COLOR, MADNESS_COLOR)
    )


def _inside_portrait(x, y):
    dx = x - PORTRAIT_CENTER_X
    dy = y - PORTRAIT_CENTER_Y
    return dx * dx + dy * dy <= PORTRAIT_INNER_RADIUS ** 2


def _draw_skull(spirit, madness_ratio, time):
    emergence = skull_emergence(spirit)
    if emergence <= 0:
        return
    bottom = SKULL_HIDDEN_BOTTOM + emergence * (
        SKULL_REST_BOTTOM - SKULL_HIDDEN_BOTTOM
    )
    left = PORTRAIT_CENTER_X - SKULL_WIDTH / 2
    if madness_ratio >= MADNESS_SHAKE_RATIO:
        left += 1 if int(time * 30) % 2 else -1
    colors = {
        "#": BONE_COLOR,
        "o": _eye_color(madness_ratio),
        "n": SOCKET_COLOR,
    }
    rows = len(SKULL_PIXELS)
    for row_index, row in enumerate(SKULL_PIXELS):
        cell_bottom = bottom + (rows - 1 - row_index) * SKULL_CELL
        cell_middle_y = cell_bottom + SKULL_CELL / 2
        # Merge horizontal runs of one colour, clipped to the round frame.
        run_start = None
        run_symbol = None
        for column in range(len(row) + 1):
            symbol = row[column] if column < len(row) else "."
            cell_left = left + column * SKULL_CELL
            if symbol != "." and not _inside_portrait(
                cell_left + SKULL_CELL / 2,
                cell_middle_y,
            ):
                symbol = "."
            if symbol == run_symbol:
                continue
            if run_symbol not in (None, "."):
                draw_rectangle(
                    left + run_start * SKULL_CELL,
                    cell_bottom,
                    cell_left - 1,
                    cell_bottom + SKULL_CELL - 1,
                    *colors[run_symbol],
                    filled=True,
                )
            run_start = column
            run_symbol = symbol


def _draw_portrait(player):
    madness_ratio = player.madness / MADNESS_MAX
    draw_circle(
        PORTRAIT_CENTER_X,
        PORTRAIT_CENTER_Y,
        PORTRAIT_RADIUS,
        *PORTRAIT_BACKGROUND,
        filled=True,
    )
    _draw_skull(player.spirit, madness_ratio, player.animation_time)
    for radius in (PORTRAIT_RADIUS, PORTRAIT_RADIUS - 1):
        draw_circle(
            PORTRAIT_CENTER_X,
            PORTRAIT_CENTER_Y,
            radius,
            *FRAME_COLOR,
        )


def _draw_madness_bar(player):
    top = MADNESS_BAR_BOTTOM + MADNESS_BAR_HEIGHT
    draw_rectangle(
        BAR_LEFT,
        MADNESS_BAR_BOTTOM,
        BAR_LEFT + BAR_WIDTH,
        top,
        *BAR_BACKGROUND,
        filled=True,
    )
    fill_width = BAR_WIDTH * min(player.madness / MADNESS_MAX, 1.0)
    if fill_width > 0:
        draw_rectangle(
            BAR_LEFT,
            MADNESS_BAR_BOTTOM,
            BAR_LEFT + fill_width,
            top,
            *MADNESS_COLOR,
            filled=True,
        )
    draw_rectangle(
        BAR_LEFT,
        MADNESS_BAR_BOTTOM,
        BAR_LEFT + BAR_WIDTH,
        top,
        *MADNESS_COLOR,
    )


def _draw_health_bar(player):
    draw_rectangle(
        BAR_LEFT,
        HEALTH_BAR_BOTTOM,
        BAR_LEFT + BAR_WIDTH,
        HEALTH_BAR_TOP,
        *BAR_BACKGROUND,
        filled=True,
    )
    health_ratio = min(max(player.health / PLAYER_MAX_HEALTH, 0.0), 1.0)
    fill_right = BAR_LEFT + BAR_WIDTH * health_ratio
    if health_ratio > 0:
        draw_rectangle(
            BAR_LEFT,
            HEALTH_BAR_BOTTOM,
            fill_right,
            HEALTH_BAR_TOP,
            *HEALTH_COLOR,
            filled=True,
        )
        stroke_x = BAR_LEFT + 4
        while stroke_x + HATCH_SLANT <= fill_right - 2:
            draw_line(
                stroke_x,
                HEALTH_BAR_BOTTOM + 2,
                stroke_x + HATCH_SLANT,
                HEALTH_BAR_TOP - 2,
                *HATCH_COLOR,
            )
            stroke_x += HATCH_SPACING
    draw_rectangle(
        BAR_LEFT,
        HEALTH_BAR_BOTTOM,
        BAR_LEFT + BAR_WIDTH,
        HEALTH_BAR_TOP,
        *FRAME_COLOR,
    )


def draw_player_status(player):
    """Draw the portrait and bars in the upper-left corner."""
    # Bars first so the portrait frame overlaps their left ends.
    _draw_madness_bar(player)
    _draw_health_bar(player)
    _draw_portrait(player)
