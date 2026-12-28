"""What the monsters do: wait, chase you, attack, get hurt, and die."""
from math import atan2, cos, hypot, sin
from random import random, uniform

from building import SQUARE

KINDS = {
    'soldier': {
        'health': 30, 'speed': 1.9, 'near': 5, 'aim': .35, 'fire': .2,
        'pain': .6, 'hurt': 'g', 'die': 'hijkl',
        'sounds': {'see': 'posit1', 'die': 'podth1'}},
    'imp': {
        'health': 75, 'speed': 2, 'near': 7, 'aim': .45, 'fire': .25,
        'pain': .4, 'hurt': 'h', 'die': 'ijklm',
        'sounds': {'see': 'bgsit1', 'die': 'bgdth1'}},
}


class Monster:
    def __init__(self, game, kind, entity):
        self.game = game
        self.kind = kind
        self.entity = entity
        self.facts = KINDS[kind]
        self.health = self.facts['health']
        self.state = 'wait'
        self.time = 0.  # How long this state still lasts
        self.look_time = uniform(0, .2)  # Not all look in the same moment
        self.sees = False
        self.rest = uniform(.3, 1)  # Until it may attack again
        self.walked = uniform(0, 1)

    @property
    def place(self):
        return self.entity.position.pos

    def show(self, letter):
        name = f'{self.kind}_{letter}'
        if self.entity.pictures.texture_key != name:
            self.entity.pictures.texture_key = name

    def say(self, what):
        self.game.play(self.facts['sounds'][what], self.place)

    def wake_up(self):
        if self.state == 'wait':
            self.state = 'chase'
            self.say('see')

    def think(self, dt):
        """Called for every living monster in every frame."""
        self.time -= dt
        self.rest -= dt
        self.look_time -= dt
        if self.look_time < 0:
            self.look_time = .15
            self.sees = self.game.can_see(self.place)
        getattr(self, self.state)(dt)

    def wait(self, dt):
        if self.sees:
            self.wake_up()

    def chase(self, dt):
        x, y = self.place
        me = self.game.player.position.pos
        to_x, to_y = me[0] - x, me[1] - y
        far = hypot(to_x, to_y) / SQUARE
        if self.sees and self.rest < 0 and far < self.facts['near'] + 2:
            self.state, self.time = 'aim', self.facts['aim']
            return
        if self.sees and far < 1:
            to_x = to_y = 0  # Close enough
        elif not self.sees or far > self.facts['near']:
            to_x, to_y = self.next_step(x, y, to_x, to_y)
        length = hypot(to_x, to_y) or 1
        speed = self.facts['speed'] * SQUARE
        self.game.steer(self.entity, to_x / length * speed,
                        to_y / length * speed, dt)
        self.walked += dt
        self.show('abcd'[int(self.walked / .15) % 4])

    def next_step(self, x, y, to_x, to_y):
        """Walk to the neighbor square that is closest to the player."""
        building, ways = self.game.building, self.game.ways
        column, row = int(x / SQUARE), int(y / SQUARE)
        here = ways.get((column, row))
        if here is None:
            return 0, 0  # A locked door is in between
        if here == 0:
            return to_x, to_y
        best = min(((column + 1, row), (column - 1, row),
                    (column, row + 1), (column, row - 1)),
                   key=lambda square: ways.get(square, 9999))
        door = building.doors.get(best)
        if door and door.open < 1:
            self.game.open_door(door)
            return 0, 0
        return (best[0] + .5) * SQUARE - x, (best[1] + .5) * SQUARE - y

    def aim(self, dt):
        self.game.steer(self.entity, 0, 0, dt)
        self.show('e')
        if self.time < 0:
            self.attack()
            self.state, self.time = 'fire', self.facts['fire']

    def fire(self, dt):
        self.game.steer(self.entity, 0, 0, dt)
        self.show('f' if self.kind == 'soldier' else 'g')
        if self.time < 0:
            self.state, self.rest = 'chase', uniform(.7, 1.8)

    def attack(self):
        game = self.game
        x, y = self.place
        me = game.player.position.pos
        far = hypot(me[0] - x, me[1] - y) / SQUARE
        angle = atan2(me[1] - y, me[0] - x)
        if self.kind == 'soldier':
            game.play('pistol', self.place)
            # The farther away you are, the harder it is to hit you.
            if game.can_see(self.place) and random() < .85 - far * .07:
                game.hurt_player(uniform(4, 12))
        elif far < 1.1:
            game.play('claw', self.place)
            game.hurt_player(uniform(10, 20))
        else:
            game.play('firsht', self.place)
            game.throw_ball(x, y, cos(angle), sin(angle))

    def hurt(self, dt):
        self.game.steer(self.entity, 0, 0, dt)
        self.show(self.facts['hurt'])
        if self.time < 0:
            self.state = 'chase'

    def get_hurt(self, points):
        """Returns True if that was too much."""
        self.health -= points
        if self.health <= 0:
            return True
        self.wake_up()
        if random() < self.facts['pain']:
            self.game.play('popain', self.place)
            self.state, self.time = 'hurt', .25
        return False
