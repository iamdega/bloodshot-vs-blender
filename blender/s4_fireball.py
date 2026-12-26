"""Fireball in Blender: a Mantaflow gas bake (160 cells on the long edge), fire and soot shaded by Cycles."""

import shutil
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

s = fresh()
s.frame_start, s.frame_end = 1, 90
cycles(s, spp=64, bounces=4, blur=False)
s.cycles.volume_bounces = 1
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Punchy"
# Gas domain
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 4.95))
dom = bpy.context.object
dom.scale = (8, 8, 10)
bpy.ops.object.transform_apply(scale=True, location=False)
d = dom.modifiers.new("f", "FLUID")
d.fluid_type = "DOMAIN"
ds = d.domain_settings
ds.domain_type = "GAS"
ds.resolution_max = 160
cache = os.path.abspath(arg("--cache", "out/fire_cache"))
shutil.rmtree(cache, True)
ds.cache_directory = cache
ds.cache_type = "ALL"
ds.cache_frame_start, ds.cache_frame_end = 1, 90
ds.use_adaptive_domain = True
ds.use_adaptive_timesteps = True
ds.cfl_condition = 4
ds.timesteps_max = 4
ds.timesteps_min = 1
ds.alpha = 0.6
ds.beta = 2.2
ds.vorticity = 0.22
ds.burning_rate = 0.30
ds.flame_smoke = 3.0
ds.flame_vorticity = 0.55
ds.flame_max_temp = 3.0
ds.flame_ignition = 1.4
ds.flame_smoke_color = (0.10, 0.09, 0.085)
ds.use_dissolve_smoke = False
for e in ("front", "back", "left", "right", "top"):
    setattr(ds, f"use_collision_border_{e}", False)
ds.use_collision_border_bottom = True
# Fuel source
bpy.ops.mesh.primitive_ico_sphere_add(radius=1.0, subdivisions=4, location=(0, 0, 0.9))
src = bpy.context.object
tx = bpy.data.textures.new("lumps", "CLOUDS")
tx.noise_scale = 0.5
dm = src.modifiers.new("d", "DISPLACE")
dm.texture = tx
dm.strength = 0.8
m = src.modifiers.new("f", "FLUID")
m.fluid_type = "FLOW"
fs = m.flow_settings
fs.flow_type = "BOTH"
fs.flow_behavior = "INFLOW"
fs.density = 0.6
fs.temperature = 2.5
fs.use_initial_velocity = True
fs.velocity_normal = 8.0
fs.velocity_coord = (0, 0, 5.0)
src.hide_render = True
for f, a in ((1, 0), (3, 0), (4, 4.0), (14, 3.0), (30, 1.8), (62, 1.0), (63, 0)):
    fs.fuel_amount = a
    fs.keyframe_insert("fuel_amount", frame=f)
    fs.use_inflow = a > 0
    fs.keyframe_insert("use_inflow", frame=f)
# Fire and smoke material
v = bpy.data.materials.new("gas")
v.use_nodes = True
t = v.node_tree
t.nodes.clear()
N, K = t.nodes.new, t.links.new
o = N("ShaderNodeOutputMaterial")
p = N("ShaderNodeVolumePrincipled")
fl = N("ShaderNodeAttribute")
fl.attribute_name = "flame"
dn = N("ShaderNodeAttribute")
dn.attribute_name = "density"
r = N("ShaderNodeValToRGB")
c = r.color_ramp
c.elements[0].position = 0.0
c.elements[0].color = (0, 0, 0, 1)
c.elements[1].position = 1
c.elements[1].color = (1, 0.62, 0.22, 1)
for q, k in ((0.25, (0.55, 0.035, 0.002, 1)), (0.6, (1, 0.22, 0.03, 1))):
    c.elements.new(q).color = k
mu = N("ShaderNodeMath")
mu.operation = "MULTIPLY"
mu.inputs[1].default_value = 11
md = N("ShaderNodeMath")
md.operation = "MULTIPLY"
md.inputs[1].default_value = 11
p.inputs["Density Attribute"].default_value = ""
p.inputs["Color"].default_value = (0.42, 0.40, 0.39, 1)
p.inputs["Anisotropy"].default_value = 0.2
K(dn.outputs["Fac"], md.inputs[0])
K(md.outputs[0], p.inputs["Density"])
K(fl.outputs["Fac"], r.inputs[0])
K(r.outputs[0], p.inputs["Emission Color"])
pw = N("ShaderNodeMath")
pw.operation = "POWER"
pw.inputs[1].default_value = 2.2
K(fl.outputs["Fac"], pw.inputs[0])
K(pw.outputs[0], mu.inputs[0])
K(mu.outputs[0], p.inputs["Emission Strength"])
K(p.outputs[0], o.inputs["Volume"])
dom.data.materials.append(v)
# Wet ground and rocks
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(mat("wet", Base_Color=(0.035, 0.037, 0.042), Roughness=0.16))
import numpy as np

rng = np.random.default_rng(3)
rock = mat("rock", Base_Color=(0.08, 0.075, 0.07), Roughness=0.7)
for i in range(46):
    a = rng.random() * 6.2832
    q = 3.2 + 7 * rng.random() ** 1.5
    z = 0.10 + 0.34 * rng.random() ** 3
    bpy.ops.mesh.primitive_ico_sphere_add(
        radius=z, subdivisions=3, location=(q * math.cos(a), q * math.sin(a), z * 0.45)
    )
    g = bpy.context.object
    g.scale = (1 + 0.6 * rng.random(), 1, 0.62 + 0.3 * rng.random())
    g.rotation_euler = (0, 0, a * 3)
    k = g.modifiers.new("d", "DISPLACE")
    k.texture = tx
    k.strength = z * 0.9
    g.data.materials.append(rock)
# Light and camera
w = bpy.data.worlds.new("w")
s.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (0.020, 0.028, 0.048, 1)
area((-12, 10, 12), (0, 0, 4), 9, 9000, (0.45, 0.62, 1))
area((14, -8, 9), (0, 0, 5), 9, 3200, (0.6, 0.72, 1))
cam = camera(s, 36)
for f in range(90):
    u = f / 89
    aim(cam, (5.5 * u - 2, -13.5 + 1.2 * u, 1.3 + 0.5 * u), (0, 0, 3.55 + 0.5 * u), frame=f + 1)
# Bake (skipped when only saving a .blend)
if arg("--blend"):
    ds.cache_directory = "//fire_cache"
else:
    t0 = time.time()
    bpy.context.view_layer.objects.active = dom
    dom.select_set(True)
    bpy.ops.fluid.bake_all()
    mark("sim_s", t0)
glare(s, 1.4, 0.22, 0.6)
go(s, "s4_fireball")
