"""Put the single pictures of Freedoom together into three big ones.

python tools/make_sheets.py FOLDER_WITH_THE_PICTURES

You only need this if you want to change the pictures.
It needs one more package: python -m pip install pillow
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SOURCE = Path(sys.argv[1])
ASSETS = Path(__file__).resolve().parent.parent / 'assets'
CELL = 80  # A wall is 80 dots high in the world of the monsters


def picture(name):
    return Image.open(SOURCE / f'{name}.png').convert('RGBA')


def sign(image, text, color):
    """Write a word in big, blocky letters on the picture."""
    small = Image.new('RGBA', (32, 11), color)
    ImageDraw.Draw(small).text((4, 0), text, (255, 255, 255, 255))
    image.paste(small.resize((96, 33), Image.NEAREST), (16, 8))


def make_walls():
    """The four walls, two doors, the exit, three floors and three ceilings."""
    old = Image.open(ASSETS / 'walls.png').crop((0, 0, 512, 128))
    door, locked, way_out = (
        picture(name).resize((128, 128), Image.NEAREST)
        for name in ('door2_4', 'door9_1', 'door3_6'))
    draw = ImageDraw.Draw(locked)
    for x in (4, 116):  # Two red stripes: this one needs the red key
        draw.rectangle((x, 6, x + 7, 108), (200, 20, 20, 255))
    sign(way_out, 'EXIT', (20, 120, 40, 255))
    others = [door, locked, way_out] + [
        picture(name).resize((128, 128), Image.NEAREST)
        for name in ('floor4_8', 'floor5_2', 'floor0_1',
                     'ceil5_1', 'ceil3_5', 'flat1')]
    sheet = Image.new('RGB', (128 * (4 + len(others)), 128))
    sheet.paste(old, (0, 0))
    for number, image in enumerate(others, 4):
        sheet.paste(image.convert('RGB'), (128 * number, 0))
    sheet.save(ASSETS / 'walls.png')


def make_sprites():
    """Every picture stands in a square of its own, with its feet at the bottom.

    So the game can swap pictures without changing the size of anything.
    """
    # Where the middle of a soldier is, so that he doesn't jump from side to side
    middle = {'possa1': 22, 'possb1': 21, 'possc1': 21, 'possd1': 21,
              'posse1': 17, 'possf1': 18, 'possg1': 19, 'possh0': 26}
    names = {f'imp_{x}': f'troo{x}1' for x in 'abcdefgh'}
    names |= {f'imp_{x}': f'troo{x}0' for x in 'ijklm'}
    names |= {f'soldier_{x}': f'poss{x}1' for x in 'abcdefg'}
    names |= {f'soldier_{x}': f'poss{x}0' for x in 'hijkl'}
    names |= {f'ball_{x}': f'bal1{x}0' for x in 'abcde'}
    names |= {f'blood_{x}': f'blud{x}0' for x in 'abc'}
    names |= {f'smoke_{x}': f'puff{x}0' for x in 'abcd'}
    names |= {'small_health': 'stima0', 'big_health': 'media0',
              'shells': 'shela0', 'box': 'ammoa0',
              'key_a': 'rkeya0', 'key_b': 'rkeyb0'}
    sheet = Image.new('RGBA', (1024, 512))
    atlas = {}
    for number, (name, file) in enumerate(names.items()):
        row, column = divmod(number, 12)
        image = picture(file)
        w, h = image.size
        x = CELL // 2 - middle.get(file, w // 2)
        # Balls, blood and smoke fly at half height, all others stand.
        flies = name.startswith(('ball', 'blood', 'smoke'))
        y = (CELL - h) // 2 if flies else CELL - h
        sheet.paste(image, (column * CELL + x, row * CELL + y))
        atlas[name] = [column * CELL, 512 - (row + 1) * CELL, CELL, CELL]
    sheet.save(ASSETS / 'sprites.png')
    (ASSETS / 'sprites.atlas').write_text(json.dumps({'sprites.png': atlas}))


def make_gun():
    """The shotgun, and the small pictures at the bottom of the screen."""
    names = {'gun_a': 'shtga0', 'gun_b': 'shtgb0', 'gun_c': 'shtgc0',
             'gun_d': 'shtgd0', 'flash_a': 'shtfa0', 'flash_b': 'shtfb0',
             'health': 'media0', 'shells': 'shela0', 'key': 'rkeya0'}
    sheet = Image.new('RGBA', (512, 256))
    atlas, x, y = {}, 1, 1
    for name, file in names.items():
        image = picture(file)
        w, h = image.size
        if x + w > 511:
            x, y = 1, 150
        sheet.paste(image, (x, y))
        atlas[name] = [x, 256 - y - h, w, h]
        x += w + 2
    sheet.save(ASSETS / 'gun.png')
    (ASSETS / 'gun.atlas').write_text(json.dumps({'gun.png': atlas}))


make_walls()
make_sprites()
make_gun()
