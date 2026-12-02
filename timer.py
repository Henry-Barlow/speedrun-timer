import tkinter as tk
import time
import queue
from pynput import keyboard


class Timer:
    def __init__(self, root):
        self.root = root
        root.title("Speedrun Timer")
        root.attributes("-topmost", True)   # stay above other windows
        root.attributes("-alpha", 0.85)     # slightly see-through
        root.overrideredirect(True)         # no title bar or borders
        root.configure(bg="black")

        self.label = tk.Label(
            root, text="0:00.00", font=("Menlo", 48), fg="white", bg="black"
        )
        self.label.pack(padx=20, pady=20)

        self.running = False
        self.start_time = 0
        self.elapsed = 0
        self.drag_x = 0
        self.drag_y = 0

        # Normal keys (only work when the timer window is focused)
        root.bind("<space>", self.toggle)
        root.bind("r", self.reset)
        root.bind("q", lambda event: self.quit())
        self.label.bind("<Button-1>", self.start_drag)
        self.label.bind("<B1-Motion>", self.do_drag)

        # Global hotkeys (work even when another app is focused)
        self.commands = queue.Queue()
        self.hotkeys = keyboard.GlobalHotKeys({
            "<ctrl>+<shift>+s": lambda: self.commands.put("toggle"),
            "<ctrl>+<shift>+r": lambda: self.commands.put("reset"),
            "<ctrl>+<shift>+q": lambda: self.commands.put("quit"),
        })
        self.hotkeys.start()

        self.update()

    def toggle(self, event=None):
        if self.running:
            self.elapsed += time.perf_counter() - self.start_time
            self.running = False
        else:
            self.start_time = time.perf_counter()
            self.running = True

    def reset(self, event=None):
        self.running = False
        self.elapsed = 0

    def quit(self):
        self.hotkeys.stop()
        self.root.destroy()

    def start_drag(self, event):
        self.root.focus_force()
        self.drag_x = event.x
        self.drag_y = event.y

    def do_drag(self, event):
        x = self.root.winfo_x() + event.x - self.drag_x
        y = self.root.winfo_y() + event.y - self.drag_y
        self.root.geometry(f"+{x}+{y}")

    def current(self):
        if self.running:
            return self.elapsed + time.perf_counter() - self.start_time
        return self.elapsed

    def format(self, t):
        minutes = int(t // 60)
        seconds = t % 60
        return f"{minutes}:{seconds:05.2f}"

    def check_commands(self):
        while not self.commands.empty():
            command = self.commands.get()
            if command == "toggle":
                self.toggle()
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
        self.root.after(10, self.update)   # run again in 10 ms


root = tk.Tk()
Timer(root)
root.mainloop()