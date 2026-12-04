import Gio from 'gi://Gio';
import GioUnix from 'gi://GioUnix';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const MODES = ['Click', 'Drag', 'Scroll', 'Double click', 'Right click'];
const SETS = ['Mode 1', 'Mode 2'];
const METHODS = ['Dwell', 'Sound'];

export class HeadMouseMenu {
    constructor(uuid) {
        const runtime = GLib.get_user_runtime_dir();
        this._file = Gio.File.new_for_path(GLib.build_filenamev([runtime, 'head-mouse-menu.json']));
        this._address = Gio.UnixSocketAddress.new(GLib.build_filenamev([runtime, 'head-mouse-menu.sock']));
        this._cancellable = new Gio.Cancellable();
        this._lastPing = 0;
        this._button = new PanelMenu.Button(0, 'Head Mouse');
        this._icon = new St.Icon({
            icon_name: 'input-mouse-symbolic', style_class: 'system-status-icon',
        });
        this._button.add_child(this._icon);

        const menu = this._button.menu;
        this._status = new PopupMenu.PopupMenuItem('Head Mouse is closed', {reactive: false});
        menu.addMenuItem(this._status);
        this._open = menu.addAction('Open Head Mouse', () => this._openSetup());
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._control = menu.addAction('Turn on computer control',
            () => this._send(this._state?.active || this._state?.recentering ? 'pause' : 'enable'));
        this._mode = new PopupMenu.PopupSubMenuMenuItem('Action');
        menu.addMenuItem(this._mode);
        this._modeItems = MODES.map(mode =>
            this._mode.menu.addAction(mode, () => this._send(`mode:${mode}`)));
        this._set = new PopupMenu.PopupSubMenuMenuItem('Control set');
        menu.addMenuItem(this._set);
        this._setItems = SETS.map(set =>
            this._set.menu.addAction(set, () => this._send(`set:${set}`)));
        this._method = new PopupMenu.PopupSubMenuMenuItem('Click method');
        menu.addMenuItem(this._method);
        this._methodItems = METHODS.map(method =>
            this._method.menu.addAction(method, () => this._send(`method:${method}`)));
        this._recenter = menu.addAction('Recenter head', () => this._send('recenter'));
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._calibrate = menu.addAction('Calibrate…', () => this._send('calibrate'));
        this._disconnect = menu.addAction('Disconnect device', () => this._send('disconnect'));
        this._quit = menu.addAction('Quit Head Mouse', () => this._send('quit'));

        this._render(null);
        Main.panel.addToStatusArea(uuid, this._button);
        this._button.connect('destroy', () => this._stop());
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 200, () => {
            this._readState();
            return GLib.SOURCE_CONTINUE;
        });
        this._readState();
    }

    _send(command) {
        let socket;
        try {
            socket = Gio.Socket.new(Gio.SocketFamily.UNIX, Gio.SocketType.DATAGRAM, Gio.SocketProtocol.DEFAULT);
            socket.set_blocking(false);
            socket.send_to(this._address, new TextEncoder().encode(command), null);
            return true;
        } catch {
            return false;
        } finally {
            socket?.close();
        }
    }

    _openSetup() {
        if (this._send('show'))
            return;
        try {
            const app = GioUnix.DesktopAppInfo.new('head-mouse.desktop');
            if (app) {
                app.launch([], global.create_app_launch_context(0, -1));
                return;
            }
        } catch (error) {
            logError(error);
        }
        Main.notify('Head Mouse', 'Start Head Mouse from your usual launcher to open setup.');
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
            const now = GLib.get_monotonic_time();
            let state = null;
            try {
                const [, bytes] = file.load_contents_finish(result);
                const candidate = JSON.parse(new TextDecoder().decode(bytes));
                const age = now - candidate.updated_us;
                if (age >= 0 && age < 1_000_000 && Array.isArray(candidate.modes))
                    state = candidate;
            } catch {
                // A stopped app has no state file.
            }
            if (state && now - this._lastPing > 1_000_000 && this._send('ping'))
                this._lastPing = now;
            this._render(state);
        });
    }

    _render(state) {
        this._state = state;
        this._status.label.text = state ? state.connection : 'Head Mouse is closed';
        this._open.label.text = state ? 'Open setup…' : 'Open Head Mouse';
        this._control.label.text = state?.active || state?.recentering ? 'Pause computer control' : 'Turn on computer control';
        this._control.setSensitive(Boolean(state?.active || state?.recentering || state?.ready));
        this._mode.label.text = state ? `Action · ${state.mode}` : 'Action';
        this._mode.setSensitive(Boolean(state));
        this._set.label.text = state ? `Control set · ${state.set}` : 'Control set';
        this._set.setSensitive(Boolean(state));
        for (const [index, item] of this._modeItems.entries()) {
            const mode = MODES[index];
            item.visible = Boolean(state?.modes.includes(mode));
            item.setOrnament(state?.mode === mode ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NONE);
        }
        for (const [index, item] of this._setItems.entries())
            item.setOrnament(state?.set === SETS[index] ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NONE);
        this._method.label.text = state ? `Click method · ${state.method}` : 'Click method';
        this._method.setSensitive(Boolean(state?.methods?.length > 1));
        for (const [index, item] of this._methodItems.entries()) {
            const method = METHODS[index];
            item.visible = Boolean(state?.methods?.includes(method));
            item.setOrnament(state?.method === method ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NONE);
        }
        this._recenter.setSensitive(Boolean(state?.ready));
        this._calibrate.setSensitive(Boolean(state?.calibrate));
        this._disconnect.setSensitive(Boolean(state?.connected));
        this._quit.setSensitive(Boolean(state));
    }

    close() {
        this._button?.destroy();
    }

    _stop() {
        GLib.Source.remove(this._timer);
        this._cancellable.cancel();
        this._button = null;
    }
}
