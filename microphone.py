"""Discover PipeWire inputs and turn short PCM blocks into two local level readings."""
from collections import deque
from dataclasses import dataclass
import json
import math
import subprocess

import numpy as np


@dataclass(frozen=True)
class Source:
    node: str
    name: str
    controller: bool = False
    default: bool = False
    muted: bool = False
    channels: int = 1


def is_controller(props):
    desc = ' '.join(str(props.get(k, '')) for k in (
        'node.name', 'node.description', 'node.nick', 'device.product.name'))
    desc = desc.casefold().replace('_', ' ')
    return any(s in desc for s in (
        'dualsense', 'ds5 mic', 'sony interactive entertainment wireless controller'))


def _muted(props):
    if props.get('mute') or props.get('softMute') or props.get('volume') == 0:
        return True
    return any(props.get(k) and not any(props[k]) for k in ('channelVolumes', 'softVolumes'))


def sources():
    """Order inputs by the session's actual default, then by PipeWire priority."""
    try:
        nodes = json.loads(subprocess.check_output(
            ['pw-dump'], timeout=.45, stderr=subprocess.DEVNULL))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None  # pw-record may still be able to use the session default.
    if not isinstance(nodes, list):
        return None
    default = None
    inputs = []
    for node in nodes:
        for item in node.get('metadata', []):
            if item.get('key') == 'default.audio.source':
                value = item.get('value')
                if isinstance(value, str):
                    try:
                        value = json.loads(value)
                    except ValueError:
                        continue
                if isinstance(value, dict):
                    default = value.get('name')
        info = node.get('info') or {}
        props = info.get('props') or {}
        name = props.get('node.name')
        if (props.get('media.class') not in ('Audio/Source', 'Audio/Source/Virtual')
                or not name or name.endswith('.monitor') or props.get('device.class') == 'monitor'):
            continue
        muted = any(_muted(p) for p in (info.get('params') or {}).get('Props', []))
        inputs.append((props, muted))
    inputs.sort(key=lambda pair: (pair[0]['node.name'] != default,
                                  -int(pair[0].get('priority.session') or 0)))
    result = []
    labels = {}
    for props, muted in inputs:
        node = props['node.name']
        pad = is_controller(props)
        name = 'DualSense' if pad else (props.get('node.nick') or props.get('node.description') or node)
        name = ' '.join(str(name).split())
        if len(name) > 32:
            name = name[:14] + '…' + name[-16:]
        labels[name] = labels.get(name, 0) + 1
        if labels[name] > 1:
            name += f' · {labels[name]}'
        # Keep both channels on stereo mics. Averaging before measuring can
        # cancel the signal on arrays with opposite polarity.
        channels = 2 if str(props.get('audio.channels')) == '2' else 1
        result.append(Source(node, name, pad, node == default, muted, channels))
    return result


class Meter:
    """The indicator shows actual input, the turbine reacts above room noise."""
    RATE = 16000
    FRAME = RATE // 100  # 10 ms, independent of the display frame rate.

    def __init__(self, channels=1):
        self.channels = channels
        self.pending = b''
        self.meter = self.level = 0.
        self.quiet = 0
        self.floor = 0.
        self.history = deque(maxlen=160)
        self.frames = 0

    def push(self, data):
        data = self.pending + data
        n = len(data) // (2*self.channels*self.FRAME)
        size = n*2*self.channels*self.FRAME
        self.pending = data[size:]
        if not n:
            return
        pcm = np.frombuffer(data, '<i2', count=size//2).reshape(n, self.FRAME, self.channels)
        # Subtract the DC component per channel before measuring energy.
        for rms in pcm.std(axis=1).max(axis=1):
            self.step(float(rms))

    def step(self, rms):
        self.frames += 1
        self.quiet = self.quiet+1 if rms < 2 else 0
        # Some DSPs ramp from digital silence to room level over 200 ms.
        # Do not let that ramp set the long-term floor. A very loud first
        # puff still registers immediately.
        if self.frames <= 25:
            self.floor = max(3., min(520., rms))
        if self.frames >= 25:
            self.history.append(rms)
            if self.frames % 10 == 0:
                # Track a low percentile so speech and short puffs don't set
                # the noise floor. Follow a quieter room faster than a louder one.
                ambient = sorted(self.history)[len(self.history)*2//5]
                self.floor = max(3., ambient if self.frames <= 40 else min(self.floor*1.10, ambient))
        display = min(1., math.log1p(rms/24)/5.5)
        self.meter += (display-self.meter)*(.42 if display > self.meter else .085)
        # Leave about 4.5 dB above the room floor before moving the turbine.
        # Limit the response to very soft sounds even in near-digital silence.
        above = math.log2(max(1., rms/max(3., self.floor)))
        drive = min(1., math.log2(1.+rms/6)/6.7, max(0., (above-.75)/2)**.72)
        self.level += (drive-self.level)*(.65 if drive > self.level else .08)
