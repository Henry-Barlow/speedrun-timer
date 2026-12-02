import sys
import os
import json
import time

from PySide6.QtCore import Qt, QTimer, Signal, QObject, QPoint
from PySide6.QtGui import QPainter, QColor, QFont, QFontMetrics, QPen
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QFrame, QLineEdit, QSlider, QLayout,
)
from pynput import keyboard

# Saved data lives in the standard Mac app-data folder
SPLITS_DIR = os.path.join(
    os.path.expanduser("~"), "Library", "Application Support", "SpeedrunTimer"
)
SPLITS_FILE = os.path.join(SPLITS_DIR, "splits.json")
DEFAULT_SPLITS = ["Split 1", "Split 2", "Split 3"]

MIN_SCALE = 0.5
MAX_SCALE = 4.0

# Panel colors
BG_RGB = (18, 20, 26)
BORDER_RGB = (44, 48, 64)

# Text colors
NUM = "#3dff6e"         # all numbers: bright green
TEXT = "#ffffff"        # split names, slider handle
MUTED = "#a3adc2"       # buttons and small controls
HEADER = "#8a94aa"      # column headings and placeholders
CURRENT = "#4de1ff"     # the split you're on now (cyan)
GOLD = "#ffc400"        # new PB / best-segment records
RED = "#ff5468"         # behind PB
FAINT = "#4f586b"       # disabled things


def load_data():
    """Returns (names, personal best, scale, background opacity, best segments)."""
    names, best, scale, alpha = list(DEFAULT_SPLITS), None, 1.0, 1.0
    segments = None
    try:
        with open(SPLITS_FILE) as f:
            data = json.load(f)
        if isinstance(data, list):           # old format: just a list of names
            data = {"names": data}
        saved_names = data.get("names")
        if isinstance(saved_names, list) and saved_names:
            names = saved_names
            saved_best = data.get("best")
            if isinstance(saved_best, list) and len(saved_best) == len(names):
                best = saved_best
            saved_segments = data.get("segments")
            if (isinstance(saved_segments, list)
                    and len(saved_segments) == len(names)
                    and all(s is None or isinstance(s, (int, float))
                            for s in saved_segments)):
                segments = saved_segments
        saved_scale = data.get("scale")
        saved_alpha = data.get("alpha")
        if isinstance(saved_scale, (int, float)):
            scale = min(max(saved_scale, MIN_SCALE), MAX_SCALE)
        if isinstance(saved_alpha, (int, float)):
            alpha = min(max(saved_alpha, 0.0), 1.0)
    except (FileNotFoundError, json.JSONDecodeError, AttributeError):
        pass
    if segments is None:
        segments = [None] * len(names)
    return names, best, scale, alpha, segments


class ClickLabel(QLabel):
    """A label that reports mouse presses, moves, releases and double-clicks.
    With passthrough=True, single clicks fall through to the window (so you
    can still drag the timer by grabbing it)."""

    pressed = Signal(QPoint)
    moved = Signal(QPoint)
    released = Signal()
    doubleClicked = Signal()

    def __init__(self, text="", passthrough=False):
        super().__init__(text)
        self.passthrough = passthrough

    def mousePressEvent(self, event):
        if self.passthrough:
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.pressed.emit(event.globalPosition().toPoint())
        event.accept()

    def mouseMoveEvent(self, event):
        if self.passthrough:
            event.ignore()
            return
        self.moved.emit(event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event):
        if self.passthrough:
            event.ignore()
            return
        self.released.emit()

    def mouseDoubleClickEvent(self, event):
        self.doubleClicked.emit()


class NameEdit(QLineEdit):
    """Text box for renaming a split. Escape cancels."""

    cancelled = Signal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            return
        super().keyPressEvent(event)


class Bridge(QObject):
    """Carries hotkey presses from the pynput thread to the window safely."""

    command = Signal(str)


class Timer(QWidget):
    def __init__(self):
        super().__init__()
        (self.split_names, self.best_times, self.scale,
         self.bg_alpha, self.best_segments) = load_data()

        self.setWindowTitle("Speedrun Timer")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.compare_times = self.best_times   # what this run is compared against
        self.new_pb = False
        self.confirming_pb = False
        self.editing = False
        self.running = False
        self.finished = False
        self.start_time = 0.0
        self.elapsed = 0.0
        self.split_times = []
        self.run_golds = []      # True for each split where you beat the best segment
        self.drag_offset = None
        self.grip_start = QPoint(0, 0)
        self.grip_w = 1
        self.grip_h = 1
        self.grip_scale = 1.0
        self.name_width = 10
        self.header_labels = []
        self.name_labels = []
        self.time_labels = []
        self.delta_labels = []
        self.best_labels = []
        self.fonts = []          # (widget, size, bold) for everything that scales

        self.confirm_timer = QTimer(self)
        self.confirm_timer.setSingleShot(True)
        self.confirm_timer.timeout.connect(self.cancel_pb_confirm)

        self.build_ui()
        self.rebuild_rows()
        self.apply_scale()

        # Global hotkeys (work when any app is focused)
        self.bridge = Bridge()
        self.bridge.command.connect(self.run_command)
        self.hotkeys = keyboard.GlobalHotKeys({
            "<ctrl>+<shift>+s": lambda: self.bridge.command.emit("toggle"),
            "<ctrl>+<shift>+n": lambda: self.bridge.command.emit("split"),
            "<ctrl>+<shift>+r": lambda: self.bridge.command.emit("reset"),
            "<ctrl>+<shift>+q": lambda: self.bridge.command.emit("quit"),
        })
        self.hotkeys.start()

        self.ticker = QTimer(self)
        self.ticker.setTimerType(Qt.TimerType.PreciseTimer)
        self.ticker.timeout.connect(self.tick)
        self.ticker.start(16)

    # ---------- building the window ----------

    def reg(self, widget, size, bold=False):
        """Register a widget so its font scales with the window."""
        self.fonts.append((widget, size, bold))
        return widget

    def paint(self, label, color):
        """Set a label's text color (only if it changed)."""
        if getattr(label, "_color", None) != color:
            label._color = color
            label.setStyleSheet(f"color: {color}; background: transparent;")

    def divider(self):
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: rgba(255, 255, 255, 45);")
        return line

    def has_records(self):
        """True if there's a saved PB or any saved best segment."""
        return bool(self.best_times) or any(s is not None for s in self.best_segments)

    def build_ui(self):
        self.root_layout = QVBoxLayout(self)
        # The window always shrinks/grows to exactly fit its contents
        self.root_layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)

        # Header
        header = QHBoxLayout()
        self.title_label = self.reg(QLabel("SPEEDRUN TIMER"), 10, True)
        self.paint(self.title_label, HEADER)
        header.addWidget(self.title_label)
        header.addStretch()
        self.quit_btn = self.reg(ClickLabel("\u00d7"), 16, True)
        self.paint(self.quit_btn, MUTED)
        self.quit_btn.pressed.connect(lambda pos: self.quit())
        header.addWidget(self.quit_btn)
        self.root_layout.addLayout(header)

        # Main timer + PB
        self.timer_label = self.reg(QLabel("0:00.00"), 60, True)
        self.timer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.paint(self.timer_label, NUM)
        self.root_layout.addWidget(self.timer_label)

        self.pb_label = self.reg(QLabel("PB --"), 16, True)
        self.pb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.paint(self.pb_label, NUM)
        self.root_layout.addWidget(self.pb_label)

        self.root_layout.addWidget(self.divider())

        # Splits
        self.splits_widget = QWidget()
        self.splits_grid = QGridLayout(self.splits_widget)
        self.splits_grid.setContentsMargins(0, 4, 0, 4)
        self.splits_grid.setColumnStretch(0, 1)
        self.root_layout.addWidget(self.splits_widget)

        self.root_layout.addWidget(self.divider())

        # Footer row 1: add split (left), reset PB (right)
        footer1 = QHBoxLayout()
        self.add_label = self.reg(ClickLabel("+ add split"), 12, True)
        self.paint(self.add_label, MUTED)
        self.add_label.pressed.connect(lambda pos: self.add_split())
        footer1.addWidget(self.add_label)
        footer1.addStretch()
        self.pb_btn = self.reg(ClickLabel("reset PB"), 12, True)
        self.pb_btn.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.paint(self.pb_btn, MUTED)
        self.pb_btn.pressed.connect(lambda pos: self.reset_pb_click())
        footer1.addWidget(self.pb_btn)
        self.root_layout.addLayout(footer1)

        # Footer row 2: background slider (left), resize grip (right)
        footer2 = QHBoxLayout()
        self.bg_text = self.reg(QLabel("background"), 10, True)
        self.paint(self.bg_text, HEADER)
        footer2.addWidget(self.bg_text)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(round(self.bg_alpha * 100))
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.slider.valueChanged.connect(self.slider_changed)
        self.slider.sliderReleased.connect(self.save_splits)
        footer2.addWidget(self.slider)
        footer2.addStretch()
        self.grip = self.reg(ClickLabel("\u25e2"), 14, True)
        self.paint(self.grip, MUTED)
        self.grip.pressed.connect(self.grip_pressed)
        self.grip.moved.connect(self.grip_moved)
        self.grip.released.connect(self.save_splits)
        footer2.addWidget(self.grip)
        self.root_layout.addLayout(footer2)

    # ---------- background (the only part that fades) ----------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Tiny minimum so the window can still be grabbed at 0%
        a = max(3, int(self.bg_alpha * 255))
        painter.setBrush(QColor(*BG_RGB, a))
        painter.setPen(QPen(QColor(*BORDER_RGB, a), 1))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 10, 10)

    def slider_changed(self, value):
        self.bg_alpha = value / 100
        self.update()

    # ---------- sizing ----------

    def fnt(self, size, bold=False):
        f = QFont("Menlo")
        f.setPixelSize(max(6, round(size * self.scale)))
        f.setBold(bold)
        return f

    def apply_scale(self):
        s = self.scale
        m = max(6, int(14 * s))
        v = max(4, int(8 * s))
        self.root_layout.setContentsMargins(m, v, m, v)
        self.root_layout.setSpacing(max(2, int(4 * s)))
        self.splits_grid.setVerticalSpacing(max(1, int(2 * s)))
        self.splits_grid.setHorizontalSpacing(max(6, int(12 * s)))

        for widget, size, bold in self.fonts:
            widget.setFont(self.fnt(size, bold))

        big = QFontMetrics(self.fnt(60, True))
        self.timer_label.setMinimumWidth(big.horizontalAdvance("00:00.00") + int(20 * s))
        small = QFontMetrics(self.fnt(12, True))
        self.pb_btn.setMinimumWidth(small.horizontalAdvance("reset PB "))

        self.slider.setFixedWidth(int(110 * s))
        handle = max(8, int(12 * s))
        groove = max(2, int(3 * s))
        self.slider.setStyleSheet(f"""
            QSlider {{ background: transparent; }}
            QSlider::groove:horizontal {{
                height: {groove}px; background: #3a4058; border-radius: 1px;
            }}
            QSlider::sub-page:horizontal {{
                background: {CURRENT}; border-radius: 1px;
            }}
            QSlider::handle:horizontal {{
                background: {TEXT}; width: {handle}px; height: {handle}px;
                margin: -{(handle - groove) // 2}px 0; border-radius: {handle // 2}px;
            }}
        """)

        self.refresh_splits()
        self.apply_row_widths()
        self.layout().invalidate()
        self.adjustSize()

    def apply_row_widths(self):
        f17 = QFontMetrics(self.fnt(17, True))
        f15 = QFontMetrics(self.fnt(15, True))
        name_w = f17.horizontalAdvance("0" * self.name_width)
        time_w = f17.horizontalAdvance("00:00.00")
        delta_w = f15.horizontalAdvance("+00:00.00")
        best_w = f15.horizontalAdvance("00:00.00")
        for lbl in self.name_labels:
            lbl.setMinimumWidth(name_w)
        for lbl in self.time_labels:
            lbl.setMinimumWidth(time_w)
        for lbl in self.delta_labels:
            lbl.setMinimumWidth(delta_w)
        for lbl in self.best_labels:
            lbl.setMinimumWidth(best_w)

    def grip_pressed(self, pos):
        self.grip_start = pos
        self.grip_w = max(1, self.width())
        self.grip_h = max(1, self.height())
        self.grip_scale = self.scale

    def grip_moved(self, pos):
        dx = pos.x() - self.grip_start.x()
        dy = pos.y() - self.grip_start.y()
        ratio = ((self.grip_w + dx) / self.grip_w + (self.grip_h + dy) / self.grip_h) / 2
        new_scale = min(max(self.grip_scale * ratio, MIN_SCALE), MAX_SCALE)
        if abs(new_scale - self.scale) >= 0.01:
            self.scale = new_scale
            self.apply_scale()

    # ---------- dragging and keys ----------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self.drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.MouseButton.LeftButton) and self.drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        self.drag_offset = None

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Space:
            self.toggle()
        elif key == Qt.Key.Key_N:
            self.split()
        elif key == Qt.Key.Key_R:
            self.reset()
        elif key == Qt.Key.Key_Q:
            self.quit()
        else:
            super().keyPressEvent(event)

    # ---------- editing splits ----------

    def can_restructure(self):
        """Adding/deleting is only allowed when no run is in progress."""
        return not self.running and not self.split_times

    def save_splits(self):
        os.makedirs(SPLITS_DIR, exist_ok=True)
        data = {
            "names": self.split_names,
            "best": self.best_times,
            "segments": self.best_segments,
            "scale": self.scale,
            "alpha": self.bg_alpha,
        }
        with open(SPLITS_FILE, "w") as f:
            json.dump(data, f)

    def clear_best(self):
        """Old PB times no longer line up once splits are added or removed."""
        self.best_times = None
        self.compare_times = None

    def rebuild_rows(self):
        while self.splits_grid.count():
            item = self.splits_grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.hide()
                widget.deleteLater()
        self.header_labels = []
        self.name_labels = []
        self.time_labels = []
        self.delta_labels = []
        self.best_labels = []
        self.name_width = max(10, max(len(n) for n in self.split_names))

        # Column headings (row 0)
        for col, text in enumerate(["SPLIT", "TIME", "+/-", "BEST"]):
            head = QLabel(text)
            align = Qt.AlignmentFlag.AlignLeft if col == 0 else Qt.AlignmentFlag.AlignRight
            head.setAlignment(align | Qt.AlignmentFlag.AlignVCenter)
            self.splits_grid.addWidget(head, 0, col)
            self.header_labels.append(head)

        # One row per split (rows 1, 2, 3, ...)
        for i, name in enumerate(self.split_names):
            name_label = ClickLabel(name, passthrough=True)
            name_label.doubleClicked.connect(lambda i=i: self.edit_split(i))
            time_label = QLabel("-")
            time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            delta_label = QLabel("")
            delta_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            best_label = QLabel("-")
            best_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            self.splits_grid.addWidget(name_label, i + 1, 0)
            self.splits_grid.addWidget(time_label, i + 1, 1)
            self.splits_grid.addWidget(delta_label, i + 1, 2)
            self.splits_grid.addWidget(best_label, i + 1, 3)
            self.name_labels.append(name_label)
            self.time_labels.append(time_label)
            self.delta_labels.append(delta_label)
            self.best_labels.append(best_label)

        self.refresh_splits()
        self.apply_row_widths()
        self.layout().invalidate()
        self.adjustSize()

    def add_split(self):
        if not self.can_restructure() or self.editing:
            return
        self.split_names.append(f"Split {len(self.split_names) + 1}")
        self.best_segments.append(None)
        self.clear_best()
        self.save_splits()
        self.rebuild_rows()
        self.edit_split(len(self.split_names) - 1)

    def edit_split(self, i):
        if self.editing:
            return
        self.editing = True
        edit = NameEdit(self.split_names[i])
        edit.setFont(self.fnt(17, True))
        edit.setStyleSheet(
            f"background: rgba(255,255,255,40); color: {TEXT};"
            f"border: 1px solid {CURRENT}; padding: 1px;"
        )
        self.name_labels[i].hide()
        self.splits_grid.addWidget(edit, i + 1, 0)
        edit.setFocus()
        edit.selectAll()
        done = []

        def finish(save):
            if done:
                return
            done.append(True)
            new_name = edit.text().strip()
            self.editing = False
            if save:
                if new_name:
                    self.split_names[i] = new_name
                elif self.can_restructure() and len(self.split_names) > 1:
                    del self.split_names[i]      # empty name = delete
                    del self.best_segments[i]
                    if i < len(self.best_segments):
                        self.best_segments[i] = None   # that segment now spans two
                    self.clear_best()
                self.save_splits()
            self.rebuild_rows()
            self.setFocus()

        edit.editingFinished.connect(lambda: finish(True))
        edit.cancelled.connect(lambda: finish(False))

    # ---------- reset personal best + best segments ----------

    def reset_pb_click(self):
        if self.running or not self.has_records():
            return
        if self.confirming_pb:
            self.confirm_timer.stop()
            self.confirming_pb = False
            self.clear_best()
            self.best_segments = [None] * len(self.split_names)
            self.run_golds = []
            self.new_pb = False
            self.save_splits()
        else:
            self.confirming_pb = True
            self.confirm_timer.start(3000)
        self.refresh_splits()

    def cancel_pb_confirm(self):
        self.confirming_pb = False
        self.refresh_splits()

    # ---------- timer controls ----------

    def run_command(self, command):
        if command == "toggle":
            self.toggle()
        elif command == "split":
            self.split()
        elif command == "reset":
            self.reset()
        elif command == "quit":
            self.quit()

    def toggle(self):
        if self.finished:
            return
        if self.running:
            self.elapsed += time.perf_counter() - self.start_time
            self.running = False
        else:
            self.start_time = time.perf_counter()
            self.running = True

    def split(self):
        if not self.running:
            return
        t = self.current()
        i = len(self.split_times)
        previous = self.split_times[-1] if self.split_times else 0.0
        segment = t - previous
        prior = self.best_segments[i]
        # Gold = you beat a best segment that already existed
        self.run_golds.append(prior is not None and segment < prior)
        self.split_times.append(t)

        if len(self.split_times) == len(self.split_names):
            self.toggle()          # last split stops the clock
            self.finished = True
            if self.best_times is None or t < self.best_times[-1]:
                self.best_times = list(self.split_times)
                self.new_pb = True
            self.commit_segments()
        self.refresh_splits()

    def commit_segments(self):
        """Save new best segments (only when a full run is finished)."""
        previous = 0.0
        for i, t in enumerate(self.split_times):
            segment = t - previous
            previous = t
            best = self.best_segments[i]
            if best is None or segment < best:
                self.best_segments[i] = segment
        self.save_splits()

    def reset(self):
        self.running = False
        self.finished = False
        self.elapsed = 0.0
        self.split_times = []
        self.run_golds = []
        self.new_pb = False
        self.compare_times = self.best_times   # next run compares to the newest PB
        self.refresh_splits()

    def quit(self):
        self.hotkeys.stop()
        QApplication.quit()

    def closeEvent(self, event):
        self.hotkeys.stop()
        super().closeEvent(event)

    # ---------- display ----------

    def current(self):
        if self.running:
            return self.elapsed + time.perf_counter() - self.start_time
        return self.elapsed

    def format(self, t):
        minutes = int(t // 60)
        seconds = t % 60
        return f"{minutes}:{seconds:05.2f}"

    def refresh_splits(self):
        # Personal best label
        if self.new_pb:
            self.pb_label.setText("New PB!")
            self.paint(self.pb_label, GOLD)
        elif self.best_times:
            self.pb_label.setText(f"PB {self.format(self.best_times[-1])}")
            self.paint(self.pb_label, NUM)
        else:
            self.pb_label.setText("PB --")
            self.paint(self.pb_label, NUM)

        # Reset PB button
        if self.confirming_pb:
            self.pb_btn.setText("confirm?")
            self.paint(self.pb_btn, RED)
        else:
            self.pb_btn.setText("reset PB")
            self.paint(self.pb_btn, MUTED if self.has_records() else FAINT)

        for head in self.header_labels:
            head.setFont(self.fnt(10, True))
            self.paint(head, HEADER)

        done = len(self.split_times)
        for i in range(len(self.split_names)):
            delta_text = ""
            delta_color = NUM
            best_text = "-"
            best_color = HEADER
            time_text = "-"
            time_color = HEADER
            name_color = TEXT                   # split names: bright white
            prior = self.best_segments[i]

            if i < done:
                time_text = self.format(self.split_times[i])
                time_color = NUM
                if self.compare_times:
                    diff = self.split_times[i] - self.compare_times[i]
                    sign = "-" if diff < 0 else "+"
                    delta_text = sign + self.format(abs(diff))
                    delta_color = NUM if diff < 0 else RED
                previous = self.split_times[i - 1] if i > 0 else 0.0
                segment = self.split_times[i] - previous
                shown = segment if (prior is None or segment < prior) else prior
                best_text = self.format(shown)
                gold = self.run_golds[i] if i < len(self.run_golds) else False
                best_color = GOLD if gold else NUM
            else:
                if i == done and not self.finished:
                    name_color = CURRENT        # the split you're on now
                if prior is not None:
                    best_text = self.format(prior)
                    best_color = NUM

            self.name_labels[i].setFont(self.fnt(17, True))
            self.time_labels[i].setFont(self.fnt(17, True))
            self.delta_labels[i].setFont(self.fnt(15, True))
            self.best_labels[i].setFont(self.fnt(15, True))
            self.paint(self.name_labels[i], name_color)
            self.time_labels[i].setText(time_text)
            self.paint(self.time_labels[i], time_color)
            self.delta_labels[i].setText(delta_text)
            self.paint(self.delta_labels[i], delta_color)
            self.best_labels[i].setText(best_text)
            self.paint(self.best_labels[i], best_color)

    def tick(self):
        # Main timer: bright green, gold on a new PB
        if self.finished and self.new_pb:
            color = GOLD
        else:
            color = NUM
        self.timer_label.setText(self.format(self.current()))
        self.paint(self.timer_label, color)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Timer()
    window.show()
    window.raise_()
    window.activateWindow()
    sys.exit(app.exec())