"""Tk presentation for the existing sensor-validated calibration sequence."""
import time
import tkinter as tk
from tkinter import ttk

from calibration_head import CalibrationHead, demonstration_pose


class AnimatedCalibration:
    def __init__(self, app):
        self.app = app
        self.window = window = tk.Toplevel(app.root)
        window.title("Head Mouse · Guided calibration")
        window.transient(app.root)
        window.protocol("WM_DELETE_WINDOW", app.dismiss_guided)
        window.bind("<Escape>", lambda _event: app.dismiss_guided())
        window.minsize(460, 510)
        window.columnconfigure(0, weight=1)
        window.rowconfigure(2, weight=1)

        self.step = ttk.Label(window, anchor="center", style="Status.TLabel")
        self.step.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 3))
        self.title = ttk.Label(window, anchor="center", font=("Helvetica", 20, "bold"))
        self.title.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))
        canvas = tk.Canvas(window, width=480, height=300, background="#152f3e", highlightthickness=0)
        canvas.grid(row=2, column=0, sticky="nsew", padx=20)
        self.head = CalibrationHead(canvas)
        self.hint = ttk.Label(window, anchor="center", justify="center", wraplength=410)
        self.hint.grid(row=3, column=0, sticky="ew", padx=20, pady=10)
        self.progress = ttk.Progressbar(window, maximum=100)
        self.progress.grid(row=4, column=0, sticky="ew", padx=20)
        controls = ttk.Frame(window)
        controls.grid(row=5, column=0, pady=14)
        self.cancel = ttk.Button(controls, text="Cancel", command=app.dismiss_guided)
        self.cancel.grid(row=0, column=0, padx=4)
        self.retry = ttk.Button(controls, text="Retry", command=app.retry_guided)
        self.start = ttk.Button(controls, text="Turn on computer control", command=app.start_guided_control)
        self.after_id = None
        self.refresh()
        window.grab_set()
        window.focus_set()

    def refresh(self):
        flow = self.app.guided
        if flow is None:
            return
        now = time.monotonic()
        snapshot = flow.snapshot(now)
        phase, step, elapsed = flow.phase, flow.step, now - flow.started
        title = snapshot["title"]
        hint = "Match the model’s position and follow each prompt."
        if phase == "countdown":
            action = {"zero": "Hold still", "right": "Turn right", "down": "Nod down"}[step]
            title = f"{action} in {max(1, 3 - int(elapsed))}"
            hint = "Face straight ahead. Wait for the model to move." if step != "zero" else "Face straight ahead."
        elif phase == "capture":
            title = {"zero": "Hold still", "right": "Turn right", "down": "Nod down"}[step]
            hint = ("Follow the model. Hold that position until the bar fills." if step != "zero"
                    else snapshot["note"] or "Keep your head still while the bar fills.")
        elif phase == "error":
            hint = snapshot["note"]
        elif phase == "done":
            hint = "Choose Done to return to setup, or turn on computer control."

        self.step.configure(text=snapshot["step"])
        self.title.configure(text=title)
        self.hint.configure(text=hint)
        self.progress["value"] = snapshot["progress"] * 100
        fresh = self.app.last_rx is not None and now - self.app.last_rx <= .25
        self.cancel.configure(text="Done" if phase == "done" else "Cancel")
        if phase == "error":
            self.retry.grid(row=0, column=1, padx=4)
            self.retry.configure(state="normal" if fresh else "disabled")
        else:
            self.retry.grid_remove()
        if phase == "done":
            self.start.grid(row=0, column=1, padx=4)
            self.start.configure(state="normal" if fresh else "disabled")
        else:
            self.start.grid_remove()
        target = step if phase == "capture" else None
        self.head.draw(*demonstration_pose(phase, step, elapsed), target)
        self.after_id = self.window.after(33, self.refresh)

    def close(self):
        if self.after_id is not None:
            self.window.after_cancel(self.after_id)
        self.window.destroy()
