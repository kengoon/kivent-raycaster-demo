"""A game in the style of Wolfenstein, made with KivEnt."""
import sys
from math import ceil, cos, exp, hypot, pi, radians, sin, tan
from pathlib import Path
from random import gauss, uniform

from kivy.config import Config
from kivy.utils import platform

PHONE = platform in ('android', 'ios')
if not PHONE:  # On a phone, every tap would count twice: as finger and mouse.
    Config.set('input', 'mouse', 'mouse,disable_multitouch')
Config.set('kivy', 'exit_on_escape', 0)

from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image
from kivy.core.window import Keyboard, Window
from kivy.graphics import BindTexture, Callback, Rectangle, RenderContext
from kivy.graphics.opengl import (
    GL_DEPTH_BUFFER_BIT, GL_DEPTH_TEST, glClear, glDisable, glEnable)
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget

import kivent_core  # noqa: F401
import kivent_cymunk  # noqa: F401
from kivent_core.managers.resource_managers import texture_manager

from building import EXIT, SIZE, SQUARE, STAY_OPEN, DOOR_TIME, Building
from gun import Gun  # noqa: F401
from levels import LEVELS
from monsters import Monster
from sounds import Sounds
from touch_controls import TouchControls, edge_of_screen

HERE = Path(__file__).resolve().parent
TOUCH = PHONE or 'touch' in sys.argv[1:]
PICTURES = 13  # Pictures in walls.png
SPEED, TURN = 3.4 * SQUARE, 2.6
PUSH = 20 * SQUARE  # How quickly something gets faster or slower
PELLETS = 7  # A shotgun shell is full of them
WALL, PLAYER, MONSTER, BALL = 1, 2, 3, 4  # Kinds of bodies for Cymunk
LETTERS = {'s': 'soldier', 'i': 'imp', 'h': 'small_health', 'H': 'big_health',
           'a': 'shells', 'A': 'box', 'k': 'key_a'}
START = {'health': 100, 'shells': 10}

texture_manager.load_atlas(str(HERE / 'assets' / 'sprites.atlas'))


def shader_text(name):
    text = (HERE / 'shaders' / name).read_text()
    if name.endswith('.fs'):
        text = (HERE / 'shaders' / 'ray.glsl').read_text() + text
    return text


class Walls(Widget):
    """One rectangle as big as the window. Its shader draws the building."""

    def __init__(self, **kwargs):
        self.canvas = RenderContext(use_parent_projection=True,
                                    use_parent_modelview=True)
        super().__init__(**kwargs)
        self.canvas.shader.vs = shader_text('walls.vs')
        self.canvas.shader.fs = shader_text('walls.fs')
        picture = Image(str(HERE / 'assets' / 'walls.png')).texture
        picture.mag_filter = 'nearest'
        with self.canvas:
            self.rectangle = Rectangle(
                texture=picture, tex_coords=(0, 0, 1, 0, 1, 1, 0, 1))
        self.canvas['pictures'] = float(PICTURES)

    def on_size(self, *args):
        self.rectangle.size = self.size


class Game(FloatLayout):
    health = NumericProperty(100)
    shells = NumericProperty(0)
    has_key = BooleanProperty(False)
    message = StringProperty('')
    kills = StringProperty('')
    redness = NumericProperty(0)  # The screen gets red when something hurts
    state = StringProperty('load')  # menu, play, pause, dead, next or won
    title = StringProperty('')
    text = StringProperty('')
    touch = BooleanProperty(TOUCH)  # Are there buttons on the screen?
    edge = NumericProperty(0)  # Free space on the left and right

    def on_kv_post(self, base_widget):
        # Without __self__ it is a weak reference, which is slower.
        self.gameworld = self.ids.gameworld.__self__
        self.physics = self.ids.physics.__self__
        self.gun = self.ids.gun.__self__
        self.sounds = Sounds()
        self.controls = None
        if self.touch:
            self.controls = TouchControls(self)
            self.ids.controls.add_widget(self.controls)
            self.bind(size=self.find_edge)
            Window.allow_screensaver = False
        self.keys = set()
        self.angle = 0.
        self.level = 0
        self.message_time = 0.
        self.monsters = {}  # The living ones. The key is the entity_id.
        self.items = {}
        self.balls = set()
        self.wall_bodies = set()
        self.effects = []
        self.hits = []
        self.gameworld.init_gameworld(
            ['position', 'rotate', 'cymunk_physics', 'pictures'],
            callback=self.start)

    def start(self):
        self.gameworld.add_state(
            'main', systems_added=['pictures'],
            systems_unpaused=['cymunk_physics', 'pictures'])
        self.gameworld.state = 'main'
        self.set_up_shaders()
        # Cymunk puts a body to sleep when it stands still for 5 seconds, and
        # a new speed doesn't wake it up: you couldn't walk any more.
        self.physics.space.sleep_time_threshold = float('inf')
        for other in (WALL, PLAYER, MONSTER, BALL):
            self.physics.add_collision_handler(
                BALL, other, begin_func=self.ball_touches)
        Window.bind(on_key_down=self.key_down, on_key_up=self.key_up,
                    on_focus=lambda *args: self.keys.clear())
        self.start_level(0, START)
        keys = ('Left thumb: walk     Right thumb: turn\n'
                'FIRE: shoot     OPEN: open doors') if self.touch else (
                'W A S D: walk     Left, right: turn\n'
                'Space: shoot     E: open doors')
        self.show_page('menu', 'KIVENT 3D', 'Find the red key and the exit.\n'
                       f'{keys}\n\n{self.press} to start')
        # KivEnt would update itself, too. Then everything would be too fast.
        Clock.unschedule(self.gameworld.update)
        Clock.schedule_interval(self.update, 0)

    def find_edge(self, *args):
        self.edge = edge_of_screen()
        self.controls.place()

    def set_up_shaders(self):
        pictures = self.ids.pictures.canvas
        pictures.shader.vs = shader_text('pictures.vs')
        pictures.shader.fs = shader_text('pictures.fs')
        pictures['square_size'] = float(SQUARE)
        with pictures.before:
            Callback(self.start_depth)
        with pictures.after:
            Callback(self.stop_depth)
        self.canvases = (self.ids.walls.canvas, pictures)
        self.map_textures = []
        for canvas in self.canvases:
            with canvas.before:
                self.map_textures.append(BindTexture(index=1))
            canvas['map'] = 1
            canvas['map_size'] = float(SIZE)

    def start_depth(self, instruction):
        """From now on, near monsters cover the ones behind them."""
        glEnable(GL_DEPTH_TEST)
        glClear(GL_DEPTH_BUFFER_BIT)

    def stop_depth(self, instruction):
        glDisable(GL_DEPTH_TEST)

    @property
    def press(self):
        return 'Tap' if self.touch else 'Press Enter or click'

    # The level ---------------------------------------------------------------

    def start_level(self, number, bag):
        """bag is what you bring with you: health and shells."""
        self.gameworld.clear_entities()
        for things in (self.monsters, self.items, self.balls,
                       self.wall_bodies, self.effects, self.hits):
            things.clear()
        self.level = number
        self.bag = dict(bag)
        self.health, self.shells = bag['health'], bag['shells']
        self.has_key, self.redness = False, 0
        level = LEVELS[number]
        self.angle = radians(level['look'])
        self.building = Building(level)
        for instruction in self.map_textures:
            instruction.texture = self.building.texture
        walls = self.ids.walls.canvas
        walls['floor_picture'] = float(7 + level['floor'])
        walls['ceiling_picture'] = float(10 + level['ceiling'])
        self.add_walls()
        for door in self.building.doors.values():
            self.close_body(door)
        for letter, x, y in self.building.things:
            if letter == '@':
                self.player = self.gameworld.entities[
                    self.add_round(x, y, .25, PLAYER)]
            else:
                self.add_thing(LETTERS[letter], x, y)
        self.monster_count = len(self.monsters)
        self.player_square = None
        self.count_kills()
        self.gun.update(0, 0)
        self.look()

    def add_thing(self, name, x, y):
        if name in ('soldier', 'imp'):
            number = self.add_round(x, y, .3, MONSTER, name + '_a')
            self.monsters[number] = Monster(
                self, name, self.gameworld.entities[number])
        else:
            self.items[self.add_picture(name, x * SQUARE, y * SQUARE)] = name

    def add_picture(self, name, x, y):
        """Something without a body: you can walk through it."""
        return self.gameworld.init_entity(
            {'position': (x, y), 'rotate': 0.,
             'pictures': {'texture': name, 'size': (SQUARE, SQUARE)}},
            ['position', 'rotate', 'pictures'])

    def add_body(self, x, y, mass, shape, info, kind, picture=None,
                 velocity=(0, 0)):
        parts = {
            'position': (x, y), 'rotate': 0.,
            'cymunk_physics': {
                'main_shape': shape, 'position': (x, y), 'angle': 0.,
                'velocity': velocity, 'angular_velocity': 0.,
                'vel_limit': 1000., 'ang_vel_limit': 0., 'mass': mass,
                'col_shapes': [{
                    'shape_type': shape, 'elasticity': 0., 'friction': 0.,
                    'collision_type': kind, 'shape_info': info}]}}
        order = ['position', 'rotate', 'cymunk_physics']
        if picture:
            parts['pictures'] = {'texture': picture, 'size': (SQUARE, SQUARE)}
            order.append('pictures')
        return self.gameworld.init_entity(parts, order)

    def add_round(self, x, y, radius, kind, picture=None, velocity=(0, 0)):
        return self.add_body(
            x * SQUARE, y * SQUARE, 10, 'circle',
            {'inner_radius': 0, 'outer_radius': radius * SQUARE, 'mass': 10,
             'offset': (0, 0)}, kind, picture, velocity)

    def add_box(self, x, y, w):
        """A wall, w squares long. It never moves, because its mass is 0."""
        number = self.add_body(
            (x + w / 2) * SQUARE, (y + .5) * SQUARE, 0, 'box',
            {'width': w * SQUARE, 'height': SQUARE, 'mass': 0}, WALL)
        self.wall_bodies.add(number)
        return number

    def add_walls(self):
        """Walls next to each other become one long box."""
        for y in range(SIZE):
            x = 0
            while x < SIZE:
                start = x
                while x < SIZE and self.building.is_wall(x, y):
                    x += 1
                if x > start:
                    self.add_box(start, y, x - start)
                x += 1

    # Doors -------------------------------------------------------------------

    def close_body(self, door):
        door.body = self.add_box(door.x, door.y, 1)

    def open_door(self, door):
        if door.moving < 1 and door.open < 1:
            door.moving = 1
            self.play('doropn', self.middle_of(door))
        door.wait = STAY_OPEN

    def middle_of(self, door):
        return (door.x + .5) * SQUARE, (door.y + .5) * SQUARE

    def somebody_in(self, door):
        x, y = self.middle_of(door)
        bodies = [self.player] + [m.entity for m in self.monsters.values()]
        return any(abs(body.position.x - x) < .85 * SQUARE
                   and abs(body.position.y - y) < .85 * SQUARE
                   for body in bodies)

    def move_doors(self, dt):
        changed = False
        for door in self.building.doors.values():
            if door.moving:
                changed = True
                door.open += door.moving * dt / DOOR_TIME
                if door.open >= 1:
                    door.open, door.moving = 1., 0
                    if door.body is not None:
                        self.wall_bodies.discard(door.body)
                        self.gameworld.remove_entity(door.body)
                        door.body = None
                    self.player_square = None  # There is a new way
                elif door.open <= 0:
                    door.open, door.moving = 0., 0
            elif door.open == 1:
                door.wait -= dt
                if door.wait < 0 and not self.somebody_in(door):
                    door.moving = -1
                    self.close_body(door)
                    self.play('dorcls', self.middle_of(door))
        if changed:
            self.building.draw()

    def in_front(self):
        """The first door or wall that we can reach with our hands."""
        x, y = self.player.position.pos
        for far in (.5, 1, 1.5):
            square = (int(x / SQUARE + cos(self.angle) * far),
                      int(y / SQUARE + sin(self.angle) * far))
            kind = self.building.kinds[square[1]][square[0]]
            if kind:
                return kind, self.building.doors.get(square)
        return 0, None

    def use(self):
        """Open the door in front of us, or leave through the exit."""
        kind, door = self.in_front()
        if door:
            if door.locked and not self.has_key:
                self.say('You need the red key.')
                self.play('noway')
            else:
                self.open_door(door)
        elif kind == EXIT:
            self.play('swtchn')
            self.finish_level()

    # Shooting ----------------------------------------------------------------

    def shoot(self):
        if not self.gun.ready:
            return
        if not self.shells:
            if self.message_time <= 0:
                self.say('No shells!')
                self.play('noway')
            return
        self.shells -= 1
        self.gun.shoot()
        self.play('shotgn')
        x, y = self.player.position.pos
        points = {}
        for _ in range(PELLETS):
            angle = self.angle + gauss(0, .04)
            number, far = self.first_hit(x, y, angle)
            # A tiny bit in front of the thing, or the wall would hide it
            far -= 6
            place = x + cos(angle) * far, y + sin(angle) * far
            if number in self.monsters:
                points[number] = points.get(number, 0) + uniform(5, 15)
                self.add_effect('blood', 'abc', *place)
            else:
                self.add_effect('smoke', 'abcd', *place)
        for number, hurt in points.items():
            if self.monsters[number].get_hurt(hurt):
                self.kill(number)
        # Everybody who can hear the shot wakes up.
        heard = self.building.ways(int(x / SQUARE), int(y / SQUARE), False)
        for monster in self.monsters.values():
            x, y = monster.place
            if heard.get((int(x / SQUARE), int(y / SQUARE)), 99) < 18:
                monster.wake_up()

    def first_hit(self, x, y, angle):
        """What is the first thing in this direction? And how far is it?"""
        length = 2 * SIZE * SQUARE
        end = x + cos(angle) * length, y + sin(angle) * length
        me = self.player.entity_id
        hits = [(part, number) for number, part, _
                in self.physics.query_segment((x, y), end)
                if number != me and number not in self.balls]
        part, number = min(hits, default=(1, None))
        return number, part * length

    def can_see(self, place):
        """Is there no wall between this place and the player?"""
        hits = self.physics.query_segment(place, self.player.position.pos)
        return not any(hit[0] in self.wall_bodies for hit in hits)

    def kill(self, number):
        monster = self.monsters.pop(number)
        monster.say('die')
        x, y = monster.place
        # The body goes away, so nobody trips over it. The pictures stay.
        self.gameworld.remove_entity(number)
        self.add_effect(monster.kind, monster.facts['die'], x, y,
                        time=.13, stays=True)
        self.count_kills()

    def count_kills(self):
        dead = self.monster_count - len(self.monsters)
        self.kills = f'{dead} / {self.monster_count}'

    def add_effect(self, name, letters, x, y, time=.09, stays=False):
        """Show some pictures, one after the other."""
        number = self.add_picture(f'{name}_{letters[0]}', x, y)
        self.effects.append({
            'number': number, 'name': name, 'letters': letters, 'step': 0,
            'time': time, 'left': time, 'stays': stays})

    def move_effects(self, dt):
        still = []
        for effect in self.effects:
            effect['left'] -= dt
            if effect['left'] < 0:
                effect['left'] += effect['time']
                effect['step'] += 1
                if effect['step'] == len(effect['letters']):
                    if not effect['stays']:
                        self.gameworld.remove_entity(effect['number'])
                    continue
                entity = self.gameworld.entities[effect['number']]
                entity.pictures.texture_key = (
                    f"{effect['name']}_{effect['letters'][effect['step']]}")
            still.append(effect)
        self.effects = still

    # Fireballs ---------------------------------------------------------------

    def throw_ball(self, x, y, to_x, to_y):
        speed = 6.5 * SQUARE
        self.balls.add(self.add_round(
            x / SQUARE, y / SQUARE, .1, BALL, 'ball_a',
            (to_x * speed, to_y * speed)))

    def ball_touches(self, space, arbiter):
        """Cymunk calls this when a fireball touches something.

        It is in the middle of its work, so nothing may be removed now.
        We only write it down, and move_balls does the rest.
        """
        numbers = [shape.body.data for shape in arbiter.shapes]
        for ball, other in (numbers, numbers[::-1]):
            if ball in self.balls and other not in self.monsters \
                    and other not in self.balls:
                self.hits.append((ball, other))
        return False  # Don't bounce

    def move_balls(self):
        for ball, other in self.hits:
            if ball not in self.balls:
                continue  # It touched two things at once
            self.balls.discard(ball)
            entity = self.gameworld.entities[ball]
            x, y = entity.position.pos
            speed = entity.cymunk_physics.body.velocity
            # A step back, so we see the fire in front of the wall
            back = .15 * SQUARE / (hypot(speed.x, speed.y) or 1)
            self.gameworld.remove_entity(ball)
            self.play('firxpl', (x, y))
            if other == self.player.entity_id:
                self.hurt_player(uniform(10, 22))
            else:
                self.add_effect('ball', 'cde', x - speed.x * back,
                                y - speed.y * back)
        self.hits.clear()

    # The player --------------------------------------------------------------

    def hurt_player(self, points):
        if self.state != 'play':
            return
        self.health = max(0, self.health - round(points))
        self.redness = min(.4, self.redness + .1 + points / 60)
        if self.health:
            self.play('plpain')
        else:
            self.play('pldeth')
            self.show_page('dead', 'YOU DIED',
                           f'{self.press} to try this level again')

    def pick_up(self):
        """Take everything that we stand on, if we need it."""
        x, y = self.player.position.pos
        for number, name in list(self.items.items()):
            place = self.gameworld.entities[number].position
            if hypot(place.x - x, place.y - y) > .5 * SQUARE:
                continue
            sound = 'itemup'
            if name in ('small_health', 'big_health'):
                if self.health >= 100:
                    continue
                more = 10 if name == 'small_health' else 25
                self.health = min(100, self.health + more)
                self.say(f'First aid: {more} more health')
            elif name in ('shells', 'box'):
                if self.shells >= 50:
                    continue
                more = 4 if name == 'shells' else 10
                self.shells = min(50, self.shells + more)
                self.say(f'{more} shells')
            else:
                self.has_key = True
                self.say('You have the red key!')
                sound = 'getpow'
            self.play(sound)
            del self.items[number]
            self.gameworld.remove_entity(number)

    def steer(self, entity, x, y, dt):
        """Bring the speed closer to x and y.

        Don't set the full speed at once: then the body would push into a wall
        with all its power in every frame, and Cymunk couldn't hold it back.
        """
        body = entity.cymunk_physics.body
        now = body.velocity
        x, y = x - now.x, y - now.y
        part = min(1, PUSH * dt / (hypot(x, y) or 1))
        body.velocity = now.x + x * part, now.y + y * part

    def key_down(self, window, key, *args):
        self.keys.add(key)
        name = Keyboard.keycode_to_string(None, key)
        if name in ('enter', 'numpadenter'):
            self.go_on()
        elif self.state == 'play':
            if name in ('e', 'f'):
                self.use()
            elif name in ('escape', 'p'):
                self.pause()

    def pause(self):
        if self.state == 'play':
            self.show_page('pause', 'PAUSE', f'{self.press} to go on')

    def key_up(self, window, key, *args):
        self.keys.discard(key)

    def on_touch_down(self, touch):
        if self.state != 'play':
            # Who dies while shooting shouldn't skip the page by accident.
            if self.state in ('menu', 'pause') \
                    or Clock.get_time() - self.page_time > .8:
                self.go_on()
        elif self.controls:
            self.controls.finger_down(touch)
        else:
            self.shoot()
        return True

    def on_touch_move(self, touch):
        if self.controls:
            self.controls.finger_move(touch)

    def on_touch_up(self, touch):
        if self.controls:
            self.controls.finger_up(touch)

    def pressed(self, *names):
        return any(Keyboard.keycodes[name] in self.keys for name in names)

    def move_player(self, dt):
        turn = self.pressed('left') - self.pressed('right')
        turn *= TURN * dt
        ahead = self.pressed('w', 'up') - self.pressed('s', 'down')
        side = self.pressed('d') - self.pressed('a')
        shoot = self.pressed('spacebar')
        if self.controls:
            turn += self.controls.take_turn()
            ahead += self.controls.ahead
            side += self.controls.side
            shoot = shoot or self.controls.fire.down
        self.angle = (self.angle + turn) % (2 * pi)
        # Never faster than SPEED, but a stick can also walk slowly.
        length = max(1, hypot(ahead, side))
        x, y = cos(self.angle), sin(self.angle)
        self.steer(self.player, (x * ahead + y * side) / length * SPEED,
                   (y * ahead - x * side) / length * SPEED, dt)
        if shoot:
            self.shoot()

    # Pages: the start, a pause, the end --------------------------------------

    def show_page(self, state, title, text):
        self.state, self.title, self.text = state, title, text
        self.page_time = Clock.get_time()
        self.keys.clear()
        self.message = ''
        if self.controls:
            self.controls.let_go()

    def finish_level(self):
        if self.level + 1 < len(LEVELS):
            self.show_page('next', f'{LEVELS[self.level]["name"]}: DONE',
                           f'Monsters: {self.kills}\n\n'
                           f'{self.press} for the next level')
        else:
            self.show_page('won', 'YOU WON!', f'Monsters: {self.kills}\n'
                           'You are out. The sun is shining!\n\n'
                           f'{self.press} to play again')

    def go_on(self):
        if self.state == 'dead':
            # Full health, or who arrives hurt would lose again and again.
            self.start_level(self.level, {
                'health': 100, 'shells': max(self.bag['shells'], 12)})
        elif self.state == 'next':
            # Everybody starts a level with a fair chance.
            self.start_level(self.level + 1, {
                'health': max(self.health, 75),
                'shells': max(self.shells, 12)})
        elif self.state == 'won':
            self.start_level(0, START)
        if self.state in ('menu', 'dead', 'next', 'won'):
            self.say(LEVELS[self.level]['name'])
        if self.state != 'play':
            self.state = 'play'

    def say(self, text):
        self.message, self.message_time = text, 2.5

    def play(self, name, place=None):
        """Things far away are quieter."""
        volume = .6
        if place:
            x, y = self.player.position.pos
            far = hypot(place[0] - x, place[1] - y) / SQUARE
            volume *= exp(-far / 7)
        self.sounds.play(name, volume)

    # Every frame -------------------------------------------------------------

    def update(self, dt):
        if self.state != 'play':
            return
        dt = min(dt, .1)
        self.move_player(dt)
        x, y = self.player.position.pos
        square = int(x / SQUARE), int(y / SQUARE)
        if square != self.player_square:
            self.player_square = square
            self.ways = self.building.ways(*square, True)
        for monster in list(self.monsters.values()):
            monster.think(dt)
        self.move_doors(dt)
        self.move_world(dt)
        if self.controls:
            kind, door = self.in_front()
            self.controls.use.opacity = (
                1 if kind == EXIT or door and door.open < 1 else .35)
        self.move_balls()
        self.move_effects(dt)
        self.pick_up()
        speed = self.player.cymunk_physics.body.velocity
        self.gun.update(dt, min(1, hypot(speed.x, speed.y) / SPEED))
        self.redness = max(0, self.redness - dt * .8)
        self.message_time -= dt
        if self.message_time < 0:
            self.message = ''
        self.look()

    def move_world(self, dt):
        """Let KivEnt move and draw everything, in steps that fit this frame.

        With steps of always the same size, some frames would get one step and
        others two, and walking wouldn't look smooth.
        """
        steps = ceil(dt * 60 - .5) or 1
        # A tiny bit less, so rounding never swallows the last step
        self.physics.update_time = dt / steps * .9999
        self.ids.pictures.update_time = dt * .9999
        self.gameworld.update(dt)

    def look(self):
        """Tell both shaders where the player is and looks."""
        x, y = self.player.position.pos
        up = tan(pi / 6)  # We see 60 degrees from bottom to top.
        values = {
            'player': (x / SQUARE, y / SQUARE),
            'forward': (cos(self.angle), sin(self.angle)),
            'view': (up * self.width / self.height, up),
            'light': 3. if self.gun.flashes else 1.}
        for canvas in self.canvases:
            for name, value in values.items():
                canvas[name] = value


def resize_without_waiting(dt):
    """Window._do_resize without setting the size of the window again.

    Android decides the size. When Kivy 2 sets it, too, both can wait for each
    other forever as you come back to the game: the screen stays black.
    https://github.com/kivy/kivy/issues/9762
    """
    Window.dispatch('on_pre_resize', *Window.size)


if platform == 'android' and hasattr(Window, '_do_resize'):
    Window._do_resize = resize_without_waiting


class GameApp(App):
    info = StringProperty('')
    title = 'KivEnt 3D'

    def build(self):
        Clock.schedule_interval(self.show_fps, .5)
        return Game()

    def on_pause(self):
        """The phone shows another app: wait for us."""
        self.root.pause()
        return True

    def shader(self, name):
        return str(HERE / 'shaders' / name)

    def icon_of(self, name):
        return f'atlas://{HERE}/assets/gun/{name}'

    def show_fps(self, dt):
        self.info = f'{Clock.get_fps():.0f} FPS'


if __name__ == '__main__':
    GameApp().run()
