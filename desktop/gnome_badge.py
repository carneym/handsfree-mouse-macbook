"""Publish the pointer badge state to the local GNOME Shell extension."""
import json
import os
from pathlib import Path
import tempfile
import time

from mode_indicator import icon_state


def gnome_badge_available():
    return "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":") and bool(
        os.environ.get("XDG_RUNTIME_DIR"))


def publish_state(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent,
                                         prefix=".head-mouse-", delete=False) as file:
            temporary = Path(file.name)
            json.dump(data, file)
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


class GnomeModeBadge:
    def __init__(self):
        self.path = Path(os.environ["XDG_RUNTIME_DIR"]) / "head-mouse-badge.json"
        self.last_state = None
        self.last_write = 0

    def show(self, mode, **options):
        colour, _symbol, progress, timer, clicked = icon_state(mode, **options)
        label = "Recenter" if options.get("recentering") else mode
        if mode == "Drag" and options.get("dragging") and not options.get("recentering"):
            label = "Holding"
        state = (label, colour, round(progress, 2), timer, clicked)
        now = time.monotonic()
        if now - self.last_write < .03 or (state == self.last_state and now - self.last_write < .2):
            return
        data = dict(zip(("label", "colour", "progress", "timer", "clicked"), state))
        data["updated_us"] = int(now * 1_000_000)
        publish_state(self.path, data)
        self.last_state, self.last_write = state, now

    def hide(self):
        if self.last_state is not None:
            self.path.unlink(missing_ok=True)
            self.last_state, self.last_write = None, 0

    def close(self):
        self.hide()
