"""Distant scenery of the storytelling template (基础远景): a ring of low-poly mountains around the play area,
in the spirit of the far hills of Unreal's empty Open World level.

    blender --background --factory-startup --python make_backdrop.py -- <out_dir> [--preview]

Writes SM_SI_Mountains.fbx (metres; the ring spans radius 3 km .. 10 km, the tallest summit is 760 m).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils import noise as mnoise

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.getcwd()
os.makedirs(OUT, exist_ok=True)

SEG_A, SEG_R = 288, 28            # angular x radial resolution
R0, R1 = 3000.0, 10000.0          # inner / outer radius (m)
PEAK = 760.0                      # tallest summit (m): about 7 degrees above the horizon, most of the range half of that


def fbm(p, octaves=5):
    v, amp, freq, total = 0.0, 1.0, 1.0, 0.0
    for _ in range(octaves):
        v += amp * (1.0 - abs(mnoise.noise(p * freq)))      # ridged: sharp crests
        total += amp
        amp *= 0.5
        freq *= 2.05
    return v / total


def height(a, t):
    """a = angle, t = 0..1 across the ring."""
    # envelope: zero at the inner edge, a main range at 45 % of the ring, a higher back range, falls behind
    env = math.sin(math.pi * min(t / 0.62, 1.0)) ** 1.4 if t < 0.62 else math.cos(math.pi * 0.5 * (t - 0.62) / 0.38) ** 0.8
    r = R0 + (R1 - R0) * t
    p = Vector((math.cos(a) * r, math.sin(a) * r, 0.0)) / 2400.0
    warp = Vector((mnoise.noise(p * 0.7 + Vector((7.1, 0, 0))), mnoise.noise(p * 0.7 + Vector((0, 3.3, 0))), 0.0)) * 0.6
    n = fbm(p + warp)
    # a few lower passes so the skyline is not a wall
    gap = 0.55 + 0.45 * (0.5 + 0.5 * mnoise.noise(Vector((math.cos(a) * 1.7, math.sin(a) * 1.7, 4.2))))
    return env * (n ** 2.4) * gap


bpy.ops.wm.read_factory_settings(use_empty=True)
bm = bmesh.new()
raw = [[height(2 * math.pi * i / SEG_A, (j / SEG_R) ** 1.25) for i in range(SEG_A)] for j in range(SEG_R + 1)]
top = max(max(r) for r in raw)
rows = []
for j in range(SEG_R + 1):
    t = j / SEG_R
    r = R0 + (R1 - R0) * (t ** 1.25)                         # denser near the viewer
    row = []
    for i in range(SEG_A):
        a = 2 * math.pi * i / SEG_A
        z = PEAK * raw[j][i] / top - 40.0 * (1.0 - t) - 6.0  # the inner edge dips under the ground plane
        row.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)))
    rows.append(row)
for j in range(SEG_R):
    for i in range(SEG_A):
        a, b = rows[j], rows[j + 1]
        bm.faces.new((a[i], a[(i + 1) % SEG_A], b[(i + 1) % SEG_A], b[i]))
bmesh.ops.triangulate(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True
uv = bm.loops.layers.uv.verify()
for f in bm.faces:
    for l in f.loops:
        c = l.vert.co
        l[uv].uv = (c.x / 1000.0, c.y / 1000.0)
me = bpy.data.meshes.new("SM_SI_Mountains")
bm.to_mesh(me)
bm.free()
mat = bpy.data.materials.new("mountains")
me.materials.append(mat)
ob = bpy.data.objects.new("SM_SI_Mountains", me)
bpy.context.scene.collection.objects.link(ob)
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
zmax = max(v.co.z for v in me.vertices)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_SI_Mountains.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="OFF",
                         add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_UNITS", use_tspace=False)
print("BACKDROP_RESULT tris=%d zmax=%.0f" % (len(me.polygons), zmax))

if "--preview" in argv:
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 420
    sc.display.shading.light = "STUDIO"
    sc.display.shading.show_shadows = True
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0.6, 0.72, 0.9)
    cd = bpy.data.cameras.new("c")
    cd.lens, cd.clip_end, cd.clip_start = 30, 30000, 1
    co = bpy.data.objects.new("c", cd)
    sc.collection.objects.link(co)
    co.location = (0, 0, 1.7)
    co.rotation_euler = (math.radians(92), 0, math.radians(30))
    sc.camera = co
    sc.render.filepath = os.path.join(OUT, "backdrop_preview.png")
    bpy.ops.render.render(write_still=True)
