"""Kinetic type in Blender: flat emission shapes and per-letter text objects in EEVEE, keyed four times a frame for true motion blur."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np

s = fresh()
s.render.engine = "BLENDER_EEVEE"
s.eevee.taa_render_samples = 64
s.render.use_motion_blur = True
s.render.motion_blur_shutter = 0.5
s.render.motion_blur_position = "CENTER"
s.eevee.motion_blur_steps = 8
s.view_settings.view_transform = "Standard"
s.render.filter_size = 1.2
cam = camera(s)
cam.data.type = "ORTHO"
cam.data.sensor_fit = "HORIZONTAL"
cam.data.ortho_scale = 960
cam.location = (0, 0, 500)
cam.data.clip_end = 2000
# Easing
sat = lambda x: min(max(x, 0.0), 1.0)
go01 = lambda t, a, d: sat((t - a) / d)
out3 = lambda u: 1 - (1 - u) ** 3
out5 = lambda u: 1 - (1 - u) ** 5
pop = lambda u: 1 + 2.9 * (u - 1) ** 3 + 1.9 * (u - 1) ** 2
whip = lambda u: 4 * u**3 if u < 0.5 else 1 - 4 * (1 - u) ** 3
hump = lambda t, a, d: math.sin(math.pi * go01(t, a, d))
lin = lambda c: tuple(
    (v / 255 / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4) for v in c
)
# Flat colours
INK, CORAL, EMBER, COBALT, AZURE, SUN, PAPER = (
    (17, 18, 28),
    (255, 112, 84),
    (222, 84, 60),
    (44, 70, 232),
    (70, 100, 250),
    (255, 200, 56),
    (252, 244, 226),
)
mats = {}


def flat(c):
    if c not in mats:
        m = bpy.data.materials.new(str(c))
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        o = t.nodes.new("ShaderNodeOutputMaterial")
        e = t.nodes.new("ShaderNodeEmission")
        e.inputs[0].default_value = (*lin(c), 1)
        t.links.new(e.outputs[0], o.inputs[0])
        mats[c] = m
    return mats[c]


A = 0.0
items = []


# Every shape or letter is one object with a function of time
def put(data, color, fn):
    """fn(t) -> x, y, sx, sy, turn in the 960 x 540 point frame, y down."""
    global A
    A += 0.05
    o = bpy.data.objects.new("o", data)
    s.collection.objects.link(o)
    o.data.materials.append(flat(color))
    o.location.z = A
    items.append((o, fn))


def poly(n, r=1.0):
    m = bpy.data.meshes.new("p")
    h = math.pi / 4 if n == 4 else 0
    k = math.sqrt(2) if n == 4 else 1
    m.from_pydata(
        [
            (r * k * math.cos(h + i / n * 2 * math.pi), r * k * math.sin(h + i / n * 2 * math.pi), 0)
            for i in range(n)
        ],
        [],
        [tuple(range(n))],
    )
    return m


def rect(c, fn):
    put(poly(4), c, lambda t: (lambda x, y, w, h: (x + w / 2, y + h / 2, w / 2, h / 2, 0))(*fn(t)))


def disc(c, fn):
    put(poly(128), c, lambda t: (lambda x, y, r: (x, y, r, r, 0))(*fn(t)))


font = bpy.data.fonts.load("C:/Windows/Fonts/seguibl.ttf")


def glyph(txt, align="CENTER"):
    c = bpy.data.curves.new("g", "FONT")
    c.body = txt
    c.font = font
    c.align_x = align
    c.resolution_u = 8
    return c


def size_of(txt):
    o = bpy.data.objects.new("m", glyph(txt, "LEFT"))
    s.collection.objects.link(o)
    bpy.context.view_layer.update()
    d = o.dimensions.copy()
    bpy.data.objects.remove(o)
    return d


CAP = 0.7
UNIT = CAP / size_of("E").y
HH = size_of("HH").x


def word(txt, size, base, color, fn, shift=0.0):
    """One object per letter; fn(i, t) -> dx, dy, sx, sy, turn about the baseline middle."""
    adv = [(size_of(f"H{c}H").x - HH) * UNIT * size for c in txt]
    w = sum(adv) - 0.02 * size * (len(txt) - 1)
    x = 480 - w / 2 + shift
    for i, c in enumerate(txt):
        mid = x + adv[i] / 2
        k = UNIT * size
        x += adv[i] - 0.02 * size
        put(
            glyph(c),
            color,
            lambda t, i=i, mid=mid, k=k: (lambda dx, dy, sx, sy, r: (mid + dx, base + dy, k * sx, k * sy, r))(
                *fn(i, t)
            ),
        )
    return w


# THREE
rect(INK, lambda t: (-10, -10, 980, 560))
for i, c in enumerate((SUN, CORAL, AZURE)):
    disc(
        c,
        lambda t, i=i: (
            480 + (i - 1) * 70,
            118,
            17 * pop(go01(t, 0.28 + 0.1 * i, 0.2)) if t > 0.28 + 0.1 * i else 0,
        ),
    )
word(
    "THREE",
    210,
    375,
    PAPER,
    lambda i, t: (
        lambda u: (
            0,
            (1 - out5(u)) * 330 - 18 * hump(t, 0.50 + 0.03 * i, 0.2),
            1,
            1 + 0.35 * math.sin(math.pi * u) * (1 - u),
            0,
        )
    )(go01(t, 0.02 + 0.045 * i, 0.30)),
)
# SECONDS
disc(CORAL, lambda t: (480, 270, 580 * whip(go01(t, 0.72, 0.26))))


def sec(i, t):
    u = go01(t, 0.86 + 0.025 * i, 0.2)
    p = pop(u) if u > 0 else 0
    return 0, (-CAP * 172 * (1 - p) if i % 2 else 0), 1 if u > 0 else 0, p, 0


word("SECONDS", 172, 330, INK, sec)
rect(EMBER, lambda t: (480 - 330 * out3(go01(t, 0.92, 0.2)), 380, 660 * out3(go01(t, 0.92, 0.2)), 16))
rect(PAPER, lambda t: (150, 380, 660 * go01(t, 1.0, 0.6), 16))
# TWO
disc(COBALT, lambda t: (0, 540, 1130 * whip(go01(t, 1.50, 0.28))))
for j in range(9):
    for i in range(16):
        x, y = 30 + 60 * i, 30 + 60 * j
        d = math.hypot(x - 480, y - 270) / 550

        def cell(t, x=x, y=y, d=d):
            h = (13 + 9 * math.sin(2 * math.pi * (t * 1.6 - d * 1.5))) * out3(go01(t, 1.62 + 0.12 * d, 0.2))
            return x, y, h, h, (t - 1.6) * 2.2 + d * 2

        put(poly(4), SUN if (i * 7 + j * 3) % 11 == 0 else AZURE, cell)
word(
    "TWO",
    300,
    375,
    PAPER,
    lambda i, t: (
        lambda u: (
            0,
            -20 * hump(t, 2.0 + 0.03 * i, 0.18),
            pop(u) if u else 0,
            pop(u) if u else 0,
            -0.44 * (1 - out3(u)),
        )
    )(go01(t, 1.70 + 0.05 * i, 0.24)),
)
# ENGINES
for i in range(8):
    rect(
        INK,
        lambda t, i=i: (lambda h: (120 * i - 0.5, 541 - h, 121, h))(
            542 * whip(go01(t, 2.14 + 0.022 * i, 0.24))
        ),
    )
W = word(
    "ENGINES",
    172,
    325,
    PAPER,
    lambda i, t: (lambda u: (0, -400 * (1 - pop(u)) if u else -500, 1, 1, 0))(
        go01(t, 2.34 + 0.028 * i, 0.26)
    ),
    -20,
)
rect(CORAL, lambda t: (460 - W / 2, 352, W * out5(go01(t, 2.55, 0.35)), 10))
disc(
    SUN,
    lambda t: (
        460 + W / 2 + 30,
        -40 + 350 * go01(t, 2.5, 0.18) ** 2 - 60 * hump(t, 2.68, 0.2) - 14 * hump(t, 2.88, 0.1),
        15,
    ),
)
# Key every object four times per frame
ts = np.arange(0, 90.01, 0.25)
for o, fn in items:
    v = np.array([fn(f / 30) for f in ts])
    o.animation_data_create()
    a = bpy.data.actions.new("a")
    sl = a.slots.new("OBJECT", "o")
    o.animation_data.action = a
    o.animation_data.action_slot = sl
    cb = a.layers.new("l").strips.new(type="KEYFRAME").channelbag(sl, ensure=True)
    vis = (np.abs(v[:, 2:4]) > 1e-4).all(1)
    for path, ix, val in (
        ("location", 0, v[:, 0] - 480),
        ("location", 1, 270 - v[:, 1]),
        ("scale", 0, np.where(vis, v[:, 2], 1e-4)),
        ("scale", 1, np.where(vis, v[:, 3], 1e-4)),
        ("rotation_euler", 2, -v[:, 4]),
    ):
        if np.ptp(val) < 1e-6:
            setattr_ = getattr(o, path)
            setattr_[ix] = val[0]
            continue
        fc = cb.fcurves.new(path, index=ix)
        fc.keyframe_points.add(len(ts))
        fc.keyframe_points.foreach_set("co", np.stack([ts, val], 1).ravel())
        fc.keyframe_points.foreach_set("interpolation", [1] * len(ts))
        fc.update()
go(s, "s6_type")
