import tkinter as tk
import time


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

        root.bind("<space>", self.toggle)             # space = start/stop
        root.bind("r", self.reset)                    # r = reset
        root.bind("q", lambda event: root.destroy())  # q = quit
        self.label.bind("<Button-1>", self.start_drag)
        self.label.bind("<B1-Motion>", self.do_drag)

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

    def start_drag(self, event):
        self.root.focus_force()   # helps keys work on a borderless window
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

    def update(self):
        self.label.config(text=self.format(self.current()))
        self.root.after(10, self.update)   # run again in 10 ms


root = tk.Tk()
Timer(root)
root.mainloop()