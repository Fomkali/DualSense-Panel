"""IMU regression tests using synthetic reports and independent 3D rotations."""
import math
import random
import struct
import unittest
from unittest.mock import patch
import zlib

import numpy as np

from sense import Motion, Sample, decode, _read_calibration


def report(bt):
    data = bytearray(63)
    struct.pack_into('<6hI', data, 15, 1798, -1991, 2377, -21, 8001, -8233, 0xfedcba98)
    if not bt:
        return b'\x01' + data
    raw = b'\x31\x01' + data + bytes(9)
    return raw + struct.pack('<I', zlib.crc32(b'\xa1' + raw))


class Calibration(unittest.TestCase):
    def calibration(self, bt, corrupt=False, zero_span=False):
        def feature(fd, command, buf):
            self.assertEqual((command, len(buf), buf[0]), (0xc0294807, 41, 5))
            struct.pack_into('<17h', buf, 1, -2, 9, -23, 9000, -9000, 10000, -10000,
                             8000, -8000, 500, 500, 8178, -8220, 8001, -8388,
                             -8233 if zero_span else 8163, -8233)
            struct.pack_into('<I', buf, 37, zlib.crc32(b'\xa3' + buf[:37]) ^ corrupt)
            return len(buf)

        with patch('sense.fcntl.ioctl', side_effect=feature):
            return _read_calibration(42, bt)

    def test_feature_scales_and_sensor_clock_on_both_transports(self):
        for bt in (True, False):
            sample = decode(report(bt), self.calibration(bt))
            self.assertEqual(sample.timestamp, 0xfedcba98)
            np.testing.assert_allclose(sample.gyro, np.radians((100., -100., 150.)))
            np.testing.assert_allclose(sample.accel, (0., 1., -1.))

    def test_bad_or_unavailable_feature_uses_nominal_scales(self):
        with patch('sense.fcntl.ioctl', side_effect=OSError):
            unavailable = _read_calibration(42, True)
        for calibration in (unavailable, self.calibration(True, corrupt=True),
                            self.calibration(False, zero_span=True)):
            sample = decode(report(True), calibration)
            self.assertEqual(sample, decode(report(False)))
            self.assertAlmostEqual(sample.gyro[1], math.radians(-1991/16))
            self.assertAlmostEqual(sample.accel[2], -8233/8192)


def rotation(axis, angle):
    """Positive right-handed model rotation, independent of the quaternion filter."""
    i, j = (axis+1) % 3, (axis+2) % 3
    result = np.eye(3)
    result[i, i] = result[j, j] = math.cos(angle)
    result[j, i] = math.sin(angle)
    result[i, j] = -result[j, i]
    return result


def pose(matrix, gyro=(0., 0., 0.)):
    right, forward, up = matrix[2]
    return Sample(gyro=gyro, accel=(right, up, -forward))


class Orientation(unittest.TestCase):
    def setUp(self):
        self.motion = Motion()
        self.motion.step(Sample(), .002)

    def rotate(self, initial, axis, angle, count=100):
        # Model +X, +Y and +Z are the sensor's +X, -Z and +Y respectively.
        rate = angle / (count*.005)
        gyro = ((rate, 0., 0.), (0., 0., -rate), (0., rate, 0.))[axis]
        for i in range(1, count+1):
            expected = initial @ rotation(axis, angle*i/count)
            self.motion.step(pose(expected, gyro), .005)
            if i in (1, count//2, count):
                np.testing.assert_allclose(self.motion.matrix(), expected, atol=1e-8)
        return expected

    def test_three_axes_both_directions_and_hold(self):
        for axis, name in enumerate(('pitch', 'roll', 'yaw')):
            for angle in (.68, -.68):
                with self.subTest(axis=name, angle=angle):
                    target = self.rotate(np.eye(3), axis, angle)
                    for _ in range(300):
                        self.motion.step(pose(target), .005)
                    self.assertAlmostEqual(getattr(self.motion, name), angle)
                    self.rotate(target, axis, -angle)

    def test_compound_rotations_and_recenter_preserve_local_axes(self):
        tilted = self.rotate(np.eye(3), 0, .8)
        base = self.rotate(tilted, 2, -.9)
        self.motion.recenter()
        np.testing.assert_allclose(self.motion.matrix(), np.eye(3), atol=1e-8)
        self.assertAlmostEqual(self.motion.roll, 0.)
        self.assertAlmostEqual(self.motion.pitch, 0.)
        self.assertAlmostEqual(self.motion.yaw, 0.)
        for i in range(1, 101):
            self.motion.step(pose(base @ rotation(1, .007*i), (0., 0., -1.4)), .005)
        for blend in (0., .5, 1.):
            np.testing.assert_allclose(self.motion.matrix(blend), rotation(1, blend*.7),
                                       atol=1e-8)

    def test_initial_tilt_and_recenter_before_first_packet(self):
        initial = pose(rotation(0, -.5))
        m = Motion()
        m.step(initial, .005)
        self.assertAlmostEqual(m.pitch, -.5)
        m = Motion()
        m.recenter()
        m.step(initial, .005)
        np.testing.assert_allclose(m.matrix(), np.eye(3), atol=1e-8)
        upside_down = Motion()
        upside_down.step(Sample(accel=(0., -1., 0.)), .005)
        self.assertAlmostEqual(upside_down.matrix()[2][2], -1.)

    def test_no_flip_through_inversion_and_full_turns(self):
        for axis in range(3):
            self.rotate(np.eye(3), axis, math.tau, 400)
        np.testing.assert_allclose(self.motion.matrix(), np.eye(3), atol=1e-8)
        self.rotate(np.eye(3), 1, 2.1)
        self.assertAlmostEqual(self.motion.yaw, 0.)

    def test_simultaneous_rotation_with_noise_and_irregular_bluetooth_timing(self):
        rng = random.Random(23)
        x, y, z = .3, -.4, math.sqrt(.75)
        cross = np.array(((0., -z, y), (z, 0., -x), (-y, x, 0.)))
        # Rodrigues' formula gives an independent reference for a tilted axis.
        ticks = 0
        angle = 0.
        for i in range(2700):
            elapsed = rng.choice((2816, 3754, 3755, 5631, 6570))
            ticks += elapsed
            speed = 0. if i < 600 else 2.3
            angle += speed * elapsed / 3_000_000
            expected = np.eye(3) + math.sin(angle)*cross + (1-math.cos(angle))*(cross @ cross)
            gyro = (speed*x + rng.gauss(.0025, .0011), speed*z + rng.gauss(-.0006, .0015),
                    -speed*y + rng.gauss(.014, .0011))
            accel = tuple(rng.gauss(v, .0013) for v in pose(expected).accel)
            self.motion.step(Sample(gyro=gyro, accel=accel, timestamp=ticks), .04)
            if i == 599:
                self.motion.recenter()
            if i >= 600 and i % 100 == 99:
                np.testing.assert_allclose(self.motion.matrix(), expected, atol=.005)

    def test_gravity_recovers_static_tilt(self):
        for _ in range(150):
            self.motion.step(Sample(accel=(-.5, math.sqrt(.6875), -.25)), .01)
        self.assertAlmostEqual(self.motion.roll, math.asin(.5), delta=.001)
        self.assertAlmostEqual(self.motion.pitch, math.asin(.25), delta=.001)

    def test_short_acceleration_does_not_tip_the_model(self):
        for _ in range(100):
            self.motion.step(Sample(), .005)
        for _ in range(8):
            self.motion.step(Sample(accel=(-.6, .8, 0.)), .005)
        self.assertLess(abs(self.motion.roll), .005)
        for _ in range(10):
            self.motion.step(Sample(accel=(1., 1., -1.)), .005)
        self.assertGreater(self.motion.bump, .4)
        self.assertLess(abs(self.motion.pitch), .005)
        self.motion.step(Sample(accel=(0., 0., 0.)), .005)
        for _ in range(200):
            self.motion.step(Sample(), .005)
        self.assertLess(self.motion.bump, .001)

    def test_stationary_bias_then_slow_pan(self):
        resting = Sample(gyro=(.002, -.001, .014))
        for _ in range(1500):
            self.motion.step(resting, .001)
        self.motion.recenter()
        for _ in range(2000):
            self.motion.step(resting, .005)
        self.assertLess(abs(self.motion.yaw), .0002)
        for _ in range(400):
            self.motion.step(Sample(gyro=(.002, .009, .014)), .005)
        self.assertAlmostEqual(self.motion.yaw, .02, delta=.0003)

    def test_sensor_time_wrap_duplicates_late_and_lost_reports(self):
        def feed(tick):
            self.motion.step(Sample(gyro=(0., 2., 0.), timestamp=tick % 2**32), .04)

        for tick in (-9000, -3000, 0, 3000, 3000, 2000, 9000):
            feed(tick)
        self.assertAlmostEqual(self.motion.yaw, .012)
        feed(3_009_000)  # A disconnected second cannot be extrapolated.
        feed(3_012_000)
        self.assertAlmostEqual(self.motion.yaw, .014)


if __name__ == '__main__':
    unittest.main()
