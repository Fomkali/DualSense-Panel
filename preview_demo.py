"""Render an optional silent walkthrough. No audio devices or HID access.

Usage: python3 -B preview_demo.py --video
Requires Pillow and ffmpeg with libx264 for export, only ModernGL for the demo.
"""
import argparse
import math
from pathlib import Path
import subprocess

import moderngl as gl
import numpy as np
from PIL import Image

from demo import Demo
from kinetics import smooth
from microphone import Meter
from render import Scene, rotation
from sense import Sample
from ui import draw

FPS = 60
LENGTHS = (345, 315, 360, 360, 344, 76)
STILLS = {(0, 42): 'assembly', (0, 210): 'vibration', (1, 84): 'left',
          (1, 243): 'triggers', (2, 114): 'touch', (2, 286): 'fingers',
          (3, 104): 'motion', (4, 33): 'idle-mic', (4, 128): 'microphone',
          (5, 35): 'outro'}


def envelope(t, start, attack, hold, release):
    return smooth((t-start)/attack)*(1.-smooth((t-start-attack-hold)/release))


class VirtualInput:
    """Feed the regular level detector generated, opposite-polarity stereo PCM."""
    name, source, controller = 'Тестовый сигнал', 'test', False
    count, error, message = 1, False, ''

    def __init__(self):
        self.rng = np.random.default_rng(42)
        self.stop()

    def refresh(self):
        return True

    def stop(self):
        self.proc, self.status = None, 'off'
        self.level = self.meter = self.t = 0.

    def start(self):
        self.proc, self.status = True, 'active'
        self.signal = Meter(2)

    def update(self, dt):
        if not self.proc:
            return
        self.t += dt
        strength = sum(envelope(self.t, t, a, h, r)*peak for t, a, h, r, peak in (
            (.49, .26, .63, .27, 1700), (2.03, .15, .12, .16, 440), (2.81, .38, .56, .27, 3250)))
        v = (9.+strength)*self.rng.normal(size=round(self.signal.RATE*dt))
        self.signal.push(np.column_stack((v, -v)).astype('<i2').tobytes())
        self.level, self.meter = self.signal.level, self.signal.meter


def strokes(t):
    if .77 <= t < 1.32:
        u = (t-.77)/.55
        a = -1.32-math.tau*1.03*u
        return ((1, .273+.156*math.cos(a)+.008*math.sin(4*a), .477+.366*math.sin(a)),)
    for i, t0 in enumerate((1.41, 1.68)):
        u = (t-t0)/.22
        if 0 <= u < 1:
            return ((i+2, .584+.289*u, .126+.698*(u if i == 0 else 1.-u)),)
    for i in range(3):
        if 2.64+.179*i <= t < 2.69+.179*i:
            return ((i+7, .23+.27*i, .53),)
    if 3.78 <= t < 4.82:
        a = math.pi*(t-3.78)/1.04
        x = .309*math.sin(a)**3
        y = .426-.0256*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))
        return ((12, .5-x, y), (13, .5+x, y))
    return ()


def pose(t):
    a = max(0., t-.77)
    u = smooth(a/.94)
    # A model-space pitch, roll and a twist, without Euler angles in the input reader.
    return rotation(.42*math.sin(2.12*a)*u, .57*math.sin(2.57*a)*u,
                    .40*math.sin(1.59*a)*u).astype('f8')


def controller(stage, t, dt):
    if stage == 1:
        both = envelope(t, 3.33, .54, .71, .43)
        left = max(both, .92*envelope(t, .75, .44, .36, .44))
        right = max(both, envelope(t, 1.93, .38, .55, .38))
        return Sample(pulls=(left, right))
    if stage == 2:
        return Sample(fingers=strokes(t))
    if stage == 3:
        matrix = pose(t)
        delta = pose(t-dt).T @ matrix
        w = (delta-delta.T)/(.0000001+2*dt)
        gx, gy, gz = w[2, 1], w[0, 2], w[1, 0]
        ax, ay, az = matrix[2]
        return Sample(gyro=(gx, gz, -gy), accel=(ax, az, -ay))
    if stage == 4 and t > 5.18:
        return Sample(fingers=((14, .5, .92-.46*smooth((t-5.18)/.5)),))
    return Sample()


def frames(scene, target, out, video):
    d = Demo()
    d.mic = VirtualInput()
    d.offline, d.pad_name = '', 'Демонстрация'
    dt = 1./(4*FPS)
    for stage, count in enumerate(LENGTHS):
        if stage:
            d.go(stage)
        for k in range(count):
            if stage == 4 and k == 41:
                d.action('action')
            for j in range(4):
                t = (k*4+j)*dt
                d.feed(controller(stage, t, dt), dt)
                d.tick(dt)
            name = STILLS.get((stage, k))
            if not (video or name):
                continue
            draw(scene, target, d)
            pixels = target.read(components=3)
            if name:
                frame = Image.frombytes('RGB', target.size, pixels, 'raw', 'RGB', 0, -1)
                frame.save(out/f'preview-{name}.png', compress_level=3)
                assert scene.ctx.error == 'GL_NO_ERROR'
            if video:
                video.stdin.write(pixels)
        print(f'{stage+1}/{len(LENGTHS)}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', action='store_true')
    parser.add_argument('--width', type=int, default=1920, choices=(1280, 1600, 1920))
    parser.add_argument('--out', type=Path, default=Path('.'))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    ctx = gl.create_standalone_context(backend='egl')
    scene = Scene(ctx)
    size = args.width, args.width*9//16
    target = ctx.simple_framebuffer(size)
    if not args.video:
        frames(scene, target, args.out, None)
        return
    path = args.out/'DualSense-preview.mp4'
    temp = path.with_suffix('.partial.mp4')
    cmd = ['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
           '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-video_size', '%dx%d' % size,
           '-framerate', str(FPS), '-i', '-', '-vf', 'vflip,scale=out_color_matrix=bt709',
           '-an', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_trc', 'bt709',
           '-color_primaries', 'bt709', '-c:v', 'libx264', '-threads', '5', '-crf', '16',
           '-preset', 'veryfast', '-movflags', '+faststart', str(temp)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as video:
        frames(scene, target, args.out, video)
    if video.returncode:
        raise subprocess.CalledProcessError(video.returncode, cmd)
    temp.replace(path)


if __name__ == '__main__':
    main()
