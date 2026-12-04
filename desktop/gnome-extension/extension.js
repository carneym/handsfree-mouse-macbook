import Cairo from 'cairo';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {HeadMouseMenu} from './menu.js';

const WIDTH = 116;
const HEIGHT = 38;
const GAP = 16;
const SYMBOLS = {
    'Click': '•',
    'Double click': '2',
    'Right click': 'R',
    'Drag': '✥',
    'Holding': '✥',
    'Scroll': '↕',
    'Page': '↕',
    'Recenter': '+',
};

function badgePosition(pointer, monitor) {
    const [x, y] = pointer;
    const right = monitor.x + monitor.width;
    const bottom = monitor.y + monitor.height;
    const left = x + GAP + WIDTH <= right ? x + GAP : x - GAP - WIDTH;
    const top = y + GAP + HEIGHT <= bottom ? y + GAP : y - GAP - HEIGHT;
    return [
        Math.max(monitor.x, Math.min(left, right - WIDTH)),
        Math.max(monitor.y, Math.min(top, bottom - HEIGHT)),
    ];
}

function drawBadge(area, state) {
    if (!state)
        return;

    const cr = area.get_context();
    try {
        const [red, green, blue] = state.colour.slice(1).match(/../g)
            .map(channel => Number.parseInt(channel, 16) / 255);
        cr.setSourceRGBA(.05, .09, .12, .94);
        cr.arc(18, 19, 17, Math.PI / 2, 3 * Math.PI / 2);
        cr.arc(WIDTH - 18, 19, 17, -Math.PI / 2, Math.PI / 2);
        cr.closePath();
        cr.fill();

        if (state.timer || state.clicked) {
            cr.setLineWidth(2.5);
            cr.setSourceRGBA(red, green, blue, .32);
            cr.arc(19, 19, 14, 0, 2 * Math.PI);
            cr.stroke();
            cr.setSourceRGB(red, green, blue);
            cr.setLineCap(Cairo.LineCap.ROUND);
            const start = -Math.PI / 2;
            cr.arc(19, 19, 14, start, start + 2 * Math.PI * (state.clicked ? 1 : state.progress));
            cr.stroke();
        }
        cr.setSourceRGB(red, green, blue);
        cr.arc(19, 19, 10.5, 0, 2 * Math.PI);
        cr.fill();

        cr.selectFontFace('Sans', Cairo.FontSlant.NORMAL, Cairo.FontWeight.BOLD);
        cr.setFontSize(15);
        const symbol = SYMBOLS[state.label];
        const bounds = cr.textExtents(symbol);
        cr.setSourceRGB(.05, .09, .12);
        cr.moveTo(19 - bounds.xBearing - bounds.width / 2,
            19 - bounds.yBearing - bounds.height / 2);
        cr.showText(symbol);

        cr.setFontSize(11);
        cr.setSourceRGB(.96, .98, 1);
        cr.moveTo(39, 23);
        cr.showText(state.label);
    } finally {
        cr.$dispose();
    }
}

export default class HeadMouseBadge extends Extension {
    enable() {
        this._menu = new HeadMouseMenu(this.uuid);
        this._file = Gio.File.new_for_path(GLib.build_filenamev([
            GLib.get_user_runtime_dir(), 'head-mouse-badge.json',
        ]));
        this._cancellable = new Gio.Cancellable();
        this._area = new St.DrawingArea({width: WIDTH, height: HEIGHT, reactive: false, visible: false});
        this._area.connect('repaint', area => drawBadge(area, this._state));
        this._area.connect('destroy', () => this._stop());
        Main.layoutManager.addTopChrome(this._area);
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 33, () => {
            this._updatePosition();
            this._readState();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _readState() {
        if (this._reading || Main.sessionMode.isLocked)
            return;
        this._reading = true;
        const cancellable = this._cancellable;
        this._file.load_contents_async(cancellable, (file, result) => {
            if (cancellable.is_cancelled())
                return;
            this._reading = false;
            let state = null;
            try {
                const [, bytes] = file.load_contents_finish(result);
                const candidate = JSON.parse(new TextDecoder().decode(bytes));
                if (Object.hasOwn(SYMBOLS, candidate.label) &&
                    /^#[0-9a-f]{6}$/i.test(candidate.colour) &&
                    typeof candidate.updated_us === 'number' &&
                    candidate.updated_us <= GLib.get_monotonic_time() &&
                    Number.isFinite(candidate.progress) && candidate.progress >= 0 &&
                    candidate.progress <= 1)
                    state = candidate;
            } catch {
                // The app removes the file when it pauses or exits.
            }
            if (state?.updated_us !== this._state?.updated_us) {
                this._state = state;
                this._area.queue_repaint();
                this._updatePosition();
            }
        });
    }

    _updatePosition() {
        if (!this._state || Main.sessionMode.isLocked ||
            GLib.get_monotonic_time() - this._state.updated_us > 500000) {
            this._area.hide();
            return;
        }
        const pointer = global.get_pointer();
        const monitor = Main.layoutManager.monitors.find(({x, y, width, height}) =>
            pointer[0] >= x && pointer[0] < x + width &&
            pointer[1] >= y && pointer[1] < y + height);
        if (!monitor) {
            this._area.hide();
            return;
        }
        this._area.set_position(...badgePosition(pointer, monitor));
        this._area.show();
    }

    disable() {
        this._menu?.close();
        this._menu = null;
        if (this._area) {
            Main.layoutManager.removeChrome(this._area);
            this._area.destroy();
        }
    }

    _stop() {
        GLib.Source.remove(this._timer);
        this._cancellable.cancel();
        this._area = this._file = this._state = this._cancellable = null;
        this._reading = false;
    }
}
