import tkinter as tk
import time


class Timer:
    def __init__(self, root):
        self.root = root
        root.title("Speedrun Timer")
        root.attributes("-topmost", True)   # stay above other windows
        root.attributes("-alpha", 0.85)     # slightly see-through
        root.configure(bg="black")

        self.label = tk.Label(
            root, text="0:00.00", font=("Menlo", 48), fg="white", bg="black"
        )
        self.label.pack(padx=20, pady=20)

        self.running = False
        self.start_time = 0
        self.elapsed = 0

        root.bind("<space>", self.toggle)   # space = start/stop
        root.bind("r", self.reset)          # r = reset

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