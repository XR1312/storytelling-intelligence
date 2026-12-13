"""sibl — scripted modelling helpers for Blender (Storytelling Intelligence, pipeline step 5).

A "model script" is a short Python file that builds one scene (场景) out of primitives and exports
  * static meshes (.fbx): the set (walls, ground, trees ... merged) and every prop that moves or is interacted with
  * <scene>.layout.json: where everything goes in Unreal — meshes, props, markers (站位/机位), lights
  * a preview render so the result can be checked without opening Blender

Run a model script headless:
    blender --background --factory-startup --python model_script.py -- <out_dir> [--tier pc|mobile]

Conventions: metres, Z up, a character's FRONT looks along -Y (Blender front view). The exporter converts to
Unreal (centimetres, front = +X is NOT assumed: positions are mirrored on Y, yaw sign flips) — model scripts
never think about that.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils import noise as mnoise

MATS = {}        # material name -> parameters (written to the layout file; Unreal builds material instances from it)
LAYOUT = {"meshes": [], "props": [], "markers": [], "lights": [], "texts": []}
BLOCKERS = []
_SPOTS = []                 # every marker in scene coordinates (for the camera previews)    # invisible walls (空气墙), exported as one hidden collision mesh by save_layout
TIER = {"name": "pc", "set_tris": 150000, "prop_tris": 12000, "segs": 1.0}
TIERS = {"pc": {"set_tris": 150000, "prop_tris": 12000, "segs": 1.0}, "mobile": {"set_tris": 40000, "prop_tris": 3000, "segs": 0.6}}


# ----------------------------------------------------------------------------- session
def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = os.path.abspath(a[0] if a else os.path.join(os.getcwd(), "out"))
    if "--tier" in a:
        set_tier(a[a.index("--tier") + 1])
    os.makedirs(out, exist_ok=True)
    return out


def set_tier(name):
    TIER.clear()
    TIER.update(TIERS[name], name=name)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    del BLOCKERS[:]
    del _SPOTS[:]
    for k in LAYOUT:
        LAYOUT[k] = []


def segs(n):
    """Scale a segment count by the quality tier (never below 6)."""
    return max(6, int(round(n * TIER["segs"])))


# ----------------------------------------------------------------------------- materials
def mat(name, color=(0.8, 0.8, 0.8), rough=0.85, metal=0.0, emit=None, emit_strength=0.0, alpha=1.0, two_sided=False, noise=0.12):
    """Flat-colour material. `noise` breaks the colour up in Unreal (0 = perfectly flat). Returns the Blender material."""
    if name in bpy.data.materials and name in MATS:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    c = tuple(color)[:3]
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*c, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Alpha"].default_value = alpha
        if emit:
            bsdf.inputs["Emission Color"].default_value = (*tuple(emit)[:3], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    m.diffuse_color = (*c, alpha)
    m.roughness = rough
    m.metallic = metal
    MATS[name] = {"color": list(c), "rough": rough, "metal": metal, "emit": list(emit) if emit else None,
                  "emit_strength": emit_strength, "alpha": alpha, "two_sided": bool(two_sided), "noise": noise}
    return m


def _m(material):
    if material is None:
        return mat("default")
    if isinstance(material, str):
        return bpy.data.materials[material] if material in MATS else mat(material)
    return material


# ----------------------------------------------------------------------------- object plumbing
def _new(name, bm, loc=(0, 0, 0), rot=(0, 0, 0), material=None, smooth=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot])
    me.materials.append(_m(material))
    if smooth is not None:
        shade(ob, smooth)
    return ob


def shade(ob, angle=40.0):
    """Smooth shading with hard edges wherever two faces meet at more than `angle` degrees."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(angle)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim)
    bm.to_mesh(me)
    bm.free()
    return ob


def move(ob, loc=None, rot=None, scale=None):
    if loc is not None:
        ob.location = loc
    if rot is not None:
        ob.rotation_euler = Euler([math.radians(a) for a in rot])
    if scale is not None:
        ob.scale = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return ob


def copy(ob, name=None, loc=None, rot=None, scale=None):
    c = ob.copy()
    c.data = ob.data.copy()
    if name:
        c.name = name
    bpy.context.scene.collection.objects.link(c)
    return move(c, loc, rot, scale)


def parent(children, to):
    for c in children:
        c.parent = to
    return to


# ----------------------------------------------------------------------------- primitives (sizes in metres)
def box(name, size=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), material=None, bevel=0.0, base=True):
    """Box of size (x, y, z). base=True: `loc` is the centre of the bottom face (things stand ON the ground)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z = v.co.z * size[2] + (size[2] / 2 if base else 0)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=0.7)
    return _new(name, bm, loc, rot, material, 40 if bevel > 0 else None)


def cyl(name, r=0.5, h=1.0, loc=(0, 0, 0), rot=(0, 0, 0), material=None, n=16, r2=None, base=True, cap=True):
    """Cylinder along Z (r2 = top radius: taper / cone when 0)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs(n) if n > 8 else n, radius1=r, radius2=r if r2 is None else max(r2, 1e-4), depth=h)
    if base:
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, h / 2))
    return _new(name, bm, loc, rot, material, 50)


def cone(name, r=0.5, h=1.0, **kw):
    return cyl(name, r, h, r2=0.0, **kw)


def sphere(name, r=0.5, loc=(0, 0, 0), material=None, n=16, scale=(1, 1, 1), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs(n), v_segments=max(4, segs(n) // 2), radius=r)
    for v in bm.verts:
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    return _new(name, bm, loc, rot, material, 180)


def blob(name, r=0.5, loc=(0, 0, 0), material=None, detail=2, rough=0.25, seed=0, scale=(1, 1, 1), flat=True):
    """Noisy icosphere: rocks, foliage clumps, bushes, clouds."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=r)
    off = Vector((seed * 13.1, seed * 7.7, seed * 3.3))
    for v in bm.verts:
        n = mnoise.noise(v.co * (1.3 / max(r, 1e-3)) + off)
        v.co *= 1.0 + rough * n
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    return _new(name, bm, loc, (0, 0, seed * 47.0), material, None if flat else 180)


def torus(name, R=1.0, r=0.1, loc=(0, 0, 0), rot=(0, 0, 0), material=None, n=24, m=8, arc=360.0):
    bm = bmesh.new()
    n, m = segs(n), max(4, segs(m))
    closed = arc >= 359.9
    cols = n if closed else n + 1
    rings = []
    for i in range(cols):
        a = math.radians(arc) * i / n
        ring = []
        for j in range(m):
            b = 2 * math.pi * j / m
            ring.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        rings.append(ring)
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % cols]
        for j in range(m):
            bm.faces.new((a[j], b[j], b[(j + 1) % m], a[(j + 1) % m]))
    return _new(name, bm, loc, rot, material, 180)


def plane(name, size=(1, 1), loc=(0, 0, 0), rot=(0, 0, 0), material=None, cuts=1):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=cuts, y_segments=cuts, size=0.5)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
    return _new(name, bm, loc, rot, material)


def lathe(name, profile, loc=(0, 0, 0), rot=(0, 0, 0), material=None, n=24, cap=True):
    """Surface of revolution around Z from (radius, height) points, bottom to top: vases, lanterns, pillars, bowls."""
    bm = bmesh.new()
    n = segs(n)
    rings = []
    for (r, z) in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if cap:
        if profile[0][0] > 1e-4:
            bm.faces.new(reversed(rings[0]))
        if profile[-1][0] > 1e-4:
            bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return _new(name, bm, loc, rot, material, 45)


def extrude(name, outline, h=1.0, loc=(0, 0, 0), rot=(0, 0, 0), material=None):
    """Prism from a 2D outline [(x, y) ...] (counter-clockwise), extruded up by h: floors, walls from a plan, plaques."""
    bm = bmesh.new()
    bot = [bm.verts.new((x, y, 0)) for x, y in outline]
    top = [bm.verts.new((x, y, h)) for x, y in outline]
    bm.faces.new(reversed(bot))
    bm.faces.new(top)
    k = len(outline)
    for i in range(k):
        bm.faces.new((bot[i], bot[(i + 1) % k], top[(i + 1) % k], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new(name, bm, loc, rot, material)


def tube(name, path, r=0.05, material=None, n=8, loc=(0, 0, 0)):
    """Round pipe along a polyline [(x, y, z) ...]: ropes, branches, railings, stems."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(path) - 1)
    for p, c in zip(sp.points, path):
        p.co = (*c, 1.0)
    cu.bevel_depth = r
    cu.bevel_resolution = max(1, n // 4)
    cu.use_fill_caps = True
    tmp = bpy.data.objects.new(name + "_c", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    me.materials.clear()
    me.materials.append(_m(material))
    return shade(ob, 60)


def wall(name, a, b, h=3.0, t=0.25, material=None, z=0.0, openings=()):
    """Straight wall from point a to point b (x, y). openings: [(start_m, width, sill, top)] doors / windows cut out."""
    a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
    length = (b - a).length
    ang = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
    parts = []
    cuts = sorted(openings)
    x = 0.0
    for (s, w, sill, top) in cuts:
        if s > x:
            parts.append((x, s, 0.0, h))
        if sill > 0:
            parts.append((s, s + w, 0.0, sill))
        if top < h:
            parts.append((s, s + w, top, h))
        x = s + w
    if x < length:
        parts.append((x, length, 0.0, h))
    bm = bmesh.new()
    for (x0, x1, z0, z1) in parts:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0)
            v.co.y *= t
            v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    return _new(name, bm, (a.x, a.y, z), (0, 0, ang), material)


def roof(name, w, d, h, loc=(0, 0, 0), rot=(0, 0, 0), material=None, eave=0.6, curve=1.6, lift=0.0, thick=0.12, n=20):
    """Hip roof over a w x d rectangle (ridge along the long side). curve > 1 = concave Chinese profile, lift = upturned
    corners (飞檐) in metres. `loc` is the centre of the eave line."""
    bm = bmesh.new()
    W, D = w / 2 + eave, d / 2 + eave
    short = min(W, D)
    nx, ny = segs(n), segs(n)
    grid = []
    for iy in range(ny + 1):
        row = []
        for ix in range(nx + 1):
            # denser sampling near the eaves where the curve lives
            u, v = ix / nx * 2 - 1, iy / ny * 2 - 1
            x, y = W * math.copysign(abs(u) ** 0.85, u), D * math.copysign(abs(v) ** 0.85, v)
            ea, eb = W - abs(x), D - abs(y)
            s = min(ea, eb) / short
            z = h * (s ** curve)
            if lift > 0:
                c = max(0.0, 1.0 - abs(ea - eb) / (short * 0.6))
                z += lift * ((1 - s) ** 3) * (c ** 2)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
    ob = _new(name, bm, loc, rot, material)
    if thick > 0:
        m = ob.modifiers.new("solid", "SOLIDIFY")
        m.thickness = thick
        m.offset = -1.0
    return shade(ob, 50)


def stairs(name, w=2.0, steps=5, rise=0.16, run=0.3, loc=(0, 0, 0), rot=(0, 0, 0), material=None):
    """Steps climbing along +Y, starting at loc."""
    bm = bmesh.new()
    for i in range(steps):
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x *= w
            v.co.y = i * run + (v.co.y + 0.5) * (run * (steps - i))
            v.co.z = (v.co.z + 0.5) * rise + i * rise
    return _new(name, bm, loc, rot, material)


def _wall_rects(length, h, cuts):
    """A wall of length x h with openings [(start, width, sill, top)] cut out -> rectangles (u0, u1, z0, z1)."""
    parts, u = [], 0.0
    for (s, w, sill, top) in sorted(cuts):
        if s > u:
            parts.append((u, s, 0.0, h))
        if sill > 0:
            parts.append((s, s + w, 0.0, sill))
        if top < h:
            parts.append((s, s + w, top, h))
        u = s + w
    if u < length:
        parts.append((u, length, 0.0, h))
    return parts


def room(name, size=(8.0, 6.0, 3.0), loc=(0, 0, 0), wall="plaster", floor="floor", ceiling="ceiling", openings=(), trim=None, trim_w=0.07):
    """An interior built like a stage set (室内场景): floor, four walls and ceiling whose faces look INWARD only.
    The player inside sees a closed room and collides with it; a camera that ends up outside the room looks straight
    through the wall (back faces are not drawn, and the camera does not collide with the shell), so every shot of the
    vocabulary also works indoors. Mark posts, beams, lattices you add along the walls with shell() as well.
    size = inner size (x, y, z) in metres; loc = centre of the floor (keep z a few cm above 0: the level has a ground).
    openings: [(side, start, width, sill, top)] doors / windows. side: "N" (+Y wall), "S" (-Y), "E" (+X), "W" (-X);
    start = metres from the wall's LEFT end as seen from inside the room. Light really shines through them.
    trim: material of the frames around the openings (None = no frames). ceiling=None leaves the room open to the sky.
    Returns the list of parts (put them into export_set)."""
    W, D, H = size
    x0, y0, z0 = loc
    frames = {  # side -> (wall length, function (u, z) -> world point, outward normal)
        "N": (W, lambda u, z: (x0 - W / 2 + u, y0 + D / 2, z0 + z), (0, 1)),
        "S": (W, lambda u, z: (x0 + W / 2 - u, y0 - D / 2, z0 + z), (0, -1)),
        "E": (D, lambda u, z: (x0 + W / 2, y0 + D / 2 - u, z0 + z), (1, 0)),
        "W": (D, lambda u, z: (x0 - W / 2, y0 - D / 2 + u, z0 + z), (-1, 0)),
    }
    parts = []
    bm = bmesh.new()
    for side, (length, at, _) in frames.items():
        cuts = [o[1:] for o in openings if o[0] == side]
        for (u0, u1, a, b) in _wall_rects(length, H, cuts):
            # counter-clockwise as seen from inside = the normal points into the room
            bm.faces.new([bm.verts.new(at(u0, a)), bm.verts.new(at(u1, a)), bm.verts.new(at(u1, b)), bm.verts.new(at(u0, b))])
    parts.append(_new(name + "_walls", bm, material=wall))
    bm = bmesh.new()
    c = [(x0 - W / 2, y0 - D / 2), (x0 + W / 2, y0 - D / 2), (x0 + W / 2, y0 + D / 2), (x0 - W / 2, y0 + D / 2)]
    bm.faces.new([bm.verts.new((x, y, z0)) for x, y in c])
    floor_ob = _new(name + "_floor", bm, material=floor)
    if ceiling:
        bm = bmesh.new()
        bm.faces.new([bm.verts.new((x, y, z0 + H)) for x, y in reversed(c)])
        parts.append(_new(name + "_ceiling", bm, material=ceiling))
    if trim:
        t = trim_w
        for i, (side, s, w, sill, top) in enumerate(openings):
            length, at, n = frames[side]
            a, b = Vector(at(s, 0)), Vector(at(s + w, 0))
            ang = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
            mid = (a + b) / 2
            depth = 0.16
            for k, u in enumerate((s, s + w)):
                p = at(u, sill)
                parts.append(box("%s_trim%d_j%d" % (name, i, k), (t, depth, top - sill), (p[0], p[1], p[2]), (0, 0, ang), trim))
            parts.append(box("%s_trim%d_top" % (name, i), (w + t, depth, t), (mid.x, mid.y, z0 + top), (0, 0, ang), trim))
            if sill > 0:
                parts.append(box("%s_trim%d_sill" % (name, i), (w + t * 2, depth + 0.06, t * 0.7), (mid.x, mid.y, z0 + sill - t * 0.7), (0, 0, ang), trim))
    shell(parts)
    return parts + [floor_ob]


def shell(parts):
    """Mark parts as belonging to a room's shell (walls, ceiling, posts, beams, window lattices): the camera does not
    collide with them, so it can stand outside the room and look in. export_set() puts them into a mesh of their own."""
    for ob in parts:
        ob["si_shell"] = 1
    return parts


def one_sided(parts, toward):
    """Things mounted on the walls of a room() — posters, signs, plates, clocks, a whiteboard: keep only the faces that
    look toward the point `toward` (x, y[, z]), normally the middle of the room. Like the walls themselves they then
    cannot be seen from behind, so a camera that stands outside the room does not find them floating in the air.
    (Text 3D lettering never shows its back.) Returns the parts."""
    t = Vector(tuple(toward) + ((1.5,) if len(toward) == 2 else ()))
    bpy.context.view_layer.update()
    for ob in parts:
        if ob.type != "MESH":
            continue
        M = ob.matrix_world
        N = M.to_3x3().inverted().transposed()
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        dead = [f for f in bm.faces if (N @ f.normal).dot(t - M @ f.calc_center_median()) <= 1e-6]
        if dead:
            bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(ob.data)
        bm.free()
    return parts


def lattice(name, size=(1.6, 1.1), loc=(0, 0, 0), rot=(0, 0, 0), material=None, nx=5, ny=3, bar=0.03, depth=0.03, frame=0.05):
    """A window / door lattice (花格窗): a frame and a grid of thin bars in the X-Z plane, `loc` = centre of the bottom
    edge. Light falls through it and draws its pattern on the floor."""
    w, h = size
    bm = bmesh.new()

    def bar_box(cx, cz, sx, sz):
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x = cx + v.co.x * sx
            v.co.y = v.co.y * depth
            v.co.z = cz + v.co.z * sz
    for cx in (-w / 2 + frame / 2, w / 2 - frame / 2):
        bar_box(cx, h / 2, frame, h)
    for cz in (frame / 2, h - frame / 2):
        bar_box(0.0, cz, w, frame)
    for i in range(1, nx):
        bar_box(-w / 2 + w * i / nx, h / 2, bar, h - frame)
    for j in range(1, ny):
        bar_box(0.0, h * j / ny, w - frame, bar)
    return _new(name, bm, loc, rot, material)


# ----------------------------------------------------------------------------- nature (low-poly, seeded)
def tree(name, h=5.0, loc=(0, 0, 0), kind="round", trunk="bark", leaf="leaf", seed=0):
    """kind: round (阔叶) | cypress (柏) | pine (松) | willow-ish 'drop'. Returns the list of parts."""
    rnd = random.Random(seed)
    x, y, z = loc
    parts = []
    if kind == "cypress":
        parts.append(cyl(name + "_trunk", 0.09 * h / 5, h * 0.22, (x, y, z), material=trunk, n=8, r2=0.07 * h / 5))
        parts.append(lathe(name + "_crown", [(0.02, h * 0.16), (0.2 * h / 5 * 2.6, h * 0.30), (0.2 * h / 5 * 3.0, h * 0.48), (0.2 * h / 5 * 2.2, h * 0.75), (0.02, h)],
                           (x, y, z), material=leaf, n=9))
        parts[-1].rotation_euler.z = rnd.random() * 6.28
        return parts
    if kind == "pine":
        parts.append(cyl(name + "_trunk", 0.12 * h / 5, h * 0.9, (x, y, z), material=trunk, n=8, r2=0.03))
        for i in range(4):
            t = i / 4
            parts.append(cone(name + "_tier%d" % i, r=h * (0.30 - 0.055 * i), h=h * 0.30, loc=(x, y, z + h * (0.22 + 0.19 * i)), material=leaf, n=8))
        return parts
    parts.append(cyl(name + "_trunk", 0.13 * h / 5, h * 0.55, (x, y, z), material=trunk, n=8, r2=0.08 * h / 5))
    k = 5 if kind == "round" else 7
    for i in range(k):
        a = rnd.random() * 6.28
        rr = rnd.uniform(0.0, 0.22) * h
        cz = z + h * rnd.uniform(0.55, 0.85)
        sc = (1, 1, 0.8) if kind == "round" else (0.8, 0.8, 1.4)
        parts.append(blob(name + "_leaf%d" % i, h * rnd.uniform(0.18, 0.27), (x + math.cos(a) * rr, y + math.sin(a) * rr, cz), leaf, 1, 0.22, seed * 10 + i, sc))
    return parts


def bamboo(name, h=6.0, loc=(0, 0, 0), stalk="bamboo", leaf="bamboo_leaf", seed=0, count=5, spread=0.5):
    """A clump of bamboo stalks with leaf sprays."""
    rnd = random.Random(seed)
    x, y, z = loc
    parts = []
    for i in range(count):
        a, rr = rnd.random() * 6.28, rnd.random() * spread
        bx, by = x + math.cos(a) * rr, y + math.sin(a) * rr
        hh = h * rnd.uniform(0.7, 1.05)
        lean = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05))
        pts, joints = [], 7
        for j in range(joints + 1):
            t = j / joints
            pts.append((bx + lean[0] * hh * t * t, by + lean[1] * hh * t * t, z + hh * t))
        parts.append(tube("%s_s%d" % (name, i), pts, 0.03 + 0.012 * rnd.random(), stalk, 6))
        for j in range(3, joints + 1):
            px, py, pz = pts[j]
            for _ in range(2):
                la = rnd.random() * 6.28
                lf = plane("%s_l%d_%d" % (name, i, len(parts)), (0.14, 0.75), (px + math.cos(la) * 0.3, py + math.sin(la) * 0.3, pz - 0.1), material=leaf)
                lf.rotation_euler = Euler((math.radians(rnd.uniform(40, 75)), 0, la + math.pi / 2))
                parts.append(lf)
    return parts


def rock(name, r=0.5, loc=(0, 0, 0), material="rock", seed=0, flat=0.7):
    return blob(name, r, loc, material, 2, 0.35, seed, (1, 1, flat))


def scatter(fn, count, area, seed=0, avoid=(), min_dist=0.0, **kw):
    """Call fn(i, x, y) at `count` random spots in area (x0, y0, x1, y1), skipping circles in avoid [(x, y, r)]."""
    rnd = random.Random(seed)
    out, pts, tries = [], [], 0
    while len(pts) < count and tries < count * 40:
        tries += 1
        x, y = rnd.uniform(area[0], area[2]), rnd.uniform(area[1], area[3])
        if any((x - ax) ** 2 + (y - ay) ** 2 < ar * ar for ax, ay, ar in avoid):
            continue
        if min_dist and any((x - px) ** 2 + (y - py) ** 2 < min_dist ** 2 for px, py in pts):
            continue
        pts.append((x, y))
        r = fn(len(pts) - 1, x, y, **kw)
        out.extend(r if isinstance(r, (list, tuple)) else [r])
    return out


# ----------------------------------------------------------------------------- kit: paths, water, Chinese architecture
def place(parts, loc=(0, 0, 0), yaw=0.0):
    """Turn a group of parts around the world origin (yaw in degrees, counter-clockwise seen from above) and then move
    it: build a thing at the origin, then place() it where it belongs."""
    M = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    for ob in parts:
        ob.matrix_basis = M @ ob.matrix_basis
    return parts


# ----------------------------------------------------------------------------- ready-made models (3D generation, libraries)
def _face_colors(me):
    """Linear RGB colour of every polygon: its texture sampled at the polygon's centre, else the material's colour."""
    import numpy as np
    uv = me.uv_layers.active.data if me.uv_layers.active else None
    cache = {}

    def source(m):
        if m is None:
            return None, (0.6, 0.6, 0.6)
        if m.name in cache:
            return cache[m.name]
        img, col = None, tuple(m.diffuse_color[:3])
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
        inp = bsdf.inputs.get("Base Color") if bsdf else None
        if inp is not None:
            col = tuple(inp.default_value[:3])
            node, hops = (inp.links[0].from_node if inp.is_linked else None), 0
            while node is not None and node.type != "TEX_IMAGE" and hops < 6:       # through mix / multiply nodes
                node, hops = next((i.links[0].from_node for i in node.inputs if i.is_linked), None), hops + 1
            if node is not None and node.type == "TEX_IMAGE" and node.image and node.image.size[0] > 0:
                im = node.image
                w, h = im.size
                px = np.empty(w * h * 4, dtype=np.float32)
                im.pixels.foreach_get(px)
                img = (px.reshape(h, w, 4), (not im.is_float) and im.colorspace_settings.name != "Non-Color")
        cache[m.name] = (img, col)
        return cache[m.name]

    out = []
    for p in me.polygons:
        m = me.materials[p.material_index] if len(me.materials) > p.material_index else None
        img, col = source(m)
        if img is not None and uv is not None:
            px, srgb = img
            u = sum(uv[i].uv[0] for i in p.loop_indices) / p.loop_total
            v = sum(uv[i].uv[1] for i in p.loop_indices) / p.loop_total
            h, w = px.shape[:2]
            c = px[int((v % 1.0) * (h - 1)), int((u % 1.0) * (w - 1)), :3]
            out.append([float(x) ** 2.2 for x in c] if srgb else [float(x) for x in c])
        else:
            out.append(list(col))
    return out


def load_model(path, name=None, loc=(0, 0, 0), yaw=0.0, height=None, colors=8, material=None):
    """Bring a ready-made model into the scene: the output of a 3D generation model (text-to-3D, image-to-3D) or a model
    from a library. Formats: .glb .gltf .fbx .obj .ply .stl.
    Everything in the file is joined into ONE mesh, stood on the ground at `loc` (centre of its footprint), turned by
    `yaw` (degrees) and scaled to `height` metres (None = keep its size).
    Looks: the texture is reduced to `colors` flat colours (one material each) so the model fits the look of the kit and
    needs no texture in Unreal; material=<name> paints it with one material of the scene instead.
    Returns [object]: pass it to export_set() / export_prop() like any other list of parts."""
    import numpy as np
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    name = name or os.path.splitext(os.path.basename(path))[0]
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=path)
    else:
        raise ValueError("load_model: unsupported format '%s' (use glb, gltf, fbx, obj, ply or stl)" % ext)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    cols = []
    for o in new:
        if o.type != "MESH":
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0:
            me.flip_normals()
        cols += _face_colors(me)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    if not bm.faces:
        bm.free()
        raise ValueError("load_model: no mesh in " + path)
    # stand it on the ground at the origin, scale to the wanted height
    lo = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
    hi = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))
    k = (float(height) / max(hi.z - lo.z, 1e-6)) if height else 1.0
    off = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for v in bm.verts:
        v.co = (v.co - off) * k
    bm.faces.ensure_lookup_table()
    mats = []
    if material is not None:
        mats = [_m(material)]
    else:
        C = np.clip(np.array(cols, dtype=np.float64), 0.0, 1.0)
        X = np.sqrt(C)                                   # cluster in a roughly perceptual space
        n = max(1, min(int(colors), len(X)))
        cent = X[np.argsort(X.sum(1))[np.linspace(0, len(X) - 1, n).astype(int)]].copy()
        lab = np.zeros(len(X), dtype=int)
        for _ in range(12):                              # k-means, seeded along brightness (deterministic)
            lab = ((X[:, None, :] - cent[None, :, :]) ** 2).sum(2).argmin(1)
            for j in range(n):
                if (lab == j).any():
                    cent[j] = X[lab == j].mean(0)
        used = sorted(set(int(j) for j in lab))
        for j in used:
            mats.append(mat("%s_c%d" % (name, len(mats)), tuple(float(x) for x in C[lab == j].mean(0)), rough=0.8, noise=0.06))
        for f, j in zip(bm.faces, lab):
            f.material_index = used.index(int(j))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_basis = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    return [shade(ob, 50)]


def _smooth_line(points, per=6):
    """Catmull-Rom through 2D points -> denser polyline."""
    pts = [Vector((p[0], p[1])) for p in points]
    if len(pts) < 3:
        return pts
    out = []
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return out


def path(name, points, width=2.0, material="earth", z=0.04, smooth=True, jitter=0.0, seed=0):
    """A ribbon on the ground along a polyline [(x, y) ...]: 小路、溪流、田埂. z = height of its surface."""
    rnd = random.Random(seed)
    line = _smooth_line(points) if smooth else [Vector((p[0], p[1])) for p in points]
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(line):
        a = line[max(i - 1, 0)]
        b = line[min(i + 1, len(line) - 1)]
        t = (b - a).normalized()
        n = Vector((-t.y, t.x))
        w = width / 2 * (1.0 + (rnd.uniform(-jitter, jitter) if jitter else 0.0))
        rows.append((bm.verts.new((p.x + n.x * w, p.y + n.y * w, z)), bm.verts.new((p.x - n.x * w, p.y - n.y * w, z))))
    for (l0, r0), (l1, r1) in zip(rows, rows[1:]):
        bm.faces.new((r0, r1, l1, l0))
    return _new(name, bm, material=material)


def pond(name, loc=(0, 0, 0), r=3.0, water="water", bank="grass", rocks="rock", seed=0, squash=0.75):
    """A still pond: water surface, a low bank, rocks on the bank — and an invisible ring so nobody walks on the water.
    Returns the visible parts."""
    rnd = random.Random(seed)
    x, y, z = loc
    parts = [cyl(name + "_water", r, 0.02, (x, y, z + 0.05), material=water, n=28)]
    parts[-1].scale = (1.0, squash, 1.0)
    bk = torus(name + "_bank", R=r + 0.3, r=0.5, loc=(x, y, z - 0.03), material=bank, n=28, m=8)
    bk.scale = (1.0, squash, 0.42)
    parts.append(bk)
    for i in range(9):
        a = rnd.random() * 6.28
        parts.append(rock("%s_rock%d" % (name, i), rnd.uniform(0.22, 0.5), (x + math.cos(a) * (r + 0.25), y + math.sin(a) * (r + 0.25) * squash, z + 0.16), rocks, seed * 7 + i))
    blocker(name + "_block", ring((x, y), r + 0.15, 14, squash), h=2.5)
    return parts


def reeds(name, loc=(0, 0, 0), count=7, h=1.1, spread=0.5, material="reed", seed=0):
    """A tuft of reeds / tall grass (thin leaning blades)."""
    rnd = random.Random(seed)
    x, y, z = loc
    bm = bmesh.new()
    for i in range(count):
        a, rr = rnd.random() * 6.28, rnd.random() * spread
        bx, by = x + math.cos(a) * rr, y + math.sin(a) * rr
        hh = h * rnd.uniform(0.6, 1.1)
        la = rnd.random() * 6.28
        lean = rnd.uniform(0.1, 0.35) * hh
        w = 0.035
        dx, dy = math.cos(la + 1.57) * w, math.sin(la + 1.57) * w
        tip = (bx + math.cos(la) * lean, by + math.sin(la) * lean, z + hh)
        mid = (bx + math.cos(la) * lean * 0.35, by + math.sin(la) * lean * 0.35, z + hh * 0.6)
        v = [bm.verts.new((bx - dx, by - dy, z)), bm.verts.new((bx + dx, by + dy, z)),
             bm.verts.new((mid[0] + dx, mid[1] + dy, mid[2])), bm.verts.new((mid[0] - dx, mid[1] - dy, mid[2])), bm.verts.new(tip)]
        bm.faces.new((v[0], v[1], v[2], v[3]))
        bm.faces.new((v[3], v[2], v[4]))
    return _new(name, bm, material=material)


def blocker(name, points, h=3.0, closed=True, t=0.2, camera=False):
    """Invisible walls (空气墙) along the polyline [(x, y) ...]: they keep the player inside the part of the scene that
    was actually built (a booth visitor must not be able to walk off into the void) and out of water. Not drawn in the
    game, no shadow. The camera passes through them — except with camera=True: use that around thickets (bamboo,
    bushes, reeds) so that neither the follow camera nor a story shot ever ends up inside the leaves."""
    n = len(points)
    for i in range(n if closed else n - 1):
        w = wall("%s_%d" % (name, i), points[i], points[(i + 1) % n], h, t, "blocker", z=-0.3)
        w.hide_render = True
        if camera:
            w["si_cam"] = 1
        BLOCKERS.append(w)
    return BLOCKERS


def ring(center, r, n=16, squash=1.0):
    """Corner points of a circle / ellipse (for blocker(), scatter areas ...)."""
    return [(center[0] + math.cos(2 * math.pi * i / n) * r, center[1] + math.sin(2 * math.pi * i / n) * r * squash) for i in range(n)]


def lantern_stone(name, loc=(0, 0, 0), h=1.5, stone="stone", glow="paper_glow"):
    """石灯笼: base, shaft, light box with glowing panels, cap. Returns the parts (export it as a prop with light=...)."""
    x, y, z = loc
    k = h / 1.5
    parts = [cyl(name + "_base", 0.30 * k, 0.14 * k, (x, y, z), material=stone, n=8),
             cyl(name + "_shaft", 0.11 * k, 0.72 * k, (x, y, z + 0.14 * k), material=stone, n=8),
             box(name + "_table", (0.50 * k, 0.50 * k, 0.07 * k), (x, y, z + 0.86 * k), material=stone),
             box(name + "_glow", (0.30 * k, 0.30 * k, 0.26 * k), (x, y, z + 0.93 * k), material=glow)]
    for i, (dx, dy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        parts.append(box("%s_post%d" % (name, i), (0.05 * k, 0.05 * k, 0.26 * k), (x + dx * 0.16 * k, y + dy * 0.16 * k, z + 0.93 * k), material=stone))
    parts.append(lathe(name + "_cap", [(0.40 * k, 0.0), (0.34 * k, 0.07 * k), (0.12 * k, 0.2 * k), (0.05 * k, 0.24 * k), (0.07 * k, 0.3 * k), (0.0, 0.36 * k)],
                       (x, y, z + 1.19 * k), material=stone, n=4))
    parts[-1].rotation_euler.z = math.radians(45)
    return parts


def capped_wall(name, a, b, h=2.8, t=0.4, material="plaster", cap="tile", openings=()):
    """院墙: a straight wall from a to b with a tiled cap. openings as in wall(). Returns the parts."""
    parts = [wall(name, a, b, h, t, material, openings=openings)]
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    length = math.hypot(bx - ax, by - ay)
    ang = math.degrees(math.atan2(by - ay, bx - ax))
    mx, my = (ax + bx) / 2, (ay + by) / 2
    bm = bmesh.new()
    prof = [(-t * 0.95, 0.0), (t * 0.95, 0.0), (t * 0.55, 0.14), (0.0, 0.3), (-t * 0.55, 0.14)]
    f0 = [bm.verts.new((-length / 2, py, pz)) for py, pz in prof]
    f1 = [bm.verts.new((length / 2, py, pz)) for py, pz in prof]
    k = len(prof)
    for i in range(k):
        bm.faces.new((f0[i], f1[i], f1[(i + 1) % k], f0[(i + 1) % k]))
    bm.faces.new(reversed(f0))
    bm.faces.new(f1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    parts.append(_new(name + "_cap", bm, (mx, my, h), (0, 0, ang), cap))
    return parts


def hall(name, w=10.0, d=6.0, h=3.4, platform=0.5, bays=3, roof_h=2.2, eave=1.0, lift=0.5, front="lattice", door_bay=None, back="wall",
         sides="wall", mid_door=0.0, steps=True, pillar="wood_red", wall_mat="plaster", roof_mat="tile", base="stone", trim="wood_dark",
         glow=None):
    """A timber-frame Chinese building (殿堂、厢房、山门、亭): stone platform with steps, pillars front and back, beams,
    walls, hip roof with upturned eaves. Built at the origin with its FRONT looking along -Y; use place() to put it
    somewhere else / turn it.
      bays       pillar intervals across the front
      front      "lattice" (lattice doors in every bay) | "wall" | "open"
      door_bay   index of a front bay that stays open as the doorway (None = closed front; with "open" it is ignored)
      back/sides "wall" | "open"
      mid_door   > 0: a wall along the middle with a doorway this wide (山门: put door-leaf props into it)
      glow       material name: paper behind the lattices glows as if a lamp burned inside
    Returns (parts, info); info = {"door": (x, y, z) of the middle doorway's threshold, "floor": platform height, ...}."""
    parts = []
    P = platform
    parts.append(box(name + "_platform", (w + 1.7, d + 1.7, P), (0, 0, 0), material=base))
    bay = w / bays
    n_steps = max(1, int(math.ceil(P / 0.17)))
    run = 0.32
    if steps and P > 0.05:
        parts.append(stairs(name + "_steps", w=bay + 0.8, steps=n_steps, rise=P / n_steps, run=run, loc=(0, -(d / 2 + 0.85) - n_steps * run, 0), material=base))
    for row, y in (("f", -d / 2), ("b", d / 2)):
        for i in range(bays + 1):
            x = -w / 2 + i * bay
            parts.append(cyl("%s_pb_%s%d" % (name, row, i), 0.25, 0.12, (x, y, P), material=base, n=10))
            parts.append(cyl("%s_p_%s%d" % (name, row, i), 0.17, h - 0.12, (x, y, P + 0.12), material=pillar, n=12))
        parts.append(box("%s_beam_%s" % (name, row), (w + 0.5, 0.2, 0.32), (0, y, P + h - 0.32), material=pillar))
        parts.append(box("%s_beam2_%s" % (name, row), (w + 0.2, 0.14, 0.14), (0, y, P + h - 0.62), material=trim))
    for sx in (-1, 1):
        parts.append(box("%s_beam_s%d" % (name, sx), (0.2, d + 0.3, 0.32), (sx * w / 2, 0, P + h - 0.32), material=pillar))
    top = h - 0.62
    if back == "wall":
        parts.append(wall(name + "_back", (-w / 2, d / 2), (w / 2, d / 2), top, 0.18, wall_mat, z=P))
    if sides == "wall":
        for sx in (-1, 1):
            parts.append(wall("%s_side%d" % (name, sx), (sx * w / 2, -d / 2), (sx * w / 2, d / 2), top, 0.18, wall_mat, z=P))
    if mid_door > 0:
        parts.append(wall(name + "_mid", (-w / 2, 0), (w / 2, 0), top, 0.24, wall_mat, z=P, openings=[(w / 2 - mid_door / 2, mid_door, 0.0, min(top - 0.25, 2.9))]))
        parts.append(box(name + "_sill", (mid_door + 0.3, 0.3, 0.1), (0, 0, P), material=trim))
    if front in ("lattice", "wall"):
        for i in range(bays):
            if door_bay is not None and i == door_bay:
                continue
            cx = -w / 2 + (i + 0.5) * bay
            if front == "wall":
                parts.append(wall("%s_front%d" % (name, i), (cx - bay / 2, -d / 2), (cx + bay / 2, -d / 2), top, 0.18, wall_mat, z=P))
                continue
            skirt = 0.85
            parts.append(box("%s_skirt%d" % (name, i), (bay - 0.36, 0.08, skirt), (cx, -d / 2, P), material=pillar))
            parts.append(lattice("%s_lat%d" % (name, i), (bay - 0.36, top - skirt), (cx, -d / 2, P + skirt), material=trim, nx=max(4, int(bay * 2.2)), ny=max(3, int((top - skirt) * 2.0))))
            if glow:
                parts.append(box("%s_paper%d" % (name, i), (bay - 0.44, 0.02, top - skirt - 0.08), (cx, -d / 2 + 0.05, P + skirt + 0.04), material=glow))
            else:
                parts.append(box("%s_paper%d" % (name, i), (bay - 0.44, 0.02, top - skirt - 0.08), (cx, -d / 2 + 0.05, P + skirt + 0.04), material=wall_mat))
        if door_bay is not None:
            # the dark of the interior behind the open doorway
            cx = -w / 2 + (door_bay + 0.5) * bay
            parts.append(box(name + "_doorway", (bay - 0.34, 0.06, top), (cx, -d / 2 + 0.6, P), material=trim))
    r = roof(name + "_roof", w + 0.7, d + 0.7, roof_h, (0, 0, P + h), material=roof_mat, eave=eave, curve=1.7, lift=lift)
    parts.append(r)
    ridge_w = max(0.6, (w - d) + 0.7) if w > d else 0.6
    parts.append(box(name + "_ridge", (ridge_w + 0.5, 0.26, 0.3), (0, 0, P + h + roof_h - 0.1), material=roof_mat))
    for sx in (-1, 1):
        parts.append(box("%s_ridge_end%d" % (name, sx), (0.22, 0.3, 0.5), (sx * (ridge_w / 2 + 0.25), 0, P + h + roof_h - 0.1), (0, sx * 18, 0), material=roof_mat))
    info = {"floor": P, "door": (0.0, 0.0 if mid_door > 0 else -d / 2, P), "bay": bay, "top": P + top, "eave_z": P + h}
    return parts, info


# ----------------------------------------------------------------------------- modifiers
def bevel(ob, width=0.02, n=2):
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width, m.segments, m.limit_method = width, n, "ANGLE"
    return ob


def subdiv(ob, levels=1):
    m = ob.modifiers.new("subd", "SUBSURF")
    m.levels = m.render_levels = levels
    return shade(ob, 180)


def solidify(ob, t=0.05):
    m = ob.modifiers.new("solid", "SOLIDIFY")
    m.thickness = t
    return ob


def array(ob, count, offset):
    m = ob.modifiers.new("array", "ARRAY")
    m.count = count
    m.use_relative_offset, m.use_constant_offset = False, True
    m.constant_offset_displace = offset
    return ob


def mirror(ob, axis="X"):
    m = ob.modifiers.new("mirror", "MIRROR")
    m.use_axis = (axis == "X", axis == "Y", axis == "Z")
    return ob


def cut(ob, cutter, keep_cutter=False):
    """Boolean difference (windows, doorways, bowls)."""
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.operation, m.object, m.solver = "DIFFERENCE", cutter, "EXACT"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(m)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    if not keep_cutter:
        bpy.data.objects.remove(cutter)
    return ob


def displace(ob, strength=0.1, scale=1.0, seed=0):
    """Push vertices along their normals by smooth noise (terrain, cloth folds, organic shapes)."""
    me = ob.data
    off = Vector((seed * 5.3, seed * 9.1, seed * 2.7))
    for v in me.vertices:
        v.co += v.normal * (mnoise.noise(v.co * scale + off) * strength)
    return ob


# ----------------------------------------------------------------------------- baking / export
def _bake(name, objs, origin=(0, 0, 0), max_tris=None):
    """Merge objects (modifiers applied, world transforms baked) into one triangulated mesh object at `origin`."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mats = []
    for o in objs:
        if o.type != "MESH":
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0:
            me.flip_normals()
        remap = []
        for m in me.materials:
            m = m or _m(None)
            if m not in mats:
                mats.append(m)
            remap.append(mats.index(m))
        if remap:
            for p in me.polygons:
                p.material_index = remap[min(p.material_index, len(remap) - 1)]
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(origin))
    bmesh.ops.triangulate(bm, faces=bm.faces)
    # box-projected UVs, 1 UV unit = 1 m (lets Unreal tile detail textures; no unwrap needed for flat colours)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co
            l[uv].uv = (c.y, c.z) if ax == 0 else ((c.x, c.z) if ax == 1 else (c.x, c.y))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    tris = len(me.polygons)
    if max_tris and tris > max_tris:
        d = ob.modifiers.new("dec", "DECIMATE")
        d.ratio = max_tris / tris
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear()
        ob.data = me2
        bpy.data.meshes.remove(me)
        me = me2
    return ob


def _export_fbx(ob, path):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, use_mesh_modifiers=False, mesh_smooth_type="OFF",
                             add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_UNITS", global_scale=1.0,
                             apply_unit_scale=True, use_tspace=False)


def ue_pos(p):
    """Blender metres -> Unreal centimetres (Y mirrored)."""
    return [round(p[0] * 100, 2), round(-p[1] * 100, 2), round(p[2] * 100, 2)]


def ue_yaw(deg):
    """Yaw of something whose front is Blender -Y rotated by `deg` around Z  ->  Unreal yaw (front = +X)."""
    return round(((90.0 - deg) + 180.0) % 360.0 - 180.0, 2)


def export_set(name, objs, out_dir, collide=True, keep=False, max_tris=None, camera=True):
    """Static scenery, merged into one mesh in scene coordinates (collision = its own triangles).
    Parts of a room shell (room(), shell()) go into a second mesh `<name>_Shell` that the camera passes through."""
    groups = [(name, [o for o in objs if not o.get("si_shell")], camera), (name + "_Shell", [o for o in objs if o.get("si_shell")], False)]
    for nm, group, cam in groups:
        if not group:
            continue
        ob = _bake(nm, group, (0, 0, 0), max_tris or TIER["set_tris"])
        _export_fbx(ob, os.path.join(out_dir, nm + ".fbx"))
        entry = {"name": nm, "file": nm + ".fbx", "collide": bool(collide), "tris": len(ob.data.polygons), "materials": [m.name for m in ob.data.materials]}
        if not cam:
            entry["camera"] = False
        LAYOUT["meshes"].append(entry)
        bpy.data.objects.remove(ob)
    return name


def export_prop(pid, objs, out_dir, pivot=None, yaw=0.0, collide=True, mesh=None, max_tris=None, **props):
    """A prop that the story refers to by id (interact / show / hide / open / light ...). Exported in its own frame:
    origin = pivot (default: centre of the footprint on the ground). Several props can share one mesh (`mesh=`).
    props: prompt="查看", examine="...", light=(r, g, b, intensity, radius[, on]), hidden=True, open_angle=90 ..."""
    name = mesh or ("SM_" + pid)
    bpy.context.view_layer.update()                  # world matrices of freshly made parts are stale until then
    xs = [(o.matrix_world @ Vector(c)) for o in objs if o.type == "MESH" for c in o.bound_box]
    lo = Vector((min(v.x for v in xs), min(v.y for v in xs), min(v.z for v in xs)))
    hi = Vector((max(v.x for v in xs), max(v.y for v in xs), max(v.z for v in xs)))
    if pivot is None:
        pivot = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)
    if not any(m["name"] == name for m in LAYOUT["meshes"]):
        # bake in the prop's own frame: undo its yaw so the same mesh can be placed at any rotation
        ob = _bake(name, objs, pivot, max_tris or TIER["prop_tris"])
        if yaw:
            ob.data.transform(Matrix.Rotation(math.radians(-yaw), 4, "Z"))
        _export_fbx(ob, os.path.join(out_dir, name + ".fbx"))
        LAYOUT["meshes"].append({"name": name, "file": name + ".fbx", "collide": bool(collide), "tris": len(ob.data.polygons),
                                 "materials": [m.name for m in ob.data.materials], "prop": True})
        bpy.data.objects.remove(ob)
    LAYOUT["props"].append(dict({"id": pid, "mesh": name, "loc": ue_pos(pivot), "yaw": round(-yaw, 2), "collide": bool(collide),
                                 "size": [round((hi.x - lo.x) * 100), round((hi.y - lo.y) * 100), round((hi.z - lo.z) * 100)]}, **props))
    return pid


def marker(mid, loc, face=None, yaw=None, kind="marker", **extra):
    """A named spot for the script: where a character stands (站位), where the camera is (kind="camera"), where the
    player starts (kind="spawn"). Direction: `face=(x, y)` look at that point, or `yaw` in degrees (0 = looking along -Y).
    A camera marker takes face=(x, y, z) and fov=<horizontal degrees> (default 45). With `fixed: true` the camera focuses on
    that face point, so aim at the thing that must be sharp (focus=<cm> overrides). save_layout() renders what each
    camera marker sees (cam_<id>.png, with grey stand-ins on the character marks) so the framing can be checked at once."""
    loc = tuple(loc) + ((0.0,) if len(loc) == 2 else ())
    if face is not None:
        y = math.degrees(math.atan2(-(face[1] - loc[1]), face[0] - loc[0]))
        if kind == "camera" and len(face) > 2:
            d = math.hypot(face[0] - loc[0], face[1] - loc[1])
            extra["pitch"] = round(math.degrees(math.atan2(face[2] - loc[2], d)), 2)
            # the point the camera aims at is also what it focuses on (cm): a close-up of a small thing stays sharp
            extra.setdefault("focus", round(math.hypot(d, face[2] - loc[2]) * 100.0))
    else:
        y = ue_yaw(yaw or 0.0)
    LAYOUT["markers"].append(dict({"id": mid, "loc": ue_pos(loc), "yaw": round(y, 2), "kind": kind}, **extra))
    _SPOTS.append({"id": mid, "kind": kind, "loc": loc, "yaw": y, "pitch": extra.get("pitch", 0.0), "fov": extra.get("fov", 45.0)})
    return mid


def light(lid, loc, color=(1.0, 0.8, 0.55), intensity=8.0, radius=8.0, kind="point", face=None, cone=45.0, shadows=True, on=True):
    """A lamp of the set. intensity in candela (a candle ~1, a lantern ~8, a strong lamp ~60). radius in metres."""
    d = {"id": lid, "kind": kind, "loc": ue_pos(loc), "color": list(color), "intensity": intensity, "radius": round(radius * 100),
         "shadows": bool(shadows), "on": bool(on)}
    if kind == "spot":
        f = face or (loc[0], loc[1], 0.0)
        dx, dy, dz = f[0] - loc[0], -(f[1] - loc[1]), f[2] - loc[2]
        d.update(yaw=round(math.degrees(math.atan2(dy, dx)), 2), pitch=round(math.degrees(math.atan2(dz, math.hypot(dx, dy))), 2), cone=cone)
    LAYOUT["lights"].append(d)
    return lid


def text3d(tid, text, loc, size=0.5, face=None, yaw=0.0, color=(0.9, 0.8, 0.5), font="title", depth=0.03, vertical=False, emit=0.0,
           glow=None, metal=None, rough=None, back=False):
    """Lettering in the scene (匾额、招牌、路标). Built in Unreal with a Text 3D actor so Chinese always renders.
    `loc` = centre of the text; it reads from the side given by `face` / `yaw` (same rule as marker).
    size = height of one character in metres. glow: 0 = purely lit, 0.12 default, 0.3 readable at night, emit=True = shines.
    Lettering is only drawn for a camera in front of it (a sign on a wall does not show through the wall from outside);
    back=True keeps it visible, mirrored, from behind as well."""
    if face is not None:
        y = math.degrees(math.atan2(-(face[1] - loc[1]), face[0] - loc[0]))
    else:
        y = ue_yaw(yaw)
    LAYOUT["texts"].append({"id": tid, "text": text, "loc": ue_pos(loc), "yaw": round(y, 2), "size": round(size * 100, 1), "color": list(color),
                            "font": font, "depth": round(depth * 100, 2), "vertical": bool(vertical), "emit": emit})
    for k, v in (("glow", glow), ("metal", metal), ("rough", rough), ("back", back or None)):
        if v is not None:
            LAYOUT["texts"][-1][k] = v
    return tid


def save_layout(out_dir, scene_id, **meta):
    if BLOCKERS:
        for name, group, cam in (("SM_%s_Blockers" % scene_id, [o for o in BLOCKERS if not o.get("si_cam")], False),
                                 ("SM_%s_CamBlockers" % scene_id, [o for o in BLOCKERS if o.get("si_cam")], True)):
            if not group:
                continue
            export_set(name, group, out_dir, collide=True, max_tris=10 ** 7)
            LAYOUT["meshes"][-1]["hidden"] = True
            LAYOUT["meshes"][-1]["camera"] = cam            # does this invisible wall stop cameras as well?
        for o in BLOCKERS:
            o.hide_render = True
            o.hide_viewport = True
    LAYOUT_OUT = dict(LAYOUT, scene=scene_id, materials=MATS, tier=TIER["name"], **{k: v for k, v in meta.items() if k not in ("cam_previews", "figure")})
    p = os.path.join(out_dir, scene_id + ".layout.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(LAYOUT_OUT, f, ensure_ascii=False, indent=1)
    tris = sum(m["tris"] for m in LAYOUT["meshes"] if not m.get("hidden"))
    if meta.get("cam_previews", True):
        try:
            preview_cameras(out_dir, figure=float(meta.get("figure", 1.7)), night=str(meta.get("mood", "")).startswith("night"))
        except Exception as e:                          # a preview must never break the export
            print("SIBL_WARN: camera previews failed: %s" % e)
    print("SIBL_RESULT:" + json.dumps({"layout": p, "meshes": len(LAYOUT["meshes"]), "props": len(LAYOUT["props"]),
                                       "markers": len(LAYOUT["markers"]), "lights": len(LAYOUT["lights"]), "tris": tris}))
    return p


# ----------------------------------------------------------------------------- preview render (AI self-check)
LETTERBOX = 0.12          # cutscene bars of the template HUD: this share of the frame height, top and bottom
DIALOGUE_BOX = (0.094, 0.906, 0.76, 0.88)     # the dialogue panel: x0, x1, y0, y1 as shares of the frame (y from the top)


def _letterbox(path):
    """Draw what the template HUD puts over a cutscene frame: the black bars and (faintly) the place of the dialogue panel."""
    import numpy
    img = bpy.data.images.load(path)
    w, h = img.size
    px = numpy.empty(w * h * 4, dtype=numpy.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)                            # row 0 is the bottom of the picture
    n = int(round(h * LETTERBOX))
    px[:n, :, :3] *= 0.1
    px[h - n:, :, :3] *= 0.1
    x0, x1, y0, y1 = DIALOGUE_BOX
    px[int(h * (1 - y1)):int(h * (1 - y0)), int(w * x0):int(w * x1), :3] *= 0.62
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def preview_cameras(out_dir, figure=1.7, night=False, letterbox=True):
    """One small picture per camera marker (cam_<id>.png): exactly the framing a `shot: CAM, fixed: true` beat will show.
    Grey stand-ins of height `figure` (metres) are put on every character mark so the staging can be judged.
    letterbox: also draw the cutscene bars (12 % of the height, top and bottom) and the place of the dialogue panel: only what
    lies between the bars is seen in the game, and what lies under the panel is half hidden while somebody speaks."""
    cams = [m for m in _SPOTS if m["kind"] == "camera"]
    if not cams:
        return []
    if "si_figure" not in MATS:
        mat("si_figure", (0.75, 0.3, 0.25), rough=0.9, noise=0.0)
        MATS.pop("si_figure", None)                     # preview only: not a material of the scene
    tmp = []
    for m in _SPOTS:
        if m["kind"] == "camera":
            continue
        x, y, z = m["loc"]
        tmp.append(cyl("_fig_" + m["id"], figure * 0.16, figure * 0.72, (x, y, z), material="si_figure", n=10))
        tmp.append(sphere("_figh_" + m["id"], figure * 0.15, (x, y, z + figure * 0.85), "si_figure", n=10))
    out = []
    for m in cams:
        x, y, z = m["loc"]
        yaw, pitch = math.radians(m["yaw"]), math.radians(m["pitch"])
        # marker yaw is an Unreal yaw (x forward, y mirrored): back to scene axes
        d = (math.cos(yaw) * math.cos(pitch), -math.sin(yaw) * math.cos(pitch), math.sin(pitch))
        lens = 18.0 / math.tan(math.radians(max(10.0, min(m["fov"], 150.0))) / 2.0)
        out.append(preview(os.path.join(out_dir, "%s.png" % m["id"]), cam=(x, y, z), target=(x + d[0] * 10, y + d[1] * 10, z + d[2] * 10),
                           res=(640, 360), lens=lens, night=night))
        if letterbox:
            _letterbox(out[-1])
    for ob in tmp:
        bpy.data.objects.remove(ob)
    return out


def preview(path, cam=(8, -10, 6), target=(0, 0, 1), res=(960, 600), lens=35, sun=(50, 20), night=False):
    """Quick material-colour render of everything in the scene (no Unreal needed)."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = res
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_shadows, sh.show_cavity = True, True
    sh.show_backface_culling = True          # rooms (room()) are one-sided: look into them as the game camera does
    sh.shadow_intensity = 0.4
    a, e = math.radians(sun[1]), math.radians(sun[0])
    sc.display.light_direction = (math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a))
    if sc.world is None:
        sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0.02, 0.03, 0.07) if night else (0.55, 0.68, 0.85)
    cd = bpy.data.cameras.new("pv")
    cd.lens = lens
    cd.clip_end = 5000
    co = bpy.data.objects.new("pv", cd)
    sc.collection.objects.link(co)
    co.location = cam
    co.rotation_euler = (Vector(target) - Vector(cam)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(co)
    return path
