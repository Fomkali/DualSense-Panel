"""Motion shared by the device, on-screen instruments and offscreen previews."""
import math
import random


def clamp(x, low=0., high=1.):
    return min(max(low, x), high)


def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)


def follow(value, goal, speed, dt):
    return goal + (value-goal)*math.exp(-speed*dt)


# The canvas is trapezoidal. Its coordinates are independent of screen resolution.
PAD_W, PAD_H = 768, 384
LIFE = 1.31


def pad_position(u, v):
    """Approximate the curved face of mesh 9, using its measured profile."""
    y = 1.63 - 1.08*v
    z = .821 - .206*(y-.806)**2 - .115*max(0., y-1.42)
    return ((u-.5)*2*(1.065-.226*v), y, z)


class Ink:
    """Track independent contact IDs, including taps and interleaved two-finger input."""
    def __init__(self):
        self.lines = []
        self.tips = {}
        self.sparks = []
        self._distance = {}
        self._active = {}
        self._seed = 0

    def clear(self):
        self.lines.clear()
        self.sparks.clear()
        self.tips.clear()
        self._distance.clear()
        self._active.clear()

    def expire(self, now):
        for points, duration in ((self.lines, LIFE), (self.sparks, .74)):
            n = 0
            while n < len(points) and now-points[n][0] > duration:
                n += 1
            if n:
                del points[:n]
            if len(points) > 1024:
                del points[:-1024]

    def _emit(self, t, x, y, dx, dy, count):
        for _ in range(count):
            self._seed = (1664525*self._seed + 1013904223) & 0xffffffff
            self.sparks.append((t, x, y, dx, dy, self._seed*.00000000023283064365))

    def feed(self, fingers, now, dt):
        new = {}
        energy, pan = 0., .5
        for n, u, v in fingers:
            # Keep the outermost points on the curved, chamfered corners.
            x, y = 26+716*clamp(u), 24+336*clamp(v)
            px, py = self.tips.get(n, (x, y))
            length = math.hypot(x-px, y-py)
            start = n not in self.tips or length > 230
            if start:
                px, py, length = x, y, 0.
                self._distance[n] = 0.
                self._emit(now, x, y, 0., 0., 9)
            elif length < 1.8:
                new[n] = (px, py)
                continue
            else:
                # A short low-pass response removes digitizer stair steps without
                # delaying fast swipes. The GPU joins subpixel capsules seamlessly.
                gain = 1-math.exp(-max(.001, dt)*(230+52*min(length, 18)))
                x, y = px+(x-px)*gain, py+(y-py)*gain
                length *= gain
            new[n] = (x, y)
            # A digitizer can send ~800 reports/s. Merge short, nearly collinear
            # runs independently per contact, leaving corners and dots intact.
            last = None if start else self._active.get(n)
            if last is not None and now-last[0] < .018:
                ax, ay = last[1:3]
                dx, dy = x-ax, y-ay
                deviation = abs((px-ax)*dy-(py-ay)*dx)
                forward = (px-ax)*(x-px)+(py-ay)*(y-py)
                if forward > 0 and deviation < .55*math.hypot(dx, dy):
                    last[3:5] = x, y
                else:
                    last = None
            else:
                last = None
            if last is None:
                line = [now, px, py, x, y, n]
                self.lines.append(line)
                self._active[n] = line
            self._distance[n] += length
            if self._distance[n] >= 7:
                count = min(12, int(self._distance[n]/7))
                self._distance[n] %= 7
                for j in range(count):
                    f = (j+.5)/count
                    self._emit(now, px+(x-px)*f, py+(y-py)*f,
                               (x-px)/length, (y-py)/length, 1)
            energy += .53 if start else min(.35, length*.012)
            pan = x/PAD_W
        # A long, still contact can outlive its original segment. Let the
        # bright spot cool from the moment of release instead of popping off.
        for n in self.tips.keys()-new.keys():
            px, py = self.tips[n]
            last = self._active.pop(n, None)
            self._distance.pop(n, None)
            if last is None or now-last[0] > .08:
                self.lines.append([now, px, py, px, py, n])
        self.tips = new
        return energy, pan


class Marbles:
    """A shallow tray of equal-mass beads. Integrate with bounded steps and drag."""
    radius = 15.

    def __init__(self, drop=True):
        rng = random.Random(64)
        self.items = [[78+(i%7)*58+rng.uniform(-6, 6), 48+(i//7)*50,
                       rng.uniform(-130, 130), rng.uniform(10, 90)] for i in range(28)]
        self.vertical = [[rng.uniform(.52, 1.48) if drop else 0., 0.]
                         for _ in self.items]
        self.time = 0.
        self.last_shake = 0.
        self.flash = [0.]*len(self.items)
        self.drop = drop

    def step(self, dt, roll, pitch, shake):
        speed, pan = 0., .5
        count = max(1, math.ceil(dt*120))
        radius = self.radius
        # A shake is a single impulse, not a new random force every render frame.
        kick = clamp(shake-self.last_shake-.10, 0., 1.)
        self.last_shake = shake
        for sub in range(count):
            h = dt/count
            self.time += h
            for i, b in enumerate(self.items):
                height = self.vertical[i]
                self.flash[i] *= math.exp(-8*h)
                if self.drop and self.time < (i%7)*.047 + (i//7)*.064:
                    continue
                if kick > .01 and sub == 0:
                    b[2] += math.sin(i*3.47)*kick*390
                    b[3] += math.cos(i*2.15)*kick*340
                    height[1] += 2.4*kick
                if height[0] or height[1]:
                    height[1] -= h*22
                    height[0] += height[1]*h
                    if height[0] < 0:
                        v = -height[1]
                        height[:] = [0., v*.32 if v > 1 else 0.]
                        if v*52 > speed:
                            speed, pan = v*52, b[0]/512
                        self.flash[i] = min(1., v*.14)
                # Constant gravity in world space, resolved in the moving tray.
                b[2] += h*(3200*math.sin(roll)-2.15*b[2])
                b[3] += h*(3200*math.sin(pitch)+48-2.15*b[3])
                for j, limit in enumerate((512, 256)):
                    b[j] += h*b[j+2]
                    if radius < b[j] < limit-radius:
                        continue
                    side = 1 if b[j] < radius else -1
                    b[j] = clamp(b[j], radius, limit-radius)
                    v = -b[j+2]*side
                    if v <= 0:
                        continue
                    if v > speed:
                        speed, pan = v, b[0]/512
                    self.flash[i] = max(self.flash[i], clamp(v/710))
                    b[j+2] = .57*side*v if v > 15 else 0.
                for j in range(i):
                    other = self.items[j]
                    dx, dy = b[0]-other[0], b[1]-other[1]
                    ds = dx*dx+dy*dy
                    if ds >= 4*radius*radius or abs(height[0]-self.vertical[j][0]) > .1:
                        continue
                    dist = math.sqrt(ds) or .001
                    dx, dy = (dx/dist, dy/dist) if ds else (1., 0.)
                    impulse = min(0., (b[2]-other[2])*dx+(b[3]-other[3])*dy)*.825
                    if -impulse*.65 > speed:
                        speed, pan = -impulse*.65, b[0]/512
                    for a, sign in ((b, 1), (other, -1)):
                        a[0] += sign*dx*(radius-dist*.5)
                        a[1] += sign*dy*(radius-dist*.5)
                        a[2] -= sign*dx*impulse
                        a[3] -= sign*dy*impulse
            # A contact resolved against another bead can cross a wall slightly.
            for b in self.items:
                b[0] = clamp(b[0], radius, 512-radius)
                b[1] = clamp(b[1], radius, 256-radius)
        return clamp((speed-78)/590), pan
