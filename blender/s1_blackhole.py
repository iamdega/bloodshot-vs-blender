"""Event Horizon in Blender: the same geodesic integrator, as an OSL shader on a card in front of the camera."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

s = fresh()
cycles(s, spp=16, bounces=0, denoise=False, blur=False)
s.cycles.shading_system = True
s.view_settings.view_transform = "Standard"
s.cycles.pixel_filter_type = "BOX"
# A card in front of the camera carries the shader
cam = camera(s, 40)
cam.location = (0, 0, 5)
bpy.ops.mesh.primitive_plane_add(size=20)
card = bpy.context.object
# The OSL shader is stored inside the .blend
m = bpy.data.materials.new("hole")
m.use_nodes = True
t = m.node_tree
t.nodes.clear()
o = t.nodes.new("ShaderNodeOutputMaterial")
e = t.nodes.new("ShaderNodeEmission")
c = t.nodes.new("ShaderNodeTexCoord")
n = t.nodes.new("ShaderNodeScript")
text = bpy.data.texts.new("s1_blackhole.osl")
text.write(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "s1_blackhole.osl")).read())
n.mode = "INTERNAL"
n.script = text
n.update()
t.links.new(c.outputs["Window"], n.inputs["UV"])
t.links.new(n.outputs["Out"], e.inputs["Color"])
t.links.new(e.outputs[0], o.inputs[0])
# Film time in seconds drives everything
w = n.inputs["Now"]
for f in (0, 90):
    w.default_value = f / 30
    w.keyframe_insert("default_value", frame=f)
linear(t)
card.data.materials.append(m)
glare(s, 0.55, 0.22, 0.5)
go(s, "s1_blackhole")
