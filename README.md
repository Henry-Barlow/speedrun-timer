# Speedrun Timer

A speedrun timer for macOS that floats over your game. It tracks your splits, compares each run against your personal best, and remembers your best time for every individual split. You can resize it, drag it anywhere, and fade out the background so only the numbers are left.

Built with Python and PySide6 (Qt).

## Features

- **Always-on-top overlay** that stays above your game or capture window
- **Global hotkeys** that work while another app is focused
- **Editable splits**: rename, add, or delete them anytime, and they're saved automatically
- **Personal best tracking** with green and red +/- comparisons at each split
- **Best segments**: a BEST column shows your fastest time ever for each split, and a record-breaking split flashes gold
- **Background slider** that fades the panel from solid to fully see-through while the numbers stay sharp
- **Resizable**: drag the corner grip and the whole timer scales together
- High-contrast bright green numbers that are easy to read mid-run

## Download (Mac)

1. Go to the [Releases page](../../releases) and download `SpeedrunTimer.zip`.
2. Unzip it and move `SpeedrunTimer.app` wherever you like, such as your Applications folder.
3. Open it. The app isn't signed with an Apple Developer account, so macOS will say it can't verify it. Try to open it once, then go to **System Settings > Privacy & Security** and click **Open Anyway**.
4. For the global hotkeys to work, add `SpeedrunTimer.app` to both **Accessibility** and **Input Monitoring** under **System Settings > Privacy & Security**, then restart the app.

The app is built for Apple Silicon Macs and may not run on older Intel Macs. It's a fairly large download (a couple hundred MB) because it bundles Qt.

## Controls

| Action | Hotkey (works anywhere) | Key (timer window focused) |
| --- | --- | --- |
| Start / stop | Ctrl + Shift + S | Space |
| Split | Ctrl + Shift + N | N |
| Reset run | Ctrl + Shift + R | R |
| Quit | Ctrl + Shift + Q | Q |

You can also quit with the **×** in the top right.

**Moving and resizing**
- Click and drag anywhere on the timer to move it.
- Drag the **◢** grip in the bottom right to resize. Everything scales together.
- Drag the **background** slider to fade the panel. At 0% only the numbers remain.

Your size and background setting are remembered between sessions.

## Splits

- **Rename:** double-click a split name, type, and press Enter (Escape cancels).
- **Add:** click **+ add split**.
- **Delete:** rename a split to nothing and press Enter.

Adding and deleting only work when a run isn't in progress. Adding or deleting a split clears your saved personal best, since the old times no longer line up. Renaming keeps everything.

## Personal best and best segments

| Column | What it shows |
| --- | --- |
| **TIME** | Your time at each split in the current run |
| **+/-** | How far ahead (green) or behind (red) your personal best you are at that split |
| **BEST** | Your fastest-ever time for that section on its own |

- Finish a run faster than your PB and it's saved automatically, with a gold **New PB!**.
- Best segments are saved when you finish a full run, so quitting or resetting mid-run never overwrites your records.
- A BEST time turns **gold** when you beat the previous record for that split.
- Click **reset PB** and then **confirm?** within 3 seconds to clear your personal best **and** all best segments.

## Using it over a game

The timer has to float above your game, so run the game in windowed or borderless-windowed mode. macOS won't show a window over an app in true full-screen mode. For console games, a capture card feeding a windowed viewer (such as QuickTime or OBS) works well.

## Run from source

Requires a Mac with Python 3.

```
git clone https://github.com/Henry-Barlow/speedrun-timer.git
cd speedrun-timer
pip3 install PySide6 pynput
python3 timer.py
```

When running from source, grant **Accessibility** and **Input Monitoring** to the app you launch it from (Terminal or VS Code).

Your splits, records, size, and background setting are saved in:

```
~/Library/Application Support/SpeedrunTimer/splits.json
```

## Build the app yourself

```
pip3 install pyinstaller
pyinstaller --windowed --noconfirm --name SpeedrunTimer timer.py
```

The app will be in the `dist` folder. To zip it for sharing:

```
cd dist
ditto -c -k --keepParent SpeedrunTimer.app SpeedrunTimer.zip
```

## Troubleshooting

- **Hotkeys do nothing:** check that the app (or Terminal/VS Code, if running from source) is enabled under both Accessibility and Input Monitoring, then restart it. After rebuilding the app you may need to remove it from those lists and add it again.
- **Timer disappears behind my game:** switch the game to windowed or borderless-windowed mode.
- **Background is invisible:** that's the slider at 0%. Drag it back up. You can still grab the timer by its text.

## Built with

- [Python](https://www.python.org/)
- [PySide6](https://doc.qt.io/qtforpython-6/) (Qt) for the interface
- [pynput](https://pypi.org/project/pynput/) for global hotkeys
- [PyInstaller](https://pyinstaller.org/) for packaging

## Author

Made by Henry Barlow ([@Henry-Barlow](https://github.com/Henry-Barlow)) as a first coding project.