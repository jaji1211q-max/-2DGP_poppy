from pico2d import draw_rectangle


PLATFORM_WIDTH = 140
PLATFORM_HEIGHT = 96


class Platform:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.width = PLATFORM_WIDTH
        self.height = PLATFORM_HEIGHT
        self.player_is_on = False

    def update(self, player):
        player_is_on = (
            player.is_visible
            and abs(player.x - self.x) <= self.width / 2
            and abs(player.y - self.y) <= self.height / 2
        )
        if player_is_on and not self.player_is_on:
            print("발판 밟음")
        self.player_is_on = player_is_on

    def draw(self):
        left = self.x - self.width / 2
        bottom = self.y - self.height / 2
        right = self.x + self.width / 2
        top = self.y + self.height / 2
        draw_rectangle(left, bottom, right, top, 48, 42, 38, filled=True)
        draw_rectangle(left, bottom, right, top, 191, 157, 111)
        draw_rectangle(
            left + 8,
            bottom + 8,
            right - 8,
            top - 8,
            104,
            82,
            66,
        )
