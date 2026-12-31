#!/usr/bin/python3
import logging
import signal
from controller import scan
from notifier import DIR, Indicator, Gio, GLib
from gi.repository import GLibUnix


class DualSensePanel(Indicator):
    def __init__(self):
        super().__init__()
        self.devices = None
        self.warned = set()
        self.pending = 0
        self.testing = False
        self.header = self.row('')
        self.charge = self.row('')
        self.row()
        self.showcase = self.row('Демонстрация DualSense', 'input-gaming-symbolic', self.demo)
        self.test = self.row('Проверить вибрацию', 'media-playback-start-symbolic', self.pulse)
        self.row('Настройки Bluetooth', 'bluetooth-symbolic', self.bluetooth)
        self.root.connect('about-to-show', lambda root: self.refresh())
        self.refresh()
        self.start()
        self.monitor = Gio.File.new_for_path('/dev/input').monitor_directory(
            Gio.FileMonitorFlags.NONE, None)
        self.monitor.connect('changed', self.input_change)
        GLib.timeout_add_seconds(12, self.poll)

    def input_change(self, *args):
        # Wait for udev to grant access to the new input node.
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(450, self.settled)

    def settled(self):
        self.pending = 0
        self.refresh()
        return False

    def poll(self):
        self.refresh()
        return True

    def refresh(self):
        return self.update(scan())

    def update(self, pads):
        if self.devices == pads:
            return False
        self.devices = pads
        self.warned.intersection_update(p.device for p in pads)
        if pads:
            pad = pads[0]
            text, icon = pad.battery
            title = f'{pad.model}  ·  {pad.transport}'
            if len(pads) > 1:
                title += f'  (+{len(pads) - 1})'
            link = 'bluetooth-active-symbolic' if pad.transport == 'Bluetooth' else 'drive-harddisk-usb-symbolic'
            self.display(pad.panel, f'{title}, {text}', True)
            if pad.low and pad.device not in self.warned:
                self.warned.add(pad.device)
                self.notify(f'Осталось {pad.panel} заряда. Подключи геймпад к питанию.')
            elif pad.level is not None and pad.level >= 25:
                self.warned.discard(pad.device)
        else:
            title, link = 'DualSense не подключён', 'bluetooth-disconnected-symbolic'
            text, icon = 'Нажми PS или подключи USB', 'input-gaming-symbolic'
            self.display('', title, False)
        self.header.property_set('label', title)
        self.header.property_set('icon-name', link)
        self.charge.property_set('label', text)
        self.charge.property_set('icon-name', icon)
        self.test.property_set_bool('visible', bool(pads))
        self.test.property_set_bool('enabled', bool(pads and pads[0].event) and not self.testing)
        self.test.property_set('label', 'Проверить вибрацию' if not pads or pads[0].event
                               else 'Вибрация недоступна')
        return True

    def pulse(self):
        if self.testing:
            return
        self.refresh()
        if not self.devices or not self.devices[0].event:
            self.notify('Геймпад недоступен. Проверь подключение.')
            return
        self.testing = True
        self.test.property_set_bool('enabled', False)
        self.launch([str(DIR / 'pulse'), str(self.devices[0].event)], rumble=True)

    def demo(self):
        self.launch(['/usr/bin/python3', '-B', str(DIR / 'showcase.py')], demo=True)

    def bluetooth(self):
        # A saturated system bus can abort new Bluetooth clients. Only probe on demand.
        def checked(source, result):
            try:
                connection = Gio.bus_get_finish(result)
                connection.set_exit_on_close(False)
            except GLib.Error as err:
                logging.warning('Bluetooth: %s', err)
                self.notify('Настройки Bluetooth временно недоступны. Используй системное меню справа вверху.')
                return
            self.launch(['/usr/bin/gnome-control-center', 'bluetooth'])
        Gio.bus_get(Gio.BusType.SYSTEM, None, checked)

    def launch(self, argv, rumble=False, demo=False):
        def done(ok):
            if rumble:
                self.testing = False
                self.refresh()
                self.test.property_set_bool('enabled', bool(self.devices and self.devices[0].event))
                if ok:
                    logging.info('Тест вибрации завершён, отправлено два импульса')
                else:
                    self.notify('Не удалось отправить вибрацию. Проверь подключение.')
            elif not ok:
                self.notify('Не удалось запустить демонстрацию DualSense.' if demo
                            else 'Не удалось открыть настройки.')

        def finished(process, result):
            try:
                done(process.wait_check_finish(result))
            except GLib.Error as err:
                logging.warning('%s', err)
                done(False)
        try:
            process = Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE)
            process.wait_check_async(None, finished)
        except GLib.Error as err:
            logging.warning('%s', err)
            done(False)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    loop = GLib.MainLoop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, sig, loop.quit)
    widget = DualSensePanel()
    loop.run()
