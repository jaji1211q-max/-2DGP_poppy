import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from pico2d import SDL_KEYDOWN, SDL_QUIT, SDLK_ESCAPE, SDLK_RIGHT

from core.gameframework import run


class GameFrameworkTests(unittest.TestCase):
    def test_runs_game_world_and_cleans_up_after_quit(self):
        quit_event = SimpleNamespace(type=SDL_QUIT)
        game_world = Mock(canvas_size=(1200, 900))
        with (
            patch("core.gameframework.open_canvas") as open_canvas,
            patch("core.gameframework.close_canvas") as close_canvas,
            patch("core.gameframework.get_events", side_effect=[[], [quit_event]]),
            patch(
                "core.gameframework.get_time",
                side_effect=[0.0, 0.0, 0.01, 0.02, 0.03],
            ),
            patch("core.gameframework.clear_canvas") as clear_canvas,
            patch("core.gameframework.update_canvas") as update_canvas,
            patch("core.gameframework.delay") as delay,
        ):
            run(game_world)

        open_canvas.assert_called_once_with(1200, 900, sync=True)
        self.assertEqual(
            game_world.mock_calls,
            [
                call.initialize(),
                call.update(0.01),
                call.draw(),
                call.finalize(),
            ],
        )
        clear_canvas.assert_called_once_with()
        update_canvas.assert_called_once_with()
        delay.assert_called_once()
        close_canvas.assert_called_once_with()

    def test_escape_is_forwarded_and_quit_request_stops_the_loop(self):
        escape_event = SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_ESCAPE)
        game_world = Mock(canvas_size=(1200, 900), quit_requested=False)

        def request_quit(event):
            game_world.quit_requested = True

        game_world.handle_event.side_effect = request_quit
        with (
            patch("core.gameframework.open_canvas"),
            patch("core.gameframework.close_canvas") as close_canvas,
            patch("core.gameframework.get_events", return_value=[escape_event]),
            patch("core.gameframework.get_time", return_value=0.0),
        ):
            run(game_world)

        game_world.handle_event.assert_called_once_with(escape_event)
        game_world.update.assert_not_called()
        game_world.draw.assert_not_called()
        game_world.finalize.assert_called_once_with()
        close_canvas.assert_called_once_with()

    def test_always_closes_canvas_when_world_drawing_fails(self):
        game_world = Mock(canvas_size=(1200, 900))
        game_world.draw.side_effect = RuntimeError("drawing failed")
        with (
            patch("core.gameframework.open_canvas"),
            patch("core.gameframework.close_canvas") as close_canvas,
            patch("core.gameframework.get_events", return_value=[]),
            patch("core.gameframework.get_time", side_effect=[0.0, 0.0, 0.01]),
            patch("core.gameframework.clear_canvas"),
            patch("core.gameframework.update_canvas"),
        ):
            with self.assertRaisesRegex(RuntimeError, "drawing failed"):
                run(game_world)

        game_world.finalize.assert_called_once_with()
        close_canvas.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
