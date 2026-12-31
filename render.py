"""One OpenGL renderer for the GTK window, previews and hardware-free tests."""
import math

import cairo
import moderngl as gl
import numpy as np

import geometry
from kinetics import PAD_H, PAD_W, clamp, pad_position, smooth
from model import read_mesh, HERE

FULL = """#version 330
out vec2 uv;
void main(){
    vec2 p=vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv=p;
    gl_Position=vec4(2.*p-1.,0.,1.);
}"""


def rotation(x, y, z):
    a, b, d = map(math.sin, (x, y, z))
    A, B, D = map(math.cos, (x, y, z))
    return np.array([[D, -d, 0], [d, D, 0], [0, 0, 1]], 'f4') @ np.array(
        [[B, 0, b], [0, 1, 0], [-b, 0, B]], 'f4') @ np.array([[1, 0, 0], [0, A, -a], [0, a, A]], 'f4')


def orientation(d):
    m = rotation(*d.angles)
    return m if d.articulation is None else m @ np.asarray(d.articulation, 'f4')


def framing(width, height):
    """Keep 3D proportions on 16:9 and 16:10 panels. Reserve room for the UI."""
    scale = min(width/1100, height/720) or 1.
    return scale, max(0., 640.-width/(2*scale))


def hit_pad(d, x, y):
    """Intersect the perspective ray of a pointer with the curved touch surface."""
    ox, oy, scale = d.camera
    qx, qy = (x-640-ox)/scale, (360-y-oy)/scale
    inverse = orientation(d).T
    vec = inverse @ np.array((-qx/14, -qy/14, 1))
    if vec[2] < .28:
        return None
    point = inverse @ np.array((qx, qy, 0))
    h = .788
    for _ in range(5):
        px, py, pz = point+vec*((h-point[2])/vec[2])
        v = (1.63-py)/1.08
        h = pad_position(0., v)[2]
    if not -.01 <= v <= 1.01:
        return None
    u = .5+px/(2*(1.065-.226*v))
    if not 0 <= u <= 1:
        return None
    return clamp((u*PAD_W-26)/716), clamp((v*PAD_H-24)/336)


def uniforms(program, **values):
    for k, v in values.items():
        program[k].value = v


def texture(ctx, size, channels=4):
    tex = ctx.texture(size, channels)
    tex.repeat_x = tex.repeat_y = False
    return tex


def shader(name):
    return (HERE/'shaders'/name).read_text()


class Overlay:
    """Upload only changed UI, oversampling letters independently of scene resolution."""
    def __init__(self, ctx):
        self.image = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1920, 1080)
        self.tex = texture(ctx, (1920, 1080))
        self.tex.swizzle = 'BGRA'
        self.key = None
        self.meter_opacity = 0.

    def begin(self):
        c = cairo.Context(self.image)
        c.scale(1.5, 1.5)
        c.set_operator(cairo.OPERATOR_CLEAR)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        return c

    def upload(self):
        self.image.flush()
        self.tex.write(self.image.get_data())


class Scene:
    def __init__(self, ctx):
        self.ctx = ctx
        self.targets = []
        self.hud = Overlay(ctx)

        def program(name):
            return ctx.program(vertex_shader=shader(name+'.vert'), fragment_shader=shader(name+'.frag'))

        def fullscreen(name):
            return ctx.vertex_array(ctx.program(vertex_shader=FULL, fragment_shader=shader(name+'.frag')), [])

        self.bg, self.bloom, self.resolve = map(fullscreen, ('background', 'bloom', 'resolve'))
        uniforms(self.resolve.program, source=0, glow=1, atmosphere=2, hud=3)
        v, ind = read_mesh()
        self.shell = geometry.silhouette(v)
        ao = np.fromfile(HERE/'occlusion.bin', 'u1').astype('f4')/255
        data = np.column_stack((v, ao))
        model = ctx.program(vertex_shader=(HERE/'controller.vert').read_text(),
                            fragment_shader=(HERE/'controller.frag').read_text())
        self.model = ctx.vertex_array(model, [(ctx.buffer(data), '3f 3f 1f 1f',
                                      'position', 'normal', 'part', 'ao')], ctx.buffer(ind))

        self.pad = ctx.framebuffer(texture(ctx, (PAD_W, PAD_H), 1))
        self.segments = ctx.buffer(reserve=1030*20, dynamic=True)
        self.ink = ctx.vertex_array(program('ink'), [(self.segments, '4f 1f /i', 'ends', 'age')])
        self.noise = ctx.texture((256, 256), 1, np.random.default_rng(42).integers(
            0, 256, (256, 256), dtype='u1'))
        self.engines = ctx.vertex_array(program('engine'), [])
        self.rings = ctx.vertex_array(program('rings'), [])
        turbine, idx = geometry.turbine()
        self.fan = ctx.vertex_array(program('turbine'), [(ctx.buffer(turbine), '3f 3f 3f',
                                    'vertex', 'normal', 'attributes')], ctx.buffer(idx))
        sphere, idx = geometry.sphere()
        self.centers = ctx.buffer(reserve=32*20, dynamic=True)
        self.beads = ctx.vertex_array(program('bead'), [(ctx.buffer(sphere), '3f', 'sphere'),
                                      (self.centers, '3f 2f /i', 'center', 'charge')], ctx.buffer(idx))
        particles = program('particle')
        cloud = geometry.surface_particles(v, ind)
        self.cloud_size = len(cloud)
        self.flashes = ctx.buffer(reserve=1030*28, dynamic=True)
        self.spark = ctx.vertex_array(particles, [(self.flashes, '4f 3f /i', 'start', 'delta')])
        self.cloud = ctx.vertex_array(particles, [(ctx.buffer(cloud), '4f 3f /i', 'start', 'delta')])
        self.flashes.clear()

    def resize(self, target):
        width, height = target.size
        s = min(1.5, width/1280, height/720)
        size = (max(1, round(1280*s)), max(1, round(720*s)))
        if self.targets and self.targets[0].size == size:
            return
        for fbo in self.targets:
            for part in (*fbo.color_attachments, fbo.depth_attachment):
                if part:
                    part.release()
            fbo.release()
        ctx = self.ctx
        samples = min(4, ctx.max_samples)
        self.targets = [
            ctx.framebuffer(ctx.renderbuffer(size, samples=samples),
                            ctx.depth_renderbuffer(size, samples=samples)),
            ctx.framebuffer(texture(ctx, size))]
        for w, h in ((426, 240), (128, 72)):
            self.targets.extend(ctx.framebuffer(texture(ctx, (w, h))) for _ in range(2))

    def paint(self, d):
        """Draw the luminous trails and the marbles' contact shadows into the same mask."""
        ctx = self.ctx
        self.pad.use()
        self.pad.clear()
        if d.stage == 2:
            lines = [(a, b, x, y, d.time-t) for t, a, b, x, y, _ in d.trails[-1024:]]
            lines += [(x, y, x, y, 0.) for x, y in d.tips.values()]
        else:
            lines = [(x*1.5, y*1.5+5, x*1.5, y*1.5+5, 0.)
                     for (x, y, _, _), (height, _) in zip(d.marble.items, d.marble.vertical)
                     if height < .15]
        if lines:
            uniforms(self.ink.program, cinema=float(d.cinema))
            self.segments.write(np.asarray(lines, 'f4'))
            ctx.enable_only(gl.BLEND)
            ctx.blend_equation = gl.MAX
            self.ink.render(gl.TRIANGLE_STRIP, vertices=4, instances=len(lines))
            ctx.blend_equation = gl.FUNC_ADD

    def draw(self, target, d):
        self.resize(target)
        frame = self.targets[0]
        ctx = self.ctx
        ctx.enable_only(0)
        ctx.blend_func = gl.ONE, gl.ONE
        if d.stage in (2, 3):
            self.paint(d)
        frame.use()
        ctx.enable_only(0)
        frame.clear()
        uniforms(self.bg.program, time=d.time, energy=tuple(d.energy), cinema=float(d.cinema))
        self.bg.render(vertices=3)

        def align(obj, **params):
            obj.program['rotation'].write(matrix)
            uniforms(obj.program, camera=camera, **params)

        transform = orientation(d)
        camera = d.camera
        if d.stage == 3 or (d.previous == 3 and d.t < .62):
            weight = smooth(d.t/.62)
            camera = geometry.frame_motion(self.shell, transform, camera,
                                           weight if d.stage == 3 else 1.-weight)
        matrix = transform.T.tobytes()
        enter = smooth((d.t-.12)/.51)
        material = 1.
        if d._first_enter:
            material = smooth(d.t/(1.46 if d.stage == 0 else .7))
        if d.outro is not None:
            material = 1.-smooth((d.outro-.05)/.91)
            enter = 1.-smooth(d.outro/.36)
        ctx.enable_only(gl.DEPTH_TEST)
        align(self.model, time=d.time, material=material, surfaceMix=enter, stage=d.stage, cinema=float(d.cinema),
              pulse=d.pulse, thrust=tuple(d.thrust), spin=d.spin, pulls=d.pulls,
              buttons=d.sample.buttons, hat=d.sample.hat, sticks=tuple((s-128)/128 for s in d.sample.sticks))
        self.pad.color_attachments[0].use(0)
        self.model.render()
        if d.stage == 4 and enter > .002:
            align(self.fan, rotor=d.rotor, openAmount=enter, spin=d.spin, level=d.mic.meter)
            self.fan.render()
        if d.stage == 3 and enter > .015:
            points = []
            for (x, y, _, _), (h, _), flash in zip(d.marble.items, d.marble.vertical, d.marble.flash):
                px, py, pz = pad_position(x/512, y/256)
                points.append((px, py, pz+.062+h, flash, h))
            self.centers.write(np.asarray(points, 'f4'))
            align(self.beads)
            self.beads.render(instances=len(points))
        frame.depth_mask = False
        ctx.enable_only(gl.BLEND | gl.DEPTH_TEST)
        try:
            self.effects(d, align, material, enter)
        finally:
            frame.depth_mask = True
        self.finish(target, d)

    def effects(self, d, align, material, enter):
        thrust, ignition = tuple(d.thrust), tuple(d.flash)
        align(self.spark, time=d.time, age=d.airflow, pulse=tuple(d.energy), cinema=float(d.cinema),
              material=material, spin=d.spin, thrust=thrust, ignition=ignition)

        def particles(kind, count, array=None):
            if count:
                self.spark.program['kind'].value = kind
                (array or self.spark).render(gl.TRIANGLE_STRIP, vertices=4, instances=count)

        particles(7, 136)
        if material < 1:
            particles(3, self.cloud_size, self.cloud)
        if d.outro is not None:
            return

        if d.stage == 0:
            particles(5, 245)
        if d.stage == 1 and max(thrust) > .003:
            self.noise.use(0)
            align(self.engines, time=d.time, thrust=thrust, ignition=ignition)
            self.engines.render(gl.TRIANGLE_STRIP, vertices=4, instances=2)
            particles(0, 620)
        if d.stage == 2:
            points = [(*pad_position(x/PAD_W, y/PAD_H), seed, max(0., d.time-born), dx, dy)
                      for born, x, y, dx, dy, seed in d.ink.sparks[-1024:]]
            if points:
                self.flashes.write(np.asarray(points, 'f4'))
                particles(1, len(points))
            if d.tips:
                self.flashes.write(np.asarray([(*pad_position(x/PAD_W, y/PAD_H), 0., 0., 0., 0.)
                                                for x, y in d.tips.values()], 'f4'))
                particles(6, len(d.tips))
        if d.stage == 4 and d.spin > .002:
            particles(2, 620)
            particles(4, 400)
        if d.stage in (0, 3, 4) and enter > .05:
            kind, n = {0: (0, 8), 3: (1, 6), 4: (2, 4)}[d.stage]
            intro = enter*(1.-smooth((d.t-1.10)/1.50))
            align(self.rings, time=d.time, pulse=tuple(d.energy), kind=kind, intro=intro,
                  spin=d.spin, rotor=d.rotor, airflow=d.airflow, velocity=tuple(d.rings))
            self.rings.render(gl.TRIANGLE_STRIP, vertices=306, instances=n)

    def finish(self, target, d):
        ctx = self.ctx
        frame, flat, near, work, far, small = self.targets
        ctx.enable_only(0)
        ctx.copy_framebuffer(flat, frame)

        def blur(src, dst, x, y, extract=0):
            dst.use()
            uniforms(self.bloom.program, stepSize=(x/src.width, y/src.height), extract=extract)
            src.color_attachments[0].use(0)
            self.bloom.render(vertices=3)

        blur(flat, near, .8, .8, 1)
        blur(near, work, 1., 0.)
        blur(work, near, 0., 1.)
        blur(near, small, 2.8, 0.)
        blur(small, far, 0., 1.15)
        blur(far, small, 1.15, 0.)
        target.use()
        ctx.enable_only(0)
        target.clear(.011, .026, .084, 1)
        w, h = target.size
        s, _ = framing(w, h)
        ctx.viewport = round((w-1280*s)/2), round((h-720*s)/2), round(1280*s), round(720*s)
        flat.color_attachments[0].use(0)
        near.color_attachments[0].use(1)
        small.color_attachments[0].use(2)
        self.hud.tex.use(3)
        uniforms(self.resolve.program, fade=smooth(((d.outro or 0.)-.77)/.48),
                 meter=(self.hud.meter_opacity, d.mic.meter))
        self.resolve.render(vertices=3)
