"""Does the game work? Three checks, and each one can run alone.

python check.py hidden    are monsters hidden behind walls and doors?
python check.py walls     do walls and closed doors stop us?
python check.py play      a robot plays all levels (add a number for its luck)

It needs two more packages: python -m pip install numpy pillow
"""
import os
import random
import sys
from math import atan2, cos, hypot, pi, sin, tan

os.environ['KIVY_NO_ARGS'] = '1'
os.environ['KIVY_AUDIO'] = 'none'
from kivy.config import Config
Config.set('graphics', 'width', 960)
Config.set('graphics', 'height', 600)

import numpy as np
from kivy.clock import Clock
from kivy.core.window import Keyboard, Window
from kivy.graphics.opengl import GL_RGBA, GL_UNSIGNED_BYTE, glReadPixels

import main
from building import EXIT, SIZE, SQUARE
from levels import LEVELS


def screen():
    Window.dispatch('on_draw')
    w, h = int(Window.width), int(Window.height)
    data = bytes(glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE))
    return np.frombuffer(data, np.uint8).reshape(h, w, 4)[..., :3]


def put(entity, x, y):
    entity.cymunk_physics.body.position = x * SQUARE, y * SQUARE
    entity.cymunk_physics.body.velocity = 0, 0
    entity.position.pos = x * SQUARE, y * SQUARE


def walls_of(building):
    return np.array([[building.is_wall(x, y) for x in range(SIZE)]
                     for y in range(SIZE)])


def in_sight(building, walls, x, y, to_x, to_y):
    """Walk to every point in tiny steps, and look if something is there.

    This is slow, but it doesn't share any idea with the shader.
    """
    way = np.linspace(0, 1, 4000)[:, None]
    ys = np.clip(y + (to_y - y) * way, 0, SIZE - .001)
    xs = np.clip(x + (to_x - x) * way, 0, SIZE - .001)
    rows, columns = ys.astype(int), xs.astype(int)
    free = ~walls[rows, columns].any(axis=0)
    for (column, row), door in building.doors.items():
        # Did we step over the middle of the door, where it isn't open?
        across, along = (xs - column, ys - row)[::1 if door.sideways else -1]
        inside = (rows == row) & (columns == column)
        over = (across[1:] >= .5) != (across[:-1] >= .5)
        shut = along[1:] >= int(door.open * 255) / 255
        free &= ~(inside[1:] & over & shut).any(axis=0)
    return free


def wider(columns, by=2):
    """The edges of a wall may be a tiny bit off."""
    return np.convolve(columns, np.ones(2 * by + 1), 'same') > 0


def check_hidden(game):
    rnd = random.Random(4)
    pictures = game.ids.pictures
    through = missing = drawn_columns = doors_between = 0
    counts = {'free': 0, 'partly': 0, 'hidden': 0}
    up = tan(pi / 6)
    for level in range(len(LEVELS)):
        game.start_level(level, main.START)
        building = game.building
        walls = walls_of(building)
        monster = next(m for m in game.monsters.values() if m.kind == 'imp')
        look = monster.entity.pictures
        # Nobody else may stand in front of it.
        for number in list(game.items) + list(game.monsters):
            if game.monsters.get(number) is not monster:
                game.gameworld.remove_entity(number)
        doors = list(building.doors.values())
        for number in range(130):
            for door in doors:
                door.open = rnd.choice((0, 1, rnd.random(), rnd.random()))
            building.draw()
            while True:
                x, y = rnd.uniform(1.3, SIZE - 1.3), rnd.uniform(1.3, SIZE - 1.3)
                if number % 2:  # Close to a door, on both sides of it
                    door = rnd.choice(doors)
                    a, b = rnd.uniform(.8, 3), -rnd.uniform(.8, 3)
                    c, d = rnd.uniform(-1, 1), rnd.uniform(-.6, .6)
                    if not door.sideways:
                        a, b, c, d = c, d, a, b
                    x, y = door.x + .5 + a, door.y + .5 + c
                    mx, my = door.x + .5 + b, door.y + .5 + d
                else:
                    mx, my = (rnd.uniform(1.3, SIZE - 1.3) for _ in range(2))
                places = ((x, y), (mx, my))
                if all(0 < a < SIZE and 0 < b < SIZE
                       and not building.kinds[int(b)][int(a)]
                       for a, b in places) and 1 < hypot(mx - x, my - y) < 9:
                    break
            put(game.player, x, y)
            put(monster.entity, mx, my)
            game.angle = atan2(my - y, mx - x) + rnd.uniform(-.4, .4)
            game.look()
            look.render = True
            pictures.update(True, 0)
            with_monster = screen()
            look.render = False
            pictures.update(True, 0)
            drawn = (with_monster != screen()).any(axis=(0, 2))
            look.render = True
            # Which columns should show it?
            fx, fy = cos(game.angle), sin(game.angle)
            far = (mx - x) * fx + (my - y) * fy
            side = (mx - x) * fy - (my - y) * fx
            w = len(drawn)
            across = (((np.arange(w) + .5) / w * 2 - 1)
                      * far * up * game.width / game.height)
            body = abs(across - side) < .36
            sight = np.zeros(w, bool)
            sight[body] = in_sight(building, walls, x, y,
                                   x + fx * far + fy * across[body],
                                   y + fy * far - fx * across[body])
            through += (drawn & ~wider(body & sight)).sum()
            # Its body is solid in the middle, so something has to be there.
            middle = abs(across - side) < .1
            lost = (middle & sight & ~wider(drawn)).sum()
            missing += lost
            drawn_columns += drawn.sum()
            if body.any():
                part = (body & sight).sum() / body.sum()
                counts['free' if part == 1 else 'partly' if part else
                       'hidden'] += 1
            doors_between += number % 2
    print(f'CHECK monsters: {counts}, {doors_between} times next to a door. '
          f'Of {drawn_columns} columns, {through} shine through and '
          f'{missing} are missing.')


def check_walls(game):
    """Run around with random keys, and count how often we are in a wall."""
    rnd = random.Random(2)
    names = ('w', 'w', 'a', 's', 'd', 'left', 'right')
    for level in range(len(LEVELS)):
        game.start_level(level, main.START)
        game.state = 'play'
        building = game.building
        for number in list(game.monsters):  # They would only disturb us
            game.monsters.pop(number)
            game.gameworld.remove_entity(number)
        inside = opened = 0
        deepest = 0.
        squares = set()
        floor = [(x + .5, y + .5) for y in range(SIZE) for x in range(SIZE)
                 if not building.kinds[y][x]]
        for number in range(9000):
            if number % 300 == 0:
                put(game.player, *rnd.choice(floor))
                game.angle = rnd.uniform(0, 2 * pi)
            if number % 40 == 0:
                game.keys = {Keyboard.keycodes[n] for n in names
                             if rnd.random() < .35}
                game.use()
                game.state = 'play'
            game.update(1 / 60)
            x, y = (value / SQUARE for value in game.player.position.pos)
            squares.add((int(x), int(y)))
            opened = max(opened, sum(d.open == 1
                                     for d in building.doors.values()))
            # How close is the nearest wall? We are .25 squares wide.
            for row in range(int(y) - 1, int(y) + 2):
                for column in range(int(x) - 1, int(x) + 2):
                    door = building.doors.get((column, row))
                    if building.is_wall(column, row) or door and door.body:
                        near = hypot(x - min(max(x, column), column + 1),
                                     y - min(max(y, row), row + 1))
                        deepest = max(deepest, .25 - near)
                        inside += near == 0
        print(f'CHECK walls, level {level + 1}: 9000 steps, {inside} inside a '
              f'wall, at most {deepest * 100:.1f}% of a square too deep, '
              f'{len(squares)} of {len(floor)} squares visited, '
              f'{opened} doors open at once')
    game.keys = set()


def robot_way(game, goals):
    """The next square on the way to the nearest goal."""
    x, y = (int(value / SQUARE) for value in game.player.position.pos)
    best = None
    for goal in goals:
        ways = game.building.ways(*goal, True)
        if (x, y) not in ways and game.has_key:
            for door in game.building.doors.values():
                door.locked = False  # We have the key
            ways = game.building.ways(*goal, True)
        steps = ways.get((x, y))
        if steps is not None and (best is None or steps < best[0]):
            best = steps, ways
    if best is None:
        return None
    ways = best[1]
    if not best[0]:
        return x, y
    return min(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)),
               key=lambda square: ways.get(square, 999))


def robot(game):
    """What a player without much talent would do."""
    x, y = (value / SQUARE for value in game.player.position.pos)
    keys = set()

    def turn_to(to_x, to_y):
        wrong = (atan2(to_y - y, to_x - x) - game.angle + pi) % (2 * pi) - pi
        if abs(wrong) > .05:
            keys.add('left' if wrong > 0 else 'right')
        return abs(wrong)

    seen = [monster.place for monster in game.monsters.values()
            if game.can_see(monster.place)]
    if seen and game.shells:
        near = min(seen, key=lambda p: hypot(p[0] / SQUARE - x,
                                             p[1] / SQUARE - y))
        to_x, to_y = near[0] / SQUARE, near[1] / SQUARE
        wrong, far = turn_to(to_x, to_y), hypot(to_x - x, to_y - y)
        if wrong < .15 and far < 6:
            keys.add('spacebar')
        keys.add('w' if far > 4 else 'a' if game.time % 2 < 1 else 'd')
        return keys
    items = {n: game.gameworld.entities[n].position.pos for n in game.items}
    goals = [(int(p[0] / SQUARE), int(p[1] / SQUARE))
             for n, p in items.items()
             if game.items[n] in ('shells', 'box') and game.shells < 45
             or game.items[n] in ('small_health', 'big_health')
             and game.health < 80
             or game.items[n] == 'key_a']
    square = robot_way(game, goals) if goals else None
    if square is None:
        kinds = game.building.kinds
        door = next((c, r) for r in range(SIZE) for c in range(SIZE)
                    if kinds[r][c] == EXIT)
        goals = [(c, r) for c, r in ((door[0] + 1, door[1]), (door[0] - 1, door[1]),
                                     (door[0], door[1] + 1), (door[0], door[1] - 1))
                 if 0 <= c < SIZE and 0 <= r < SIZE and not kinds[r][c]]
        square = robot_way(game, goals)
        if square == (int(x), int(y)):
            if turn_to(door[0] + .5, door[1] + .5) < .2:
                game.use()
            return keys
    door = game.building.doors.get(square)
    if turn_to(square[0] + .5, square[1] + .5) < .3:
        if door and door.open < 1:
            game.use()
        else:
            keys.add('w')
    return keys


def check_play(game):
    luck = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    random.seed(luck)
    game.go_on()
    deaths = 0
    game.time = 0.
    started, story = 0., []
    while game.state != 'won' and game.time < 1500 and deaths < 25:
        if game.state != 'play':
            if game.state == 'dead':
                deaths += 1
            else:
                story.append(f'{LEVELS[game.level]["name"]} '
                             f'{game.time - started:.0f} s, {game.kills} '
                             f'monsters, health {game.health}, '
                             f'shells {game.shells}, {deaths} deaths so far')
            started = game.time
            game.go_on()
        game.keys = {Keyboard.keycodes[name] for name in robot(game)}
        game.update(1 / 60)
        game.time += 1 / 60
    story.append(f'the last level {game.time - started:.0f} s, {game.kills}, '
                 f'health {game.health}')
    where = [round(v / SQUARE, 1) for v in game.player.position.pos]
    print(f'CHECK robot {luck}: {game.state} after {game.time:.0f} s and '
          f'{deaths} deaths, level {game.level + 1} at {where}, key '
          f'{game.has_key}; ' + '; '.join(story))
    # Play long enough, and something forgotten would fill the memory.
    count = game.gameworld.entity_manager.get_active_entity_count
    numbers = set()
    for _ in range(5):
        game.start_level(0, main.START)
        numbers.add(count())
    print(f'CHECK robot {luck}: entities in a fresh level 1: {numbers}')


CHECKS = {'hidden': check_hidden, 'walls': check_walls, 'play': check_play}


def run(dt):
    Clock.unschedule(app.root.update)
    names = sys.argv[1:2] or ['hidden', 'walls', 'play']
    for name in names:
        CHECKS[name](app.root)
    sys.stdout.flush()
    os._exit(0)


app = main.GameApp()
app.bind(on_start=lambda *_: Clock.schedule_once(run, 2))
app.run()
