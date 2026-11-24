from pico2d import draw_rectangle


PLATFORM_WIDTH = 140
PLATFORM_HEIGHT = 96
RAISED_HEIGHT = 12


class Platform:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.width = PLATFORM_WIDTH
        self.height = PLATFORM_HEIGHT
        self.player_is_on = False
        self.poppy_is_on = False
        self.is_raised = False
        self.is_activated = False

    def update(self, player, poppy=None):
        was_raised = self.is_raised
        self.player_is_on = self._character_is_on_platform(player)
        self.poppy_is_on = self._character_is_on_platform(poppy)
        self.is_raised = self.player_is_on or self.poppy_is_on
        self.is_activated = self.is_raised
        raised_this_frame = self.is_raised and not was_raised
        if raised_this_frame:
            print("발판 밟음")
        return raised_this_frame

    def _character_is_on_platform(self, character):
        return (
            character is not None
            and getattr(character, "is_visible", True)
            and not getattr(character, "is_eaten", False)
            and abs(character.x - self.x) <= self.width / 2
            and abs(character.y - self.y) <= self.height / 2
        )

    def draw(self):
        left = self.x - self.width / 2
        bottom = self.y - self.height / 2
        right = self.x + self.width / 2
        top = self.y + self.height / 2
        if self.is_raised:
            frame_color = (164, 37, 39)
            plate_color = (89, 29, 33)
        else:
            frame_color = (191, 157, 111)
            plate_color = (104, 82, 66)
        raised_offset = RAISED_HEIGHT if self.is_raised else 0
        draw_rectangle(left, bottom, right, top, 24, 21, 22, filled=True)
        draw_rectangle(
            left,
            bottom + raised_offset,
            right,
            top + raised_offset,
            *frame_color,
        )
        draw_rectangle(
            left + 8,
            bottom + 8 + raised_offset,
            right - 8,
            top - 8 + raised_offset,
            *plate_color,
            filled=True,
        )
