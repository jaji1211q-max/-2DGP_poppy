"""In-game HUD (기획서 그림 14 창귀/착란 UI, 그림 23 HUD).

Bottom-left corner, left to right:
  * 창귀 portrait - a skull rises from the bottom as more 창귀 is carried;
    once fully visible the 착란 gauge starts filling. Small pips above it
    show the exact 창귀 count.
  * 착란 gauge (thin red bar) over the hatched HP bar.
  * Above the bars: the two spells of the weapon in hand (large) and the
    two spells of the stowed weapon (small, greyed out).
  * 총 잔탄수: a vertical magazine gauge at the right end of the bars.
The mouse cursor is replaced by a crosshair; while 강 is active a small
"강" badge with its remaining time follows the cursor.
"""

from math import exp

import pico2d.pico2d as _pico2d_core
from pico2d import draw_circle, draw_line, draw_rectangle
from sdl2 import (
    SDL_BLENDMODE_BLEND,
    SDL_BLENDMODE_NONE,
    SDL_SetRenderDrawBlendMode,
)

import text
from player import (
    CANVAS_HEIGHT,
    FULL_RELOAD_DURATION,
    GUN_MAGAZINE_SIZE,
    GUN_MODE_POSSESSED,
    GUN_RELOAD_DURATION,
    JEOL_COOLDOWN_DURATION,
    KANG_DURATION,
    MADNESS_MAX,
    MADNESS_SAFE_SPIRIT,
    PLAYER_MAX_HEALTH,
    SPIRIT_COST,
    SPIRIT_MAX,
    WEAPON_GUN,
    WEAPON_SWORD,
)

HUD_MARGIN = 20
PORTRAIT_RADIUS = 34
PORTRAIT_CENTER_X = HUD_MARGIN + PORTRAIT_RADIUS
PORTRAIT_CENTER_Y = HUD_MARGIN + PORTRAIT_RADIUS
PORTRAIT_BOTTOM = PORTRAIT_CENTER_Y - PORTRAIT_RADIUS
PORTRAIT_TOP = PORTRAIT_CENTER_Y + PORTRAIT_RADIUS
PORTRAIT_INNER_RADIUS = PORTRAIT_RADIUS - 3

SPIRIT_PIP_SIZE = 9
SPIRIT_PIP_SPACING = 13
SPIRIT_PIP_BOTTOM = PORTRAIT_TOP + 8

# Both bars start just inside the portrait's right edge, as in the sketch.
BAR_LEFT = PORTRAIT_CENTER_X + PORTRAIT_RADIUS - 2
BAR_WIDTH = 290
BAR_RIGHT = BAR_LEFT + BAR_WIDTH
MADNESS_BAR_HEIGHT = 7
MADNESS_BAR_BOTTOM = PORTRAIT_CENTER_Y + 5
MADNESS_BAR_TOP = MADNESS_BAR_BOTTOM + MADNESS_BAR_HEIGHT
HEALTH_BAR_HEIGHT = 18
HEALTH_BAR_TOP = PORTRAIT_CENTER_Y - 1
HEALTH_BAR_BOTTOM = HEALTH_BAR_TOP - HEALTH_BAR_HEIGHT
HATCH_SPACING = 12
HATCH_SLANT = 9

SPELL_BOTTOM = MADNESS_BAR_TOP + 12
ACTIVE_SPELL_SIZE = 42
ACTIVE_SPELL_GAP = 8
STANDBY_SPELL_SIZE = 30
STANDBY_SPELL_GAP = 6
ACTIVE_SPELL_LEFT = BAR_LEFT + 14
STANDBY_SPELL_LEFT = (
    ACTIVE_SPELL_LEFT + 2 * ACTIVE_SPELL_SIZE + ACTIVE_SPELL_GAP + 26
)

AMMO_LEFT = BAR_RIGHT + 18
AMMO_WIDTH = 18
AMMO_BOTTOM = HUD_MARGIN
AMMO_HEIGHT = 112
AMMO_CELL_GAP = 3

CROSSHAIR_RADIUS = 9
CROSSHAIR_ARM = 15
KANG_BADGE_RADIUS = 14
KANG_BADGE_OFFSET = (18, -30)

FRAME_COLOR = (232, 232, 232)
PORTRAIT_BACKGROUND = (24, 26, 32)
BAR_BACKGROUND = (40, 43, 50)
BONE_COLOR = (226, 220, 204)
SOCKET_COLOR = (24, 26, 32)
MADNESS_COLOR = (226, 38, 44)
HEALTH_COLOR = (196, 72, 78)
HATCH_COLOR = (70, 18, 24)
HEALTH_TRAIL_COLOR = (240, 214, 200)
SPIRIT_COLOR = (166, 112, 224)
EMPTY_COLOR = (64, 69, 76)
SPELL_BACKGROUND = (30, 33, 40)
SPELL_COOLDOWN_COLOR = (12, 13, 16)
STANDBY_FRAME_COLOR = (130, 134, 142)
STANDBY_TEXT_COLOR = (130, 134, 142)
LOCKED_TEXT_COLOR = (96, 100, 108)
KANG_COLOR = (94, 196, 132)
NO_SPIRIT_COLOR = (226, 38, 44)
AMMO_COLOR = (236, 201, 102)
POSSESSED_AMMO_COLOR = (166, 112, 224)
RELOAD_COLOR = (120, 104, 60)
CROSSHAIR_COLOR = (245, 245, 245)
MADNESS_SHAKE_RATIO = 0.75
# The HUD fades when the player walks behind it, so they are never hidden.
HUD_HIDDEN_OPACITY = 0.3
HUD_FADE_RATE = 10.0
# Lost HP lingers as a pale bar, then drains away, so hits read clearly.
HEALTH_TRAIL_HOLD = 0.45
HEALTH_TRAIL_RATE = 6.0

# (name, key) per weapon. 붐 and 풀 리로드 are planned but not in the beta,
# so they are shown locked.
WEAPON_SPELLS = {
    WEAPON_SWORD: (("절", "Q"), ("강", "F")),
    WEAPON_GUN: (("붐", "Q"), ("풀리로드", "F")),
}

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


class _HealthTrail:
    """Pale bar showing recently lost HP: holds briefly, then drains."""

    def __init__(self):
        self.player = None
        self.value = 0.0
        self.last_health = 0.0
        self.hold = 0.0

    def update(self, player, delta_time):
        if (
            self.player is not player
            or player.health >= self.value
            or player.health > self.last_health
        ):
            self.player = player
            self.value = player.health
            self.last_health = player.health
            self.hold = 0.0
            return
        if player.health < self.last_health:
            # Every new hit restarts the hold, so combos stay readable.
            self.hold = HEALTH_TRAIL_HOLD
        self.last_health = player.health
        if self.hold > 0:
            self.hold = max(0.0, self.hold - delta_time)
            return
        self.value = player.health + (self.value - player.health) * exp(
            -HEALTH_TRAIL_RATE * delta_time
        )
        if self.value - player.health < 0.05:
            self.value = player.health

    def value_for(self, player):
        return self.value if self.player is player else player.health


_health_trail = _HealthTrail()
# Current HUD opacity (eased) and the opacity used by the draw helpers.
_hud_opacity = 1.0
_draw_opacity = 1.0


def hud_bounds():
    """Screen rectangle (left, bottom, right, top) the HUD covers."""
    return (
        HUD_MARGIN,
        HUD_MARGIN,
        AMMO_LEFT + AMMO_WIDTH,
        max(
            SPELL_BOTTOM + ACTIVE_SPELL_SIZE,
            SPIRIT_PIP_BOTTOM + SPIRIT_PIP_SIZE,
            AMMO_BOTTOM + AMMO_HEIGHT,
        ),
    )


def update_hud(player, delta_time, player_screen_bounds=None):
    """Advance HUD animations: the trailing damage bar, and fading out
    while ``player_screen_bounds`` overlaps the HUD."""
    global _hud_opacity
    _health_trail.update(player, delta_time)
    hidden = False
    if player_screen_bounds is not None:
        left, bottom, right, top = player_screen_bounds
        hud_left, hud_bottom, hud_right, hud_top = hud_bounds()
        hidden = (
            left < hud_right and right > hud_left
            and bottom < hud_top and top > hud_bottom
        )
    target = HUD_HIDDEN_OPACITY if hidden else 1.0
    _hud_opacity = target + (_hud_opacity - target) * exp(
        -HUD_FADE_RATE * delta_time
    )


def hud_opacity():
    return _hud_opacity


# Draw helpers: every HUD primitive goes through these so the whole HUD can
# be drawn translucent.
def _alpha():
    return int(255 * _draw_opacity)


def _rect(*args, **kwargs):
    draw_rectangle(*args, a=_alpha(), **kwargs)


def _circle(*args, **kwargs):
    draw_circle(*args, a=_alpha(), **kwargs)


def _line(*args, **kwargs):
    draw_line(*args, a=_alpha(), **kwargs)


def _text(*args, **kwargs):
    text.draw_text(*args, opacity=_draw_opacity, **kwargs)


def skull_emergence(spirit):
    """0 = hidden below the frame, 1 = fully risen (when 착란 starts)."""
    return min(max(spirit / (MADNESS_SAFE_SPIRIT + 1), 0.0), 1.0)


def _clamp01(value):
    return min(max(value, 0.0), 1.0)


def _blend(color_a, color_b, ratio):
    return tuple(
        round(a + (b - a) * ratio) for a, b in zip(color_a, color_b)
    )


def _inside_portrait(x, y):
    dx = x - PORTRAIT_CENTER_X
    dy = y - PORTRAIT_CENTER_Y
    return dx * dx + dy * dy <= PORTRAIT_INNER_RADIUS ** 2


def _outline(left, bottom, right, top, color, thickness=1):
    for inset in range(thickness):
        _rect(
            left + inset,
            bottom + inset,
            right - inset,
            top - inset,
            *color,
        )


# --- 창귀 portrait --------------------------------------------------------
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
        "o": _blend(SOCKET_COLOR, MADNESS_COLOR, madness_ratio),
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
                _rect(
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
    madness_ratio = _clamp01(player.madness / MADNESS_MAX)
    _circle(
        PORTRAIT_CENTER_X,
        PORTRAIT_CENTER_Y,
        PORTRAIT_RADIUS,
        *PORTRAIT_BACKGROUND,
        filled=True,
    )
    _draw_skull(player.spirit, madness_ratio, player.animation_time)
    for radius in (PORTRAIT_RADIUS, PORTRAIT_RADIUS - 1):
        _circle(
            PORTRAIT_CENTER_X,
            PORTRAIT_CENTER_Y,
            radius,
            *FRAME_COLOR,
        )


def _draw_spirit_pips(player):
    for index in range(SPIRIT_MAX):
        left = HUD_MARGIN + index * SPIRIT_PIP_SPACING
        _rect(
            left,
            SPIRIT_PIP_BOTTOM,
            left + SPIRIT_PIP_SIZE,
            SPIRIT_PIP_BOTTOM + SPIRIT_PIP_SIZE,
            *(SPIRIT_COLOR if index < player.spirit else EMPTY_COLOR),
            filled=True,
        )


# --- 착란 / HP bars -------------------------------------------------------
def _draw_madness_bar(player):
    _rect(
        BAR_LEFT,
        MADNESS_BAR_BOTTOM,
        BAR_RIGHT,
        MADNESS_BAR_TOP,
        *BAR_BACKGROUND,
        filled=True,
    )
    fill_width = BAR_WIDTH * _clamp01(player.madness / MADNESS_MAX)
    if fill_width > 0:
        _rect(
            BAR_LEFT,
            MADNESS_BAR_BOTTOM,
            BAR_LEFT + fill_width,
            MADNESS_BAR_TOP,
            *MADNESS_COLOR,
            filled=True,
        )
    _outline(BAR_LEFT, MADNESS_BAR_BOTTOM, BAR_RIGHT, MADNESS_BAR_TOP,
             MADNESS_COLOR)


def _draw_health_bar(player):
    _rect(
        BAR_LEFT,
        HEALTH_BAR_BOTTOM,
        BAR_RIGHT,
        HEALTH_BAR_TOP,
        *BAR_BACKGROUND,
        filled=True,
    )
    health_ratio = _clamp01(player.health / PLAYER_MAX_HEALTH)
    fill_right = BAR_LEFT + BAR_WIDTH * health_ratio
    trail_ratio = _clamp01(
        _health_trail.value_for(player) / PLAYER_MAX_HEALTH
    )
    if trail_ratio > health_ratio:
        _rect(
            fill_right,
            HEALTH_BAR_BOTTOM,
            BAR_LEFT + BAR_WIDTH * trail_ratio,
            HEALTH_BAR_TOP,
            *HEALTH_TRAIL_COLOR,
            filled=True,
        )
    if health_ratio > 0:
        _rect(
            BAR_LEFT,
            HEALTH_BAR_BOTTOM,
            fill_right,
            HEALTH_BAR_TOP,
            *HEALTH_COLOR,
            filled=True,
        )
        stroke_x = BAR_LEFT + 4
        while stroke_x + HATCH_SLANT <= fill_right - 2:
            _line(
                stroke_x,
                HEALTH_BAR_BOTTOM + 2,
                stroke_x + HATCH_SLANT,
                HEALTH_BAR_TOP - 2,
                *HATCH_COLOR,
            )
            stroke_x += HATCH_SPACING
    _outline(BAR_LEFT, HEALTH_BAR_BOTTOM, BAR_RIGHT, HEALTH_BAR_TOP,
             FRAME_COLOR)
    _text(
        "HP",
        (BAR_LEFT + BAR_RIGHT) / 2,
        (HEALTH_BAR_BOTTOM + HEALTH_BAR_TOP) / 2,
        13,
        FRAME_COLOR,
        align=text.ALIGN_CENTER,
        bold=True,
    )


# --- spells -----------------------------------------------------------------
def spell_states(player, weapon, has_mark=False):
    """Return [(name, key, state, ratio)] for the two spells of ``weapon``.

    state is one of "ready", "cooldown" (ratio = remaining), "active"
    (ratio = remaining duration), "no_spirit" or "locked". 붐 needs a 창귀
    mark (``has_mark``) instead of 창귀, and shows "no_spirit" without one.
    """
    states = []
    has_spirit = player.spirit >= SPIRIT_COST
    for name, key in WEAPON_SPELLS[weapon]:
        if key is None:
            states.append((name, key, "locked", 0.0))
        elif name == "절":
            ratio = _clamp01(
                player.jeol_cooldown_remaining / JEOL_COOLDOWN_DURATION
            )
            if ratio > 0:
                states.append((name, key, "cooldown", ratio))
            else:
                # A possessed-shot mark lets 절 dash for free.
                states.append((name, key, "ready", 0.0))
        elif name == "붐":
            states.append(
                (name, key, "ready" if has_mark else "no_spirit", 0.0)
            )
        else:
            if name == "풀리로드":
                ratio = _clamp01(
                    player.full_reload_time_remaining / FULL_RELOAD_DURATION
                )
            else:
                ratio = _clamp01(player.kang_time_remaining / KANG_DURATION)
            if ratio > 0:
                states.append((name, key, "active", ratio))
            elif has_spirit:
                states.append((name, key, "ready", 0.0))
            else:
                states.append((name, key, "no_spirit", 0.0))
    return states


def _draw_spell(left, size, name, key, state, ratio, standby):
    bottom = SPELL_BOTTOM
    right = left + size
    top = bottom + size
    _rect(left, bottom, right, top, *SPELL_BACKGROUND, filled=True)
    if state == "cooldown":
        _rect(
            left,
            top - size * ratio,
            right,
            top,
            *SPELL_COOLDOWN_COLOR,
            filled=True,
        )
    elif state == "active":
        _rect(
            left,
            bottom,
            left + size * ratio,
            bottom + 4,
            *KANG_COLOR,
            filled=True,
        )

    if standby:
        frame_color = STANDBY_FRAME_COLOR
        text_color = STANDBY_TEXT_COLOR
    elif state == "active":
        frame_color = KANG_COLOR
        text_color = KANG_COLOR
    elif state == "no_spirit":
        frame_color = NO_SPIRIT_COLOR
        text_color = STANDBY_TEXT_COLOR
    elif state == "locked":
        frame_color = STANDBY_FRAME_COLOR
        text_color = LOCKED_TEXT_COLOR
    elif state == "cooldown":
        frame_color = FRAME_COLOR
        text_color = STANDBY_TEXT_COLOR
    else:
        frame_color = FRAME_COLOR
        text_color = FRAME_COLOR
    _outline(left, bottom, right, top, frame_color,
             thickness=1 if standby else 2)

    _text(
        name,
        left + size / 2,
        bottom + size / 2 + (0 if standby or key is None else 3),
        13 if standby else 18,
        text_color,
        align=text.ALIGN_CENTER,
        bold=True,
        max_width=size - 6,
    )
    if key is not None and not standby:
        _text(key, right - 4, bottom + 8, 10, text_color,
                       align=text.ALIGN_RIGHT)


def _draw_spells(player, has_mark=False):
    standby_weapon = (
        WEAPON_GUN if player.weapon == WEAPON_SWORD else WEAPON_SWORD
    )
    for index, spell in enumerate(
        spell_states(player, player.weapon, has_mark)
    ):
        left = ACTIVE_SPELL_LEFT + index * (
            ACTIVE_SPELL_SIZE + ACTIVE_SPELL_GAP
        )
        _draw_spell(left, ACTIVE_SPELL_SIZE, *spell, standby=False)
    for index, spell in enumerate(
        spell_states(player, standby_weapon, has_mark)
    ):
        left = STANDBY_SPELL_LEFT + index * (
            STANDBY_SPELL_SIZE + STANDBY_SPELL_GAP
        )
        _draw_spell(left, STANDBY_SPELL_SIZE, *spell, standby=True)


# --- 총 잔탄수 -------------------------------------------------------------
def _draw_ammo(player):
    right = AMMO_LEFT + AMMO_WIDTH
    top = AMMO_BOTTOM + AMMO_HEIGHT
    _rect(AMMO_LEFT, AMMO_BOTTOM, right, top, *BAR_BACKGROUND,
                   filled=True)
    cell_height = (
        AMMO_HEIGHT - AMMO_CELL_GAP * (GUN_MAGAZINE_SIZE + 1)
    ) / GUN_MAGAZINE_SIZE
    ammo_color = (
        POSSESSED_AMMO_COLOR
        if player.gun_mode == GUN_MODE_POSSESSED
        else AMMO_COLOR
    )
    if player.is_reloading:
        reload_ratio = _clamp01(
            1 - player.reload_time_remaining / GUN_RELOAD_DURATION
        )
        _rect(
            AMMO_LEFT + AMMO_CELL_GAP,
            AMMO_BOTTOM + AMMO_CELL_GAP,
            right - AMMO_CELL_GAP,
            AMMO_BOTTOM + AMMO_CELL_GAP
            + (AMMO_HEIGHT - 2 * AMMO_CELL_GAP) * reload_ratio,
            *RELOAD_COLOR,
            filled=True,
        )
    else:
        for index in range(player.ammo):
            cell_bottom = AMMO_BOTTOM + AMMO_CELL_GAP + index * (
                cell_height + AMMO_CELL_GAP
            )
            _rect(
                AMMO_LEFT + AMMO_CELL_GAP,
                cell_bottom,
                right - AMMO_CELL_GAP,
                cell_bottom + cell_height,
                *ammo_color,
                filled=True,
            )
    _outline(AMMO_LEFT, AMMO_BOTTOM, right, top,
             FRAME_COLOR if player.weapon == WEAPON_GUN
             else STANDBY_FRAME_COLOR)


# --- cursor -----------------------------------------------------------------
def _draw_cursor(player):
    x = player.mouse_x
    y = CANVAS_HEIGHT - player.mouse_y
    _circle(x, y, CROSSHAIR_RADIUS, *CROSSHAIR_COLOR)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        _line(
            x + dx * 4,
            y + dy * 4,
            x + dx * CROSSHAIR_ARM,
            y + dy * CROSSHAIR_ARM,
            *CROSSHAIR_COLOR,
        )
    kang_ratio = _clamp01(player.kang_time_remaining / KANG_DURATION)
    if kang_ratio > 0:
        badge_x = x + KANG_BADGE_OFFSET[0]
        badge_y = y + KANG_BADGE_OFFSET[1]
        _circle(badge_x, badge_y, KANG_BADGE_RADIUS, *SPELL_BACKGROUND,
                    filled=True)
        # Remaining time drains the coloured ring from full to a sliver.
        _circle(badge_x, badge_y, KANG_BADGE_RADIUS, *KANG_COLOR)
        _rect(
            badge_x - KANG_BADGE_RADIUS,
            badge_y - KANG_BADGE_RADIUS - 5,
            badge_x - KANG_BADGE_RADIUS + 2 * KANG_BADGE_RADIUS * kang_ratio,
            badge_y - KANG_BADGE_RADIUS - 3,
            *KANG_COLOR,
            filled=True,
        )
        _text("강", badge_x, badge_y, 13, KANG_COLOR,
                       align=text.ALIGN_CENTER, bold=True)


def draw_hud(player, show_cursor=True, has_mark=False):
    """Draw the whole player HUD (bottom-left) and the crosshair."""
    global _draw_opacity
    renderer = getattr(_pico2d_core, "renderer", None)
    _draw_opacity = min(_hud_opacity, 1.0)
    translucent = _draw_opacity < 0.995 and renderer
    if translucent:
        SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND)
    else:
        _draw_opacity = 1.0
    try:
        _draw_spells(player, has_mark)
        _draw_ammo(player)
        # Bars before the portrait so its frame overlaps their left ends.
        _draw_madness_bar(player)
        _draw_health_bar(player)
        _draw_portrait(player)
        _draw_spirit_pips(player)
    finally:
        _draw_opacity = 1.0
        if translucent:
            SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_NONE)
    if show_cursor:
        _draw_cursor(player)
