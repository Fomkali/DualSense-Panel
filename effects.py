"""Generate short, non-musical effects and matching actuator signals locally."""
import ctypes as ct
import json
import logging
import os
import subprocess
import threading
import time

import numpy as np

import microphone
from sense import state

TICK = 32/3000
MODES = ('DualSense', 'ПК', 'ПК · вибрация', 'Без звука')


class Encoder:
    """Fixed size stereo Opus frames for the controller's speaker."""
    def __init__(self):
        lib = self.lib = ct.CDLL('libopus.so.0')
        ptr, i = ct.c_void_p, ct.c_int
        lib.opus_encoder_create.argtypes = [i, i, i, ct.POINTER(i)]
        lib.opus_encoder_create.restype = ptr
        lib.opus_encoder_ctl.argtypes = [ptr, i]
        lib.opus_encode.argtypes = [ptr, ptr, i, ptr, i]
        lib.opus_encoder_destroy.argtypes = [ptr]
        err = i()
        self.ctx = lib.opus_encoder_create(48000, 2, 2049, ct.byref(err))
        if not self.ctx:
            raise OSError('libopus init')
        self.pkt = ct.create_string_buffer(200)
        for key, value in ((4002, 160000), (4006, 0), (4010, 0)):
            if lib.opus_encoder_ctl(self.ctx, key, i(value)) != 0:
                self.close()
                raise OSError('libopus settings')

    def encode(self, mono):
        samples = np.repeat(mono, 2).astype('<i2')
        if self.lib.opus_encode(self.ctx, samples.ctypes.data, 480, self.pkt, 200) != 200:
            raise OSError('libopus frame')
        return self.pkt.raw

    def close(self):
        if self.ctx:
            self.lib.opus_encoder_destroy(self.ctx)
            self.ctx = None


def target(direction):
    """Use a device only if PipeWire explicitly identifies a PlayStation controller."""
    try:
        nodes = json.loads(subprocess.check_output(['pw-dump'], timeout=1.5, stderr=subprocess.DEVNULL))
        for node in nodes:
            props = node.get('info', {}).get('props', {})
            name = props.get('node.name', '')
            if name and props.get('media.class') == 'Audio/'+direction and microphone.is_controller(props):
                return name
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def stop_process(proc):
    if proc:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=.35)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for f in (proc.stdout, proc.stdin):
            if f:
                f.close()


class Mic:
    """Opt-in, local level meter. Never create an audio file or open a BT duplex stream."""
    def __init__(self):
        self.proc = None
        self.prefer_controller = True
        self._choice = None
        self._inputs = []
        self._input = None
        self.stop()

    @property
    def source(self):
        return self._input.node if self._input else None

    @property
    def name(self):
        return self._input.name if self._input else 'Системный микрофон'

    @property
    def controller(self):
        return bool(self._input and self._input.controller)

    @property
    def count(self):
        return len(self._inputs)

    def refresh(self):
        """List names without starting a recording or changing the system default."""
        inputs = microphone.sources()
        if inputs is None:
            return True  # Let pw-record use the system default without pw-dump.
        self._inputs = sorted(inputs, key=lambda x: (x.controller != self.prefer_controller, not x.default))
        if not self.proc:
            self._input = next((x for x in self._inputs if x.node == self._choice),
                               self._inputs[0] if self._inputs else None)
        return bool(self._inputs)

    def cycle(self):
        self.refresh()
        if not self._inputs:
            return
        index = next((i for i, x in enumerate(self._inputs) if x.node == self.source), -1)
        selected = self._inputs[(index+1) % self.count]
        if selected.node == self.source:
            return
        active = self.proc is not None
        self.stop()
        self._choice = selected.node
        self._input = selected
        if active:
            self._open()

    def start(self):
        self.stop()
        if self.refresh():
            self._open()
        else:
            self._fail('Микрофон не найден')

    def _open(self):
        channels = self._input.channels if self._input else 1
        self._signal = microphone.Meter(channels)
        argv = ['pw-record', '--raw', f'--rate={microphone.Meter.RATE}', '--format=s16',
                f'--channels={channels}', '--latency=20ms']
        if self.source:
            # A hot-unplug must not silently open a different microphone.
            argv += ['--target', self.source, '--properties',
                     '{"node.dont-fallback":true,"node.dont-reconnect":true}']
        try:
            self.proc = subprocess.Popen([*argv, '-'], stdout=subprocess.PIPE, bufsize=0)
            os.set_blocking(self.proc.stdout.fileno(), False)
            self.last = time.monotonic()
            self._check_at = self.last+.8
            self._status()
        except FileNotFoundError:
            self._fail('Не найден pw-record')
        except OSError:
            self._fail('Нет доступа к микрофону')

    def _status(self):
        if self._input and self._input.muted:
            self.status, self.message = 'muted', 'Вход выключен в настройках звука'
            self.level = self.meter = 0.
        elif self._signal.quiet >= 85:
            self.status, self.message = 'silent', 'Нет сигнала. Проверь вход'
        elif self._signal.frames >= 40 or self.level > .1:
            self.status, self.message = 'active', ''
        else:
            self.status, self.message = 'starting', ''

    def _check_input(self, now):
        # Inspect mute changes off the render thread, only during silence.
        if self._pending:
            inputs = self._pending.pop()
            self._pending = None
            if inputs is not None:
                updated = next((x for x in inputs if x.node == self.source), None)
                if not updated:
                    self._fail('Микрофон отключён')
                    return
                if self._input.muted != updated.muted:
                    self._signal = microphone.Meter(self._signal.channels)
                    self.level = self.meter = 0.
                self._input = updated
                self._status()
        if (self.source and self._pending is None and now >= self._check_at
                and (self._input.muted or self._signal.quiet >= 40)):
            self._check_at = now+1.
            result = self._pending = []
            threading.Thread(target=lambda: result.append(microphone.sources()), daemon=True).start()

    def update(self, dt):
        if not self.proc:
            return
        now = time.monotonic()
        if self.proc.poll() is not None:
            self._fail('Микрофон недоступен')
            return
        try:
            chunk = self.proc.stdout.read(16384)
        except OSError:
            self._fail('Не удалось прочитать сигнал')
            return
        if chunk:
            self.last = now
            self._signal.push(chunk)
            self.level, self.meter = self._signal.level, self._signal.meter
            self._status()
        elif chunk == b'' or now-self.last > 2.:
            self._fail('Нет данных от микрофона')
            return
        elif now-self.last > .15:
            self.level = self.meter = 0.
        self._check_input(now)

    def _fail(self, reason):
        self.stop()
        self.status, self.message = 'error', reason
        self.error = True

    def stop(self):
        stop_process(self.proc)
        self.proc = None
        self._signal = self._pending = None
        self.level = self.meter = 0.
        self.status, self.message = 'off', ''
        self.error = False


class Effects:
    """Run at the audio clock independently of the compositor."""
    def __init__(self, link):
        self.link = link
        self.mode = 0
        self.command = (0., 0., 0., 0., 0., (0, 0))
        self.done = threading.Event()
        self.error = None
        self.updated = time.monotonic()
        self.phase = 0
        self.rand = np.random.default_rng()
        self.thread = threading.Thread(target=self.worker, daemon=True)

    def start(self):
        self.thread.start()

    def set(self, left, right, hz, tone, volume, triggers=(0, 0)):
        self.command = (left, right, hz, tone, volume, triggers)
        self.updated = time.monotonic()

    def silence(self):
        self.set(0, 0, 0, 0, 0)

    def stop(self):
        self.done.set()
        self.thread.join(timeout=1.)

    def render(self, cmd, count):
        l, r, freq, tone, amp, _ = cmd
        # Slew the envelopes over each frame to avoid discontinuities.
        t = np.arange(1, count+1) / count
        a, b, _, _, v, _ = self.prev
        waves = np.zeros((count, 2))
        if max(l, r, a, b):
            p = (self.phase + t*freq*TICK)*np.pi*2
            wave = (np.sin(p) + .13*np.sin(2*p))*.56
            waves[:, 0] = wave * (a + (l-a)*t)
            waves[:, 1] = wave * (b + (r-b)*t)
            self.phase = (self.phase+freq*TICK) % 1
        sound = self.quiet
        if amp or v:
            t = self.at
            p = (self.ap + t*tone*TICK)*np.pi*2
            self.ap = (self.ap+tone*TICK) % 1
            noise = self.rand.standard_normal(len(t))
            if tone < 300:
                texture = .26*np.sin(p) + .25*(noise + np.roll(noise, 1))
            else:
                texture = np.sin(p)*.65 + np.sin(p*2)*.12 + noise*.125
            sound = ((v+(amp-v)*t)*texture*10500).clip(-25000, 25000).astype('<i2')
        self.prev = cmd
        return waves, sound

    def worker(self):
        proc = codec = None
        last_mode = last_state = None
        link = self.link
        sink = None if link.bt else target('Sink')
        self.ap = 0.
        self.prev = (0., 0., 0., 0., 0., (0, 0))
        self.at = np.arange(1, 481)/480
        self.quiet = np.zeros(480, '<i2')
        clock = time.monotonic()
        try:
            while not self.done.is_set():
                mode = self.mode
                cmd = self.command
                if time.monotonic()-self.updated > .45:
                    cmd = (0., 0., 0., 0., 0., (0, 0))
                if mode != last_mode:
                    stop_process(proc)
                    proc = None
                    if not link.bt and not sink and mode in (0, 1):
                        self.mode = 2
                        continue
                    if link.bt and mode == 0 and not codec:
                        try:
                            codec = Encoder()
                        except OSError:
                            self.mode = 1
                            continue
                    quad = bool(sink and mode == 0)
                    if mode in (1, 2) or quad:
                        args = ['pw-play', '--raw', '--rate=48000', '--format=s16', '--latency=30ms']
                        if quad:
                            args += ['--target', sink, '--channels=4', '--channel-map=FL,FR,RL,RR',
                                     '--properties', '{"stream.dont-remix":true,"node.dont-fallback":true}']
                        else:
                            args += ['--channels=1']
                        try:
                            proc = subprocess.Popen([*args, '-'], stdin=subprocess.PIPE, bufsize=0)
                            os.set_blocking(proc.stdin.fileno(), False)
                        except OSError:
                            self.mode = 3
                            continue
                    link.reset()
                    last_mode, last_state = mode, None
                    clock = time.monotonic()

                if proc and proc.poll() is not None:
                    self.mode = 2 if quad else 3
                    continue
                rumble = mode == 2 or (not link.bt and not quad)
                motors = tuple(int(212*min(x, 1)) for x in cmd[:2]) if rumble else None
                common = state(cmd[5], mode == 0, motors)
                if common != last_state:
                    link.apply(common)
                    last_state = common
                waves, sound = self.render(cmd, 512 if quad else 32)
                if link.bt and not rumble:
                    raw = (waves*127).clip(-127, 127).astype('i1').tobytes()
                    try:
                        link.play(raw, codec.encode(sound) if mode == 0 else None, common)
                    except OSError:
                        self.mode = 1 if mode == 0 else 2
                        continue
                if proc:
                    pcm = np.interp(np.arange(512)*480/512, np.arange(480), sound)
                    if quad:
                        pcm = np.column_stack((pcm, pcm, waves*32000))
                    try:
                        proc.stdin.write(pcm.astype('<i2').tobytes())
                    except BrokenPipeError:
                        self.mode = 2 if quad else 3
                clock += TICK
                now = time.monotonic()
                if clock < now - TICK:
                    clock = now
                self.done.wait(max(0., clock-now))
        except Exception as exc:
            self.error = str(exc)
            logging.exception('DualSense output')
        finally:
            link.reset()
            if codec:
                codec.close()
            stop_process(proc)
