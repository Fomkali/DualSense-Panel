"""Simulated reports, no actual hardware writes or mic access."""
import struct
import unittest
from unittest.mock import patch
import zlib

import numpy as np

from demo import Demo
from effects import Encoder, Mic
from sense import Sample, decode, control, stream, state, trigger, CROSS, CIRCLE, TRIANGLE, SQUARE


def report(bt=True):
    data = bytearray(63)
    data[:6] = bytes([122,125,133,132,0,255])
    data[7] = CROSS | 8
    struct.pack_into('<hhhhhh',data,15,-512,1024,0,0,8192,-300)
    for i,(tag,x,y) in enumerate(((3,1919,1079),(4,360,540))):
        data[32+i*4:36+i*4] = bytes([tag,x & 255,(x >> 8) | (y & 15)<<4,y >> 4])
    if not bt:
        return bytes([1])+data
    raw = bytes([0x31,0xb1])+data+bytes(9)
    return raw + struct.pack('<I', zlib.crc32(b'\xa1'+raw))


class Protocol(unittest.TestCase):
    def test_input(self):
        sample = decode(report())
        self.assertEqual(sample,decode(report(False)))
        self.assertEqual(sample.buttons,CROSS)
        np.testing.assert_allclose(sample.gyro, np.radians((-32.,64.,0.)))
        self.assertEqual(sample.accel[1],1.)
        self.assertEqual(sample.fingers[0],(3,1.,1.))
        self.assertAlmostEqual(sample.fingers[1][1],360/1919)
        self.assertEqual(sample.pulls,(0,1))
        self.assertIsNone(decode(report()[:-1]+bytes([report()[-1]^3])))
        self.assertIsNone(decode(bytes(15)))

    def test_output(self):
        common=state((1,2))
        self.assertEqual(len(common),47)
        self.assertEqual(common[10:21],trigger(2))
        self.assertEqual(common[21:32],trigger(1))
        self.assertEqual(common[19],28)
        self.assertEqual(state()[10],5)
        self.assertEqual(state()[21],5)
        self.assertEqual(len(control(common,1,False)),63)
        for packet,n in ((control(common,35,True),78), (stream(35,0,bytes(64)),142),
                         (stream(35,0,bytes(64),bytes(200),common),398)):
            self.assertEqual(len(packet),n)
            self.assertEqual(packet[1],0x30)
            self.assertEqual(zlib.crc32(b'\xa2'+packet[:-4]),
                             int.from_bytes(packet[-4:],'little'))
            if n>78:
                self.assertEqual(packet[4]&1,0)  # No BT microphone.
        self.assertFalse(state(speaker=True)[0]&64)

    def test_audio(self):
        codec=Encoder()
        try:
            self.assertEqual(len(codec.encode(np.zeros(480,'i2'))),200)
        finally:
            codec.close()


class Interaction(unittest.TestCase):
    def test_stages(self):
        d=Demo()
        def step(s):
            d.feed(s,.01)
            d.tick(.01)
        step(Sample())
        step(Sample(buttons=CROSS))
        step(Sample(buttons=CROSS))
        self.assertEqual(d.stage,1)
        step(Sample(pulls=(.81,0)))
        self.assertEqual(d.output[-1],(2,1))
        for _ in range(90): step(Sample(pulls=(.81,0)))
        self.assertEqual(d.output[-1],(1,1))
        step(decode(report()))
        self.assertEqual(d.stage,2)
        self.assertEqual(d.output[-1],(0,0))
        self.assertEqual(len(d.tips),2)
        self.assertGreater(max(d.pulse),0.)
        step(Sample(buttons=SQUARE))
        self.assertEqual(d.mode,1)
        self.assertTrue(d.trails)
        for _ in range(140): step(Sample())
        self.assertFalse(d.trails)
        d.go(3)
        for _ in range(150): step(Sample(accel=(-.5,.87,0)))
        self.assertLess(d.articulation[2][0],-.2)
        self.assertGreater(sum(b[0] for b in d.marble.items)/28,300)
        step(Sample(buttons=CROSS))
        self.assertEqual(d.stage,4)
        self.assertIsNone(d.mic.proc)
        step(Sample(fingers=((1,.5,.95),)))
        step(Sample(fingers=((1,.5,.11),)))
        self.assertIsNotNone(d.outro)
        for _ in range(130): step(Sample())
        self.assertTrue(d.done)

    @patch('microphone.sources', return_value=None)
    @patch('effects.subprocess.Popen')
    def test_microphone(self,popen,target):
        d=Demo(4)
        d.tick(.02)
        popen.assert_not_called()
        p=popen.return_value
        p.poll.return_value=None
        p.stdout.read.return_value=np.tile(np.array([3200,-3200],'<i2'),128).tobytes()
        d.feed(Sample(),.01)
        with patch('effects.os.set_blocking'):
            d.feed(Sample(buttons=TRIANGLE),.01)
        d.tick(.025)
        self.assertGreater(d.spin,.1)
        d.feed(Sample(buttons=CIRCLE),.01)
        self.assertIsNone(d.mic.proc)
        p.terminate.assert_called_once()

    def test_scene(self):
        import moderngl as gl
        from render import Scene
        from ui import draw
        ctx=gl.create_standalone_context(backend='egl')
        scene=Scene(ctx)
        f=ctx.simple_framebuffer((960,540))
        d=Demo()
        frames=set()
        for i in range(5):
            d.go(i)
            for _ in range(40):
                d.tick(.025)
            draw(scene,f,d)
            buf=f.read()
            self.assertGreater(np.frombuffer(buf,np.uint8).std(),30)
            frames.add(zlib.crc32(buf))
            self.assertEqual(ctx.error,'GL_NO_ERROR')
        self.assertEqual(len(frames),5)


if __name__=='__main__':
    unittest.main()
