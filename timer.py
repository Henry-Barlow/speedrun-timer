import tkinter as tk
import time
import queue
import json
import os
from pynput import keyboard

# splits.json lives next to this file
SPLITS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "splits.json")
DEFAULT_SPLITS = ["Split 1", "Split 2", "Split 3"]


def load_data():
    """Returns (split names, personal best times or None)."""
    try:
        with open(SPLITS_FILE) as f:
            data = json.load(f)
        if isinstance(data, list):           # old format: just a list of names
            data = {"names": data, "best": None}
        names = data.get("names")
        best = data.get("best")
        if isinstance(names, list) and names:
            if not (isinstance(best, list) and len(best) == len(names)):
                best = None
            return names, best
    except (FileNotFoundError, json.JSONDecodeError, AttributeError):
        pass
    return list(DEFAULT_SPLITS), None


class Timer:
    def __init__(self, root):
        self.root = root
        root.title("Speedrun Timer")
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.85)
        root.overrideredirect(True)
        root.configure(bg="black")

        self.label = tk.Label(
            root, text="0:00.00", font=("Menlo", 48), fg="white", bg="black"
        )
        self.label.pack(padx=20, pady=(20, 0))

        self.pb_label = tk.Label(
            root, text="PB --", font=("Menlo", 14), fg="gray", bg="black"
        )
        self.pb_label.pack(pady=(0, 10))

        self.splits_frame = tk.Frame(root, bg="black")
        self.splits_frame.pack(padx=20, pady=(0, 20), fill="x")
        self.splits_frame.columnconfigure(1, weight=1)

        self.split_names, self.best_times = load_data()
        self.compare_times = self.best_times   # what this run is compared against
        self.new_pb = False
        self.name_labels = []
        self.time_labels = []
        self.delta_labels = []

        self.running = False
        self.finished = False
        self.start_time = 0
        self.elapsed = 0
        self.split_times = []
        self.drag_x = 0
        self.drag_y = 0

        # Normal keys (only when the timer window is focused)
        root.bind("<space>", self.toggle)
        root.bind("n", self.split)
        root.bind("r", self.reset)
        root.bind("q", self.quit_key)
        root.bind("<Button-1>", self.start_drag)
        root.bind("<B1-Motion>", self.do_drag)

        # Global hotkeys (work when any app is focused)
        self.commands = queue.Queue()
        self.hotkeys = keyboard.GlobalHotKeys({
            "<ctrl>+<shift>+s": lambda: self.commands.put("toggle"),
            "<ctrl>+<shift>+n": lambda: self.commands.put("split"),
            "<ctrl>+<shift>+r": lambda: self.commands.put("reset"),
            "<ctrl>+<shift>+q": lambda: self.commands.put("quit"),
        })
        self.hotkeys.start()

        self.rebuild_rows()
        self.update()

    # ---------- editing splits ----------

    def typing(self):
        """True if the user is typing in a rename box."""
        return isinstance(self.root.focus_get(), tk.Entry)

    def can_restructure(self):
        """Adding/deleting is only allowed when no run is in progress."""
        return not self.running and not self.split_times

    def save_splits(self):
        data = {"names": self.split_names, "best": self.best_times}
        with open(SPLITS_FILE, "w") as f:
            json.dump(data, f)

    def clear_best(self):
        """Old times no longer line up once splits are added or removed."""
        self.best_times = None
        self.compare_times = None

    def rebuild_rows(self):
        for widget in self.splits_frame.winfo_children():
            widget.destroy()
        self.name_labels = []
        self.time_labels = []
        self.delta_labels = []

        for i, name in enumerate(self.split_names):
            name_label = tk.Label(
                self.splits_frame, text=name, font=("Menlo", 16),
                fg="gray", bg="black", anchor="w"
            )
            name_label.grid(row=i, column=0, sticky="w")
            name_label.bind("<Double-Button-1>", lambda e, i=i: self.edit_split(i))

            time_label = tk.Label(
                self.splits_frame, text="-", font=("Menlo", 16),
                fg="gray", bg="black", anchor="e"
            )
            time_label.grid(row=i, column=1, sticky="e", padx=(30, 0))

            delta_label = tk.Label(
                self.splits_frame, text="", font=("Menlo", 14),
                fg="gray", bg="black", anchor="e", width=9
            )
            delta_label.grid(row=i, column=2, sticky="e", padx=(10, 0))

            self.name_labels.append(name_label)
            self.time_labels.append(time_label)
            self.delta_labels.append(delta_label)

        add_label = tk.Label(
            self.splits_frame, text="+ add split", font=("Menlo", 12),
            fg="gray", bg="black", anchor="w"
        )
        add_label.grid(row=len(self.split_names), column=0, columnspan=3,
                       sticky="w", pady=(8, 0))
        add_label.bind("<Button-1>", self.add_split)

        self.refresh_splits()

    def add_split(self, event=None):
        if not self.can_restructure():
            return
        self.split_names.append(f"Split {len(self.split_names) + 1}")
        self.clear_best()
        self.save_splits()
        self.rebuild_rows()
        self.edit_split(len(self.split_names) - 1)

    def edit_split(self, i):
        if self.typing():
            return
        entry = tk.Entry(self.splits_frame, font=("Menlo", 16), width=14)
        entry.insert(0, self.split_names[i])
        self.name_labels[i].grid_remove()
        entry.grid(row=i, column=0, sticky="w")
        entry.focus_force()
        entry.select_range(0, tk.END)

        def finish(event=None, save=True):
            new_name = entry.get().strip()
            entry.destroy()
            if save:
                if new_name:
                    self.split_names[i] = new_name
                elif self.can_restructure() and len(self.split_names) > 1:
                    del self.split_names[i]   # empty name = delete
                    self.clear_best()
                self.save_splits()
            self.rebuild_rows()
            self.root.focus_force()

        entry.bind("<Return>", finish)
        entry.bind("<Escape>", lambda e: finish(save=False))

    # ---------- timer controls ----------

    def toggle(self, event=None):
        if event is not None and self.typing():
            return
        if self.finished:
            return
        if self.running:
            self.elapsed += time.perf_counter() - self.start_time
            self.running = False
        else:
            self.start_time = time.perf_counter()
            self.running = True

    def split(self, event=None):
        if event is not None and self.typing():
            return
        if not self.running:
            return
        self.split_times.append(self.current())
        if len(self.split_times) == len(self.split_names):
            self.toggle()          # last split stops the clock
            self.finished = True
            total = self.split_times[-1]
            if self.best_times is None or total < self.best_times[-1]:
                self.best_times = list(self.split_times)
                self.new_pb = True
                self.save_splits()
        self.refresh_splits()

    def reset(self, event=None):
        if event is not None and self.typing():
            return
        self.running = False
        self.finished = False
        self.elapsed = 0
        self.split_times = []
        self.new_pb = False
        self.compare_times = self.best_times   # next run compares to the newest PB
        self.refresh_splits()

    def quit_key(self, event):
        if not self.typing():
            self.quit()

    def quit(self):
        self.hotkeys.stop()
        self.root.destroy()

    # ---------- dragging ----------

    def start_drag(self, event):
        if isinstance(event.widget, tk.Entry):
            return                 # let clicks in the rename box work
        self.root.focus_force()
        self.drag_x = event.x_root - self.root.winfo_x()
        self.drag_y = event.y_root - self.root.winfo_y()

    def do_drag(self, event):
        if isinstance(event.widget, tk.Entry):
            return
        x = event.x_root - self.drag_x
        y = event.y_root - self.drag_y
        self.root.geometry(f"+{x}+{y}")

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
            self.pb_label.config(text="New PB!", fg="gold")
        elif self.best_times:
            self.pb_label.config(text=f"PB {self.format(self.best_times[-1])}", fg="gray")
        else:
            self.pb_label.config(text="PB --", fg="gray")

        done = len(self.split_times)
        for i in range(len(self.split_names)):
            delta_text = ""
            delta_color = "gray"
            if i < done:
                color = "white"                 # finished
                text = self.format(self.split_times[i])
                if self.compare_times:
                    diff = self.split_times[i] - self.compare_times[i]
                    sign = "-" if diff < 0 else "+"
                    delta_text = sign + self.format(abs(diff))
                    delta_color = "lime" if diff < 0 else "red"
            elif i == done and not self.finished:
                color = "yellow"                # current split
                text = "-"
            else:
                color = "gray"                  # upcoming
                text = "-"
            self.name_labels[i].config(fg=color)
            self.time_labels[i].config(fg=color, text=text)
            self.delta_labels[i].config(fg=delta_color, text=delta_text)

    def check_commands(self):
        while not self.commands.empty():
            command = self.commands.get()
            if command == "toggle":
                self.toggle()
            elif command == "split":
                self.split()
            elif command == "reset":
                self.reset()
            elif command == "quit":
                self.quit()
                return False
        return True

    def update(self):
        if not self.check_commands():
            return
        self.label.config(text=self.format(self.current()))
        self.root.after(10, self.update)


root = tk.Tk()
Timer(root)
root.mainloop()