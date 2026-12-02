# Speedrun Timer

A simple, always-on-top speedrun timer for macOS. It floats over your game or capture window, tracks your splits, and compares each run against your personal best. It's built with Python and tkinter.

## Features

- Always-on-top, borderless, draggable overlay
- **Global hotkeys** that work while another app is focused
- **Editable splits**: rename, add, or delete them anytime
- **Personal best tracking** with green/red comparisons at each split
- Splits and PB are saved automatically between sessions
- Reset your PB whenever you want

## Download (Mac)

1. Go to the [Releases page](../../releases) and download `SpeedrunTimer.zip`.
2. Unzip it and move `SpeedrunTimer.app` wherever you like (for example, Applications).
3. Open it. Because the app isn't signed with an Apple Developer account, macOS will warn that it can't verify it. To open it anyway, go to **System Settings > Privacy & Security** and click **Open Anyway**.
4. For the global hotkeys to work, add `SpeedrunTimer.app` to both **Accessibility** and **Input Monitoring** under **System Settings > Privacy & Security**, then restart the app.

The app is built for Apple Silicon Macs and may not run on older Intel Macs.

## Controls

| Action | Hotkey (works anywhere) | Key (timer window focused) |
| --- | --- | --- |
| Start / stop | Ctrl + Shift + S | Space |
| Split | Ctrl + Shift + N | N |
| Reset run | Ctrl + Shift + R | R |
| Quit | Ctrl + Shift + Q | Q |

**Editing splits**
- Double-click a split name to rename it (press Enter to confirm).
- Click **+ add split** to add one.
- Rename a split to nothing and press Enter to delete it.
- Adding or deleting splits clears your saved PB, since the old times no longer line up. You can only add or delete when a run isn't in progress.

**Personal best**
- Finish a run faster than your PB and it's saved automatically.
- Click **reset PB**, then click again within 3 seconds to confirm.

## Using it over a game

The timer needs to float above your game, so run the game in windowed or borderless-windowed mode. macOS won't show a window over an app in true full-screen mode. For console games, a capture card feeding a windowed viewer (like QuickTime or OBS) works well.

## Run from source

Requires Python 3 (tkinter included) and a Mac.

```
git clone https://github.com/Henry-Barlow/speedrun-timer.git
cd speedrun-timer
pip3 install pynput
python3 timer.py
```

Your splits and PB are saved in `~/Library/Application Support/SpeedrunTimer/splits.json`.

## Build the app yourself

```
pip3 install pyinstaller
pyinstaller --windowed --noconfirm --name SpeedrunTimer timer.py
```

The app will be in the `dist` folder.

## Built with

- [Python](https://www.python.org/) and tkinter
- [pynput](https://pypi.org/project/pynput/) for global hotkeys
- [PyInstaller](https://pyinstaller.org/) for packaging

## Author

Made by Henry Barlow ([@Henry-Barlow](https://github.com/Henry-Barlow)) as a first coding project.
