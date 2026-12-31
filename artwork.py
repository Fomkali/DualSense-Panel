"""High-resolution, application-local typography and controller hints."""
import ctypes
from functools import lru_cache
import math
import os

import cairo
import numpy as np

import lettering
from model import HERE

WHITE = 'f7fbff'
ICE = 'c0d8ff'
BLUE = '79dbff'
GOLD = 'ffbf65'


@lru_cache(1)
def typesetter():
    """Register Roboto only for this process, without changing system fonts."""
    fc = ctypes.CDLL('libfontconfig.so.1')
    register = fc.FcConfigAppFontAddFile
    register.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    register.restype = ctypes.c_int
    return 'Roboto' if register(None, os.fsencode(HERE/'Roboto.ttf')) else 'Sans'


@lru_cache(12)
def settings(weight):
    opt = cairo.FontOptions()
    opt.set_hint_style(cairo.HINT_STYLE_NONE)
    opt.set_hint_metrics(cairo.HINT_METRICS_OFF)
    opt.set_antialias(cairo.ANTIALIAS_GRAY)
    opt.set_variations(f'wght={weight}')
    return opt


@lru_cache(128)
def rgb(value):
    return tuple(int(value[i:i+2], 16)/255 for i in (0, 2, 4))


def ink(c, color, a=1):
    c.set_source_rgba(*rgb(color), min(1., max(0., a)))


def text(c, x, y, label, size=18, col=WHITE, align='center', a=1, weight=400, spacing=0, limit=0):
    c.set_font_options(settings(weight))
    c.select_font_face(typesetter())
    c.set_font_size(size)
    w = c.text_extents(label).x_advance+spacing*(len(label)-1)
    if limit and w > limit:
        prefix = label
        while prefix and w > limit:
            prefix = prefix[:-1]
            label = prefix+'…'
            w = c.text_extents(label).x_advance+spacing*len(prefix)
    x -= w*{'left': 0, 'center': .5, 'right': 1}[align]
    ink(c, col, a)
    baseline = y+size*.341
    if spacing:
        glyphs = c.get_scaled_font().text_to_glyphs(x, baseline, label, False)
        c.show_glyphs([(g.index, g.x+spacing*i, g.y) for i, g in enumerate(glyphs)])
    else:
        c.move_to(x, baseline)
        c.show_text(label)
    return w


def paint(c, color, alpha=1, width=0):
    ink(c, color, alpha)
    if width:
        c.set_line_width(width)
        c.stroke()
    else:
        c.fill()


def dot(c, x, y, r, color, a=1, w=0):
    c.new_sub_path()
    c.arc(x, y, r, 0, math.tau)
    paint(c, color, a, w)


def haze(c, x, y, rx, ry, col, a=1):
    c.save()
    c.translate(x, y)
    c.scale(rx, ry)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    for p, opacity in ((0, a), (.47, .33*a), (1, 0)):
        g.add_color_stop_rgba(p, *rgb(col), opacity)
    c.set_source(g)
    c.rectangle(-1, -1, 2, 2)
    c.fill()
    c.restore()


def box(c, x, y, w, h, r, color, a=1, stroke=0):
    r = min(w/2, h/2, r)
    c.new_sub_path()
    for i, (dx, dy) in enumerate(((w-r, r), (w-r, h-r), (r, h-r), (r, r))):
        c.arc(x+dx, y+dy, r, (i-1)*math.pi/2, i*math.pi/2)
    c.close_path()
    paint(c, color, a, stroke)


def line(c, p, q, color, w=1, a=1):
    c.move_to(*p)
    c.line_to(*q)
    paint(c, color, a, w)


def glyph(c, k, x, y, r, col, w=2, a=1):
    if k == 0:
        c.move_to(x, y-r)
        c.line_to(x+.94*r, y+.7*r)
        c.line_to(x-.94*r, y+.7*r)
        c.close_path()
        paint(c, col, a, w)
    elif k == 1:
        dot(c, x, y, r*.92, col, a, w)
    elif k == 2:
        for i in (-1, 1):
            line(c, (x-r*.74, y-i*r*.74), (x+r*.74, y+i*r*.74), col, w, a)
    elif k == 3:
        box(c, x-r*.8, y-r*.8, r*1.6, r*1.6, r*.08, col, a, w)


def _soften(mask, radius):
    """Three small separable box passes approximate a diffuse optical glow."""
    for _ in range(3):
        for axis in (0, 1):
            pad = [(0, 0), (0, 0)]
            pad[axis] = (radius+1, radius)
            column = np.pad(mask, pad).cumsum(axis=axis)
            head = [slice(None), slice(None)]
            tail = head.copy()
            head[axis] = slice(2*radius+1, None)
            tail[axis] = slice(None, -2*radius-1)
            mask = (column[tuple(head)]-column[tuple(tail)])/(2*radius+1)
    return mask


@lru_cache(5)
def _title_image(label):
    """Build the face and halo from a single glyph mask at HUD resolution."""
    w, h = 924, 144
    mask = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    c = cairo.Context(mask)
    c.translate(w*.5, h*.5)
    cap_height = 34.35*1.5
    c.scale(cap_height/100., cap_height/100.)
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    lettering.trace(c, label)
    x0, y0, x1, y1 = c.path_extents()
    shape = c.copy_path()
    c.new_path()
    c.translate(-(x0+x1)*.5, -(y0+y1)*.5)
    c.append_path(shape)
    c.set_source_rgba(1., 1., 1., 1.)
    c.fill()
    mask.flush()
    field = np.frombuffer(mask.get_data(), 'u1').reshape(h, w).astype('f4')
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(image)
    for radius, color, strength in ((13, '495bf9', .34), (4, '90afff', .38)):
        blurred = _soften(field, radius).clip(0, 255).astype('u1')
        halo = cairo.ImageSurface.create_for_data(blurred, cairo.FORMAT_A8, w, h)
        ink(c, color, strength)
        c.mask_surface(halo)
    face = cairo.LinearGradient(0, (h-cap_height)/2, 0, (h+cap_height)/2)
    for p, col in ((0., 'c9dcff'), (.33, 'bfd1ff'), (.65, 'baccff'), (1., 'afc5ff')):
        face.add_color_stop_rgb(p, *rgb(col))
    c.set_source(face)
    c.mask_surface(mask)
    return image


def lit_title(c, y, label, opacity):
    image = _title_image(label)
    c.save()
    c.scale(1/1.5, 1/1.5)
    c.set_source_surface(image, 960-image.get_width()/2, round(1.5*y)-image.get_height()/2)
    c.paint_with_alpha(opacity)
    c.restore()
