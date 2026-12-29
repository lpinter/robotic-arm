"""Show live Xbox controller input in a window. No ESP32 needed.

python pc/visualizer.py
"""
import tkinter as tk

from controller import DEADZONE, arm_command, load_xinput, read_pad

BG, PANEL, LINE = "#1b1e24", "#2a2f38", "#596273"
TEXT, DIM, ON = "#f0f2f5", "#a4adbb", "#4cc2ff"
STICK_RADIUS = 65

# name: (XInput bit, x, y, active color)
BUTTONS = {
    "Y": (0x8000, 560, 105, "#ffd43b"),
    "X": (0x4000, 520, 145, "#4dabf7"),
    "B": (0x2000, 600, 145, "#ff6b6b"),
    "A": (0x1000, 560, 185, "#69db7c"),
    "LB": (0x0100, 120, 75, ON),
    "RB": (0x0200, 440, 75, ON),
    "Back": (0x0020, 245, 75, ON),
    "Start": (0x0010, 315, 75, ON),
    "\u25b2": (0x0001, 280, 125, ON),
    "\u25bc": (0x0002, 280, 205, ON),
    "\u25c0": (0x0004, 240, 165, ON),
    "\u25b6": (0x0008, 320, 165, ON),
}


class Visualizer:
    def __init__(self, root):
        self.root = root
        self.xinput = load_xinput()
        root.title("Controller test")
        root.resizable(False, False)
        self.canvas = c = tk.Canvas(root, width=680, height=430, bg=BG,
                                    highlightthickness=0)
        c.pack()

        self.status = self.text(340, 22, "", 12)
        self.triggers = [self.make_trigger("LT", 40), self.make_trigger("RT", 360)]
        self.buttons = {name: self.make_button(name, x, y)
                        for name, (_, x, y, _) in BUTTONS.items()}
        self.left = self.make_stick("Left stick: turn / tilt", 120, 185)
        self.right = self.make_stick("Right stick: head", 440, 185)

        c.create_line(20, 310, 660, 310, fill=LINE)
        self.text(20, 330, "Arm speeds (-1000 to 1000)", 10, DIM, "w")
        self.bars = [self.make_bar(name, 355 + i * 24)
                     for i, name in enumerate(("Turn", "Tilt", "Head"))]
        self.text(560, 330, "Command", 10, DIM)
        self.command = self.text(560, 360, "", 12)
        self.center = self.text(560, 395, "", 11, "#69db7c")

    def text(self, x, y, text, size, fill=TEXT, anchor="center"):
        return self.canvas.create_text(x, y, text=text, fill=fill, anchor=anchor,
                                       font=("Segoe UI", size))

    def make_trigger(self, name, x):
        self.text(x, 50, name, 10, DIM)
        self.canvas.create_rectangle(x + 20, 44, x + 160, 56, fill=PANEL, outline="")
        bar = self.canvas.create_rectangle(x + 20, 44, x + 20, 56, fill=ON, outline="")
        return bar, x + 20

    def make_button(self, name, x, y):
        w = 24 if len(name) > 2 else 18
        shape = self.canvas.create_oval(x - w, y - 16, x + w, y + 16,
                                        fill=PANEL, outline=LINE)
        return shape, self.text(x, y, name, 10)

    def make_stick(self, name, x, y):
        c, r = self.canvas, STICK_RADIUS
        ring = c.create_oval(x - r, y - r, x + r, y + r, fill=PANEL,
                             outline=LINE, width=2)
        d = r * DEADZONE / 32767
        c.create_rectangle(x - d, y - d, x + d, y + d, outline=LINE, dash=(3, 3))
        dot = c.create_oval(0, 0, 0, 0, fill=ON, outline="")
        self.text(x, y + r + 16, name, 10, DIM)
        value = self.text(x, y + r + 36, "", 10)
        return x, y, ring, dot, value

    def make_bar(self, name, y):
        self.text(20, y, name, 10, TEXT, "w")
        self.canvas.create_rectangle(70, y - 6, 390, y + 6, fill=PANEL, outline="")
        bar = self.canvas.create_rectangle(230, y - 6, 230, y + 6, fill=ON, outline="")
        self.canvas.create_line(230, y - 8, 230, y + 8, fill=LINE)
        return bar, self.text(440, y, "0", 10, TEXT, "e"), y

    def draw_stick(self, stick, raw_x, raw_y, pressed):
        x, y, ring, dot, value = stick
        px = x + raw_x / 32768 * STICK_RADIUS
        py = y - raw_y / 32768 * STICK_RADIUS
        c = self.canvas
        c.coords(dot, px - 9, py - 9, px + 9, py + 9)
        c.itemconfig(ring, outline=ON if pressed else LINE)
        c.itemconfig(value, text=f"X {raw_x}   Y {raw_y}")

    def draw(self, pad):
        c = self.canvas
        for (bar, x), level in zip(self.triggers, (pad.lt, pad.rt)):
            c.coords(bar, x, 44, x + 140 * level / 255, 56)
        for name, (bit, _, _, color) in BUTTONS.items():
            shape, label = self.buttons[name]
            pressed = pad.buttons & bit
            c.itemconfig(shape, fill=color if pressed else PANEL)
            c.itemconfig(label, fill=BG if pressed else TEXT)
        self.draw_stick(self.left, pad.lx, pad.ly, pad.buttons & 0x0040)
        self.draw_stick(self.right, pad.rx, pad.ry, pad.buttons & 0x0080)

        command = arm_command(pad)
        *speeds, center = map(int, command.split(","))
        for (bar, value, y), v in zip(self.bars, speeds):
            end = 230 + 160 * v / 1000
            c.coords(bar, min(230, end), y - 6, max(230, end), y + 6)
            c.itemconfig(value, text=v)
        c.itemconfig(self.command, text=command)
        c.itemconfig(self.center, text="Return to center" if center else "")

    def update(self):
        pad = read_pad(self.xinput)
        if pad:
            self.canvas.itemconfig(self.status, text="Controller connected",
                                   fill="#69db7c")
            self.draw(pad)
        else:
            self.canvas.itemconfig(self.status, fill="#ff6b6b",
                                   text="No controller found: check the USB cable")
        self.root.after(16 if pad else 500, self.update)


if __name__ == "__main__":
    window = tk.Tk()
    Visualizer(window).update()
    window.mainloop()
