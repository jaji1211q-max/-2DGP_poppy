from pico2d import draw_rectangle

from player import CANVAS_HEIGHT, CANVAS_WIDTH, FLOOR_HEIGHT, Player


class GameWorld:
    canvas_size = (1200, 900)

    def initialize(self):
        self.player = Player()

    def handle_event(self, event):
        self._get_player().handle_event(event)

    def update(self, delta_time):
        self._get_player().update(delta_time)

    def draw(self):
        draw_rectangle(
            0,
            0,
            CANVAS_WIDTH,
            FLOOR_HEIGHT,
            58,
            63,
            70,
            filled=True,
        )
        self._get_player().draw()

    def finalize(self):
        self.player = None

    def _get_player(self):
        if not hasattr(self, "player") or self.player is None:
            raise RuntimeError("GameWorld must be initialized before use.")
        return self.player
