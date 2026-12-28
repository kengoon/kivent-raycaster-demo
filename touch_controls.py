"""Buttons for phones: a stick on the left, and three buttons on the right.

Try them on a computer with: python main.py touch
"""
from math import hypot, pi

from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line
from kivy.properties import BooleanProperty, NumericProperty
from kivy.uix.label import Label
from kivy.uix.widget import Widget

DRAG = 1.3 * pi  # How far one drag across the whole screen turns you
STILL = .2  # So close to the middle of the stick, you don't walk
FULL = .7  # From here on, you walk as fast as you can


class RoundButton(Label):
    down = BooleanProperty(False)

    def __init__(self, action, **kwargs):
        super().__init__(bold=True, outline_width=2,
                         size_hint=(None, None), **kwargs)
        self.action = action
        with self.canvas.before:
            self.color_of_circle = Color(1, 1, 1, .15)
            self.circle = Ellipse()
            Color(1, 1, 1, .5)
            self.edge = Line(width=1.5)
        self.bind(pos=self.draw, size=self.draw, down=self.draw)

    def draw(self, *args):
        self.color_of_circle.a = .45 if self.down else .15
        self.circle.pos, self.circle.size = self.pos, self.size
        self.edge.circle = (*self.center, self.width / 2)
        self.font_size = self.height / 4.5

    def hit(self, touch):
        # A bit bigger than it looks, because thumbs are big
        return hypot(touch.x - self.center_x,
                     touch.y - self.center_y) < self.width * .6


class TouchControls(Widget):
    """The game reads ahead, side and turn from here."""
    ahead = NumericProperty(0)
    side = NumericProperty(0)

    def __init__(self, game, **kwargs):
        super().__init__(**kwargs)
        self.game = game
        self.turn = 0.  # What the fingers turned since the last frame
        self.fire = RoundButton('fire', text='FIRE')
        self.use = RoundButton('use', text='OPEN')
        self.pause = RoundButton('pause', text='II')
        self.buttons = (self.fire, self.use, self.pause)
        for button in self.buttons:
            self.add_widget(button)
        with self.canvas:
            self.ring_color = Color(1, 1, 1, .3)
            self.ring = Line(width=2)
            self.knob_color = Color(1, 1, 1, .4)
            self.knob = Ellipse()
        self.jobs = {}  # What every finger does. The key is touch.uid.
        self.bind(size=self.place)

    def place(self, *args):
        h = self.height
        edge = self.game.edge
        self.reach = h * .15  # How far the stick can be moved
        self.home = edge + h * .25, h * .27
        self.fire.size = h * .25, h * .25
        self.fire.pos = self.width - edge - h * .31, h * .1
        self.use.size = h * .17, h * .17
        self.use.pos = self.width - edge - h * .53, h * .07
        self.pause.size = h * .11, h * .11
        self.pause.pos = self.width - edge - h * .14, h * .86
        self.draw_stick(self.home, self.home)

    def draw_stick(self, middle, knob):
        self.ring.circle = (*middle, self.reach)
        size = self.reach * .9
        self.knob.size = size, size
        self.knob.pos = knob[0] - size / 2, knob[1] - size / 2

    def finger_down(self, touch):
        for button in self.buttons:
            if button.hit(touch):
                button.down = True
                self.jobs[touch.uid] = button
                if button is self.use:
                    self.game.use()
                elif button is self.pause:
                    self.game.pause()
                return
        if touch.x < self.width * .4:
            # The newest finger walks. Sometimes a phone doesn't tell us that
            # the last one is gone, and then the stick would be stuck.
            self.jobs = {uid: job for uid, job in self.jobs.items()
                         if isinstance(job, RoundButton) or job[0] != 'walk'}
            # Pressing the top of the circle has to walk ahead at once. Only if
            # your thumb is far away from the circle, it comes to your thumb.
            x, y = self.home
            far = hypot(touch.x - x, touch.y - y)
            middle = self.home if far < self.reach * 1.7 else touch.pos
            self.jobs[touch.uid] = 'walk', middle
            self.move_stick(touch, middle)
        else:
            self.jobs[touch.uid] = 'turn', None

    def finger_move(self, touch):
        job = self.jobs.get(touch.uid)
        if job is None:
            return
        if isinstance(job, tuple) and job[0] == 'walk':
            self.move_stick(touch, job[1])
        elif isinstance(job, tuple) or job is self.fire:
            # You can also turn with the finger that shoots.
            self.turn -= touch.dx / self.width * DRAG

    def move_stick(self, touch, middle):
        x, y = middle
        dx, dy = touch.x - x, touch.y - y
        far = hypot(dx, dy) or 1
        part = far / self.reach
        # Small wobbles of the thumb don't count.
        speed = min(1, max(0, (part - STILL) / (FULL - STILL)))
        self.side, self.ahead = dx / far * speed, dy / far * speed
        shown = min(1, 1 / part)
        self.draw_stick(middle, (x + dx * shown, y + dy * shown))

    def finger_up(self, touch):
        job = self.jobs.pop(touch.uid, None)
        if isinstance(job, RoundButton):
            job.down = False
        elif job and job[0] == 'walk':
            self.stop_walking()

    def stop_walking(self):
        self.side = self.ahead = 0
        self.draw_stick(self.home, self.home)

    def let_go(self):
        """Forget all fingers, for example when a page comes up."""
        self.jobs.clear()
        self.turn = 0.
        for button in self.buttons:
            button.down = False
        self.stop_walking()

    def take_turn(self):
        turn, self.turn = self.turn, 0.
        return turn


def edge_of_screen():
    """Phones have round corners and a notch: stay away from them."""
    area = getattr(Window, 'safe_area', None)  # Only newer versions of Kivy
    side = 0
    if isinstance(area, dict):
        side = max(area.get('left', 0), area.get('right', 0))
    return max(side, Window.width * .05)
