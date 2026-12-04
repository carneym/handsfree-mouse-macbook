"""A virtual mouse for Linux desktop sessions, including Wayland."""


class LinuxPointer:
    def __init__(self):
        try:
            from evdev import UInput, UInputError, ecodes
        except ImportError as error:
            raise RuntimeError("Install the Linux evdev dependency. See the Linux setup in README.md.") from error

        self.codes = ecodes
        self.position = (0, 0)
        try:
            self.device = UInput({
                ecodes.EV_KEY: [ecodes.BTN_LEFT, ecodes.BTN_RIGHT],
                ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y, ecodes.REL_HWHEEL, ecodes.REL_WHEEL],
            }, name="Head Mouse")
        except (OSError, UInputError) as error:
            raise RuntimeError(
                f"Cannot open the Linux virtual mouse ({error}). "
                "Check /dev/uinput and your user permissions. See the Linux setup in README.md."
            ) from error

    def button(self, right=False):
        return self.codes.BTN_RIGHT if right else self.codes.BTN_LEFT

    def move(self, dx, dy):
        self._relative(self.codes.REL_X, dx, self.codes.REL_Y, dy)
        # Wayland does not expose global pointer coordinates to this app.
        # Dwell uses only the distance between Head Mouse movement samples.
        x, y = self.position
        self.position = x + dx, y + dy

    def scroll(self, dx, dy):
        self._relative(self.codes.REL_HWHEEL, dx, self.codes.REL_WHEEL, dy)

    def _emit(self, kind, events):
        try:
            for code, value in events:
                self.device.write(kind, code, value)
            self.device.syn()
        except OSError:
            self.close()
            raise

    def _relative(self, x_code, dx, y_code, dy):
        events = [(code, value) for code, value in ((x_code, dx), (y_code, dy)) if value]
        if events:
            self._emit(self.codes.EV_REL, events)

    def press(self, button):
        self._emit(self.codes.EV_KEY, [(button, 1)])

    def release(self, button):
        if not self.closed:
            self._emit(self.codes.EV_KEY, [(button, 0)])

    def click(self, button, count=1):
        for _ in range(count):
            self.press(button)
            self.release(button)

    @property
    def closed(self):
        return self.device is None

    def close(self):
        if not self.closed:
            device, self.device = self.device, None
            device.close()
