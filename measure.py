"""Measure the speed, without waiting for the screen.

python measure.py 1280 800
python measure.py full
"""
import os
import sys
from time import perf_counter

os.environ['KIVY_NO_ARGS'] = '1'
from kivy.config import Config
Config.set('graphics', 'vsync', 0)
Config.set('graphics', 'maxfps', 0)
if sys.argv[1] == 'full':
    Config.set('graphics', 'fullscreen', 'auto')
else:
    Config.set('graphics', 'width', sys.argv[1])
    Config.set('graphics', 'height', sys.argv[2])

from kivy.clock import Clock
from kivy.core.window import Keyboard, Window
from kivy.graphics.opengl import glFinish

import main

FRAMES = 1500


def run(dt):
    game = app.root
    Clock.unschedule(game.update)
    game.start_level(2, main.START)  # The level with the most monsters
    game.state = 'play'
    for monster in game.monsters.values():
        monster.wake_up()
    times, work = [], []
    for number in range(FRAMES + 100):
        # Walk around: ahead, and a turn now and then
        game.keys = {Keyboard.keycodes['w']}
        if number // 60 % 3 == 0:
            game.keys.add(Keyboard.keycodes['left'])
        game.health = 100  # Nobody dies here
        start = perf_counter()
        game.update(1 / 60)
        updated = perf_counter()
        Window.dispatch('on_draw')
        glFinish()  # Wait until everything is really drawn
        Window.dispatch('on_flip')
        times.append(perf_counter() - start)
        work.append(updated - start)
    times, work = sorted(times[100:]), sorted(work[100:])
    middle, slow = times[FRAMES // 2], times[FRAMES * 99 // 100]
    print(f'SPEED {int(Window.width)} x {int(Window.height)} dots: '
          f'{1 / middle:.0f} FPS, {middle * 1000:.2f} ms for one picture '
          f'(moving everything {work[FRAMES // 2] * 1000:.2f} ms), '
          f'the slowest 1% take {slow * 1000:.2f} ms or more')
    app.stop()


app = main.GameApp()
app.bind(on_start=lambda *_: Clock.schedule_once(run, 1.5))
app.run()
