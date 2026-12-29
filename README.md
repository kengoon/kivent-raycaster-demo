# KivEnt 3D

A small game in the style of Wolfenstein, made with KivEnt: three levels, two kinds of monsters, one shotgun.

![The game](screenshot.png)

## Play it on Android

**[Download the game (APK, 35 MB)](https://github.com/kengoon/kivent-raycaster-demo/releases/latest/download/KivEnt-3D.apk)**

1. Open this page on your phone, and tap the link.
2. Open the downloaded file. Android asks if your browser may install apps: allow it.
3. Tap "Install", and then "Open".

You need Android 7 or newer, and a 64-bit phone. Most phones from the last years are. Android warns you because the
game isn't from the Play Store. The app is a test version: it doesn't ask for any permissions.

## Start it on a computer

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

With uv:

```bash
uv venv
source .venv/bin/activate
uv pip install --prerelease allow --index https://kengoon.github.io/kivent/simple/ "kivy>=2.3.1,<3" kivent-core kivent-cymunk
python main.py
```

`requirements.txt` gets unofficial test builds of KivEnt, because it isn't on PyPI yet.

## Play

Find the red key, open the red door, and leave through the exit.

| Key | What it does |
|---|---|
| W, S or up, down | Walk ahead and back |
| A, D | Walk to the side |
| Left, right | Turn |
| Space or a click | Shoot |
| E or F | Open a door, or use the exit |
| Esc or P | Pause |

On a phone:

| Finger | What it does |
|---|---|
| Left thumb | Walk. Press the top of the circle to walk ahead, or push the stick where you want to go. |
| Drag on the right side | Turn |
| FIRE | Shoot. Hold it to go on shooting, and drag to aim. |
| OPEN | Open a door, or use the exit. It lights up when you can. |
| II | Pause |

You can try the buttons on a computer, too: `python main.py touch`

Soldiers are weak, but their bullets are fast. Imps need more shells, but you can step aside when they throw a fireball.
Everybody who hears your shot comes to look for you. A closed door keeps the noise in.

## Make your own level

Open `levels.py`. Every level is a picture made of letters: `1` is a wall, `D` is a door, `s` is a soldier.
All letters are explained at the top of the file.

## Build the phone apps yourself

You need [KivyForge](https://github.com/ElliotGarbus/kivyforge). First copy the game into the phone projects:

```bash
python phones/copy_game.py
```

**Android:** plug in your phone and allow USB debugging.

```bash
cd phones/android
kivyforge lock -p android
kivyforge run -p android --device
```

**iPhone:** you need a Mac with Xcode, and your Apple team id.

```bash
cd phones/ios
kivyforge lock -p ios
kivyforge build -p ios --team-id YOUR_TEAM_ID
kivyforge open
```

In Xcode, check your team under "Signing & Capabilities", choose your iPhone, and press the play button. With a free Apple
account, an iPhone can only hold three apps of your own.

## How it works

| File | What is in it |
|---|---|
| `main.py` | The game: you, shooting, doors, fireballs, and things to collect |
| `monsters.py` | What the monsters do: wait, chase, attack, get hurt |
| `building.py` | The squares of a level, its doors, and the way to the player |
| `levels.py` | The three levels |
| `touch_controls.py` | The stick and the buttons for phones |
| `gun.py`, `sounds.py`, `game.kv` | The shotgun, the sounds, and everything on the screen |

- **The walls, floors and doors** are one rectangle, as big as the window. For every dot on the screen,
  `shaders/ray.glsl` walks from square to square until it finds something. The distance says how tall it is there.
- **Monsters, fireballs, items, blood and smoke** are KivEnt entities, drawn by one `RotateRenderer` with its own shader.
  It asks the same question: how far is the wall in this column? If the wall is closer, nothing is drawn there.
- **Cymunk** moves you, the monsters and the fireballs. It also tells us what a bullet hits first, and whether a monster
  can see you.

## Other files

These need two more packages: `python -m pip install numpy pillow` (with uv: `uv pip install numpy pillow`)

- `check.py` checks the game: `python check.py hidden`, `walls` or `play`. With `play`, a robot plays all levels.
- `measure.py` measures the speed: `python measure.py 1280 800` or `python measure.py full`
- `tools/make_sheets.py` made the big pictures in `assets`.

## License

The code is under the MIT license, see `LICENSE`. The pictures and sounds are from Freedoom and have their own license,
see `assets/README.md`.
