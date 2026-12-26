"""Jewel in Blender: a dispersive brilliant inside three spinning rings, over a black mirror and 26 glass beads."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
from mathutils import Vector, Quaternion

s = fresh()
cycles(s, spp=128, bounces=12)
s.cycles.caustics_refractive = s.cycles.caustics_reflective = True
s.cycles.sample_clamp_indirect = 12
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Punchy"
s.view_settings.exposure = 0.45
P = lambda x, y, z: Vector((x, -z, y))
MID = P(0, 2.6, 0)
T = 2 * math.pi
rng = np.random.default_rng(21)
# Brilliant-cut diamond, one flat triangle per facet
pts = []
for n, r, y, off in (
    (8, 0.55, 0.36, 0),
    (8, 0.80, 0.215, 0.5),
    (16, 1, 0.03, 0),
    (16, 1, -0.02, 0),
    (8, 0.46, -0.50, 0.5),
):
    pts += [P(r * math.cos((i + off) / n * T), y, r * math.sin((i + off) / n * T)) for i in range(n)]
pts.append(P(0, -0.88, 0))
tri = []
for i in range(8):
    j, k, g = (i + 1) % 8, (i + 7) % 8, 2 * i
    if 0 < i < 7:
        tri.append((0, i, i + 1))
    tri += [
        (i, 8 + i, j),
        (i, 8 + k, 16 + g),
        (i, 16 + g, 8 + i),
        (8 + i, 16 + g, 17 + g),
        (8 + i, 17 + g, 16 + (g + 2) % 16),
        (48 + i, 32 + g, 33 + g),
        (48 + i, 33 + g, 32 + (g + 2) % 16),
        (32 + g, 48 + k, 56),
        (32 + g, 56, 48 + i),
    ]
for j in range(16):
    n = (j + 1) % 16
    tri += [(16 + j, 16 + n, 32 + n), (16 + j, 32 + n, 32 + j)]
tri = [
    (a, b, c) if (pts[b] - pts[a]).cross(pts[c] - pts[a]).dot(pts[a] + pts[b] + pts[c]) > 0 else (a, c, b)
    for a, b, c in tri
]
me = bpy.data.meshes.new("stone")
me.from_pydata(pts, [], tri)
stone = bpy.data.objects.new("stone", me)
s.collection.objects.link(stone)
stone.scale = (1.12,) * 3
me.materials.append(
    mat(
        "diamond",
        Base_Color=(1, 1, 1),
        Roughness=0.0,
        IOR=2.417,
        Transmission_Weight=1.0,
        Transmission_Dispersion_Scale=1.0,
        Transmission_Dispersion_Abbe_Number=24.7,
    )
)


# Three metal rings
def ring(name, R, r, color, rough):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=256, minor_segments=48)
    o = bpy.context.object
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat(name, Base_Color=color, Metallic=1.0, Roughness=rough))
    return o


gold = ring("gold", 1.60, 0.085, (1, 0.70, 0.27), 0.10)
steel = ring("steel", 1.92, 0.065, (0.80, 0.83, 0.88), 0.07)
rose = ring("rose", 2.24, 0.055, (0.96, 0.45, 0.32), 0.14)
for o, ax, a0, w in (
    (stone, P(0.20, 1, 0.08), 0, 1.5),
    (gold, P(1, 0, 0), 0.7, 1.9),
    (steel, P(0, 0, 1), 1.2, -1.6),
    (rose, P(1, 0, 1), 1.9, 1.3),
):
    o.location = MID
    o.rotation_mode = "QUATERNION"
    for f in range(91):
        o.rotation_quaternion = Quaternion(ax.normalized(), a0 + w * f / 30)
        o.keyframe_insert("rotation_quaternion", frame=f)
    linear(o)
# Coloured glass beads
inks = ((0.10, 3.4, 4.2), (3.8, 0.35, 2.4), (4.2, 2.6, 0.12), (0.12, 1.3, 5.0), (1.6, 4.0, 0.35))
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=128, ring_count=64)
b0 = bpy.context.object
bpy.ops.object.shade_smooth()
bm = b0.data
bpy.data.objects.remove(b0)
for i in range(26):
    a, q, z = rng.random() * T, 1.9 + 3.8 * rng.random(), 0.15 + 0.27 * rng.random()
    o = bpy.data.objects.new("bead", bm.copy())
    s.collection.objects.link(o)
    o.scale = (z,) * 3
    o.location = P(q * math.cos(a), z, q * math.sin(a))
    m = mat(f"bead{i}", Base_Color=(1, 1, 1), Roughness=0.0, IOR=1.5, Transmission_Weight=1.0)
    t = m.node_tree
    v = t.nodes.new("ShaderNodeVolumeAbsorption")
    k = np.array(inks[i % 5]) * 0.27 / z
    v.inputs["Color"].default_value = (*(1 - k / k.max()), 1)
    v.inputs["Density"].default_value = k.max()
    t.links.new(v.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Volume"])
    o.data.materials.append(m)
bpy.ops.mesh.primitive_plane_add(size=160)
bpy.context.object.data.materials.append(mat("floor", Base_Color=(0.012, 0.013, 0.018), Roughness=0.14))
# Lights: two strips, one overhead, twelve small sparkle lights
w = bpy.data.worlds.new("w")
s.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (0.010, 0.012, 0.020, 1)
L = [
    area(P(-5.5, 6, 4), MID, 1.2, 900, (1, 0.955, 0.867), 6),
    area(P(6, 5, -2.5), MID, 1.0, 950, (0.44, 0.63, 1), 6),
    area(P(0.5, 9.5, 0.5), MID, 3, 520, (1, 0.96, 0.92)),
]
for i in range(12):
    a = i / 12 * T + 0.2
    L.append(
        area(
            P(7 * math.cos(a), 4.2 + 2.4 * math.sin(i * 2.4), 7 * math.sin(a)),
            MID,
            0.30,
            46,
            (1, 0.957, 0.87),
        )
    )
for o in L:
    o.visible_camera = False
# Camera with depth of field
cam = camera(s, 32)
c = cam.data
c.dof.use_dof = True
c.dof.aperture_fstop = 1.0
c.dof.aperture_blades = 0
f_len = c.lens / 1000
c.dof.aperture_fstop = f_len / (2 * 0.07)
for f in range(91):
    u = f / 90
    a = -0.42 + 0.62 * u
    d = 10.6 - 2.3 * u
    aim(cam, P(d * math.sin(a), 3.5 - 0.5 * u, d * math.cos(a)), P(0, 2.3, 0), frame=f)
    c.dof.focus_distance = d - 0.6
    c.dof.keyframe_insert("focus_distance", frame=f)
glare(s, 1.0, 0.16, 0.45)
go(s, "s5_jewel")
