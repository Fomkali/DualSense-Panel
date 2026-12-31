"""Read only Sony gamepads bound to the HID bus. No persistent input handles."""
import os
import re
from dataclasses import dataclass
from pathlib import Path

TRANSPORT = {'0003': 'USB', '0005': 'Bluetooth'}
MODEL = {'0CE6': 'DualSense', '0DF2': 'DualSense Edge'}
SONY = re.compile(r'(0003|0005):054C:(0CE6|0DF2)\.([0-9A-Fa-f]+)')
FF_RUMBLE = 0x50


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ''


def supports_rumble(path):
    # sysfs prints machine words from most significant to least significant.
    words = read(path / 'capabilities/ff').split()
    try:
        return len(words) >= 2 and bool(int(words[-2], 16) & (1 << (FF_RUMBLE - 64)))
    except ValueError:
        return False


@dataclass(frozen=True)
class Pad:
    device: str
    model: str
    transport: str
    level: int | None
    status: str
    event: Path | None

    @property
    def panel(self):
        return '' if self.level is None else f'{self.level}%'

    @property
    def battery(self):
        if self.level is None:
            return 'Заряд неизвестен', 'battery-missing-symbolic'
        charging = self.status == 'Charging'
        name = {'Charging': 'Заряжается', 'Full': 'Заряжен'}.get(self.status, 'Заряд')
        if self.low:
            name = 'Низкий заряд'
        step = 10 * ((self.level + 5) // 10)
        suffix = '-charging' if charging else ''
        return f'{name}  ·  {self.panel}', f'battery-level-{step}{suffix}-symbolic'

    @property
    def low(self):
        return self.level is not None and self.level <= 15 and self.status == 'Discharging'


def scan(hid=Path('/sys/bus/hid/devices'), inputs=Path('/dev/input')):
    pads = []
    for path in sorted(hid.glob('*:054C:*')):
        match = SONY.fullmatch(path.name)
        if not match:
            continue
        bus, product, _ = match.groups()
        power = next(path.glob('power_supply/ps-controller-battery-*'), None)
        level = status = event = None
        if power:
            raw = read(power / 'capacity')
            if raw.isdigit() and 0 <= int(raw) <= 100:
                level = int(raw)
            status = read(power / 'status')
        for ev in path.glob('input/input*/event[0-9]*'):
            node = inputs / ev.name
            if supports_rumble(ev.parent) and os.access(node, os.R_OK | os.W_OK):
                event = node
                break
        if path.exists():
            pads.append(Pad(path.name, MODEL[product], TRANSPORT[bus], level, status or '', event))
    return pads
