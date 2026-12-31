"""Visual and interaction regressions, without opening a microphone or a controller."""
import math
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import moderngl as gl
import numpy as np

from artwork import _title_image
from demo import Demo
from geometry import frame_motion, silhouette
from kinetics import Ink, pad_position, LIFE
from model import read_mesh
from render import Scene, orientation, hit_pad, rotation, framing
from sense import CREATE, L1, R1, TRIANGLE, Sample
from showcase import Window, Gdk
from ui import VIDEO_TITLES, button_at, draw


def advance(d, seconds=1., report=Sample()):
    for _ in range(round(120*seconds)):
        d.feed(report, 1/120)
        d.tick(1/120)


class Touch(unittest.TestCase):
    def test_long_hold_fades_after_each_release(self):
        ink = Ink()
        left, right = (3, .15, .12), (9, .74, .94)
        ink.feed((left, right), 0., .001)
        ink.expire(2.)
        self.assertFalse(ink.lines)
        ink.feed((right,), 2., .001)
        self.assertEqual(list(ink.tips), [9])
        self.assertEqual(ink.lines[-1][-1], 3)
        self.assertEqual(ink.lines[-1][1:3], ink.lines[-1][3:5])
        ink.feed((), 2.45, .001)
        ink.expire(2.1+LIFE)
        self.assertEqual([x[-1] for x in ink.lines], [9])
        ink.expire(2.5+LIFE)
        self.assertFalse(ink.lines)

    def test_interleaved_contacts_lift_and_disappear(self):
        ink = Ink()
        for i in range(80):
            x = i/300
            ink.feed(((3, .11+x, .12), (5, .82-x, .7)), i/800, .00125)
        self.assertEqual(len(ink.tips), 2)
        self.assertTrue(ink.sparks)
        self.assertLess(len(ink.lines), 30)
        for t, x, y, u, v, n in ink.lines:
            self.assertEqual(y, v)
            self.assertTrue(max(x, u) < 384 if n == 3 else min(x, u) > 384)
        ink.feed((), .102, .00125)
        ink.feed(((5, .5, .65),), .109, .00125)
        t, x, y, u, v, _ = ink.lines[-1]
        self.assertEqual((x, y), (u, v))
        ink.feed((), .12, .00125)
        ink.expire(.12+LIFE)
        self.assertFalse(ink.lines or ink.sparks or ink.tips)

    def test_hit_test_accounts_for_surface_and_perspective(self):
        d = Demo(2)
        advance(d)
        for angles in ((-.045, 0., 0.), (.37, .25, -.4), (-.34, -.22, .45)):
            d.angles = angles
            for u, v in ((0., 0.), (1., 1.), (.28, .71), (.5, .5)):
                p = pad_position((26+716*u)/768, (24+336*v)/384)
                x, y, z = orientation(d) @ p
                a, b, k = d.camera
                point = hit_pad(d, 640+a+x*k/(1-z/14), 360-b-y*k/(1-z/14))
                np.testing.assert_allclose(point, (u, v), atol=.001)
        self.assertIsNone(hit_pad(d, 10, 10))

    def test_hardware_replaces_mouse_and_clear_is_immediate(self):
        d = Demo(2)
        d.pointer((.5, .7))
        self.assertIn(128, d.tips)
        d.feed(Sample(fingers=((5, .1, .2), (6, .3, .67))), .005)
        self.assertEqual(set(d.tips), {5, 6})
        self.assertIsNone(d.mouse)
        d.action('action')
        self.assertFalse(d.tips or d.trails or d.ink.sparks)


class Navigation(unittest.TestCase):
    def test_style_and_keyboard_pulls(self):
        d = Demo(1)
        w = SimpleNamespace(demo=d, keys=set())
        d.feed(Sample(), .01)
        d.feed(Sample(buttons=CREATE), .01)
        self.assertFalse(d.cinema)
        d.feed(Sample(buttons=L1), .01)
        self.assertTrue(d.help)
        for key in (Gdk.KEY_Tab, Gdk.KEY_Cyrillic_shorti, Gdk.KEY_e):
            Window.key(w, None, key)
            Window.key(w, None, key)
        self.assertTrue(d.cinema)
        advance(d, .5)
        self.assertTrue(all(x > .8 for x in d.thrust))
        for key in (Gdk.KEY_Cyrillic_shorti, Gdk.KEY_e):
            Window.release_key(w, None, key)
        advance(d, .8)
        self.assertTrue(all(x < .01 for x in d.thrust))

    @patch('microphone.sources', return_value=[])
    def test_mic_buttons_do_not_overlap(self, _):
        d = Demo(4)
        for xy, label in (((440, 631), 'action'), ((519, 631), 'action'),
                          ((608, 631), 'back'), ((752, 631), 'next'),
                          ((450, 565), 'source'), ((671, 565), 'source')):
            self.assertEqual(button_at(d, *xy), label)
        d.mic.cycle = Mock()
        d.feed(Sample(), .01)
        d.feed(Sample(buttons=R1), .01)
        d.mic.cycle.assert_called_once()
        self.assertIsNone(d.mic.proc)

    def test_focus_loss_releases_effects_and_contacts_twice(self):
        d = Demo(2)
        d.pointer((.25, .48))
        d.hold[0] = True
        d.mic = Mock()
        link, effects = Mock(), Mock()
        w = SimpleNamespace(demo=d, keys={Gdk.KEY_q}, effects=effects, link=link)
        Window.stop(w)
        Window.stop(w)
        effects.stop.assert_called_once()
        link.close.assert_called_once()
        self.assertTrue(d.mic.stop.called)
        self.assertFalse(d.tips or d.trails or w.keys or any(d.hold))

    @patch('microphone.sources', return_value=[])
    def test_tilt_blends_into_next_view_and_recenter(self, _):
        d = Demo(3)
        advance(d)
        advance(d, 1.5, Sample(accel=(-.7, math.sqrt(.51), 0.)))
        before = orientation(d)
        self.assertGreater(abs(before[0, 2]), .6)
        d.action('action')
        d.tick(.001)
        np.testing.assert_allclose(orientation(d), before, atol=.001)
        advance(d, .45, Sample(accel=(-.7, math.sqrt(.51), 0.)))
        self.assertLess(abs(orientation(d)[0, 2]), .01)
        advance(d, 1.4)
        before = orientation(d)
        d.go(4)
        d.tick(.001)
        np.testing.assert_allclose(orientation(d), before, atol=.001)

    def test_projection_limits_inverted_and_sideways_poses(self):
        v, _ = read_mesh()
        shell = silhouette(v)
        for size in ((1920, 1080), (1920, 1200), (1024, 768), (3440, 1440)):
            factor, inset = framing(*size)
            self.assertTrue(0 <= inset <= 90.01)
            self.assertLessEqual(factor*720, size[1]+.01)
        for theta in np.linspace(-math.pi, math.pi, 16):
            m = rotation(theta, theta*.63, theta*1.3)
            _, y, k = frame_motion(shell, m, (0, -72, 131), 1)
            p = v[:, :3] @ m.T
            screen_y = 360-y-k*p[:, 1]/(1.-p[:, 2]/14.)
            self.assertGreater(screen_y.min(), 168)
            self.assertLess(screen_y.max(), 691)


class Graphics(unittest.TestCase):
    def test_all_capitals_have_unclipped_glow_and_measured_size(self):
        for label in VIDEO_TITLES:
            with self.subTest(label=label):
                image = _title_image(label)
                image.flush()
                pixels = np.frombuffer(image.get_data(), 'u1').reshape(
                    image.get_height(), image.get_width(), 4)
                alpha = pixels[..., 3]
                self.assertFalse(alpha[[0, -1], :].any() or alpha[:, [0, -1]].any())
                y, x = np.where(alpha > 190)
                self.assertAlmostEqual(np.ptp(y)+1, 52, delta=2)
                self.assertAlmostEqual((x.max()+x.min()+1)/2, image.get_width()/2, delta=1)
                self.assertGreater((alpha[:43, :] > 3).sum(), 500)
                if label == 'TOUCH PAD':
                    self.assertAlmostEqual(np.ptp(x)+1, 358, delta=3)
                    b, g, r = np.median(pixels[alpha==255, :3], axis=0)
                    self.assertTrue(b > 249 and 198 <= g <= 215 and 179 <= r <= 198)

    def test_halo_axes_follow_sensor_to_model_conversion(self):
        for i, velocity in enumerate(((1, 0, 0), (0, 0, -1), (0, 1, 0))):
            d = Demo(3)
            advance(d, .08, Sample(gyro=velocity))
            self.assertEqual(np.argmax(d.rings), i)
            self.assertGreater(d.rings[i], .6)

    @patch('microphone.sources', return_value=[])
    def test_effects_are_visible_in_actual_framebuffers(self, _):
        ctx = gl.create_standalone_context(backend='egl')
        scene = Scene(ctx)
        target = ctx.simple_framebuffer((960, 600))
        d = Demo(1)
        d.pad_name = 'Test'
        d.offline = ''

        def read():
            draw(scene, target, d)
            pixels = np.frombuffer(target.read(), 'u1').reshape(600, 960, 3)[::-1].astype(float)
            self.assertEqual(ctx.error, 'GL_NO_ERROR')
            return pixels

        advance(d)
        base = read()
        advance(d, .48, Sample(pulls=(1., 0.)))
        live = read()
        self.assertGreater(live[493:, :354, 2].mean(), live[493:, -354:, 2].mean()+10)
        self.assertGreater(np.mean(abs(live-base)), 4)
        d.go(2)
        advance(d)
        base = read()
        d.pointer((.50, .5))
        live = read()
        self.assertGreater(np.max(live[260:378, 430:530, 2]-base[260:378, 430:530, 2]), 90)
        d.action('style')
        self.assertGreater(np.mean(abs(read()-base)), 10)
        d.go(4)
        advance(d)
        base = read()
        d.mic.meter = .93
        live = read()
        self.assertGreater(np.max(live[462:483, 552:650]-base[462:483, 552:650]), 60)
        advance(d, .60, Sample(pulls=(0., 1.)))
        self.assertGreater(np.mean(abs(read()[250:430, 401:559]-live[250:430, 401:559])), 6)
        d.go(5)
        advance(d, .64)
        self.assertGreater(read().std(), 10.)
        advance(d, .65)
        self.assertTrue(d.done)
        self.assertLess(read().max(), 2)


if __name__ == '__main__':
    unittest.main()
