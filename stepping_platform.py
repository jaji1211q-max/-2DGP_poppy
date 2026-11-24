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
        self.is_activated = False

    def update(self, player):
        player_is_on = (
            player.is_visible
            and abs(player.x - self.x) <= self.width / 2
            and abs(player.y - self.y) <= self.height / 2
        )
        stepped_on = player_is_on and not self.player_is_on
        if stepped_on:
            print("발판 밟음")
            self.is_activated = True
        self.player_is_on = player_is_on
        return stepped_on

    def draw(self):
        left = self.x - self.width / 2
        bottom = self.y - self.height / 2
        right = self.x + self.width / 2
        top = self.y + self.height / 2
        if self.is_activated:
            frame_color = (164, 37, 39)
            plate_color = (89, 29, 33)
        else:
            frame_color = (191, 157, 111)
            plate_color = (104, 82, 66)
        draw_rectangle(left, bottom, right, top, 24, 21, 22, filled=True)
        draw_rectangle(left, bottom, right, top, *frame_color)
        draw_rectangle(
            left + 8,
            bottom + 8,
            right - 8,
            top - 8,
            *plate_color,
            filled=True,
        )
