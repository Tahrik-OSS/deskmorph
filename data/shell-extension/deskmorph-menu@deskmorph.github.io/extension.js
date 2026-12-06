// DeskMorph Classic Menus: cascading menus in the style of classic desktops.
// Part of DeskMorph (GPL-3.0-or-later).
//
// GNOME Shell's own submenus expand inline. Classic desktops opened each
// submenu beside its parent item, so this extension draws its own menus on a
// full-screen overlay: one panel per open level, placed next to the item
// that opened it.

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GMenu from 'gi://GMenu';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as SystemActions from 'resource:///org/gnome/shell/misc/systemActions.js';
import {Extension, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const HOVER_DELAY_MS = 180;
const MAX_RECENT = 12;
const DESKMORPH_APP = 'io.github.Tahrik_OSS.DeskMorph.desktop';

// ------------------------------------------------------------------ helpers

function appSystem() {
    return Shell.AppSystem.get_default();
}

function launchApp(app) {
    if (app.can_open_new_window())
        app.open_new_window(-1);
    else
        app.activate();
}

function launchUri(uri) {
    try {
        Gio.AppInfo.launch_default_for_uri(uri, global.create_app_launch_context(0, -1));
    } catch (e) {
        logError(e, `DeskMorph menu: cannot open ${uri}`);
    }
}

function spawn(argv) {
    try {
        Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE);
    } catch (e) {
        logError(e, `DeskMorph menu: cannot run ${argv[0]}`);
    }
}

function lookupApp(...ids) {
    for (const id of ids) {
        const app = appSystem().lookup_app(id);
        if (app)
            return app;
    }
    return null;
}

function appItem(app) {
    return {label: app.get_name(), gicon: app.get_icon(), action: () => launchApp(app)};
}

function dirUri(dir) {
    return dir ? Gio.File.new_for_path(dir).get_uri() : null;
}

function specialDir(kind) {
    const dir = GLib.get_user_special_dir(kind);
    return dir && dir !== GLib.get_home_dir() && GLib.file_test(dir, GLib.FileTest.IS_DIR) ? dir : null;
}

function placeItem(label, iconName, dir) {
    return {label, icon: iconName, action: () => launchUri(dirUri(dir))};
}

// Applications grouped the way the classic menus showed them, read from the
// freedesktop menu tree (Accessories, Games, Graphics, Internet, Office…).
function applicationCategories() {
    const tree = new GMenu.Tree({
        menu_basename: 'applications.menu',
        flags: GMenu.TreeFlags.SORT_DISPLAY_NAME,
    });
    try {
        tree.load_sync();
    } catch (e) {
        logError(e, 'DeskMorph menu: cannot read the applications menu');
        return [];
    }
    return directoryItems(tree.get_root_directory());
}

function directoryItems(dir) {
    const items = [];
    const iter = dir.iter();
    let type;
    while ((type = iter.next()) !== GMenu.TreeItemType.INVALID) {
        if (type === GMenu.TreeItemType.DIRECTORY) {
            const sub = iter.get_directory();
            const children = directoryItems(sub);
            if (children.length)
                items.push({label: sub.get_name(), gicon: sub.get_icon(), children});
        } else if (type === GMenu.TreeItemType.ENTRY) {
            const entry = iter.get_entry();
            const info = entry.get_app_info();
            if (info.get_nodisplay())
                continue;
            const app = appSystem().lookup_app(entry.get_desktop_file_id());
            if (app)
                items.push(appItem(app));
        }
    }
    return items;
}

function categoryNamed(categories, ...names) {
    return categories.find(c => names.includes(c.label));
}

// The panels of GNOME Settings (Displays, Sound, Mouse…), as Preferences.
function settingsPanels() {
    const items = [];
    for (const info of Gio.AppInfo.get_all()) {
        const cats = info.get_categories() ?? '';
        if (!cats.includes('X-GNOME-Settings-Panel'))
            continue;
        const app = appSystem().lookup_app(info.get_id());
        if (app)
            items.push(appItem(app));
    }
    items.sort((a, b) => a.label.localeCompare(b.label));
    return items;
}

function recentDocuments() {
    const path = GLib.build_filenamev([GLib.get_user_data_dir(), 'recently-used.xbel']);
    let text;
    try {
        text = new TextDecoder().decode(GLib.file_get_contents(path)[1]);
    } catch {
        return [];
    }
    const found = [];
    const re = /<bookmark\s[^>]*?href="([^"]+)"[^>]*?modified="([^"]+)"/g;
    let m;
    while ((m = re.exec(text)) !== null)
        found.push({uri: m[1].replace(/&amp;/g, '&'), modified: m[2]});
    found.sort((a, b) => b.modified.localeCompare(a.modified));
    const items = [];
    const seen = new Set();
    for (const {uri} of found) {
        if (items.length >= MAX_RECENT || seen.has(uri))
            continue;
        seen.add(uri);
        const file = Gio.File.new_for_uri(uri);
        if (!uri.startsWith('file://') || !file.query_exists(null))
            continue;
        const [type] = Gio.content_type_guess(file.get_basename(), null);
        items.push({
            label: file.get_basename(),
            gicon: Gio.content_type_get_icon(type),
            action: () => launchUri(uri),
        });
    }
    return items.length ? items : [{label: _('(Empty)'), insensitive: true}];
}

function bookmarks() {
    const path = GLib.build_filenamev([GLib.get_user_config_dir(), 'gtk-3.0', 'bookmarks']);
    let text;
    try {
        text = new TextDecoder().decode(GLib.file_get_contents(path)[1]);
    } catch {
        return [];
    }
    const items = [];
    for (const line of text.split('\n')) {
        const [uri, ...rest] = line.trim().split(' ');
        if (!uri)
            continue;
        const file = Gio.File.new_for_uri(uri);
        const label = rest.join(' ') || file.get_basename() || uri;
        items.push({label, icon: 'folder', action: () => launchUri(uri)});
    }
    return items;
}

function userName() {
    return GLib.get_real_name() && GLib.get_real_name() !== 'Unknown'
        ? GLib.get_real_name() : GLib.get_user_name();
}

function userAvatar() {
    for (const path of [`/var/lib/AccountsService/icons/${GLib.get_user_name()}`,
        GLib.build_filenamev([GLib.get_home_dir(), '.face'])]) {
        if (GLib.file_test(path, GLib.FileTest.EXISTS))
            return Gio.FileIcon.new(Gio.File.new_for_path(path));
    }
    return Gio.ThemedIcon.new('avatar-default');
}

function openSearch() {
    Main.overview.show();
    Main.overview.searchEntry?.grab_key_focus();
}

const systemActions = () => SystemActions.getDefault();

// --------------------------------------------------------------- the menus

// Items: {label, icon | gicon, action?, children? (array or function),
//         separator?, insensitive?, bold?, styleClass?}

const Cascade = class {
    constructor(style, onClosed) {
        this._style = style;
        this._onClosed = onClosed;
        this._levels = [];   // [{panel, owner}] per open level
        this._timer = 0;
        this._overlay = null;
        this._grab = null;
    }

    get isOpen() {
        return this._overlay !== null;
    }

    // root: function(cascade) returning the level 0 panel actor
    open(button, buildRoot) {
        this.close();
        const overlay = new St.Widget({
            reactive: true,
            can_focus: true,
            x: 0, y: 0,
            width: global.stage.width,
            height: global.stage.height,
            style_class: `dm-overlay dm-${this._style}`,
        });
        Main.layoutManager.uiGroup.add_child(overlay);
        this._overlay = overlay;
        this._button = button;
        overlay.connect('button-press-event', (_a, event) => {
            if (global.stage.get_event_actor(event) === overlay) {
                this.close();
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
        overlay.connect('key-press-event', (_a, event) => {
            if (event.get_key_symbol() === Clutter.KEY_Escape) {
                this.close();
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
        overlay.connect('motion-event', (_a, event) => {
            if (global.stage.get_event_actor(event) === overlay && this.onOverlayMotion)
                this.onOverlayMotion(event);
            return Clutter.EVENT_PROPAGATE;
        });

        const panel = buildRoot(this);
        this._place(panel, null, 0);
        this._levels = [{panel, owner: null}];

        this._grab = Main.pushModal(overlay, {actionMode: Shell.ActionMode.POPUP});
        if ((this._grab.get_seat_state() & Clutter.GrabState.KEYBOARD) === 0) {
            Main.popModal(this._grab);
            this._grab = null;
            this.close();
            return;
        }
        overlay.grab_key_focus();
        button.add_style_pseudo_class('checked');
    }

    close() {
        if (this._timer) {
            GLib.source_remove(this._timer);
            this._timer = 0;
        }
        if (!this._overlay)
            return;
        if (this._grab) {
            Main.popModal(this._grab);
            this._grab = null;
        }
        this._button?.remove_style_pseudo_class('checked');
        this._overlay.destroy();
        this._overlay = null;
        this._levels = [];
        this._onClosed?.();
    }

    // ---- building blocks, also used by the custom root layouts

    panel(items, level, extraClass = '') {
        const box = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            style_class: `dm-menu dm-level-${Math.min(level, 1)} ${extraClass}`,
        });
        for (const item of items)
            box.add_child(this.itemActor(item, level));
        return box;
    }

    itemActor(item, level) {
        if (item.separator)
            return new St.Widget({style_class: 'dm-separator', x_expand: true});
        const actor = new St.BoxLayout({
            style_class: `dm-item ${item.styleClass ?? ''}`,
            reactive: !item.insensitive,
            track_hover: !item.insensitive,
            x_expand: item.expand ?? true,
        });
        if (item.insensitive)
            actor.add_style_pseudo_class('insensitive');
        if (item.icon || item.gicon) {
            // pass only one of gicon/icon_name: setting the other to null clears it
            const props = {style_class: 'dm-item-icon', y_align: Clutter.ActorAlign.CENTER};
            if (item.gicon)
                props.gicon = item.gicon;
            else
                props.icon_name = item.icon;
            actor.add_child(new St.Icon(props));
        }
        const label = new St.Label({
            text: item.label,
            style_class: item.bold ? 'dm-item-label dm-bold' : 'dm-item-label',
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        actor.add_child(label);
        if (item.subtitle) {
            label.text = '';
            const col = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, x_expand: true,
                y_align: Clutter.ActorAlign.CENTER});
            col.add_child(new St.Label({text: item.label, style_class: 'dm-item-label dm-bold'}));
            col.add_child(new St.Label({text: item.subtitle, style_class: 'dm-item-subtitle'}));
            actor.replace_child(label, col);
        }
        if (item.children)
            actor.add_child(new St.Label({text: '▸', style_class: 'dm-arrow', y_align: Clutter.ActorAlign.CENTER}));
        if (item.insensitive)
            return actor;
        actor._dmItem = item;
        actor._dmLevel = level;

        actor.connect('notify::hover', () => {
            if (actor.hover)
                this._hovered(actor, item, level);
        });
        actor.connect('button-release-event', () => {
            if (item.children) {
                this._openChild(actor, item, level);
            } else if (item.action) {
                this.close();
                item.action();
            }
            return Clutter.EVENT_STOP;
        });
        return actor;
    }

    // ---- hover and submenus

    _hovered(actor, item, level) {
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, HOVER_DELAY_MS, () => {
            this._timer = 0;
            if (!this._overlay || !actor.hover)
                return GLib.SOURCE_REMOVE;
            if (item.children)
                this._openChild(actor, item, level);
            else
                this._truncate(level + 1);
            return GLib.SOURCE_REMOVE;
        });
    }

    _truncate(keep) {
        while (this._levels.length > keep) {
            const {panel, owner} = this._levels.pop();
            owner?.remove_style_pseudo_class('open');
            panel.destroy();
        }
    }

    _openChild(actor, item, level) {
        const open = this._levels[level + 1];
        if (open && open.owner === actor)
            return;
        this._truncate(level + 1);
        let children = typeof item.children === 'function' ? item.children() : item.children;
        if (!children.length)
            children = [{label: _('(Empty)'), insensitive: true}];
        const panel = this.panel(children, level + 1);
        this._place(panel, actor, level + 1);
        actor.add_style_pseudo_class('open');
        this._levels.push({panel, owner: actor});
    }

    // ---- placement

    _place(panel, owner, level) {
        if (owner && !owner.has_allocation()) {
            // the parent menu is not laid out yet: place this one just before
            // the next redraw, when it is
            panel.opacity = 0;
            this._overlay.add_child(panel);
            global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
                if (panel.get_parent() === this._overlay) {
                    this._overlay.remove_child(panel);
                    panel.opacity = 255;
                    this._place(panel, owner, level);
                }
                return GLib.SOURCE_REMOVE;
            });
            return;
        }
        const monitor = Main.layoutManager.findMonitorForActor(this._button) ??
            Main.layoutManager.primaryMonitor;
        let content = panel;
        this._overlay.add_child(panel);
        let [, natW] = panel.get_preferred_width(-1);
        let [, natH] = panel.get_preferred_height(natW);
        const maxH = monitor.height - 8;
        if (natH > maxH) {
            // too many items: scroll inside the panel
            this._overlay.remove_child(panel);
            const scroll = new St.ScrollView({
                style_class: panel.style_class,
                hscrollbar_policy: St.PolicyType.NEVER,
                vscrollbar_policy: St.PolicyType.AUTOMATIC,
            });
            panel.style_class = 'dm-menu-inner';
            scroll.set_child(panel);
            this._overlay.add_child(scroll);
            content = scroll;
            [, natW] = scroll.get_preferred_width(-1);
            natW += 16;
            natH = maxH;
            content.set_size(natW, natH);
        }
        let x, y;
        if (!owner) {
            const [bx, by] = this._button.get_transformed_position();
            const [bw, bh] = this._button.get_transformed_size();
            x = bx;
            const below = by + bh / 2 < monitor.y + monitor.height / 2;
            y = below ? by + bh : by - natH;
        } else {
            const [ox, oy] = owner.get_transformed_position();
            const [ow] = owner.get_transformed_size();
            const parentPanel = this._levels[level - 1]?.panel;
            const [px] = parentPanel ? parentPanel.get_transformed_position() : [ox];
            x = ox + ow - 3;
            if (x + natW > monitor.x + monitor.width)
                x = px - natW + 3;  // no room on the right: open to the left
            y = oy - 3;
        }
        x = Math.max(monitor.x, Math.min(x, monitor.x + monitor.width - natW));
        y = Math.max(monitor.y, Math.min(y, monitor.y + monitor.height - natH));
        content.set_position(Math.round(x), Math.round(y));
        // keep the scroll frame and its panel together when the level closes
        if (content !== panel)
            panel.connect('destroy', () => content.destroy());
    }
};

function findItem(root, text) {
    const stack = [root];
    while (stack.length) {
        const a = stack.shift();
        if (a instanceof St.Label && a.text === text) {
            let p = a.get_parent();
            while (p && !(p.has_style_class_name?.('dm-item')))
                p = p.get_parent();
            if (p)
                return p;
        }
        stack.push(...a.get_children());
    }
    return null;
}

// ---------------------------------------------------------- panel buttons

const MenuButton = GObject.registerClass(
class MenuButton extends PanelMenu.Button {
    _init(owner, name, text, styleClass, icon = null) {
        super._init(0.0, name, true);
        this._owner = owner;
        this.add_style_class_name(styleClass);
        const box = new St.BoxLayout({style_class: 'dm-button-box'});
        if (icon) {
            box.add_child(new St.Icon({
                style_class: 'dm-button-icon',
                gicon: icon,
                y_align: Clutter.ActorAlign.CENTER,
            }));
        }
        if (text) {
            box.add_child(new St.Label({
                text,
                style_class: 'dm-button-label',
                y_align: Clutter.ActorAlign.CENTER,
            }));
        }
        this.add_child(box);
    }

    vfunc_event(event) {
        const type = event.type();
        if (type === Clutter.EventType.BUTTON_PRESS || type === Clutter.EventType.TOUCH_BEGIN) {
            this._owner.toggle(this);
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }
});

// -------------------------------------------------------- menu contents

class Menus {
    constructor(ext) {
        this._ext = ext;
    }

    // ---- Windows 98

    win98Root(c) {
        const programs = () => {
            const cats = applicationCategories();
            return cats.length ? cats : [{label: _('(Empty)'), insensitive: true}];
        };
        const settings = () => [
            ...[lookupApp('org.gnome.Settings.desktop', 'gnome-control-center.desktop')]
                .filter(Boolean).map(app => ({...appItem(app), label: _('Control Panel')})),
            {label: _('Printers'), icon: 'printer', action: () => spawn(['gnome-control-center', 'printers'])},
            {label: _('Taskbar…'), icon: 'preferences-desktop',
                action: () => spawn(['gnome-extensions', 'prefs', 'dash-to-panel@jderose9.github.com'])},
            ...[lookupApp(DESKMORPH_APP)].filter(Boolean).map(app => ({...appItem(app), label: _('Desktop Themes…')})),
        ];
        const find = () => [
            {label: _('Files or Folders…'), icon: 'system-file-manager',
                action: () => launchUri(dirUri(GLib.get_home_dir()))},
            {label: _('Using GNOME Search…'), icon: 'system-search', action: openSearch},
        ];
        const items = [
            {label: _('Programs'), icon: 'applications-other', children: programs},
            {label: _('Documents'), icon: 'folder-documents', children: () => recentDocuments()},
            {label: _('Settings'), icon: 'preferences-system', children: settings},
            {label: _('Find'), icon: 'system-search', children: find},
            {label: _('Help'), icon: 'help-browser', action: () => spawn(['yelp'])},
            {label: _('Run…'), icon: 'system-run', action: () => Main.openRunDialog()},
            {separator: true},
            {label: _('Log Off %s…').format(GLib.get_user_name()), icon: 'system-log-out',
                action: () => systemActions().activateLogout()},
            {label: _('Shut Down…'), icon: 'system-shutdown', action: () => systemActions().activatePowerOff()},
        ];
        const root = new St.BoxLayout({style_class: 'dm-menu dm-level-0 dm-win98-root'});
        const banner = new St.Widget({style_class: 'dm-win98-banner', y_expand: true});
        // St draws a background image from the top at its natural size; the
        // text sits at the bottom of the image, so anchor it to the bottom.
        const BANNER_H = 470;
        const placeBanner = () => banner.set_style(
            `background-image: url("file://${this._ext.path}/banner-98.svg");` +
            `background-position: 0px ${Math.round(banner.height - BANNER_H)}px;`);
        banner.connect('notify::height', placeBanner);
        placeBanner();
        root.add_child(banner);
        const list = c.panel(items, 0, 'dm-win98-list');
        root.add_child(list);
        return root;
    }

    // ---- Windows XP

    xpRoot(c) {
        const root = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL,
            style_class: 'dm-menu dm-level-0 dm-xp-root',
        });
        const header = new St.BoxLayout({style_class: 'dm-xp-header'});
        header.add_child(new St.Icon({gicon: userAvatar(), style_class: 'dm-xp-avatar'}));
        header.add_child(new St.Label({text: userName(), style_class: 'dm-xp-user',
            y_align: Clutter.ActorAlign.CENTER}));
        root.add_child(header);

        const body = new St.BoxLayout({style_class: 'dm-xp-body'});
        const fav = global.settings.get_strv('favorite-apps')
            .map(id => appSystem().lookup_app(id)).filter(Boolean);
        const left = [];
        const browser = fav.find(a => /firefox|chrom|brave|epiphany|browser/i.test(a.get_id()));
        const mail = lookupApp('org.gnome.Evolution.desktop', 'thunderbird.desktop', 'org.mozilla.Thunderbird.desktop');
        if (browser)
            left.push({...appItem(browser), label: _('Internet'), subtitle: browser.get_name()});
        if (mail)
            left.push({...appItem(mail), label: _('E-mail'), subtitle: mail.get_name()});
        if (left.length)
            left.push({separator: true});
        const used = new Set([browser, mail].filter(Boolean).map(a => a.get_id()));
        const recent = Shell.AppUsage.get_default().get_most_used()
            .filter(a => a && !used.has(a.get_id())).slice(0, 6);
        const extra = recent.length ? recent : fav.filter(a => !used.has(a.get_id())).slice(0, 6);
        for (const app of extra)
            left.push(appItem(app));
        const leftCol = c.panel(left, 0, 'dm-xp-left');
        leftCol.add_child(new St.Widget({y_expand: true}));
        leftCol.add_child(new St.Widget({style_class: 'dm-separator'}));
        leftCol.add_child(c.itemActor({
            label: _('All Programs'), styleClass: 'dm-xp-allprograms', bold: true,
            children: () => applicationCategories(),
        }, 0));
        body.add_child(leftCol);

        const settingsApp = lookupApp('org.gnome.Settings.desktop', 'gnome-control-center.desktop');
        const right = [
            placeItem(_('My Documents'), 'folder-documents', specialDir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) ?? GLib.get_home_dir()),
            {label: _('My Recent Documents'), icon: 'document-open-recent', children: () => recentDocuments()},
            placeItem(_('My Pictures'), 'folder-pictures', specialDir(GLib.UserDirectory.DIRECTORY_PICTURES)),
            placeItem(_('My Music'), 'folder-music', specialDir(GLib.UserDirectory.DIRECTORY_MUSIC)),
            {label: _('My Computer'), icon: 'computer', action: () => launchUri('computer:///')},
            {separator: true},
            ...(settingsApp ? [{...appItem(settingsApp), label: _('Control Panel')}] : []),
            {label: _('Printers and Faxes'), icon: 'printer', action: () => spawn(['gnome-control-center', 'printers'])},
            {separator: true},
            {label: _('Help and Support'), icon: 'help-browser', action: () => spawn(['yelp'])},
            {label: _('Search'), icon: 'system-search', action: openSearch},
            {label: _('Run…'), icon: 'system-run', action: () => Main.openRunDialog()},
        ].filter(i => i.separator || i.children || i.action);
        body.add_child(c.panel(right, 0, 'dm-xp-right'));
        root.add_child(body);

        const footer = new St.BoxLayout({style_class: 'dm-xp-footer'});
        footer.add_child(new St.Widget({x_expand: true}));
        footer.add_child(c.itemActor({label: _('Log Off'), icon: 'system-log-out', styleClass: 'dm-xp-footer-item', expand: false,
            action: () => systemActions().activateLogout()}, 0));
        footer.add_child(c.itemActor({label: _('Turn Off Computer'), icon: 'system-shutdown',
            styleClass: 'dm-xp-footer-item dm-xp-off', expand: false, action: () => systemActions().activatePowerOff()}, 0));
        root.add_child(footer);
        return root;
    }

    // ---- GNOME 2

    gnome2Applications(c) {
        const items = applicationCategories();
        return c.panel(items.length ? items : [{label: _('(Empty)'), insensitive: true}], 0, 'dm-gnome2-root');
    }

    gnome2Places(c) {
        const home = GLib.get_home_dir();
        const items = [
            placeItem(_('Home Folder'), 'user-home', home),
            placeItem(_('Desktop'), 'user-desktop', specialDir(GLib.UserDirectory.DIRECTORY_DESKTOP)),
        ];
        for (const [kind, icon] of [[GLib.UserDirectory.DIRECTORY_DOCUMENTS, 'folder-documents'],
            [GLib.UserDirectory.DIRECTORY_DOWNLOAD, 'folder-download'],
            [GLib.UserDirectory.DIRECTORY_MUSIC, 'folder-music'],
            [GLib.UserDirectory.DIRECTORY_PICTURES, 'folder-pictures'],
            [GLib.UserDirectory.DIRECTORY_VIDEOS, 'folder-videos']]) {
            const dir = specialDir(kind);
            if (dir)
                items.push(placeItem(GLib.path_get_basename(dir), icon, dir));
        }
        const marks = bookmarks();
        const list = [
            ...items.filter(i => i.action),
            ...(marks.length ? [{separator: true}, ...marks] : []),
            {separator: true},
            {label: _('Computer'), icon: 'computer', action: () => launchUri('computer:///')},
            {label: _('Network'), icon: 'network-workgroup', action: () => launchUri('network:///')},
            {label: _('Connect to Server…'), icon: 'network-server', action: () => launchUri('other-locations:///')},
            {separator: true},
            {label: _('Search for Files…'), icon: 'system-search', action: openSearch},
            {label: _('Recent Documents'), icon: 'document-open-recent', children: () => recentDocuments()},
        ];
        return c.panel(list, 0, 'dm-gnome2-root');
    }

    gnome2System(c) {
        const admin = () => {
            const tools = categoryNamed(applicationCategories(), 'System Tools', 'System', 'Administration');
            return tools ? tools.children : [];
        };
        const about = lookupApp('gnome-about-panel.desktop', 'gnome-info-overview-panel.desktop',
            'gnome-system-panel.desktop');
        const list = [
            {label: _('Preferences'), icon: 'preferences-desktop', children: () => settingsPanels()},
            {label: _('Administration'), icon: 'preferences-system', children: admin},
            {separator: true},
            {label: _('Help and Support'), icon: 'help-browser', action: () => spawn(['yelp'])},
            ...(about ? [{...appItem(about), label: _('About GNOME')}] : []),
            {separator: true},
            {label: _('Lock Screen'), icon: 'system-lock-screen', action: () => systemActions().activateLockScreen()},
            {label: _('Log Out %s…').format(GLib.get_user_name()), icon: 'system-log-out',
                action: () => systemActions().activateLogout()},
            {label: _('Shut Down…'), icon: 'system-shutdown', action: () => systemActions().activatePowerOff()},
        ];
        return c.panel(list, 0, 'dm-gnome2-root');
    }
}

// --------------------------------------------------------------- extension

export default class DeskMorphMenuExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._menus = new Menus(this);
        this._buttons = [];
        this._cascade = null;
        this._styleId = this._settings.connect('changed::style', () => this._rebuild());
        this._rebuild();
        // DeskMorph keeps the previous menu enabled until this extension has
        // loaded (GNOME Shell only finds new extensions at login). Now that it
        // has, turn the previous menu off so the panel never shows two.
        this._takeOverId = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            this._takeOverId = 0;
            for (const uuid of this._settings.get_strv('replaces')) {
                if (Main.extensionManager.lookup(uuid))
                    Main.extensionManager.disableExtension(uuid);
            }
            return GLib.SOURCE_REMOVE;
        });
    }

    disable() {
        if (this._takeOverId) {
            GLib.source_remove(this._takeOverId);
            this._takeOverId = 0;
        }
        this._settings.disconnect(this._styleId);
        this._clear();
        this._settings = null;
        this._menus = null;
    }

    _clear() {
        this._cascade?.close();
        this._cascade = null;
        for (const b of this._buttons)
            b.destroy();
        this._buttons = [];
    }

    _rebuild() {
        this._clear();
        const style = this._settings.get_string('style');
        this._cascade = new Cascade(style, null);
        const add = (key, button, index) => {
            Main.panel.addToStatusArea(`${this.uuid}-${key}`, button, index, 'left');
            button._dmBuild = null;
            this._buttons.push(button);
            return button;
        };
        const iconFile = name => Gio.FileIcon.new(Gio.File.new_for_path(`${this.path}/${name}`));
        if (style === 'gnome2') {
            add('apps', new MenuButton(this, _('Applications'), _('Applications'), 'dm-button dm-gnome2-button'), 0)
                ._dmBuild = c => this._menus.gnome2Applications(c);
            add('places', new MenuButton(this, _('Places'), _('Places'), 'dm-button dm-gnome2-button'), 1)
                ._dmBuild = c => this._menus.gnome2Places(c);
            add('system', new MenuButton(this, _('System'), _('System'), 'dm-button dm-gnome2-button'), 2)
                ._dmBuild = c => this._menus.gnome2System(c);
            // like GNOME 2: with one menu open, pointing at the next opens it
            this._cascade.onOverlayMotion = event => {
                const [px, py] = event.get_coords();
                for (const b of this._buttons) {
                    if (b === this._cascade._button)
                        continue;
                    const [bx, by] = b.get_transformed_position();
                    const [bw, bh] = b.get_transformed_size();
                    if (px >= bx && px < bx + bw && py >= by && py < by + bh) {
                        this.toggle(b);
                        break;
                    }
                }
            };
        } else if (style === 'xp') {
            add('start', new MenuButton(this, _('Start'), _('start'), 'dm-button dm-start dm-xp-start',
                iconFile('start-xp.svg')), 0)._dmBuild = c => this._menus.xpRoot(c);
        } else {
            add('start', new MenuButton(this, _('Start'), _('Start'), 'dm-button dm-start dm-win98-start',
                iconFile('start-98.svg')), 0)._dmBuild = c => this._menus.win98Root(c);
        }
    }

    toggle(button) {
        const c = this._cascade;
        if (c.isOpen && c._button === button) {
            c.close();
            return;
        }
        c.open(button, cascade => button._dmBuild(cascade));
    }

    // For automated screenshots: open a menu and a chain of submenus.
    // `button` is the index of the panel button, `labels` the items to open.
    openForTest(button = 0, labels = []) {
        const b = this._buttons[button];
        if (!b)
            return false;
        this.toggle(b);
        let level = 0;
        const step = () => {
            if (level >= labels.length)
                return GLib.SOURCE_REMOVE;
            const root = this._cascade._levels[level]?.panel;
            const actor = root && findItem(root, labels[level]);
            if (actor)
                this._cascade._openChild(actor, actor._dmItem, actor._dmLevel);
            level++;
            return actor ? GLib.SOURCE_CONTINUE : GLib.SOURCE_REMOVE;
        };
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 150, step);
        return true;
    }
}
