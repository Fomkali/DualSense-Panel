"""Small StatusNotifierItem adapter for the Ubuntu AppIndicators extension."""
import logging
from pathlib import Path
import gi
gi.require_version('Dbusmenu', '0.4')
from gi.repository import Dbusmenu, Gio, GLib

DIR = Path(__file__).resolve().parent
ITEM = 'org.kde.StatusNotifierItem'
WATCHER = 'org.kde.StatusNotifierWatcher'
PROPERTIES = 'org.freedesktop.DBus.Properties'
PATH = '/StatusNotifierItem'
MENU = '/Menu'
V = GLib.Variant


class Indicator:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.root = Dbusmenu.Menuitem.new()
        self.server = Dbusmenu.Server.new(MENU)
        self.server.set_root(self.root)
        self.props = {
            'Category': V('s', 'Hardware'), 'Id': V('s', 'dualsense-panel'),
            'Title': V('s', 'DualSense'), 'Status': V('s', 'Active'),
            'WindowId': V('i', 0), 'ItemIsMenu': V('b', True), 'Menu': V('o', MENU),
            'IconThemePath': V('s', ''), 'IconName': V('s', ''),
            'IconAccessibleDesc': V('s', ''), 'IconPixmap': V('a(iiay)', []),
            'OverlayIconName': V('s', ''), 'OverlayIconPixmap': V('a(iiay)', []),
            'AttentionIconName': V('s', ''), 'AttentionIconPixmap': V('a(iiay)', []),
            'AttentionMovieName': V('s', ''), 'XAyatanaLabel': V('s', ''),
            'XAyatanaLabelGuide': V('s', ''),
        }

    def start(self):
        properties = ''.join(
            f'<property name="{k}" type="{v.get_type_string()}" access="read"/>'
            for k, v in self.props.items())
        xml = f"""<node><interface name="{ITEM}">{properties}
            <signal name="NewIcon"/>
            <signal name="XAyatanaNewLabel"><arg type="s"/><arg type="s"/></signal>
            </interface></node>"""
        self.node = Gio.DBusNodeInfo.new_for_xml(xml)
        self.bus.register_object(PATH, self.node.interfaces[0], None,
                                 lambda bus, sender, path, iface, name: self.props[name], None)
        # Re-register when Shell unlocks or the AppIndicators extension is restarted.
        Gio.bus_watch_name_on_connection(self.bus, WATCHER, Gio.BusNameWatcherFlags.NONE,
                                         self._register, None)

    def _register(self, bus, name, owner):
        bus.call(name, '/StatusNotifierWatcher', name, 'RegisterStatusNotifierItem',
                 V('(s)', (PATH,)), None, Gio.DBusCallFlags.NONE, 5000, None, self._ready)

    def _ready(self, bus, result):
        try:
            bus.call_finish(result)
        except GLib.Error as err:
            logging.warning('AppIndicators: %s', err)
            GLib.timeout_add_seconds(8, self._retry)

    def _retry(self):
        self._register(self.bus, WATCHER, None)
        return False

    def display(self, label, description, connected):
        icon = 'dualsense-symbolic.svg' if connected else 'dualsense-idle-symbolic.svg'
        state = {'IconName': str(DIR / icon), 'IconAccessibleDesc': description,
                 'XAyatanaLabel': label}
        changed = {k: V('s', v) for k, v in state.items() if self.props[k].unpack() != v}
        if not changed:
            return
        self.props.update(changed)
        self.bus.emit_signal(None, PATH, PROPERTIES, 'PropertiesChanged',
                             V('(sa{sv}as)', (ITEM, changed, [])))
        if 'IconName' in changed:
            self.bus.emit_signal(None, PATH, ITEM, 'NewIcon', None)
        if 'XAyatanaLabel' in changed:
            self.bus.emit_signal(None, PATH, ITEM, 'XAyatanaNewLabel', V('(ss)', (label, '')))

    def row(self, text=None, icon=None, action=None):
        row = Dbusmenu.Menuitem.new()
        if text is None:
            row.property_set('type', 'separator')
        else:
            row.property_set('label', text)
            row.property_set_bool('enabled', action is not None)
            if icon:
                row.property_set('icon-name', icon)
            if action:
                row.connect('item-activated', lambda item, timestamp: action())
        self.root.child_append(row)
        return row

    def notify(self, message):
        dest = 'org.freedesktop.Notifications'
        self.bus.call(dest, '/org/freedesktop/Notifications', dest, 'Notify',
                      V('(susssasa{sv}i)', ('DualSense', 0, 'input-gaming-symbolic',
                          'DualSense', message, [], {'transient': V('b', True)}, 4500)),
                      None, Gio.DBusCallFlags.NONE, 4000, None, None)
