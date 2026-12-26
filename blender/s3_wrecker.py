"""Wrecker in Blender: the same ball, rod and 351 bricks through Bullet, then Cycles. World is (x, -z, y) of the Y-up film."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
from mathutils import Vector, Quaternion

COLS, ROWS, LEAD, ROD, BALL = 20, 18, 36, 11.0, 1.5
A = Vector((0, 0, 14.4))
rng = np.random.default_rng(5)
# The simulation starts 36 frames early, so the ball is already moving
s = fresh()
s.frame_start, s.frame_end = LEAD, LEAD + 89
cycles(s, spp=96, bounces=6)
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Punchy"
bpy.ops.rigidbody.world_add()
rw = s.rigidbody_world
col = bpy.data.collections.new("bodies")
s.collection.children.link(col)
rw.collection = col
rw.substeps_per_frame = 8
rw.solver_iterations = 10
rw.point_cache.frame_start = 0
rw.point_cache.frame_end = LEAD + 91


def body(o, kind="ACTIVE", shape="BOX", mass=1.0, fr=0.7, re=0.12, damp=0.02):
    col.objects.link(o)
    b = o.rigid_body
    b.type = kind
    b.collision_shape = shape
    b.mass = mass
    b.friction = fr
    b.restitution = re
    b.linear_damping = damp
    b.angular_damping = 0.05
    b.use_margin = True
    b.collision_margin = 0.0
    return b


def obj(name, me, loc):
    o = bpy.data.objects.new(name, me)
    o.location = loc
    return o


def prim(op, m, smooth=False, **k):
    getattr(bpy.ops.mesh, op)(**k)
    o = bpy.context.object
    me = o.data
    bpy.data.objects.remove(o)
    me.materials.append(m)
    if smooth:
        me.shade_smooth()
    return me


# Materials and floor
steel = mat("steel", Base_Color=(0.78, 0.80, 0.84), Metallic=1.0, Roughness=0.11)
ground = mat("floor", Base_Color=(0.070, 0.075, 0.09), Roughness=0.30)
toy = mat("toy", Roughness=0.38, Coat_Weight=0.7, Coat_Roughness=0.08)
n = toy.node_tree
oi = n.nodes.new("ShaderNodeObjectInfo")
n.links.new(oi.outputs["Color"], n.nodes["Principled BSDF"].inputs["Base Color"])
fl = obj("floor", prim("primitive_cube_add", ground, size=1), (0, 0, -0.5))
fl.scale = (180, 180, 1)
body(fl, "PASSIVE", fr=0.7)
# Ball on a pinned rod
lean = -1.309
ball = obj(
    "ball",
    prim("primitive_uv_sphere_add", steel, True, radius=BALL, segments=192, ring_count=96),
    A + Vector((ROD * math.sin(lean), 0, -ROD * math.cos(lean))),
)
b = body(ball, shape="SPHERE", mass=90.0, fr=0.4, re=0.22, damp=0.0)
b.use_deactivation = False
pin = obj("pin", prim("primitive_cube_add", steel, size=0.1), A)
body(pin, "PASSIVE").collision_collections = [i == 19 for i in range(20)]
j = bpy.data.objects.new("joint", None)
j.location = A
s.collection.objects.link(j)
jc = bpy.data.collections.new("joints")
s.collection.children.link(jc)
rw.constraints = jc
jc.objects.link(j)
j.rigid_body_constraint.type = "POINT"
j.rigid_body_constraint.object1 = ball
j.rigid_body_constraint.object2 = pin
# Bricks: bevelled mesh, colour per object
bm = prim("primitive_cube_add", toy, size=1)
bm.transform(__import__("mathutils").Matrix.Diagonal((0.392, 0.792, 0.396, 1)))
ramp = [
    np.array(c)
    for c in (
        (0.010, 0.045, 0.22),
        (0.060, 0.030, 0.36),
        (0.42, 0.025, 0.20),
        (0.85, 0.10, 0.045),
        (0.95, 0.42, 0.035),
    )
]
rest = obj("rest", bm, (0, 0, -60))
s.collection.objects.link(rest)
bv = rest.modifiers.new("b", "BEVEL")
bv.width = 0.03
bv.segments = 3
bm2 = bpy.data.meshes.new_from_object(rest.evaluated_get(bpy.context.evaluated_depsgraph_get()))
bpy.data.objects.remove(rest)
bm2.shade_smooth()
for r in range(ROWS):
    t = r / (ROWS - 1) * 3.999
    i = int(t)
    base = ramp[i] * (1 - t + i) + ramp[i + 1] * (t - i)
    for c in range(COLS - r % 2):
        o = obj("brick", bm2, (0, -(c + 0.5 * (r % 2) - 9.5) * 0.8, 0.2 + 0.4 * r))
        o.color = (*(base * (0.78 + 0.44 * rng.random())), 1)
        body(o)
rod = obj(
    "rod",
    prim("primitive_cylinder_add", steel, True, radius=0.07, depth=ROD - BALL + 0.05, vertices=16),
    (0, 0, -(ROD - BALL) / 2),
)
s.collection.objects.link(rod)
hub = bpy.data.objects.new("hub", None)
hub.location = A
s.collection.objects.link(hub)
rod.parent = hub
k = hub.constraints.new("DAMPED_TRACK")
k.target = ball
k.track_axis = "TRACK_NEGATIVE_Z"
# Light and camera
w = bpy.data.worlds.new("w")
s.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (0.055, 0.070, 0.105, 1)
area((9, -13, 15), (0, 0, 3), 9, 6200, (1, 0.887, 0.726))
area((-14, 9, 9), (0, 0, 3), 8, 5600, (0.41, 0.59, 1))
cam = camera(s, 34)
for f in range(91):
    u = f / 90
    aim(cam, (16.5 - 2.5 * u, -(12.5 - 4 * u), 3 + 0.8 * u), (0, 0.6, 3.6 - 0.8 * u), frame=LEAD + f)
# Simulate
t = time.time()
bpy.ops.ptcache.bake_all(bake=True)
mark("sim_s", t)
# Optional: write body positions per frame for sound/motion/
if arg("--motion"):
    bodies = [ball] + [o for o in col.objects if o.name.startswith("brick")]
    with open(arg("--motion"), "w") as h:
        for f in range(91):
            s.frame_set(LEAD + f)
            h.write(
                "P "
                + " ".join(
                    f"{p.x:.5f} {p.z:.5f} {-p.y:.5f}" for p in (o.matrix_world.translation for o in bodies)
                )
                + "\n"
            )
glare(s, 1.2, 0.06, 0.4)
go(s, "s3_wrecker")
