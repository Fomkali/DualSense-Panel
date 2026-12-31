"""Synthetic PCM and PipeWire snapshots only. No sound devices or files."""
import json
import subprocess
import unittest
from unittest.mock import Mock, patch

import numpy as np

from effects import Mic
from microphone import Meter, Source, sources


PC = Source('alsa_input.pc', 'Digital Microphone', default=True)
PAD = Source('alsa_input.pad', 'DualSense', controller=True, channels=2)


def node(name, nick, kind='Audio/Source', **params):
    return {'info': {'props': {'node.name': name, 'node.nick': nick,
                              'media.class': kind, 'audio.channels': 2},
                     'params': {'Props': [params]}}}


class Discovery(unittest.TestCase):
    @patch('microphone.subprocess.check_output')
    def test_default_and_mute(self, dump):
        dump.return_value = json.dumps([
            node('alsa_input.foo', 'Stereo Microphone', channelVolumes=[0, 0]),
            node('alsa_input.bar', 'Digital Microphone', channelVolumes=[.7, 0]),
            node('alsa_input.usb-Sony_Interactive_Entertainment_Wireless_Controller', 'Analog', mute=True),
            node('ds5', 'DS5 Mic', softMute=True),
            node('monitor.monitor', 'Speakers'),
            node('sink', 'DualSense', 'Audio/Sink'),
            {'metadata': [{'key': 'default.audio.source', 'value': {'name': 'alsa_input.bar'}}]},
        ])
        inputs = sources()
        self.assertEqual(len(inputs), 4)
        self.assertEqual(inputs[0], Source('alsa_input.bar', 'Digital Microphone', default=True, channels=2))
        self.assertTrue(all(x.muted for x in inputs[1:]))
        self.assertTrue(all(x.controller for x in inputs[2:]))

    @patch('microphone.subprocess.check_output')
    def test_unavailable_graph(self, dump):
        for error in (FileNotFoundError(), subprocess.TimeoutExpired('pw-dump', .45), ValueError()):
            dump.side_effect = error
            self.assertIsNone(sources())

    @patch('microphone.subprocess.check_output')
    def test_duplicate_labels_and_serialized_default(self, dump):
        dump.return_value = json.dumps([
            node('usb.a', 'USB Mic'), node('usb.b', 'USB Mic'),
            {'metadata': [{'key': 'default.audio.source', 'value': json.dumps({'name': 'usb.b'})}]},
        ])
        first, second = sources()
        self.assertEqual(first.node, 'usb.b')
        self.assertNotEqual(first.name, second.name)


class Response(unittest.TestCase):
    def test_floor_then_quiet_voice_then_release(self):
        rng = np.random.default_rng(433)
        for ambient in (8, 320):
            with self.subTest(ambient=ambient):
                m = Meter()
                noise = rng.normal(0, ambient, m.RATE*2)
                noise[:3200] *= np.linspace(0, 1, 3200)**5  # device wake-up ramp
                m.push(noise.astype('<i2').tobytes())
                self.assertLess(m.level, .01)
                self.assertGreater(m.meter, .015)
                quiet = np.sin(np.arange(3200)*2*np.pi*200/m.RATE)*ambient*4
                m.push(quiet.astype('<i2').tobytes())
                self.assertGreater(m.level, .25)
                before = m.level
                m.push(bytes(m.FRAME*2))
                self.assertGreater(m.level, 0.)
                self.assertLess(m.level, before)
                m.push(bytes(m.RATE*2))
                self.assertLess(m.level, .005)

    def test_soft_puff_stereo_and_arbitrary_read_boundaries(self):
        m = Meter(2)
        m.push(bytes(m.RATE*4))
        # A mono average would be silent, so read both channels independently.
        puff = np.random.default_rng(5).normal(0, 45, 3200)
        raw = np.column_stack((puff, -puff)).astype('<i2').tobytes()
        for pos in range(0, len(raw), 197):
            m.push(raw[pos:pos+197])
        self.assertGreater(m.level, .35)
        self.assertGreater(m.meter, .10)
        self.assertEqual(m.pending, b'')
        self.assertEqual(m.frames, 120)

    def test_dc_and_clipping(self):
        m = Meter()
        m.push(np.full(m.RATE, -1234, '<i2').tobytes())
        self.assertEqual(m.level, 0)
        self.assertEqual(m.meter, 0)
        m.push(np.tile(np.array([32767, -32768], '<i2'), m.FRAME).tobytes())
        self.assertTrue(.8 < m.level <= 1.)
        self.assertTrue(.5 < m.meter <= 1.)


class Capture(unittest.TestCase):
    def setUp(self):
        self.inputs = self.enterContext(patch('microphone.sources', return_value=[PC, PAD]))
        self.popen = self.enterContext(patch('effects.subprocess.Popen'))
        self.enterContext(patch('effects.os.set_blocking'))
        self.proc = self.popen.return_value
        self.proc.poll.return_value = None
        self.mic = Mic()
        self.addCleanup(self.mic.stop)

    def test_opt_in_and_switch_live(self):
        m = self.mic
        m.refresh()
        self.assertTrue(m.controller)
        self.assertEqual(m.count, 2)
        m.cycle()
        self.assertFalse(m.controller)
        self.assertEqual(m.name, PC.name)
        self.popen.assert_not_called()
        m.start()
        self.assertEqual(m.status, 'starting')
        args = self.popen.call_args.args[0]
        self.assertEqual(args[args.index('--target')+1], PC.node)
        self.assertEqual(args[-1], '-')
        self.assertIn('--raw', args)
        self.assertTrue(json.loads(args[args.index('--properties')+1])['node.dont-fallback'])
        self.assertEqual(self.popen.call_args.kwargs['stdout'], subprocess.PIPE)
        other = Mock()
        other.poll.return_value = None
        self.popen.return_value = other
        m.cycle()
        self.proc.terminate.assert_called_once()
        self.proc.stdout.close.assert_called_once()
        self.assertIs(m.proc, other)
        self.assertTrue(m.controller)
        self.assertIn('--channels=2', self.popen.call_args.args[0])
        m.stop()
        other.terminate.assert_called_once()
        self.assertIsNone(m.proc)
        self.assertEqual((m.status, m.level, m.meter), ('off', 0., 0.))

    def test_bluetooth_and_missing_discovery_tool(self):
        self.mic.prefer_controller = False
        self.mic.start()
        self.assertEqual(self.mic.source, PC.node)
        self.mic.stop()
        self.inputs.return_value = None
        fallback = Mic()
        self.addCleanup(fallback.stop)
        fallback.start()
        self.assertNotIn('--target', self.popen.call_args.args[0])
        self.assertFalse(fallback.controller)

    def test_no_capture_if_only_monitors_available(self):
        self.inputs.return_value = []
        self.mic.start()
        self.assertTrue(self.mic.error)
        self.popen.assert_not_called()

    def check_inputs(self, inputs):
        # Run the metadata probe synchronously here to avoid thread races in tests.
        self.inputs.return_value = inputs
        self.mic._check_at = 0.
        with patch('effects.threading.Thread', side_effect=lambda target, daemon: Mock(start=target)):
            self.mic.update(.01)
            self.mic.update(.01)

    def test_silence_mute_and_recovery(self):
        self.inputs.return_value = [PC]
        m = self.mic
        m.start()
        self.proc.stdout.read.return_value = bytes(3200)
        for _ in range(10):
            m.update(.1)
        self.assertEqual(m.status, 'silent')
        self.assertTrue(m.message)
        self.assertFalse(m.error)
        muted = Source(PC.node, PC.name, muted=True)
        self.check_inputs([muted])
        self.assertEqual(m.status, 'muted')
        self.assertEqual(m.level, 0.)
        self.check_inputs([PC])
        self.proc.stdout.read.return_value = np.tile(np.array([30, -30], '<i2'), 800).tobytes()
        for _ in range(5):
            m.update(.1)
        self.assertEqual(m.level, 0.)
        self.proc.stdout.read.return_value = np.tile(np.array([256, -256], '<i2'), 320).tobytes()
        m.update(.04)
        self.assertEqual(m.status, 'active')
        self.assertEqual(m.message, '')
        self.assertGreater(m.level, .25)

    def test_lost_source_does_not_open_another(self):
        m = self.mic
        m.start()
        self.proc.stdout.read.return_value = bytes(12800)
        m.update(.2)
        self.check_inputs([PC])
        self.assertTrue(m.error)
        self.assertEqual(m.status, 'error')
        self.assertIsNone(m.proc)
        self.popen.assert_called_once()

    def test_missing_tool_dead_process_stall_and_io_error(self):
        m = self.mic
        self.popen.side_effect = FileNotFoundError
        m.start()
        self.assertTrue(m.error)
        self.assertIn('pw-record', m.message)
        self.popen.side_effect = None
        self.proc.poll.return_value = 1
        m.start()
        m.update(.01)
        self.assertIsNone(m.proc)
        self.assertTrue(m.error)
        self.proc.poll.return_value = None
        self.proc.stdout.read.return_value = None
        m.start()
        m.last -= 3
        m.update(.01)
        self.assertIsNone(m.proc)
        self.assertTrue(m.error)
        self.proc.stdout.read.side_effect = OSError()
        m.start()
        m.update(.01)
        self.assertIsNone(m.proc)
        self.assertTrue(m.error)


if __name__ == '__main__':
    unittest.main()
