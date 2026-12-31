"""The five instruments share a timeline, both on screen and on the gamepad."""
import math

from effects import Mic
from kinetics import Ink, Marbles, clamp, follow, smooth
from sense import Sample, Motion, CROSS, CIRCLE, TRIANGLE, SQUARE, OPTIONS, PAD, L1, R1, CREATE

NAMES = ('Вибрация', 'Адаптивные курки', 'Сенсорная панель', 'Датчики движения', 'Микрофон')
# Screen offsets, projection scale and camera tilt. Positive Y moves the pad up.
VIEWS = ((0, -57, 134, -.18), (0, -47, 139, .655), (0, -232, 183, -.045),
         (0, -72, 131, -.62), (0, -108, 174, -.86))
REST = (1., 0., 0., 0.)


class Demo:
    def __init__(self, stage=0):
        self.mic = Mic()
        self.motion = Motion()
        self.sample = Sample()
        self.stage = -1
        self.time = self.t = 0.
        self.mode = 0
        self.done = False
        self.outro = None
        self.orbit = [0., 0.]
        self.dragging = False
        self.pad_name = ''
        self.offline = 'Подключи DualSense по Bluetooth или USB'
        self.action_age = self.info_age = self.center_age = 10.
        self.help = False
        self.cinema = True
        self.hover = None
        self.inset = 0.
        self.prev_keys = None
        self.view = (0, -46, 92, .21)
        self.angles = (0, 0, 0)
        self.camera = self.view[:3]
        self.hold = [False, False]
        self.keys_pull = [0., 0.]
        self.pulls = (0., 0.)
        self.articulation = None
        self.attitude = REST
        self.mouse = None
        self.go(stage)

    @property
    def trails(self):
        return self.ink.lines

    @property
    def tips(self):
        return self.ink.tips

    def go(self, stage):
        self.mic.stop()
        self.from_view = (*self.camera, self.angles[0]-self.orbit[0])
        self.from_yaw = self.angles[1]-self.orbit[1]
        self.from_bank = self.angles[2]
        self.from_attitude = self.attitude
        if stage == 5:
            self.outro = 0.
            return
        if not 0 <= stage <= 4:
            self.done = True
            return
        self.outro = None
        self.previous = self.stage
        self.stage = stage
        self.t = 0.
        self.ink = Ink()
        self.mouse = None
        self.contact = {}
        self.airflow = 0.
        self.spin = self.rotor = self.impact = self.scratch = 0.
        self.pan = .5
        self.ignition = [None, None]
        self.thrust = [0., 0.]
        self.flash = [0., 0.]
        self.marble = Marbles()
        self.pulse = (0., 0.)
        self.rings = [0., 0., 0.]
        self.energy = [0., 0.]
        self.action_age = self.center_age = 10.
        self.output = (0., 0., 0., 0., 0., (0, 0))
        self._stroke_time = self.time
        self._first_enter = self.previous == -1
        if stage == 3:
            self.motion.recenter()
        if stage == 4:
            self.mic.prefer_controller = not self.pad_name.startswith('Bluetooth')
            self.mic.refresh()

    def action(self, key):
        if self.outro is not None:
            self.done = True
            return
        if key == 'back':
            self.go(self.stage-1)
        elif key == 'next':
            self.go(self.stage+1)
        elif key == 'quit':
            self.mic.stop()
            self.done = True
        elif key == 'audio':
            self.mode = (self.mode+1) % 4
            self.action_age = 0.
        elif key == 'source' and self.stage == 4:
            self.mic.cycle()
            self.spin = 0.
        elif key == 'help':
            self.help = not self.help
        elif key == 'style':
            self.cinema = not self.cinema
            self.hover = None
            self.info_age = 10.
        elif key == 'action':
            if self.stage == 4:
                if self.mic.proc:
                    self.mic.stop()
                else:
                    self.mic.start()
                self.spin = 0.
            elif self.stage == 2:
                self.ink.clear()
                self.scratch = 0.
            elif self.stage == 3:
                self.from_attitude = self.attitude
                self.motion.recenter()
                self.center_age = 0.
                self.marble = Marbles(False)
                self.rings = [.5, .5, .5]
            else:
                self.go(self.stage)

    def paint(self, fingers, dt):
        self._stroke_time = min(self.time+.042, max(self.time, self._stroke_time)+dt)
        energy, pan = self.ink.feed(fingers, self._stroke_time, dt)
        if energy:
            self.pan = pan
            self.scratch = clamp(self.scratch+energy)

    def pointer(self, pos):
        """A pointer contact is an alternative input, never a second hardware tap."""
        self.mouse = pos
        if self.stage == 2 and not self.sample.fingers:
            self.paint(((128, *pos),) if pos else (), .008)

    def feed(self, sample, dt):
        self.motion.step(sample, dt)
        self.sample = sample
        pressed = 0 if self.prev_keys is None else sample.buttons & ~self.prev_keys
        self.prev_keys = sample.buttons
        if pressed & OPTIONS:
            self.action('quit')
        elif pressed & CROSS:
            self.action('next')
        elif pressed & CIRCLE:
            self.action('back')
        elif pressed & TRIANGLE or (self.stage == 2 and pressed & PAD):
            self.action('action')
        elif pressed & SQUARE:
            self.action('audio')
        elif pressed & R1 and self.stage == 4:
            self.action('source')
        elif pressed & L1:
            self.action('help')
        elif pressed & CREATE:
            self.action('style')
        if self.outro is not None or self.done:
            return
        if self.stage == 2:
            if sample.fingers:
                self.mouse = None
            if not self.mouse:
                self.paint(sample.fingers, dt)
        if self.stage == 4:
            start = {n: self.contact.get(n, y) for n, x, y in sample.fingers}
            if any(start[n]-y > .50 for n, x, y in sample.fingers):
                self.action('next')
            self.contact = start

    def vibration(self, t):
        left = right = 0.
        hz, tone = 95., 840.
        for sec, pan in ((.53,.1), (.8,.9), (1.2,.05), (1.42,.95), (1.67,.24), (1.83,.76)):
            u = t-sec
            if 0 <= u < .22:
                a = math.exp(-u*16)
                left += a*(1-pan)
                right += a*pan
                tone, hz = 1260-300*pan-u*2100, 142-245*u
        if 2.15 < t < 4.2:
            u = (t-2.15)/2.05
            pan = .5-.5*math.cos(u*math.pi*3)
            a = math.sin(math.pi*u)**.5
            left, right = a*(1-pan), a*pan
            hz, tone = 75+115*u, 410+520*u
        if 4.27 < t < 4.9:
            u = (t-4.27)/.63
            left = right = .8*(1-u)**1.4
            hz, tone = 119-68*u, 230-120*u
        return max(left, self.pulls[0]*.78), max(right, self.pulls[1]*.78), hz, tone

    def engines(self, t, dt):
        modes = []
        for j, p in enumerate(self.pulls):
            if p < .21:
                self.ignition[j] = None
            elif self.ignition[j] is None and p > .42:
                self.ignition[j] = t
                self.flash[j] = 1.
            firing = self.ignition[j] is not None and t-self.ignition[j] < .84
            modes.append(2 if firing else 1)
            goal = clamp((p-.038)/.962)**.77
            self.thrust[j] = follow(self.thrust[j], goal, 22 if goal > self.thrust[j] else 11, dt)
            self.flash[j] *= math.exp(-dt*6.8)
        return tuple(modes)

    def tick(self, dt):
        dt = clamp(dt, .0001, .075)
        self.time += dt
        self.t += dt
        self.action_age += dt
        self.info_age += dt
        self.center_age += dt
        if self.outro is not None:
            self.outro += dt
            u = clamp(self.outro/1.26)
            x, y, k, tilt = self.from_view
            self.camera = (x, y+(y*-1.-12)*smooth(u*1.7), k+(111-k)*smooth(u))
            self.angles = tuple(v*(1-smooth(u*2)) for v in (tilt, self.from_yaw, self.from_bank))
            self.attitude = Motion.interpolate(self.from_attitude, REST, smooth(u*2))
            self.articulation = Motion.as_matrix(self.attitude)
            a = .44*max(0., 1.-u*2)
            self.output = (a, a, 68+110*u, 390+1520*u, a*.58, (0, 0))
            self.done = u >= 1
            return
        self.mic.update(dt)
        t, s = self.t, self.stage
        for i in range(2):
            self.keys_pull[i] = follow(self.keys_pull[i], float(self.hold[i]), 6 if self.hold[i] else 13, dt)
            if self.keys_pull[i] < .001:
                self.keys_pull[i] = 0.
        self.pulls = tuple(max(x, y) for x, y in zip(self.sample.pulls, self.keys_pull))
        self.ink.expire(self.time)
        self.scratch *= math.exp(-dt*13)
        left = right = volume = 0.
        hz, tone = 95., 840.
        triggers = (0, 0)
        bank = yaw = pitch = lift = 0.
        blend = smooth(t/(.8 if self._first_enter else .62))
        pose_blend = smooth(self.center_age/.28) if self.center_age < 1. else blend
        self.attitude = Motion.interpolate(self.from_attitude, self.motion.attitude if s == 3 else REST,
                                           pose_blend)
        self.articulation = Motion.as_matrix(self.attitude) if s == 3 or self.attitude != REST else None
        if s == 0:
            left, right, hz, tone = self.vibration(t-(.68 if self._first_enter else 0.))
            volume = max(left, right)*.52
            yaw = math.sin(self.time*.83)*.082
            bank = .025*(right-left)
        if s == 1:
            triggers = self.engines(t, dt)
            left, right = (p*(.52+.16*math.cos(t*66+4*j)) for j, p in enumerate(self.pulls))
            hz, tone = 57+54*max(self.pulls), 88+130*max(self.pulls)
            volume = .68*max(self.pulls)
            bank = (self.thrust[1]-self.thrust[0])*.204
            lift = sum(self.thrust)*11 + sum(self.flash)*4
            pitch = -.09*max(self.thrust)
        if s == 2:
            a = min(.64, self.scratch*.68+.042*len(self.tips))
            left, right = a*(1-self.pan), a*self.pan
            hz, tone, volume = 115+50*self.pan, 750+self.pan*1020+235*a, .57*a
        if s == 3:
            hit, pan = self.marble.step(dt, self.motion.roll, self.motion.pitch, self.motion.bump)
            hit = max(hit, clamp((self.motion.bump-.32)*1.5))
            self.impact *= math.exp(-dt*17)
            if hit > self.impact:
                self.impact, self.pan = hit, pan
            left, right = self.impact*(1-self.pan), self.impact*self.pan
            hz, tone, volume = 85+67*self.pan, 610+510*self.pan, .57*self.impact
            gx, gy, gz = self.sample.gyro
            for i, omega in enumerate((gx, -gz, gy)):
                self.rings[i] = max(self.rings[i]*math.exp(-dt*2.7), clamp((abs(omega)-.07)*.74))
        if s == 4:
            power = max(self.mic.level, self.pulls[1])
            self.spin = follow(self.spin, power, 14 if power > self.spin else 2.5, dt)
            self.airflow += dt*(.48+1.23*self.spin)
            self.rotor = (self.rotor + dt*self.spin*14.5) % math.tau
            left = right = self.spin*.20
            hz, tone = 58+self.spin*71, 100+self.spin*135
            volume = 0 if self.mic.proc else self.spin*.38
            lift = 16*self.spin
            pitch = .07*self.spin
        if .09 < t < .23 and s and not self.mic.proc:
            volume = max(volume, .15*(.23-t)/.14)
            tone = 920+(t-.09)*2300
        self.output = left, right, hz, tone, volume, triggers
        self.pulse = left, right
        self.energy = [max(p, e*math.exp(-dt*5.2)) for p, e in zip(self.pulse, self.energy)]
        self.view = tuple(a+(b-a)*blend for a, b in zip(self.from_view, VIEWS[s]))
        lift += math.sin(self.time*1.52)*(2.6 if s in (0, 1, 4) else 0.)
        jitter = math.sin(t*84)*max(left, right)*(1.8 if s == 0 else .7 if s == 1 else 0)
        x, y, k, tilt = self.view
        arc = math.sin(math.pi*blend)
        self.camera = (x+jitter, y+lift*blend-jitter+8*arc, k*(1-.055*arc))
        if not self.dragging:
            self.orbit = [v*math.exp(-dt*8) for v in self.orbit]
        self.angles = (tilt+pitch*blend+self.orbit[0],
                       self.from_yaw*(1-blend)+yaw*blend+self.orbit[1]+.085*arc,
                       self.from_bank*(1-blend)+bank*blend)
