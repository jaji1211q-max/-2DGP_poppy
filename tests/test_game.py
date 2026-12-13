import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (
    SDL_BUTTON_LEFT,
    SDL_KEYDOWN,
    SDL_MOUSEBUTTONDOWN,
    SDLK_DOWN,
    SDLK_ESCAPE,
    SDLK_RETURN,
    SDLK_d,
)

import core.hud as hud
import core.savegame as savegame
from core.game import (
    ACTION_CONTINUE,
    ACTION_NEW_GAME,
    DEATH_TIME_SCALE,
    ENDING_DELAY,
    ENDING_INPUT_DELAY,
    ENDING_TITLE,
    FADE_IN_DURATION,
    FADE_OUT_DURATION,
    ACTION_LOAD,
    ACTION_QUIT,
    ACTION_SAVE,
    ACTION_TUTORIAL,
    GAME_OVER_FADE_DURATION,
    STATE_ENDING,
    STATE_GAME_OVER,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_TITLE,
    Game,
)
from player.player import (
    CANVAS_HEIGHT,
    JEOL_COOLDOWN_DURATION,
    PLAYER_MAX_HEALTH,
    SPIRIT_COST,
    SPIRIT_MAX,
    WEAPON_GUN,
    WEAPON_SWORD,
    Player,
)
import enemies.skull as skull


def key(code):
    return SimpleNamespace(type=SDL_KEYDOWN, key=code)


class GameTestCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.save_path = Path(directory.name) / "save.json"
        self.game = Game(save_path=self.save_path)
        self.game.initialize()
        self.addCleanup(self.game.finalize)

    def actions(self):
        return [action for _, action, _ in self.game.menu.items]

    def choose(self, action):
        self.game.perform(action)
        self.finish_fade()

    def finish_fade(self):
        self.game.update(FADE_OUT_DURATION)


class TitleScreenTest(GameTestCase):
    def test_starts_on_title_with_continue_disabled_without_a_save(self):
        self.assertEqual(self.game.state, STATE_TITLE)
        enabled = {action: on for _, action, on in self.game.menu.items}
        self.assertFalse(enabled[ACTION_CONTINUE])
        self.assertEqual(self.game.menu.selected, 0)

    def test_enter_on_new_game_fades_out_then_starts_play(self):
        self.game.handle_event(key(SDLK_RETURN))
        self.assertEqual(self.game.state, STATE_TITLE)
        self.assertEqual(self.game.fade_phase, "out")
        # Input is ignored while the screen fades out.
        self.game.handle_event(key(SDLK_DOWN))
        self.assertEqual(self.game.menu.selected, 0)

        self.finish_fade()

        self.assertEqual(self.game.state, STATE_PLAYING)
        self.assertAlmostEqual(self.game.fade_alpha(), 1.0)
        self.game.update(FADE_IN_DURATION)
        self.assertEqual(self.game.fade_alpha(), 0.0)
        self.assertIsNotNone(self.game.world.player)

    def test_keyboard_skips_disabled_items(self):
        self.game.handle_event(key(SDLK_DOWN))

        self.assertEqual(
            self.actions()[self.game.menu.selected], ACTION_TUTORIAL
        )

    def test_tutorial_menu_item_opens_the_tutorial_room(self):
        self.game.handle_event(key(SDLK_DOWN))
        self.game.handle_event(key(SDLK_RETURN))
        self.finish_fade()

        self.assertEqual(self.game.state, STATE_PLAYING)
        self.assertTrue(self.game.in_tutorial)
        self.assertIsNotNone(self.game.world.tutorial)
        self.assertEqual(self.game.world.enemies, [])

    def test_tutorial_cannot_be_saved(self):
        self.game.start_tutorial()
        self.game.pause()

        labels = {action: enabled for _, action, enabled in self.game.menu.items}
        self.assertFalse(labels[ACTION_SAVE])

    def test_finishing_the_tutorial_returns_to_the_title(self):
        self.game.start_tutorial()
        self.game.world.tutorial.finished = True
        self.game.update(1 / 60)
        self.finish_fade()

        self.assertEqual(self.game.state, STATE_TITLE)

    def test_clicking_quit_requests_quit(self):
        left, bottom, right, top = self.game.menu.item_bounds(3)
        self.game.handle_event(
            SimpleNamespace(
                type=SDL_MOUSEBUTTONDOWN,
                button=SDL_BUTTON_LEFT,
                x=(left + right) / 2,
                y=CANVAS_HEIGHT - (bottom + top) / 2,
            )
        )

        self.assertTrue(self.game.quit_requested)

    def test_escape_on_title_quits(self):
        self.game.handle_event(key(SDLK_ESCAPE))

        self.assertTrue(self.game.quit_requested)


class PauseTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.game.start_new_game()

    def test_escape_pauses_and_freezes_the_world(self):
        player = self.game.world.player
        self.game.handle_event(key(SDLK_d))
        self.game.handle_event(key(SDLK_ESCAPE))
        start_x = player.x

        self.game.update(0.5)

        self.assertEqual(self.game.state, STATE_PAUSED)
        self.assertEqual(player.x, start_x)
        self.assertEqual(player.pressed_keys, set())

    def test_escape_again_resumes(self):
        self.game.handle_event(key(SDLK_ESCAPE))
        self.game.handle_event(key(SDLK_ESCAPE))

        self.assertEqual(self.game.state, STATE_PLAYING)

    def test_save_from_pause_menu_writes_a_save_and_enables_load(self):
        self.game.handle_event(key(SDLK_ESCAPE))
        self.choose(ACTION_SAVE)

        self.assertTrue(self.save_path.exists())
        self.assertEqual(self.game.state, STATE_PAUSED)
        enabled = {action: on for _, action, on in self.game.menu.items}
        self.assertTrue(enabled[ACTION_LOAD])
        self.assertIsNotNone(self.game.notice)


class GameOverTest(GameTestCase):
    def setUp(self):
        super().setUp()
        self.game.start_new_game()

    def die(self):
        self.game.world.player.health = 0
        self.game.update(0.0)

    def test_death_opens_game_over_after_a_fade(self):
        self.die()

        self.assertEqual(self.game.state, STATE_GAME_OVER)
        # Input is ignored until the fade finishes.
        self.game.handle_event(key(SDLK_RETURN))
        self.assertEqual(self.game.state, STATE_GAME_OVER)

        self.game.update(GAME_OVER_FADE_DURATION)
        self.game.handle_event(key(SDLK_RETURN))
        self.finish_fade()
        self.assertEqual(self.game.state, STATE_PLAYING)
        self.assertEqual(self.game.world.player.health, PLAYER_MAX_HEALTH)

    def test_game_over_can_reload_the_last_save(self):
        player = self.game.world.player
        player.health = 40
        player.spirit = 5
        self.game.save()

        self.die()
        self.game.update(GAME_OVER_FADE_DURATION)
        self.game.handle_event(key(SDLK_RETURN))
        self.finish_fade()

        self.assertEqual(self.game.state, STATE_PLAYING)
        self.assertEqual(self.game.world.player.health, 40)
        self.assertEqual(self.game.world.player.spirit, 5)

    def test_entering_the_boss_arena_autosaves(self):
        self.game.world.start_boss_battle()
        self.game.update(0.0)

        data = savegame.load_save(self.save_path)
        self.assertEqual(data["stage"], savegame.STAGE_BOSS)


class SaveGameTest(GameTestCase):
    def test_round_trip_restores_position_and_resources(self):
        self.game.start_new_game()
        player = self.game.world.player
        player.x += 120
        player.health = 55
        player.spirit = 4
        player.madness = 30.0
        player.ammo = 2
        player.weapon = WEAPON_GUN
        saved_x = player.x
        savegame.save_game(self.game.world, self.save_path)

        self.game.start_new_game()
        self.assertTrue(self.game.load())

        player = self.game.world.player
        self.assertEqual(player.x, saved_x)
        self.assertEqual(player.health, 55)
        self.assertEqual(player.spirit, 4)
        self.assertEqual(player.madness, 30.0)
        self.assertEqual(player.ammo, 2)
        self.assertEqual(player.weapon, WEAPON_GUN)

    def test_boss_save_reloads_into_the_arena(self):
        self.game.start_new_game()
        self.game.world.start_boss_battle()
        savegame.save_game(self.game.world, self.save_path)

        self.game.open_title()
        self.choose(ACTION_CONTINUE)

        self.assertIsNotNone(self.game.world.battle)
        self.assertEqual(self.game.world.player.x, skull.ARENA_PLAYER_START_X)

    def test_corrupt_or_dead_saves_are_ignored(self):
        self.save_path.write_text("{not json", encoding="utf-8")
        self.assertIsNone(savegame.load_save(self.save_path))

        self.game.start_new_game()
        data = savegame.snapshot(self.game.world)
        data["player"]["health"] = 0
        self.save_path.write_text(json.dumps(data), encoding="utf-8")
        self.assertIsNone(savegame.load_save(self.save_path))
        self.assertFalse(self.game.load())

    def test_out_of_range_values_are_clamped(self):
        self.game.start_new_game()
        data = savegame.snapshot(self.game.world)
        data["player"]["spirit"] = 99
        data["player"]["health"] = 999
        self.save_path.write_text(json.dumps(data), encoding="utf-8")

        loaded = savegame.load_save(self.save_path)

        self.assertEqual(loaded["player"]["health"], PLAYER_MAX_HEALTH)
        self.assertLessEqual(loaded["player"]["spirit"], SPIRIT_MAX)


class EndingTest(GameTestCase):
    def clear_boss(self):
        self.game.start_new_game()
        self.game.fade_phase = None
        self.game.world.start_boss_battle()
        self.game.world.battle.is_cleared = True

    def test_beating_skull_shows_thank_you_for_playing(self):
        self.clear_boss()
        self.game.update(ENDING_DELAY / 2)
        self.assertEqual(self.game.state, STATE_PLAYING)

        self.game.update(ENDING_DELAY)
        self.finish_fade()

        self.assertEqual(self.game.state, STATE_ENDING)
        self.assertEqual(ENDING_TITLE, "THANK YOU FOR PLAYING")

    def test_ending_returns_to_the_title_after_a_moment(self):
        self.clear_boss()
        self.game.update(ENDING_DELAY)
        self.finish_fade()

        # Input right away is ignored, so a held key cannot skip it.
        self.game.handle_event(key(SDLK_RETURN))
        self.assertIsNone(self.game.fade_action)
        self.game.update(ENDING_INPUT_DELAY)
        self.game.handle_event(key(SDLK_RETURN))
        self.finish_fade()

        self.assertEqual(self.game.state, STATE_TITLE)


class GameDrawTest(GameTestCase):
    def draw(self):
        with (
            patch("core.game.draw_rectangle"),
            patch("core.game.draw_translucent_rectangle"),
            patch("core.game.map_structure.draw"),
            patch("core.gameworld.draw_rectangle"),
            patch("maps.map_structure.draw"),
            patch("player.player.draw_sprite"),
            patch("core.combat.draw_rectangle"),
            patch("enemies.enemy.draw_sprite"),
            patch("enemies.enemy.draw_rectangle"),
            patch("core.hud.draw_hud") as draw_hud,
        ):
            self.game.draw()
        return draw_hud

    def test_every_screen_draws_and_crosshair_only_shows_in_play(self):
        self.assertFalse(self.draw().called)

        self.game.start_new_game()
        self.assertTrue(self.draw().call_args.kwargs["show_cursor"])

        self.game.pause()
        self.assertFalse(self.draw().call_args.kwargs["show_cursor"])

        self.game.open_game_over()
        self.game.update(GAME_OVER_FADE_DURATION)
        self.assertFalse(self.draw().call_args.kwargs["show_cursor"])


class SpellSlotTest(unittest.TestCase):
    def test_sword_spells_show_cooldown_active_and_missing_spirit(self):
        player = Player()
        player.jeol_cooldown_remaining = JEOL_COOLDOWN_DURATION / 2
        player.spirit = SPIRIT_COST - 1

        (jeol, kang) = hud.spell_states(player, WEAPON_SWORD)

        self.assertEqual(jeol[2:], ("cooldown", 0.5))
        self.assertEqual(kang[2], "no_spirit")

        player.kang_time_remaining = 1.0
        self.assertEqual(hud.spell_states(player, WEAPON_SWORD)[1][2],
                         "active")

    def test_gun_spells_show_mark_and_full_reload_state(self):
        player = Player()
        states = hud.spell_states(player, WEAPON_GUN)
        self.assertEqual(
            [(name, key, state) for name, key, state, _ in states],
            [("붐", "Q", "no_spirit"), ("풀리로드", "F", "ready")],
        )

        player.switch_weapon()
        player.activate_full_reload()
        states = hud.spell_states(player, WEAPON_GUN, has_mark=True)
        self.assertEqual(
            [state for _, _, state, _ in states], ["ready", "active"]
        )


if __name__ == "__main__":
    unittest.main()
