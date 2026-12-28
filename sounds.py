"""All sounds. The same one can be heard several times at once."""
from pathlib import Path

try:
    from kivy.core.audio_output import SoundLoader  # Kivy 3
except ImportError:
    from kivy.core.audio import SoundLoader  # Kivy 2

FOLDER = Path(__file__).resolve().parent / 'assets' / 'sounds'
COPIES = 3


class Sounds:
    def __init__(self):
        self.sounds = {}
        self.turn = {}
        for file in sorted(FOLDER.glob('*.wav')):
            copies = [SoundLoader.load(str(file)) for _ in range(COPIES)]
            name = file.stem[2:]  # dspistol is pistol
            self.sounds[name] = [sound for sound in copies if sound]
            self.turn[name] = 0

    def play(self, name, volume=1.):
        copies = self.sounds[name]
        if not copies or volume < .03:
            return
        self.turn[name] = (self.turn[name] + 1) % len(copies)
        sound = copies[self.turn[name]]
        sound.volume = volume
        sound.play()
