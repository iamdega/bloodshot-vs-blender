"""Shared set-up for the Blender side: Cycles on OptiX, 1080p30, 90 frames, straight to H.264."""

import json, math, os, sys, time
import bpy

ARGS = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []


def arg(name, default=None):
    """Read an option after the -- on Blender's command line."""
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


T0 = time.time()
STATS = {}


def mark(name, t):
    """Print the seconds since t, for the benchmark log."""
    STATS[name] = round(time.time() - t, 2)
    print("MARK", name, STATS[name], flush=True)


def fresh():
    """Empty scene: 1080p, 30 fps, 90 frames."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = 30
    s.frame_start = 0
    s.frame_end = 89
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1920, 1080, 100
    return s


def cycles(s, spp=48, bounces=6, denoise=True, blur=True):
    """Path tracing on the graphics card with OptiX."""
    import addon_utils

    addon_utils.enable("cycles")
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device = "GPU"
    c.samples = int(arg("--spp", spp))
    c.use_adaptive_sampling = False
    c.max_bounces = bounces
    c.diffuse_bounces = c.glossy_bounces = c.transmission_bounces = bounces
    c.use_denoising = denoise
    if denoise:
        c.denoiser = "OPTIX"
    s.render.use_persistent_data = True
    s.render.use_motion_blur = blur
    s.render.motion_blur_shutter = 0.5


def mat(name, **kw):
    """Principled material; keyword Base_Color sets the socket 'Base Color'."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree
    b = n.nodes.get("Principled BSDF")
    if not b:
        b = n.nodes.new("ShaderNodeBsdfPrincipled")
        o = n.nodes.new("ShaderNodeOutputMaterial")
        n.links.new(b.outputs[0], o.inputs[0])
    for k, v in kw.items():
        k = k.replace("_", " ")
        b.inputs[k].default_value = (*v, 1.0) if k in ("Base Color", "Emission Color") else v
    return m


def area(loc, target, size, power, color=(1, 1, 1), sy=None):
    """Area light aimed at a point."""
    from mathutils import Vector

    l = bpy.data.lights.new("area", "AREA")
    l.energy = power
    l.color = color
    l.size = size
    if sy:
        l.shape = "RECTANGLE"
        l.size_y = sy
    o = bpy.data.objects.new("area", l)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(s, fov_v=30.0):
    """Camera with a vertical field of view in degrees."""
    c = bpy.data.cameras.new("cam")
    c.sensor_fit = "VERTICAL"
    c.angle = math.radians(fov_v)
    o = bpy.data.objects.new("cam", c)
    bpy.context.collection.objects.link(o)
    s.camera = o
    return o


def aim(cam, eye, target, frame=None):
    """Point the camera, and key it when a frame is given."""
    from mathutils import Vector

    cam.location = eye
    cam.rotation_mode = "QUATERNION"
    q = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y")
    if frame is not None and frame and cam.rotation_quaternion.dot(q) < 0:
        q.negate()
    cam.rotation_quaternion = q
    if frame is not None:
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_quaternion", frame=frame)


def linear(o):
    """Constant speed between all keys of an object or node tree."""
    a = o.animation_data.action
    for l in a.layers:
        for st in l.strips:
            for cb in st.channelbags:
                for f in cb.fcurves:
                    for k in f.keyframe_points:
                        k.interpolation = "LINEAR"


def glare(s, threshold=1.2, strength=0.35, size=0.5):
    """Bloom in the compositor."""
    t = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
    s.compositing_node_group = t
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    r = t.nodes.new("CompositorNodeRLayers")
    g = t.nodes.new("CompositorNodeGlare")
    o = t.nodes.new("NodeGroupOutput")
    for k, v in (
        ("Type", "Bloom"),
        ("Quality", "High"),
        ("Threshold", threshold),
        ("Strength", strength),
        ("Size", size),
    ):
        if k in g.inputs:
            g.inputs[k].default_value = v
    t.links.new(r.outputs["Image"], g.inputs["Image"])
    t.links.new(g.outputs["Image"], o.inputs[0])
    s.render.compositor_device = "GPU"


def go(s, name):
    """Render stills, save a .blend, or render the full film to MP4."""
    out = os.path.abspath(arg("--out", "out"))
    st = arg("--stills")
    i = s.render.image_settings
    mark("build_s", T0)
    t = time.time()
    if arg("--motion"):
        return
    if arg("--blend"):
        s.render.filepath = "//"
        bpy.ops.wm.save_as_mainfile(
            filepath=os.path.abspath(arg("--blend")), compress=True, relative_remap=True
        )
        return
    if st:
        i.media_type = "IMAGE"
        i.file_format = "PNG"
        for f in st.split(","):
            s.frame_set(int(f) + s.frame_start)
            s.render.filepath = os.path.join(out, f"{name}_bl_{int(f):03d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        i.media_type = "VIDEO"
        i.file_format = "FFMPEG"
        f = s.render.ffmpeg
        f.format = "MPEG4"
        f.codec = "H264"
        f.constant_rate_factor = "PERC_LOSSLESS"
        f.ffmpeg_preset = "GOOD"
        f.audio_codec = "NONE"
        s.render.filepath = os.path.join(out, f"{name}_blender.mp4")
        s.render.use_file_extension = False
        bpy.ops.render.render(animation=True)
    mark("render_s", t)
    mark("inside_s", T0)
    print("STATS", json.dumps(STATS), flush=True)
