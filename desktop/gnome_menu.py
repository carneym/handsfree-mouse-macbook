"""Bridge the GNOME Shell menu to the Head Mouse Tk event loop."""
import fcntl
import os
from pathlib import Path
import socket
import time

from gnome_badge import publish_state

SOCKET_NAME = "head-mouse-menu.sock"
STATE_NAME = "head-mouse-menu.json"


def show_running_app():
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
            sender.setblocking(False)
            sender.sendto(b"show", str(Path(runtime) / SOCKET_NAME))
        return True
    except OSError:
        return False


class GnomeMenu:
    def __init__(self, app):
        self.app = app
        runtime = Path(os.environ["XDG_RUNTIME_DIR"])
        self.socket_path = runtime / SOCKET_NAME
        self.state_path = runtime / STATE_NAME
        self.lock = (runtime / "head-mouse-menu.lock").open("a")
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.next_sync = 0
        self.last_ping = None
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.socket_path.unlink(missing_ok=True)
            self.socket.bind(str(self.socket_path))
            self.socket_path.chmod(0o600)
            self.socket.setblocking(False)
            self.sync()
        except BaseException:
            self.socket.close()
            self.lock.close()
            raise

    def can_reopen(self):
        return self.last_ping is not None and time.monotonic() - self.last_ping < 4

    def process_actions(self):
        for _ in range(16):
            try:
                raw = self.socket.recv(128)
            except BlockingIOError:
                break
            try:
                self.apply(raw.decode("ascii"))
            except UnicodeDecodeError:
                continue
            except Exception as error:
                self.app.pause()
                self.app.notice.set(f"Top-bar action failed. {error}")

    def apply(self, command):
        app = self.app
        action, _, value = command.partition(":")
        if action == "ping":
            self.last_ping = time.monotonic()
        elif action == "show":
            app.show_setup()
        elif action == "pause":
            app.pause()
        elif action == "enable" and not (app.active and not app.practice.get()):
            if self.ready():
                app.toggle_computer()
                if not app.active:
                    app.show_setup()
        elif action == "mode" and value in app.available_modes():
            if value != app.action_mode.get():
                app.change_mode(value)
        elif action == "set" and value in ("Mode 1", "Mode 2"):
            if value != app.mode_set.get():
                app.mode_set.set(value)
                app.change_mode_set()
        elif action == "method" and value in self.click_methods():
            if value != app.click_method.get():
                app.click_method.set(value)
                app.change_click_method()
        elif action == "recenter" and self.ready():
            app.start_recenter()
        elif action == "calibrate":
            app.show_setup()
            if self.fresh() and not app.capture:
                app.open_animated_calibration()
        elif action == "disconnect" and app.feed:
            app.disconnect("Disconnected.")
        elif action == "quit":
            app.root.after_idle(app.close)

    def click_methods(self):
        return ("Dwell",) if self.app.connection_name() == "AirPods Pro" else ("Dwell", "Sound")

    def fresh(self):
        return self.app.last_rx is not None and time.monotonic() - self.app.last_rx <= .25

    def ready(self):
        app = self.app
        return bool(self.fresh() and app.motion is not None and not app.capture and
                    not app.recentering and not app.guided_running)

    def sync(self):
        now = time.monotonic()
        if now < self.next_sync:
            return
        self.next_sync = now + .2
        app = self.app
        try:
            publish_state(self.state_path, {
                "updated_us": int(now * 1_000_000),
                "connection": app.connection_status.get(),
                "mode": app.action_mode.get(),
                "set": app.mode_set.get(),
                "modes": app.available_modes(),
                "method": app.click_method.get(),
                "methods": self.click_methods(),
                "active": app.active and not app.practice.get(),
                "ready": self.ready(),
                "calibrate": self.fresh() and not app.capture,
                "connected": bool(app.feed),
                "recentering": bool(app.recentering),
            })
        except OSError:
            # The setup window remains available if the shell cannot read state.
            pass

    def close(self):
        self.socket.close()
        try:
            self.socket_path.unlink(missing_ok=True)
            self.state_path.unlink(missing_ok=True)
        finally:
            self.lock.close()
