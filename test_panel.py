"""Run with GIO_USE_VFS=local dbus-run-session -- /usr/bin/python3 -B -m unittest -v."""
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from controller import Pad, scan
from panel import DualSensePanel


class Detection(unittest.TestCase):
    def test_driver(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hid, dev = root / 'hid', root / 'dev'
            dev.mkdir()
            (hid / '0005:054C:09CC.0003').mkdir(parents=True)
            self.assertEqual(scan(hid, dev), [])
            usb = hid / '0003:054C:0CE6.0001'
            battery = usb / 'power_supply/ps-controller-battery-test'
            battery.mkdir(parents=True)
            (battery / 'capacity').write_text('75\n')
            (battery / 'status').write_text('Charging\n')
            for n, cap in [(11, '0'), (12, '107030000 0'), (13, '0')]:
                base = usb / 'input' / f'input{n}'
                (base / 'capabilities').mkdir(parents=True)
                (base / 'capabilities/ff').write_text(cap)
                (base / f'event{n}').mkdir()
                (dev / f'event{n}').touch()
            self.assertEqual(scan(hid, dev), [Pad(usb.name, 'DualSense', 'USB', 75,
                                                  'Charging', dev / 'event12')])
            (dev / 'event12').unlink()
            (battery / 'capacity').write_text('unknown')
            current = scan(hid, dev)[0]
            self.assertIsNone(current.event)
            self.assertEqual(current.panel, '')
            self.assertEqual(current.battery[0], 'Заряд неизвестен')


class Widget(unittest.TestCase):
    @patch('panel.scan', return_value=[])
    @patch.object(DualSensePanel, 'start')
    @patch.object(DualSensePanel, 'notify')
    def test_transitions(self, notify, start, scan_pads):
        widget = DualSensePanel()
        def label():
            return widget.props['XAyatanaLabel'].unpack()
        self.assertEqual(label(), '')
        self.assertFalse(widget.test.property_get_bool('visible'))
        bt = Pad('sample', 'DualSense', 'Bluetooth', 75, 'Discharging', Path('event12'))
        widget.update([bt])
        self.assertEqual(label(), '75%')
        self.assertTrue(widget.test.property_get_bool('enabled'))
        self.assertIn('Bluetooth', widget.header.property_get('label'))
        self.assertFalse(widget.update([bt]))
        widget.update([replace(bt, level=15)])
        widget.update([replace(bt, level=5)])
        widget.update([replace(bt, level=0)])
        self.assertEqual(label(), '0%')
        notify.assert_called_once()
        widget.update([replace(bt, transport='USB', level=10, status='Charging')])
        self.assertIn('Заряжается', widget.charge.property_get('label'))
        self.assertIn('charging', widget.charge.property_get('icon-name'))
        self.assertIn('USB', widget.header.property_get('label'))
        notify.assert_called_once()
        widget.update([])
        self.assertEqual(label(), '')
        self.assertIn('idle', widget.props['IconName'].unpack())
        self.assertFalse(widget.test.property_get_bool('visible'))
        widget.update([replace(bt, event=None)])
        self.assertEqual(label(), '75%')
        self.assertFalse(widget.test.property_get_bool('enabled'))
        widget.update([bt])
        self.assertTrue(widget.test.property_get_bool('enabled'))
        with patch.object(widget, 'launch') as launch:
            widget.pulse()  # Disconnected after opening the menu
            launch.assert_not_called()
