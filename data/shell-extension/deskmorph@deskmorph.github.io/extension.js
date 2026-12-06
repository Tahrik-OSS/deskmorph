// DeskMorph Quick Switch: a panel menu that runs `deskmorph apply <look>`.
// Part of DeskMorph (GPL-3.0).

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const APP_ID = 'io.github.Tahrik_OSS.DeskMorph';

const LOOKS = [
    ['cupertino', 'Cupertino'],
    ['redmond11', 'Redmond 11'],
    ['luna', 'Luna'],
    ['classic98', 'Classic 98'],
    ['human', 'Human'],
];

function baseCommand() {
    const exe = GLib.find_program_in_path('deskmorph');
    if (exe)
        return [exe];
    return ['flatpak', 'run', APP_ID];
}

export default class DeskMorphExtension extends Extension {
    enable() {
        this._button = new PanelMenu.Button(0.0, 'DeskMorph', false);
        this._button.add_child(new St.Icon({
            icon_name: 'preferences-desktop-appearance-symbolic',
            style_class: 'system-status-icon',
        }));

        const header = new PopupMenu.PopupMenuItem('Desktop look', {reactive: false});
        this._button.menu.addMenuItem(header);
        for (const [id, label] of LOOKS) {
            const item = new PopupMenu.PopupMenuItem(label);
            item.connect('activate', () => this._run(['apply', id], `${label} applied`));
            this._button.menu.addMenuItem(item);
        }
        this._button.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const restore = new PopupMenu.PopupMenuItem('Restore my original layout');
        restore.connect('activate', () => this._run(['restore'], 'Original layout restored'));
        this._button.menu.addMenuItem(restore);
        const open = new PopupMenu.PopupMenuItem('Open DeskMorph…');
        open.connect('activate', () => this._spawn([]));
        this._button.menu.addMenuItem(open);

        Main.panel.addToStatusArea(this.uuid, this._button, 0, 'right');
    }

    disable() {
        this._button?.destroy();
        this._button = null;
    }

    _spawn(args) {
        const proc = Gio.Subprocess.new([...baseCommand(), ...args],
            Gio.SubprocessFlags.STDERR_PIPE);
        return proc;
    }

    _run(args, okMessage) {
        let proc;
        try {
            proc = this._spawn(args);
        } catch (e) {
            Main.notifyError('DeskMorph', `Could not start DeskMorph: ${e.message}`);
            return;
        }
        proc.communicate_utf8_async(null, null, (p, res) => {
            try {
                const [, , stderr] = p.communicate_utf8_finish(res);
                if (p.get_successful())
                    Main.notify('DeskMorph', okMessage);
                else
                    Main.notifyError('DeskMorph', stderr || 'Switching failed');
            } catch (e) {
                Main.notifyError('DeskMorph', e.message);
            }
        });
    }
}
