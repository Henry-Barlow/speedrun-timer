import tkinter as tk
import time
import queue
import json
import os
from pynput import keyboard

# splits.json lives next to this file
SPLITS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "splits.json")
DEFAULT_SPLITS = ["Split 1", "Split 2", "Split 3"]


def load_splits():
    try:
        with open(SPLITS_FILE) as f:
            names = json.load(f)
        if isinstance(names, list) and names:
            return names
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return list(DEFAULT_SPLITS)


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
        self.label.pack(padx=20, pady=(20, 10))

        self.splits_frame = tk.Frame(root, bg="black")
        self.splits_frame.pack(padx=20, pady=(0, 20), fill="x")
        self.splits_frame.columnconfigure(1, weight=1)

        self.split_names = load_splits()
        self.name_labels = []
        self.time_labels = []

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
        with open(SPLITS_FILE, "w") as f:
            json.dump(self.split_names, f)

    def rebuild_rows(self):
        for widget in self.splits_frame.winfo_children():
            widget.destroy()
        self.name_labels = []
        self.time_labels = []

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

            self.name_labels.append(name_label)
            self.time_labels.append(time_label)

        add_label = tk.Label(
            self.splits_frame, text="+ add split", font=("Menlo", 12),
            fg="gray", bg="black", anchor="w"
        )
        add_label.grid(row=len(self.split_names), column=0, columnspan=2,
                       sticky="w", pady=(8, 0))
        add_label.bind("<Button-1>", self.add_split)

        self.refresh_splits()

    def add_split(self, event=None):
        if not self.can_restructure():
            return
        self.split_names.append(f"Split {len(self.split_names) + 1}")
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
        self.refresh_splits()

    def reset(self, event=None):
        if event is not None and self.typing():
            return
        self.running = False
        self.finished = False
        self.elapsed = 0
        self.split_times = []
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
        done = len(self.split_times)
        for i in range(len(self.split_names)):
            if i < done:
                color = "white"                 # finished
                text = self.format(self.split_times[i])
            elif i == done and not self.finished:
                color = "yellow"                # current split
                text = "-"
            else:
                color = "gray"                  # upcoming
                text = "-"
            self.name_labels[i].config(fg=color)
            self.time_labels[i].config(fg=color, text=text)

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