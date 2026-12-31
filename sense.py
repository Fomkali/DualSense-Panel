"""DualSense input and temporary output reports for the interactive demo."""
from dataclasses import dataclass
import fcntl
import math
import os
from pathlib import Path
import struct
import zlib

from controller import SONY

SQUARE, CROSS, CIRCLE, TRIANGLE = 16, 32, 64, 128
L1, R1, CREATE, OPTIONS, PAD = 256, 512, 4096, 8192, 1 << 17


@dataclass(frozen=True)
class Sample:
    """Motion is in rad/s and g in the controller frame (+X right, +Y up, +Z near)."""
    buttons: int = 0
    sticks: tuple = (128, 128, 128, 128)
    pulls: tuple = (0., 0.)
    gyro: tuple = (0., 0., 0.)
    accel: tuple = (0., 1., 0.)
    fingers: tuple = ()
    effects: tuple = (0, 0)
    hat: int = 8
    timestamp: int | None = None  # 32-bit IMU clock, 3 ticks per microsecond


_NOMINAL = ((0., math.radians(1/16)),) * 3 + ((0., 1/8192),) * 3


def _read_calibration(fd, bt):
    """Read DualSense factory offsets and scales once, as in SDL's PS5 driver."""
    data = bytearray(41)
    data[0] = 0x05
    try:
        size = fcntl.ioctl(fd, 0xc0294807, data)  # HIDIOCGFEATURE(41)
    except OSError:
        return _NOMINAL
    if size != len(data) or data[0] != 0x05:
        return _NOMINAL
    if bt and zlib.crc32(b'\xa3' + data[:-4]) != int.from_bytes(data[-4:], 'little'):
        return _NOMINAL
    values = struct.unpack_from('<17h', data, 1)
    speed = math.radians(values[9] + values[10])
    endpoints = values[3:9] + values[11:17]  # gyro then accelerometer (+, -)
    calibration = []
    for i, (_, nominal) in enumerate(_NOMINAL):
        hi, lo = endpoints[2*i:2*i+2]
        if hi <= lo:
            return _NOMINAL
        bias = values[i] if i < 3 else (hi + lo) / 2
        scale = (speed if i < 3 else 2) / (hi - lo)
        if abs(bias) > 1024 or not .5*nominal <= scale <= 1.5*nominal:
            return _NOMINAL
        calibration.append((bias, scale))
    return tuple(calibration)


def decode(raw, calibration=_NOMINAL):
    if len(raw) == 78 and raw[0] == 0x31:
        if raw[1] & 2 or zlib.crc32(b'\xa1' + raw[:-4]) != int.from_bytes(raw[-4:], 'little'):
            return
        data = raw[2:]
    elif len(raw) == 64 and raw[0] == 1:
        data = raw[1:]
    else:
        return
    fingers = []
    for pos in (32, 36):
        n, x, xy, y = data[pos:pos+4]
        if n & 128:
            continue
        x, y = x + ((xy & 15) << 8), (xy >> 4) + (y << 4)
        if x < 1920 and y < 1080:
            fingers.append((n, x/1919, y/1079))
    axes = tuple((v-bias)*scale for v, (bias, scale) in
                 zip(struct.unpack_from('<6h', data, 15), calibration))
    return Sample(int.from_bytes(data[7:10], 'little') & ~15, tuple(data[:4]),
                  (data[4]/255, data[5]/255), axes[:3], axes[3:], tuple(fingers),
                  (data[42], data[41]), data[7] & 15, struct.unpack_from('<I', data, 27)[0])


def trigger(mode):
    # Gradual resistance in ten zones, with a brief vibration at ignition.
    if mode == 0:
        return b'\x05' + bytes(10)
    forces = (0, 0, 1, 2, 3, 4, 5, 5, 4, 3) if mode == 1 else (0, 0, 3, 4, 4, 4, 3, 3, 3, 3)
    mask = sum(1 << i for i, f in enumerate(forces) if f)
    packed = sum((f-1) << (3*i) for i, f in enumerate(forces) if f)
    return struct.pack('<BHI2xBx', 0x21 if mode == 1 else 0x26, mask, packed,
                       0 if mode == 1 else 28)


def state(triggers=(0, 0), speaker=False, motors=None):
    out = bytearray(47)
    out[0] = 0x0c
    out[10:21], out[21:32] = trigger(triggers[1]), trigger(triggers[0])
    if speaker:
        # Output path only. Leave input gain, mute, player LEDs and light bar alone.
        out[0] |= 0xa0
        out[1], out[5], out[7], out[37] = 0x80, 95, 0x30, 2
    if motors is not None:
        out[0] |= 3
        out[2], out[3] = motors[1], motors[0]
    return out


def checksum(packet):
    packet[-4:] = struct.pack('<I', zlib.crc32(b'\xa2' + packet[:-4]))
    return packet


def control(common, seq, bt):
    if not bt:
        return b'\x02' + common + bytes(15)
    return checksum(bytearray([0x31, (seq % 16) << 4, 0x10]) + common + bytes(28))


def stream(seq, index, haptics, opus=None, common=None):
    # 32 stereo frames at 3 kHz per tick. No Bluetooth mic duplex (mask bit 0).
    assert len(haptics) == 64
    pkt = bytearray(142 if opus is None else 398)
    pkt[0:5] = bytes([0x32 if opus is None else 0x36, (seq % 16) << 4, 0x91, 7, 0xfe])
    pkt[5:10] = bytes([32])*5
    pkt[10] = index % 256
    pos = 11
    if opus is not None:
        assert len(opus) == 200 and len(common) == 47
        pkt[11:13] = bytes([0x90, 63])
        pkt[13:60] = common
        pkt[142:144] = bytes([0x93, 200])
        pkt[144:344] = opus
        pos = 76
    pkt[pos:pos+2] = bytes([0x92, 64])
    pkt[pos+2:pos+66] = haptics
    return checksum(pkt)


class Link:
    def __init__(self, pad):
        match = SONY.fullmatch(pad.device)
        if not match:
            raise OSError('Unknown controller')
        root = Path('/sys/bus/hid/devices') / pad.device / 'hidraw'
        node = next(root.glob('hidraw[0-9]*'), None)
        if not node:
            raise OSError('DualSense unavailable')
        self.bt = match[1] == '0005'
        self.seq = self.index = 0
        self.fd = os.open('/dev/' + node.name, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            # Verify HIDIOCGRAWINFO after opening, in case hidrawN was recycled.
            info = fcntl.ioctl(self.fd, 0x80084803, bytes(8))
            if struct.unpack('=IHH', info) != (int(match[1], 16), 0x054c, int(match[2], 16)):
                raise OSError('Device changed')
            self.calibration = _read_calibration(self.fd, self.bt)
        except Exception:
            os.close(self.fd)
            raise

    def samples(self):
        for _ in range(128):
            try:
                raw = os.read(self.fd, 256)
            except BlockingIOError:
                return
            if not raw:
                raise OSError('Disconnected')
            sample = decode(raw, self.calibration)
            if sample:
                yield sample

    def write(self, data):
        if os.write(self.fd, data) != len(data):
            raise OSError('Short HID report')
        self.seq += 1

    def apply(self, common):
        self.write(control(common, self.seq, self.bt))

    def play(self, haptics, opus=None, common=None):
        self.write(stream(self.seq, self.index, haptics, opus, common))
        self.index += 1

    def reset(self):
        try:
            self.apply(state(motors=(0, 0)))
            self.apply(state())
        except OSError:
            pass

    def close(self):
        os.close(self.fd)


def _multiply(q, p):
    w, x, y, z = q
    a, b, c, d = p
    return (w*a - x*b - y*c - z*d, w*b + x*a + y*d - z*c,
            w*c - x*d + y*a + z*b, w*d + x*c - y*b + z*a)


def _unit(v):
    norm = math.hypot(*v)
    return tuple(x/norm for x in v)


def _turn(q, axis, angle):
    """Apply a rotation in local axes, keeping the quaternion on the unit sphere."""
    speed = math.hypot(*axis)
    if not speed or not angle:
        return q
    s = math.sin(angle/2) / speed
    x, y, z = axis
    return _unit(_multiply(q, (math.cos(angle/2), x*s, y*s, z*s)))


def _up(q):
    # Last row of R is world up expressed in the controller frame.
    w, x, y, z = q
    return (2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y))


class Motion:
    """Quaternion complementary filter. Model axes are right, triggers, face up."""
    def __init__(self):
        self._q = self._reference = (1., 0., 0., 0.)
        self._started = self._pending_center = self._calibrated = False
        self._timestamp = None
        self._bias = self._mean = (0., 0., 0.)
        self._quiet = self._shock = self.bump = 0.

    def recenter(self):
        """Set all three neutral axes without disturbing drift estimation or gravity."""
        w, x, y, z = self._q
        self._reference = (w, -x, -y, -z)
        self._pending_center = not self._started
        self._shock = self.bump = 0.

    def _correct_rate(self, rate, accel, gravity, dt):
        # A sustained quiet interval identifies zero-rate bias. Once learnt, only
        # accept small changes so even slow, deliberate pans get through.
        if (math.dist(rate, self._bias) > (.008 if self._calibrated else .035)
                or abs(gravity-1) > .05
                or (self._quiet and math.dist(accel, self._anchor) > .016)):
            self._quiet = 0.
        else:
            if not self._quiet:
                self._anchor = accel
            self._quiet += dt
            k = dt / min(self._quiet, .35)
            self._mean = tuple(m+(r-m)*k for r, m in zip(rate, self._mean))
            if self._quiet >= .28 and math.dist(self._mean, self._bias) < (
                    .004 if self._calibrated else .026):
                k = dt*.25 if self._calibrated else 1.
                self._bias = tuple(b+(m-b)*k for b, m in zip(self._bias, self._mean))
                self._calibrated = True
                return (0., 0., 0.)
        return tuple(v-b for v, b in zip(rate, self._bias))

    def _correct_tilt(self, accel, gravity, dt):
        # Trust gravity gradually. Translation and haptics also affect the IMU,
        # so ignore large shocks and bound the correction while moving.
        trust = min(1., (.16 - abs(gravity-1))/.12)
        if trust <= 0:
            return
        ax, ay, az = (v/gravity for v in accel)
        x, y, z = _up(self._q)
        error = (ay*z-az*y, az*x-ax*z, ax*y-ay*x)
        angle = math.atan2(math.hypot(*error), ax*x + ay*y + az*z)
        if math.pi-angle < 1e-8:  # exactly inverted, choose a perpendicular axis
            error = (0., z, -y) if abs(x) < .9 else (-z, 0., x)
        still = self._quiet > .16
        gain = 5.5 if still else .7
        correction = (angle if still else min(angle, .09)) * (1-math.exp(-gain*trust*dt))
        self._q = _turn(self._q, error, correction)

    def step(self, sample, dt):
        # Bluetooth batches are irregular. Use elapsed sensor time including
        # 32-bit wrap and skip old or duplicate packets and long gaps.
        if sample.timestamp is not None:
            if self._timestamp is None:
                dt = 0.
            else:
                delta = (sample.timestamp - self._timestamp) & 0xffffffff
                # Ignore a packet up to 100 ms late. Larger backwards steps
                # rebase the clock like any other interruption.
                if delta == 0 or delta > 2**32 - 300_000:
                    return
                dt = delta / 3_000_000
        self._timestamp = sample.timestamp
        gx, gy, gz = sample.gyro
        ax, ay, az = sample.accel
        accel = ax, -az, ay
        gravity = math.hypot(*accel)
        if not self._started:
            if abs(gravity-1) < .16:
                # Shortest rotation from measured up to +Z. Yaw is unobservable.
                self._q = (_unit((gravity+ay, -az, -ax, 0.))
                           if gravity+ay > 1e-8 else (0., 1., 0., 0.))
            self._started = True
            if self._pending_center:
                self.recenter()
        if not 0 < dt <= .05:
            self._quiet = self._shock = self.bump = 0.
            return
        rate = self._correct_rate((gx, -gz, gy), accel, gravity, dt)
        self._q = _turn(self._q, rate, math.hypot(*rate)*dt)
        self._correct_tilt(accel, gravity, dt)
        self._shock += (gravity - 1 - self._shock) * (1-math.exp(-dt/.009))
        self.bump = max(self.bump * math.exp(-dt*12), min(2., abs(self._shock)))

    @property
    def roll(self):
        """Inclination of the right grip below neutral, in radians."""
        x, y, z = _up(_multiply(self._reference, self._q))
        return math.atan2(-x, math.hypot(y, z))

    @property
    def pitch(self):
        """Inclination of the triggers above neutral, in radians."""
        x, y, z = _up(_multiply(self._reference, self._q))
        return math.atan2(y, math.hypot(x, z))

    @property
    def yaw(self):
        """Twist about neutral up, positive for a turn to the left."""
        w, _, _, z = _multiply(self._reference, self._q)
        # A roll through 90 degrees should never look like a half-turn in yaw.
        return math.atan2(2*w*z, w*w-z*z) if w*w + z*z > 1e-12 else 0.

    @property
    def attitude(self):
        return _multiply(self._reference, self._q)

    @staticmethod
    def interpolate(start, goal, blend):
        """Travel the shortest arc, including when leaving a tilted pose."""
        if blend >= 1:
            return goal
        w, x, y, z = start
        w, x, y, z = _multiply((w, -x, -y, -z), goal)
        if w < 0:
            w, x, y, z = -w, -x, -y, -z
        return _turn(start, (x, y, z), 2*math.atan2(math.hypot(x, y, z), w)*max(0., blend))

    def matrix(self, blend=1.):
        return self.as_matrix(self.interpolate((1., 0., 0., 0.), self.attitude, blend))

    @staticmethod
    def as_matrix(q):
        w, x, y, z = q
        return ((1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y)),
                (2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x)),
                _up((w, x, y, z)))
