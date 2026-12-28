"""Copy the game into both phone projects. Run it before every build."""
import shutil
from pathlib import Path

PHONES = Path(__file__).resolve().parent
GAME = PHONES.parent
NOT_NEEDED = {'check.py', 'measure.py'}

for phone in ('android', 'ios'):
    target = PHONES / phone / 'src'
    if target.exists():
        shutil.rmtree(target)
    target.mkdir()
    for file in [*GAME.glob('*.py'), *GAME.glob('*.kv')]:
        if file.name not in NOT_NEEDED:
            shutil.copy(file, target)
    for folder in ('assets', 'shaders'):
        shutil.copytree(GAME / folder, target / folder)
    shutil.copy(PHONES / 'icon.png', PHONES / phone)
print('The game is copied.')
