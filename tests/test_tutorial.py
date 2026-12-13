"""The tutorial room walks through every step when its actions happen."""

import unittest
from types import SimpleNamespace

from pico2d import (
    SDL_BUTTON_LEFT,
    SDL_KEYDOWN,
    SDL_KEYUP,
    SDL_MOUSEBUTTONDOWN,
    SDLK_1,
    SDLK_RETURN,
    SDLK_e,
    SDLK_f,
    SDLK_q,
)

import maps.tutorial_map as tutorial_map
from core.gameworld import GameWorld
from player.player import PLAYER_HEIGHT, WEAPON_GUN, WEAPON_SWORD
from core.tutorial import CLEAR_DELAY, MOVE_DISTANCE, SPIRIT_GOAL


def key(code, kind=SDL_KEYDOWN):
    return SimpleNamespace(type=kind, key=code)


def click():
    return SimpleNamespace(
        type=SDL_MOUSEBUTTONDOWN, button=SDL_BUTTON_LEFT, x=None, y=None
    )


class TutorialTest(unittest.TestCase):
    def setUp(self):
        self.world = GameWorld()
        self.world.initialize(tutorial=True)
        self.tutorial = self.world.tutorial
        self.player = self.world.player
        self.world.update(0)

    def tearDown(self):
        self.world.finalize()

    def press(self, code):
        self.world.handle_event(key(code))
        self.world.handle_event(key(code, SDL_KEYUP))

    def finish_step(self):
        index = self.tutorial.index
        for _ in range(int(CLEAR_DELAY * 60) + 90):
            self.world.update(1 / 60)
            if self.tutorial.index != index:
                return
        self.fail(f"step {index} ({self.tutorial.step.title}) not cleared")

    def spawn_dummy_in_front(self, distance=30):
        self.player.aim_x = self.player.x + distance
        self.player.aim_y = self.player.y + PLAYER_HEIGHT / 2
        self.press(SDLK_1)
        return self.world.targets[-1]

    def test_tutorial_room_has_no_enemies_and_its_own_map(self):
        self.assertIs(self.world.stage, tutorial_map)
        self.assertEqual(self.world.enemies, [])
        self.assertEqual(self.world.targets, [])
        self.assertEqual(self.world.map_width, tutorial_map.MAP_WIDTH)

    def test_every_step_can_be_completed(self):
        # 1. move
        self.player.x += MOVE_DISTANCE
        self.finish_step()

        # 2. jump onto the high platform
        left, right, surface_y = tutorial_map.HIGH_PLATFORM
        self.player.x = (left + right) / 2
        self.player.y = self.player.ground_y = surface_y
        self.player.is_grounded = True
        self.tutorial._last_x = self.player.x
        self.finish_step()

        # 3. kill dummies with the sword to collect 창귀
        self.assertEqual(self.player.spirit, 0)
        self.assertEqual(self.player.weapon, WEAPON_SWORD)
        while self.player.spirit < SPIRIT_GOAL:
            target = self.spawn_dummy_in_front()
            while target.is_alive:
                self.player.sword_attack_time_remaining = 0
                self.player.sword_cooldown_remaining = 0
                self.world.handle_event(click())
                self.world.update(0.4)
        self.finish_step()

        # 4. 창귀/착란 explanation waits for Enter
        self.world.update(1.0)
        self.assertEqual(self.tutorial.step.title, "창귀와 착란")
        self.press(SDLK_RETURN)

        # 5. 절 through a dummy
        target = self.spawn_dummy_in_front(120)
        self.player.aim_x = target.x + 200
        self.press(SDLK_q)
        self.finish_step()

        # 6. 강, then hit a dummy
        self.press(SDLK_f)
        self.spawn_dummy_in_front()
        self.player.sword_attack_time_remaining = 0
        self.world.handle_event(click())
        self.finish_step()

        # 7. gun hit
        self.world.handle_event(
            SimpleNamespace(type=1027, x=0, y=1)  # SDL_MOUSEWHEEL
        )
        self.assertEqual(self.player.weapon, WEAPON_GUN)
        target = self.spawn_dummy_in_front(200)
        self.player.aim_x = target.x
        self.player.aim_y = target.y + 10
        self.world.projectiles.append(self.player.create_gun_projectile())
        self.finish_step()

        # 8. possessed shot leaves a mark
        self.press(SDLK_e)
        self.player.aim_x = self.player.x + 150
        self.world.projectiles.append(self.player.create_gun_projectile())
        self.finish_step()

        # 9. 붐 next to a dummy
        self.spawn_dummy_in_front(150)
        self.world.spirit_mark = (self.player.x + 150, self.player.y + 10)
        self.press(SDLK_q)
        self.finish_step()

        # 10. 풀리로드
        self.press(SDLK_f)
        self.finish_step()

        # 11. done: Enter finishes
        self.assertTrue(self.tutorial.is_last_step)
        self.press(SDLK_RETURN)
        self.assertTrue(self.tutorial.finished)

    def test_player_cannot_die_in_the_tutorial(self):
        self.player.health = 1
        self.world.update(1 / 60)
        self.assertGreater(self.player.health, 1)


if __name__ == "__main__":
    unittest.main()
