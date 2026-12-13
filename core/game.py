"""Screens around the game world: title, play, pause (ESC) and game over.

Game wraps a GameWorld and exposes the same interface the framework
drives (initialize / handle_event / update / draw / finalize). It sets
``quit_requested`` when the player chooses to leave the game.
"""

from math import exp

import pico2d.pico2d as _pico2d_core
from pico2d import (
    SDL_KEYDOWN,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEMOTION,
    SDL_BUTTON_LEFT,
    SDLK_DOWN,
    SDLK_ESCAPE,
    SDLK_KP_ENTER,
    SDLK_RETURN,
    SDLK_SPACE,
    SDLK_UP,
    SDLK_s,
    SDLK_w,
    draw_rectangle,
)
from sdl2 import SDL_DISABLE, SDL_ENABLE, SDL_ShowCursor

import maps.map_structure as map_structure
import core.savegame as savegame
import core.sprites as sprites
import core.text as text
from core.gameworld import GameWorld
from player.player import CANVAS_HEIGHT, CANVAS_WIDTH
from core.sprites import draw_translucent_rectangle

STATE_TITLE = "title"
STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_GAME_OVER = "game_over"
STATE_ENDING = "ending"

ACTION_NEW_GAME = "new_game"
ACTION_TUTORIAL = "tutorial"
ACTION_CONTINUE = "continue"
ACTION_RESUME = "resume"
ACTION_SAVE = "save"
ACTION_LOAD = "load"
ACTION_RESTART = "restart"
ACTION_TITLE = "title"
ACTION_QUIT = "quit"

# Screen changes fade through black: out, run the change, then back in.
FADE_OUT_DURATION = 0.25
FADE_IN_DURATION = 0.35
FADE_OUT = "out"
FADE_IN = "in"
# On death the world keeps running in slow motion while the screen reddens.
DEATH_TIME_SCALE = 0.25
PAUSE_OVERLAY_DURATION = 0.12
MENU_HIGHLIGHT_RATE = 18.0

MENU_ITEM_WIDTH = 300
MENU_ITEM_HEIGHT = 46
MENU_ITEM_GAP = 12
NOTICE_DURATION = 2.0
GAME_OVER_FADE_DURATION = 1.2
# After the boss falls the arena plays on for a moment, then the ending.
ENDING_DELAY = 2.5
ENDING_FADE_IN = 1.5
# Input is ignored this long so a held attack does not skip the ending.
ENDING_INPUT_DELAY = 1.5
ENDING_TITLE = "THANK YOU FOR PLAYING"
TITLE_PAN_SPEED = 30.0

TEXT_COLOR = (236, 236, 236)
DISABLED_TEXT_COLOR = (98, 102, 110)
ACCENT_COLOR = (226, 38, 44)
MENU_BACKGROUND = (22, 24, 30)
MENU_SELECTED_BACKGROUND = (64, 20, 26)
MENU_FRAME_COLOR = (120, 124, 132)


class Menu:
    """Vertical list of options, driven by keyboard or mouse."""

    def __init__(self, items, center_x, top):
        # items: [(label, action, enabled)]
        self.items = items
        self.center_x = center_x
        self.top = top
        self.selected = 0
        self._select_first_enabled()
        self.highlight_y = self._selected_top()

    def _selected_top(self):
        return self.item_bounds(self.selected)[3]

    def update(self, delta_time):
        """Slide the highlight toward the selected item."""
        target = self._selected_top()
        self.highlight_y = target + (self.highlight_y - target) * exp(
            -MENU_HIGHLIGHT_RATE * delta_time
        )

    def _select_first_enabled(self):
        for index, (_, _, enabled) in enumerate(self.items):
            if enabled:
                self.selected = index
                return

    def item_bounds(self, index):
        top = self.top - index * (MENU_ITEM_HEIGHT + MENU_ITEM_GAP)
        return (
            self.center_x - MENU_ITEM_WIDTH / 2,
            top - MENU_ITEM_HEIGHT,
            self.center_x + MENU_ITEM_WIDTH / 2,
            top,
        )

    def _move(self, step):
        count = len(self.items)
        index = self.selected
        for _ in range(count):
            index = (index + step) % count
            if self.items[index][2]:
                self.selected = index
                return

    def _item_at(self, x, y):
        for index, (_, _, enabled) in enumerate(self.items):
            left, bottom, right, top = self.item_bounds(index)
            if enabled and left <= x <= right and bottom <= y <= top:
                return index
        return None

    def handle_event(self, event):
        """Return the chosen action, or None."""
        if event.type == SDL_KEYDOWN:
            if event.key in (SDLK_UP, SDLK_w):
                self._move(-1)
            elif event.key in (SDLK_DOWN, SDLK_s):
                self._move(1)
            elif event.key in (SDLK_RETURN, SDLK_KP_ENTER, SDLK_SPACE):
                label, action, enabled = self.items[self.selected]
                return action if enabled else None
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            if event.x is None or event.y is None:
                return None
            index = self._item_at(event.x, CANVAS_HEIGHT - event.y)
            if index is None:
                return None
            self.selected = index
            if (
                event.type == SDL_MOUSEBUTTONDOWN
                and event.button == SDL_BUTTON_LEFT
            ):
                return self.items[index][1]
        return None

    def draw(self):
        for index in range(len(self.items)):
            left, bottom, right, top = self.item_bounds(index)
            draw_rectangle(left, bottom, right, top, *MENU_BACKGROUND,
                           filled=True)
            draw_rectangle(left, bottom, right, top, *MENU_FRAME_COLOR)
        if self.items[self.selected][2]:
            left = self.center_x - MENU_ITEM_WIDTH / 2
            right = self.center_x + MENU_ITEM_WIDTH / 2
            top = self.highlight_y
            bottom = top - MENU_ITEM_HEIGHT
            draw_rectangle(left, bottom, right, top,
                           *MENU_SELECTED_BACKGROUND, filled=True)
            draw_rectangle(left, bottom, right, top, *ACCENT_COLOR)
            draw_rectangle(left, bottom, left + 5, top, *ACCENT_COLOR,
                           filled=True)
        for index, (label, _, enabled) in enumerate(self.items):
            left, bottom, right, top = self.item_bounds(index)
            selected = index == self.selected and enabled
            text.draw_text(
                label,
                self.center_x,
                (bottom + top) / 2,
                20,
                TEXT_COLOR if enabled else DISABLED_TEXT_COLOR,
                align=text.ALIGN_CENTER,
                bold=selected,
            )


def _canvas_ready():
    return bool(getattr(_pico2d_core, "renderer", None))


def _show_system_cursor(visible):
    if _canvas_ready():
        SDL_ShowCursor(SDL_ENABLE if visible else SDL_DISABLE)


def _finish_preloading():
    if _canvas_ready():
        sprites.preload_assets()


class Game:
    canvas_size = GameWorld.canvas_size

    def __init__(self, world=None, save_path=savegame.SAVE_PATH):
        self.world = world if world is not None else GameWorld()
        self.save_path = save_path
        self.state = None
        self.menu = None
        self.world_started = False
        self.quit_requested = False
        self.notice = None
        self.notice_time_remaining = 0.0
        self.game_over_time = 0.0
        self.title_time = 0.0
        self._was_in_boss_battle = False
        self.fade_phase = None
        self.fade_time = 0.0
        self.fade_action = None
        self.hitstop_remaining = 0.0
        self.overlay_time = 0.0
        self.clear_time = 0.0
        self.ending_time = 0.0

    # --- framework interface ------------------------------------------------
    def initialize(self):
        if _canvas_ready():
            # Load every image and font while the window is still black,
            # so no sprite's first appearance stalls a frame mid-game.
            text.preload_fonts()
            sprites.preload_assets()
        self.open_title()
        self.fade_phase = FADE_IN
        self.fade_time = 0.0

    def handle_event(self, event):
        if self.fade_phase == FADE_OUT:
            return
        if self.state == STATE_PLAYING:
            if event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
                self.pause()
            else:
                self.world.handle_event(event)
            return
        if self.state == STATE_ENDING:
            if self.ending_time >= ENDING_INPUT_DELAY and (
                event.type == SDL_MOUSEBUTTONDOWN
                or (
                    event.type == SDL_KEYDOWN
                    and event.key
                    in (SDLK_RETURN, SDLK_KP_ENTER, SDLK_SPACE, SDLK_ESCAPE)
                )
            ):
                self.fade_to(self.open_title)
            return
        if event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            if self.state == STATE_PAUSED:
                self.resume()
            elif self.state == STATE_TITLE:
                self.quit_requested = True
            return
        if self.state == STATE_GAME_OVER and (
            self.game_over_time < GAME_OVER_FADE_DURATION
        ):
            return
        action = self.menu.handle_event(event) if self.menu else None
        if action is not None:
            self.perform(action)

    def update(self, delta_time):
        self.notice_time_remaining = max(
            0.0, self.notice_time_remaining - delta_time
        )
        if self.notice_time_remaining == 0:
            self.notice = None
        if self.menu is not None:
            self.menu.update(delta_time)
        if self.fade_phase == FADE_OUT:
            self.fade_time += delta_time
            if self.fade_time >= FADE_OUT_DURATION:
                action = self.fade_action
                self.fade_action = None
                self.fade_phase = FADE_IN
                self.fade_time = 0.0
                action()
            return
        if self.fade_phase == FADE_IN:
            self.fade_time += delta_time
            if self.fade_time >= FADE_IN_DURATION:
                self.fade_phase = None

        if self.state == STATE_TITLE:
            self.title_time += delta_time
        elif self.state == STATE_PAUSED:
            self.overlay_time += delta_time
        elif self.state == STATE_GAME_OVER:
            if self.game_over_time < GAME_OVER_FADE_DURATION:
                self.world.update(delta_time * DEATH_TIME_SCALE)
            self.game_over_time += delta_time
        elif self.state == STATE_PLAYING:
            self._update_play(delta_time)
        elif self.state == STATE_ENDING:
            self.ending_time += delta_time

    def _update_play(self, delta_time):
        # Hit-stop: the world freezes for a moment on heavy hits while the
        # screen shake keeps running.
        self.hitstop_remaining = max(
            self.hitstop_remaining, self.world.take_hitstop()
        )
        if self.hitstop_remaining > 0:
            frozen = min(delta_time, self.hitstop_remaining)
            self.hitstop_remaining -= frozen
            self.world.update_effects(frozen)
            delta_time -= frozen
            if delta_time <= 0:
                return
        self.world.update(delta_time)
        if self.in_tutorial and self.world.tutorial.finished:
            if self.fade_phase != FADE_OUT:
                self.fade_to(self.open_title)
            return
        in_boss_battle = (
            self.world.battle is not None
            and self.world.transition_time is None
        )
        if in_boss_battle and not self._was_in_boss_battle:
            # Checkpoint: entering the boss arena saves automatically.
            self.save(notice="자동 저장되었습니다")
        self._was_in_boss_battle = in_boss_battle
        if self.world.player.health <= 0:
            self.open_game_over()
            return
        if self.world.battle is not None and self.world.battle.is_cleared:
            # Skull is down: let the explosion play, then the ending.
            self.world.player.health = max(self.world.player.health, 1)
            self.clear_time += delta_time
            if self.clear_time >= ENDING_DELAY and self.fade_phase is None:
                self.fade_to(self.open_ending)

    def draw(self):
        if self.state == STATE_TITLE:
            self._draw_title()
            self._draw_fade()
            return
        if self.state == STATE_ENDING:
            self._draw_ending()
            self._draw_fade()
            return
        self.world.draw(show_cursor=self.state == STATE_PLAYING)
        if self.state == STATE_PAUSED:
            self._draw_pause()
        elif self.state == STATE_GAME_OVER:
            self._draw_game_over()
        self._draw_notice()
        self._draw_fade()

    def fade_alpha(self):
        if self.fade_phase == FADE_OUT:
            return min(self.fade_time / FADE_OUT_DURATION, 1.0)
        if self.fade_phase == FADE_IN:
            return max(1.0 - self.fade_time / FADE_IN_DURATION, 0.0)
        return 0.0

    def _draw_fade(self):
        alpha = self.fade_alpha()
        if alpha > 0:
            draw_translucent_rectangle(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT,
                                       0, 0, 0, int(255 * alpha))

    def finalize(self):
        if self.world_started:
            self.world.finalize()
            self.world_started = False
        _show_system_cursor(True)

    # --- state changes ------------------------------------------------------
    def fade_to(self, action):
        """Fade to black, run ``action``, then fade back in."""
        self.fade_phase = FADE_OUT
        self.fade_time = 0.0
        self.fade_action = action

    def perform(self, action):
        if action == ACTION_NEW_GAME:
            self.fade_to(self.start_new_game)
        elif action == ACTION_RESTART:
            self.fade_to(
                self.start_tutorial
                if self.in_tutorial
                else self.start_new_game
            )
        elif action == ACTION_TUTORIAL:
            self.fade_to(self.start_tutorial)
        elif action in (ACTION_CONTINUE, ACTION_LOAD):
            if self.has_save():
                self.fade_to(self.load)
            else:
                self.show_notice("불러올 저장 파일이 없습니다")
        elif action == ACTION_RESUME:
            self.resume()
        elif action == ACTION_SAVE:
            self.save()
            self.open_pause_menu()
            self.menu.selected = 1
        elif action == ACTION_TITLE:
            self.fade_to(self.open_title)
        elif action == ACTION_QUIT:
            self.quit_requested = True

    def has_save(self):
        return savegame.has_save(self.save_path)

    def open_title(self):
        if self.world_started:
            self.world.finalize()
            self.world_started = False
        self.state = STATE_TITLE
        self.title_time = 0.0
        self.menu = Menu(
            [
                ("새 게임", ACTION_NEW_GAME, True),
                ("이어하기", ACTION_CONTINUE, self.has_save()),
                ("튜토리얼", ACTION_TUTORIAL, True),
                ("게임 종료", ACTION_QUIT, True),
            ],
            CANVAS_WIDTH / 2,
            CANVAS_HEIGHT * 0.45,
        )
        _show_system_cursor(True)

    def open_ending(self):
        if self.world_started:
            self.world.finalize()
            self.world_started = False
        self.state = STATE_ENDING
        self.menu = None
        self.ending_time = 0.0
        _show_system_cursor(False)

    def _enter_play(self):
        self.clear_time = 0.0
        self.hitstop_remaining = 0.0
        self.world_started = True
        self.state = STATE_PLAYING
        self.menu = None
        self._was_in_boss_battle = self.world.battle is not None
        _show_system_cursor(False)

    def start_new_game(self):
        _finish_preloading()
        if self.world_started:
            self.world.finalize()
        self.world.initialize()
        self._enter_play()

    def start_tutorial(self):
        _finish_preloading()
        if self.world_started:
            self.world.finalize()
        self.world.initialize(tutorial=True)
        self._enter_play()

    @property
    def in_tutorial(self):
        return (
            self.world_started
            and getattr(self.world, "tutorial", None) is not None
        )

    def load(self):
        data = savegame.load_save(self.save_path)
        if data is None:
            self.show_notice("불러올 저장 파일이 없습니다")
            return False
        _finish_preloading()
        if self.world_started:
            self.world.finalize()
        savegame.apply_save(self.world, data)
        self._enter_play()
        self.show_notice("저장 지점에서 시작합니다")
        return True

    def save(self, notice="저장되었습니다"):
        try:
            savegame.save_game(self.world, self.save_path)
        except OSError:
            self.show_notice("저장에 실패했습니다")
            return False
        self.show_notice(notice)
        return True

    def pause(self):
        # Keys held when pausing would never see their key-up; drop them.
        self.world.player.pressed_keys.clear()
        self.open_pause_menu()
        _show_system_cursor(True)

    def open_pause_menu(self):
        if self.state != STATE_PAUSED:
            self.overlay_time = 0.0
        self.state = STATE_PAUSED
        self.menu = Menu(
            [
                ("계속하기", ACTION_RESUME, True),
                # The tutorial room is not part of the story; no saving.
                ("저장하기", ACTION_SAVE, not self.in_tutorial),
                ("불러오기", ACTION_LOAD, self.has_save()),
                ("타이틀로", ACTION_TITLE, True),
                ("게임 종료", ACTION_QUIT, True),
            ],
            CANVAS_WIDTH / 2,
            CANVAS_HEIGHT * 0.62,
        )

    def resume(self):
        self.state = STATE_PLAYING
        self.menu = None
        _show_system_cursor(False)

    def open_game_over(self):
        self.world.player.pressed_keys.clear()
        self.state = STATE_GAME_OVER
        self.game_over_time = 0.0
        has_save = self.has_save()
        self.menu = Menu(
            [
                ("저장 지점에서 다시", ACTION_LOAD, has_save),
                ("처음부터 다시", ACTION_RESTART, True),
                ("타이틀로", ACTION_TITLE, True),
            ],
            CANVAS_WIDTH / 2,
            CANVAS_HEIGHT * 0.45,
        )
        _show_system_cursor(True)

    def show_notice(self, message):
        self.notice = message
        self.notice_time_remaining = NOTICE_DURATION

    # --- drawing ------------------------------------------------------------
    def _draw_title(self):
        draw_rectangle(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT, 8, 9, 12,
                       filled=True)
        pan_range = max(map_structure.MAP_WIDTH - CANVAS_WIDTH, 1)
        pan = (self.title_time * TITLE_PAN_SPEED) % (2 * pan_range)
        camera_x = pan if pan <= pan_range else 2 * pan_range - pan
        map_structure.draw(camera_x, 0)
        draw_translucent_rectangle(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT,
                                   6, 6, 10, 190)
        center_x = CANVAS_WIDTH / 2
        title_y = CANVAS_HEIGHT * 0.7
        draw_rectangle(center_x - 160, title_y - 64, center_x + 160,
                       title_y - 60, *ACCENT_COLOR, filled=True)
        text.draw_text("창귀", center_x, title_y + 10, 96, TEXT_COLOR,
                       align=text.ALIGN_CENTER, bold=True)
        self.menu.draw()
        text.draw_text(
            "↑↓ / W S 선택   Enter 결정   ESC 종료",
            center_x, 60, 15, DISABLED_TEXT_COLOR,
            align=text.ALIGN_CENTER,
        )
        self._draw_notice()

    def _draw_pause(self):
        ratio = min(self.overlay_time / PAUSE_OVERLAY_DURATION, 1.0)
        draw_translucent_rectangle(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT,
                                   0, 0, 0, int(170 * ratio))
        center_x = CANVAS_WIDTH / 2
        text.draw_text("일시정지", center_x, CANVAS_HEIGHT * 0.74, 48,
                       TEXT_COLOR, align=text.ALIGN_CENTER, bold=True)
        self.menu.draw()
        text.draw_text("ESC 계속하기", center_x, CANVAS_HEIGHT * 0.2, 15,
                       DISABLED_TEXT_COLOR, align=text.ALIGN_CENTER)

    def _draw_game_over(self):
        ratio = min(self.game_over_time / GAME_OVER_FADE_DURATION, 1.0)
        draw_translucent_rectangle(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT,
                                   40, 0, 4, int(200 * ratio))
        if ratio < 1.0:
            return
        center_x = CANVAS_WIDTH / 2
        text.draw_text("GAME OVER", center_x, CANVAS_HEIGHT * 0.66, 72,
                       ACCENT_COLOR, align=text.ALIGN_CENTER, bold=True)
        text.draw_text("일도는 쓰러졌다", center_x, CANVAS_HEIGHT * 0.57, 22,
                       TEXT_COLOR, align=text.ALIGN_CENTER)
        self.menu.draw()

    def _draw_ending(self):
        draw_rectangle(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT, 0, 0, 0,
                       filled=True)
        alpha = min(self.ending_time / ENDING_FADE_IN, 1.0)
        center_x = CANVAS_WIDTH / 2
        text.draw_text(ENDING_TITLE, center_x, CANVAS_HEIGHT * 0.55, 72,
                       TEXT_COLOR, align=text.ALIGN_CENTER, bold=True,
                       max_width=CANVAS_WIDTH - 80, opacity=alpha)
        draw_translucent_rectangle(
            center_x - 220, CANVAS_HEIGHT * 0.55 - 58,
            center_x + 220, CANVAS_HEIGHT * 0.55 - 54,
            *ACCENT_COLOR, int(255 * alpha),
        )
        if self.ending_time >= ENDING_INPUT_DELAY:
            hint_alpha = min(
                (self.ending_time - ENDING_INPUT_DELAY) / 0.6, 1.0
            )
            text.draw_text("Enter를 눌러 타이틀로", center_x,
                           CANVAS_HEIGHT * 0.38, 18, TEXT_COLOR,
                           align=text.ALIGN_CENTER, opacity=hint_alpha)

    def _draw_notice(self):
        if self.notice is None:
            return
        draw_translucent_rectangle(
            CANVAS_WIDTH / 2 - 170, CANVAS_HEIGHT - 86,
            CANVAS_WIDTH / 2 + 170, CANVAS_HEIGHT - 50,
            0, 0, 0, 180,
        )
        text.draw_text(self.notice, CANVAS_WIDTH / 2, CANVAS_HEIGHT - 68,
                       18, TEXT_COLOR, align=text.ALIGN_CENTER)
