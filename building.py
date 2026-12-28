"""The building of one level: its squares, its doors, and the ways through it."""
from collections import deque

from kivy.graphics.texture import Texture

SIZE = 24  # Squares in a row
SQUARE = 64  # Size of one square for Cymunk
DOOR, LOCKED, EXIT = 5, 6, 7  # Their pictures in walls.png
SOLID = {'1': 1, '2': 2, '3': 3, '4': 4, 'D': DOOR, 'R': LOCKED, 'X': EXIT}
DOOR_TIME = .6  # Seconds that a door needs to open
STAY_OPEN = 4  # Seconds until it closes again


class Door:
    def __init__(self, x, y, locked, sideways):
        self.x, self.y = x, y
        self.locked = locked
        self.sideways = sideways  # True: you walk through it from left to right
        self.open = 0.  # 0 is closed, 1 is open
        self.moving = 0  # 1 opens, -1 closes, 0 stands still
        self.wait = 0.
        self.body = None  # The entity that stops everybody


class Building:
    def __init__(self, level):
        rows = level['map'].split()[::-1]  # Turned over, because y goes up
        self.kinds = [[SOLID.get(letter, 0) for letter in row] for row in rows]
        self.things = [(letter, x + .5, y + .5) for y, row in enumerate(rows)
                       for x, letter in enumerate(row)
                       if letter != '.' and letter not in SOLID]
        self.doors = {}
        for y, row in enumerate(self.kinds):
            for x, kind in enumerate(row):
                if kind in (DOOR, LOCKED):
                    sideways = not (row[x - 1] and row[x + 1])
                    self.doors[x, y] = Door(x, y, kind == LOCKED, sideways)
        self.texture = Texture.create((SIZE, SIZE), colorfmt='rgba')
        self.texture.mag_filter = self.texture.min_filter = 'nearest'
        # Phones may forget pictures while another app is open.
        self.texture.add_reload_observer(lambda texture: self.draw())
        self.draw()

    def draw(self):
        """Tell the shaders about the squares: one dot for each of them.

        red: the picture, green: how far the door is open,
        blue: 0 for a wall, and 128 or 255 for the two directions of a door
        """
        dots = bytearray()
        for y, row in enumerate(self.kinds):
            for x, kind in enumerate(row):
                door = self.doors.get((x, y))
                if door:
                    dots += bytes((kind, int(door.open * 255),
                                   128 if door.sideways else 255, 255))
                else:
                    dots += bytes((kind, 0, 0, 255))
        self.texture.blit_buffer(bytes(dots), colorfmt='rgba')

    def is_wall(self, x, y):
        """Is this square a wall? Doors aren't."""
        return bool(self.kinds[y][x]) and (x, y) not in self.doors

    def ways(self, x, y, through_doors):
        """How many steps is every square away from this one?

        It spreads out like water: first the squares next to us, then the
        squares next to those... Monsters walk to the smaller number.
        """
        steps = {(x, y): 0}
        todo = deque(steps)
        while todo:
            x, y = todo.popleft()
            for square in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if square in steps or self.is_wall(*square):
                    continue
                door = self.doors.get(square)
                if door and door.open < 1 and (
                        not through_doors or door.locked):
                    continue
                steps[square] = steps[x, y] + 1
                todo.append(square)
        return steps
