"""LIFE in Blender: Conway's rule on a 96 x 54 torus, seeded by the word itself. 5,184 pillars, each one a light."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np

W, H, GENS = 96, 54, 27
FONT = {
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "I": "11111 00100 00100 00100 00100 00100 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "E": "11111 10000 10000 11110 10000 10000 11111",
}


# Run the whole game first
def world():
    a = np.zeros((H, W), bool)
    for k, ch in enumerate("LIFE"):
        for r, row in enumerate(FONT[ch].split()):
            for c, bit in enumerate(row):
                if bit == "1":
                    a[16 + r * 3 : 19 + r * 3, 12 + k * 19 + c * 3 : 15 + k * 19 + c * 3] = 1
    age = np.where(a, 9, 0)
    dead = np.full((H, W), 99)
    first = a.copy()
    out = [(a, age, dead, first)]
    for _ in range(GENS):
        n = sum(np.roll(np.roll(a, i, 0), j, 1).astype(int) for i in (-1, 0, 1) for j in (-1, 0, 1)) - a
        b = (n == 3) | (a & (n == 2))
        age = np.where(b, np.where(a, age + 1, 1), 0)
        dead = np.where(b, 99, np.where(a, 1, np.minimum(dead + 1, 99)))
        first = first & b
        a = b
        out.append((a, age, dead, first))
    return out


# Pillar height and glow for one generation
def look(state):
    a, age, dead, first = state
    k = np.clip((age - 1) / 6.0, 0, 1)[..., None]
    born = np.array([0.12, 1.0, 0.55]) * 1.15 * (1 - k) + np.array([0.02, 0.20, 1.0]) * 1.7 * k
    born = np.where(first[..., None], np.array([1.0, 0.30, 0.03]) * 1.5, born)
    ash = np.array([0.55, 0.02, 0.42]) * 0.85 * (0.70**dead)[..., None]
    return np.where(a, 1.0 + 0.14 * np.minimum(age, 9), 0.0), np.where(a[..., None], born, ash)


L = [look(x) for x in world()]
X, Y = np.meshgrid(np.arange(W) - W / 2 + 0.5, H / 2 - 0.5 - np.arange(H))


def pose(f):
    g = min(max((f - 15) / 3.0, 0), GENS - 1e-3)
    i = int(g)
    e = 1 - (1 - (g - i)) ** 3
    lift = L[i][0] * (1 - e) + L[i + 1][0] * e
    glow = L[i][1] * (1 - e) + L[i + 1][1] * e
    q = np.clip((f / 30.0 - (X + W / 2) / W * 0.22) / 0.2, 0, 1)
    q = 1 - (1 - q) ** 3
    return lift * q, glow * q[..., None]


def path(t):
    u = min(max((t - 0.35) / 2.65, 0), 1)
    u = u * u * u * (u * (6 * u - 15) + 10)
    m = lambda a, b: a + (b - a) * u
    return (m(0, -17), -m(30, 31), m(66, 8.5)), (m(0, 5), -m(1.5, -3), 0)


# Scene
s = fresh()
cycles(s, spp=64, bounces=4, blur=False)
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Punchy"
# One bevelled pillar, instanced on a grid of points
bpy.ops.mesh.primitive_cube_add(size=1)
cube = bpy.context.object
cube.scale = (0.92, 0.92, 4)
bpy.ops.object.transform_apply(scale=True)
b = cube.modifiers.new("b", "BEVEL")
b.width = 0.07
b.segments = 3
bpy.ops.object.shade_smooth()
cube.modifiers.new("n", "WEIGHTED_NORMAL")
cube.data.transform(__import__("mathutils").Matrix.Translation((0, 0, -2)))
cube.location.z = -50
m = mat("cell", Base_Color=(0.03, 0.03, 0.035), Roughness=0.32, Coat_Weight=0.5, Coat_Roughness=0.12)
t = m.node_tree
at = t.nodes.new("ShaderNodeAttribute")
at.attribute_type = "INSTANCER"
at.attribute_name = "glow"
p = t.nodes["Principled BSDF"]
t.links.new(at.outputs["Color"], p.inputs["Emission Color"])
p.inputs["Emission Strength"].default_value = 1
cube.data.materials.append(m)
me = bpy.data.meshes.new("grid")
me.vertices.add(W * H)
me.attributes.new("glow", "FLOAT_COLOR", "POINT")
grid = bpy.data.objects.new("grid", me)
bpy.context.collection.objects.link(grid)
gn = bpy.data.node_groups.new("gn", "GeometryNodeTree")
gn.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry")
gn.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry")
i, o, io, oi = (
    gn.nodes.new(k)
    for k in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeInstanceOnPoints", "GeometryNodeObjectInfo")
)
oi.inputs["Object"].default_value = cube
oi.inputs["As Instance"].default_value = True
gn.links.new(i.outputs[0], io.inputs["Points"])
gn.links.new(oi.outputs["Geometry"], io.inputs["Instance"])
gn.links.new(io.outputs[0], o.inputs[0])
grid.modifiers.new("gn", "NODES").node_group = gn


# Update heights and colours before each frame
def step(sc, *_):
    lift, glow = pose(sc.frame_current)
    co = np.stack([X, Y, lift], -1).astype("f4").ravel()
    me.vertices.foreach_set("co", co)
    me.attributes["glow"].data.foreach_set(
        "color", np.concatenate([glow, np.ones((H, W, 1))], -1).astype("f4").ravel()
    )
    me.update()


bpy.app.handlers.frame_change_pre.append(step)
step(s)
# Light and camera
w = bpy.data.worlds.new("w")
s.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (0.010, 0.014, 0.028, 1)
area((-30, 50, 45), (0, 0, 0), 40, 9000, (0.55, 0.7, 1))
cam = camera(s, 36)
for f in range(90):
    aim(cam, *path(f / 30.0), frame=f)
glare(s, 0.8, 0.20, 0.5)
go(s, "s2_life")
