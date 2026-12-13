"""Step-by-step tutorial played in the tutorial room (tutorial_map).

Each step shows a short instruction panel and watches the world for the
action it teaches. 창귀 and spell steps use the training dummy the player
spawns with the 1 key. Steps that only explain something wait for Enter.
"""

from collections import Counter

from pico2d import SDL_KEYDOWN, SDLK_KP_ENTER, SDLK_RETURN

import core.text as text
import maps.tutorial_map as tutorial_map
from player.player import (
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    GUN_MODE_NORMAL,
    PLAYER_MAX_HEALTH,
    WEAPON_GUN,
    WEAPON_SWORD,
)
from core.sprites import draw_translucent_rectangle

MOVE_DISTANCE = 500.0
SPIRIT_GOAL = 3
# Spell steps start with at least this many 창귀 so they cannot get stuck.
SPELL_STEP_SPIRIT = 3
CLEAR_DELAY = 0.9

PANEL_WIDTH = 760
PANEL_TOP = CANVAS_HEIGHT - 18
PANEL_PADDING = 16
TITLE_SIZE = 20
LINE_SIZE = 15
LINE_GAP = 24
PANEL_COLOR = (0, 0, 0, 175)
TITLE_COLOR = (235, 225, 205)
LINE_COLOR = (205, 210, 215)
PROGRESS_COLOR = (166, 112, 224)
CLEAR_COLOR = (120, 220, 140)
HINT_COLOR = (226, 90, 90)
CONFIRM_TEXT = "Enter를 눌러 계속"


class Step:
    def __init__(self, title, lines, check=None, progress=None,
                 on_start=None):
        self.title = title
        self.lines = lines
        # check(world, tutorial) -> bool. None: wait for Enter.
        self.check = check
        self.progress = progress
        self.on_start = on_start

    @property
    def needs_confirm(self):
        return self.check is None


def _hold(weapon):
    def start(world, tutorial):
        player = world.player
        if player.weapon != weapon:
            player.switch_weapon()
        if weapon == WEAPON_GUN:
            player.gun_mode = GUN_MODE_NORMAL
        player.spirit = max(player.spirit, SPELL_STEP_SPIRIT)
    return start


def _start_spirit_step(world, tutorial):
    _hold(WEAPON_SWORD)(world, tutorial)
    world.player.spirit = 0


def _start_possessed_step(world, tutorial):
    _hold(WEAPON_GUN)(world, tutorial)


def _start_boom_step(world, tutorial):
    player = world.player
    if player.weapon != WEAPON_GUN:
        player.switch_weapon()
    player.spirit = max(player.spirit, SPELL_STEP_SPIRIT)


def _on_high_platform(world, tutorial):
    player = world.player
    left, right, surface_y = tutorial_map.HIGH_PLATFORM
    return (
        player.is_grounded
        and abs(player.y - surface_y) < 1
        and left <= player.x <= right
    )


def build_steps():
    return [
        Step(
            "이동",
            ["A / D (또는 ← / →) 로 좌우로 움직여 보세요."],
            check=lambda world, t: t.moved >= MOVE_DISTANCE,
            progress=lambda world, t: (
                f"{int(min(t.moved / MOVE_DISTANCE, 1) * 100)}%"
            ),
        ),
        Step(
            "점프",
            [
                "Space로 점프합니다. 공중에서 한 번 더 누르면 2단 점프.",
                "앞쪽의 높은 발판에 올라가 보세요.",
            ],
            check=_on_high_platform,
        ),
        Step(
            "검과 창귀",
            [
                "왼쪽 클릭으로 검을 휘두릅니다.",
                "1 키를 누르면 마우스 위치에 훈련용 더미가 생깁니다.",
                "더미를 처치하면 창귀를 얻습니다. 창귀를 모아 보세요.",
            ],
            check=lambda world, t: world.player.spirit >= SPIRIT_GOAL,
            progress=lambda world, t: (
                f"창귀 {min(world.player.spirit, SPIRIT_GOAL)} / {SPIRIT_GOAL}"
            ),
            on_start=_start_spirit_step,
        ),
        Step(
            "창귀와 착란",
            [
                "창귀는 요술에 쓰는 자원이며 최대 15개까지 모을 수 있습니다.",
                "왼쪽 아래 초상화의 해골이 떠오를수록 창귀가 많다는 뜻입니다.",
                "9개를 넘게 지니면 착란 게이지가 차고,",
                "가득 차면 피해를 입고 잠시 기절합니다.",
            ],
        ),
        Step(
            "요술: 절",
            [
                "검을 든 상태에서 Q: 마우스 방향으로 돌진하며 경로를 벱니다.",
                "창귀 1개를 씁니다. 1 키로 더미를 만들고 절로 베어 보세요.",
            ],
            check=lambda world, t: t.count(world, "jeol_hits") >= 1,
            on_start=_hold(WEAPON_SWORD),
        ),
        Step(
            "요술: 강",
            [
                "검을 든 상태에서 F: 창귀 1개로 8초 동안 검이 강해지고",
                "벤 대상에게 지속 피해를 줍니다. 강을 켜고 더미를 베어 보세요.",
            ],
            check=lambda world, t: t.count(world, "kang_hits") >= 1,
            on_start=_hold(WEAPON_SWORD),
        ),
        Step(
            "총",
            [
                "마우스 휠로 무기를 바꿉니다. 총은 왼쪽 클릭으로 쏘고 R로 재장전.",
                "총으로 더미를 맞혀 보세요.",
            ],
            check=lambda world, t: t.count(world, "gun_hits") >= 1,
        ),
        Step(
            "빙의 사격",
            [
                "총을 든 상태에서 E로 빙의 사격 모드를 켭니다.",
                "빙의 사격은 창귀 1개로 조준한 곳에 창귀 표식을 남깁니다.",
                "표식을 남겨 보세요.",
            ],
            check=lambda world, t: t.count(world, "marks_placed") >= 1,
            on_start=_start_possessed_step,
        ),
        Step(
            "요술: 붐",
            [
                "총을 든 상태에서 Q: 창귀 표식을 터뜨려 주변에 피해를 줍니다.",
                "더미 근처에 표식을 남기고 붐으로 터뜨려 보세요.",
            ],
            check=lambda world, t: t.count(world, "boom_hits") >= 1,
            on_start=_start_boom_step,
        ),
        Step(
            "요술: 풀리로드",
            [
                "총을 든 상태에서 F: 창귀 1개로 탄창을 즉시 채우고",
                "6초 동안 총의 피해가 1.5배가 됩니다. 사용해 보세요.",
            ],
            check=lambda world, t: (
                world.player.full_reload_time_remaining > 0
            ),
            on_start=_start_boom_step,
        ),
        Step(
            "튜토리얼 완료",
            [
                "기본 조작과 요술을 모두 익혔습니다!",
                "Enter를 누르면 타이틀로 돌아갑니다.",
            ],
        ),
    ]


class Tutorial:
    def __init__(self):
        self.steps = build_steps()
        self.index = 0
        self.started = False
        self.clear_time = None
        self.finished = False
        self.moved = 0.0
        self._last_x = None
        self._baseline = Counter()

    @property
    def step(self):
        return self.steps[self.index]

    @property
    def is_last_step(self):
        return self.index == len(self.steps) - 1

    def count(self, world, key):
        """How often ``key`` happened since the current step started."""
        return world.stats[key] - self._baseline[key]

    def _start_step(self, world):
        self._baseline = Counter(world.stats)
        self.clear_time = None
        if self.step.on_start is not None:
            self.step.on_start(world, self)

    def advance(self, world):
        if self.is_last_step:
            self.finished = True
            return
        self.index += 1
        self._start_step(world)

    def handle_event(self, world, event):
        if event.type != SDL_KEYDOWN or event.key not in (
            SDLK_RETURN,
            SDLK_KP_ENTER,
        ):
            return False
        if self.step.needs_confirm and self.started:
            self.advance(world)
            return True
        return False

    def update(self, world, delta_time):
        player = world.player
        if not self.started:
            self.started = True
            self._start_step(world)
        # Nothing can kill the player here.
        player.health = PLAYER_MAX_HEALTH
        if self._last_x is not None:
            self.moved += abs(player.x - self._last_x)
        self._last_x = player.x

        if self.clear_time is not None:
            self.clear_time += delta_time
            if self.clear_time >= CLEAR_DELAY:
                self.advance(world)
            return
        check = self.step.check
        if check is not None and check(world, self):
            self.clear_time = 0.0

    # --- drawing -----------------------------------------------------------
    def draw(self, world):
        step = self.step
        lines = list(step.lines)
        extra = None
        if self.clear_time is not None:
            extra = ("완료!", CLEAR_COLOR)
        elif step.needs_confirm and not self.is_last_step:
            extra = (CONFIRM_TEXT, PROGRESS_COLOR)
        elif step.progress is not None:
            extra = (step.progress(world, self), PROGRESS_COLOR)
        hint = None
        if (
            self.clear_time is None
            and step.check is not None
            and self.index >= 4
            and world.player.spirit <= 0
        ):
            hint = "창귀가 없습니다. 더미를 처치해 창귀를 모으세요."

        row_count = 1 + len(lines) + (extra is not None) + (hint is not None)
        height = PANEL_PADDING * 2 + TITLE_SIZE + (row_count - 1) * LINE_GAP
        left = CANVAS_WIDTH / 2 - PANEL_WIDTH / 2
        right = CANVAS_WIDTH / 2 + PANEL_WIDTH / 2
        bottom = PANEL_TOP - height
        draw_translucent_rectangle(left, bottom, right, PANEL_TOP,
                                   *PANEL_COLOR)

        y = PANEL_TOP - PANEL_PADDING - TITLE_SIZE / 2
        text.draw_text(
            f"튜토리얼 {self.index + 1}/{len(self.steps)} · {step.title}",
            CANVAS_WIDTH / 2, y, TITLE_SIZE, TITLE_COLOR,
            align=text.ALIGN_CENTER, bold=True,
        )
        for line in lines:
            y -= LINE_GAP
            text.draw_text(line, CANVAS_WIDTH / 2, y, LINE_SIZE, LINE_COLOR,
                           align=text.ALIGN_CENTER,
                           max_width=PANEL_WIDTH - 2 * PANEL_PADDING)
        if extra is not None:
            y -= LINE_GAP
            text.draw_text(extra[0], CANVAS_WIDTH / 2, y, LINE_SIZE,
                           extra[1], align=text.ALIGN_CENTER, bold=True)
        if hint is not None:
            y -= LINE_GAP
            text.draw_text(hint, CANVAS_WIDTH / 2, y, LINE_SIZE, HINT_COLOR,
                           align=text.ALIGN_CENTER)
