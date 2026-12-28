"""The shotgun at the bottom of the screen."""
from math import sin
from pathlib import Path

from kivy.atlas import Atlas
from kivy.graphics import Color, Rectangle
from kivy.uix.widget import Widget

FILE = Path(__file__).resolve().parent / 'assets' / 'gun.atlas'
# What we see after a shot, and for how long: fire, then load the next shell
SHOT = (('gun_a', 'flash_a', .05), ('gun_a', 'flash_b', .06),
        ('gun_a', None, .2), ('gun_b', None, .08), ('gun_c', None, .1),
        ('gun_d', None, .14), ('gun_c', None, .1), ('gun_b', None, .08))
# How far the big pictures are pushed to the right and under the screen
MOVED = {'gun_a': (0, 0), 'gun_b': (16, -66), 'gun_c': (18, -76),
         'gun_d': (24, -62)}


class Gun(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pictures = Atlas(str(FILE)).textures
        for texture in self.pictures.values():
            texture.mag_filter = 'nearest'
        self.step = len(SHOT)  # Behind the last one: the gun is ready
        self.time = 0.
        self.walked = 0.
        with self.canvas:
            self.flash_color = Color(1, 1, 1, 0)
            self.flash = Rectangle()
            Color(1, 1, 1, 1)
            self.gun = Rectangle()

    @property
    def ready(self):
        return self.step == len(SHOT)

    @property
    def flashes(self):
        return not self.ready and SHOT[self.step][1] is not None

    def shoot(self):
        self.step, self.time = 0, SHOT[0][2]

    def update(self, dt, speed):
        """speed is 0 when you stand and 1 when you run."""
        self.time -= dt
        while self.time < 0 and not self.ready:
            self.step += 1
            if not self.ready:
                self.time += SHOT[self.step][2]
        self.walked += dt * speed
        name, flash = 'gun_a', None
        if not self.ready:
            name, flash, _ = SHOT[self.step]
        dot = self.height / 210  # The size of one dot of the picture
        swing = speed if self.ready else 0
        middle = self.center_x + sin(self.walked * 7) * 7 * dot * swing
        bottom = self.y - abs(sin(self.walked * 7)) * 5 * dot * swing
        x, y = MOVED[name]
        texture = self.pictures[name]
        w, h = texture.size
        self.gun.texture = texture
        self.gun.size = w * dot, h * dot
        self.gun.pos = middle + (x - w / 2) * dot, bottom + y * dot
        self.flash_color.a = 1 if flash else 0
        if flash:
            texture = self.pictures[flash]
            w, h = texture.size
            self.flash.texture = texture
            self.flash.size = w * dot, h * dot
            self.flash.pos = middle - w / 2 * dot, bottom + 34 * dot
