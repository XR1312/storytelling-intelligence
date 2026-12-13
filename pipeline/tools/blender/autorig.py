"""autorig — give an unrigged biped a simple rig (Storytelling Intelligence, pipeline step 6).

Models that come out of a 3D generator (image-to-3D ...) and many free downloads are ONE dense mesh without bones,
standing in a T- or A-pose. rebind.py can only re-bind characters that have a rig, so for those models it calls
`rig()` first. What that does:

  1. joins the meshes, applies their transforms, turns the model so that it looks along -Y, puts the feet on z = 0
  2. REDUCES the triangles first; everything after that - measuring, skinning - works on the light mesh. A closed
     model that is far over the budget gets a NEW SURFACE instead of a thinned one: an adaptive voxel remesh (fine
     enough to keep the fingers apart) down to 2.5 times the target, a little smoothing, then collapse decimation to
     85 % of the budget. Collapsing the original fifty-fold in one go leaves long needle triangles along the limbs,
     which show as ridges once a joint bends. A model with open edges is collapsed directly ("remesh": false forces
     that). The light mesh gets a NEW UV map and its texture is BAKED from the dense original (base colour only):
     the UV map of a generated model is thousands of tiny islands, and a new surface has none at all
  3. finds the joints from cross-sections of the body (no machine learning, nothing to download):
        legs      the height where the gap between the legs closes is the crotch; ankles where the foot ends
        arms      walk from the finger tips towards the body; the arm ends where its cross-section merges with the torso
        shoulders above the armpit - but never so far in that an arm hanging down would run through a fat belly
        head      the narrowest place above the shoulders is the neck (a blob without a neck: a fixed share)
  4. builds a plain armature (hips, spine, chest, neck, head, shoulder/upperarm/lowerarm/hand, thigh/calf/foot/toes)
     and skins the mesh with Blender's automatic weights. Generated meshes have holes and folds on which those fail,
     so they are then computed on a closed voxel copy and carried over (last resort: weights from the distance to
     the bones)
  5. REFINES the mesh where it bends, with the rest of the budget: an edge that is long AND crosses a change of the
     skin weights turns into a ridge as soon as the joint bends. Those edges are split, the worst first

The result is an ordinary rigged character: rebind.py then matches the bones by name, fits the standard skeleton,
brings the arms from the T-pose down to the standard A-pose and moves the weights over.

Requirements for the source model: one character, upright, both arms away from the body (T-pose, or A-pose down to
about 50 degrees), legs apart. When a joint is found in the wrong place, look at <name>_rig_*.png, then put the
right place into the spec: "joints": {"upperarm_l": [x, y, z], ...} (metres in the space of <name>.rebind.json ->
"autorig" -> "joints": character looks along -Y, left hand on +X, floor at 0). A joint given for _l only is mirrored.
"""
import fnmatch
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

SIDES = (("l", 1.0), ("r", -1.0))
IDLE_ARM = math.radians(12.0)      # how far from the vertical the arms of the standard idle animation hang


class RigError(RuntimeError):
    pass


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def coords(me):
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def deselect_all():
    bpy.context.view_layer.update()                     # objects removed a moment ago still sit in the list until then
    for o in bpy.context.view_layer.objects:
        if o is not None:
            o.select_set(False)


def apply_modifier(ob, mod):
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
        bpy.ops.object.modifier_apply(modifier=mod.name)


# ----------------------------------------------------------------------------- 1. one clean mesh, upright, facing -Y
def gather(objs, drop):
    """-> one mesh object with an identity transform (everything else that was imported is removed)."""
    meshes, left = [], []
    for o in objs:
        if o.type != "MESH":
            continue
        if any(fnmatch.fnmatch(o.name, pat) for pat in drop) or not o.visible_get() or len(o.data.polygons) == 0:
            left.append(o.name)
            continue
        meshes.append(o)
    if not meshes:
        raise RigError("the model contains no mesh")
    bpy.context.view_layer.update()
    for o in meshes:
        if o.data.users > 1:
            o.data = o.data.copy()
        if o.data.shape_keys:
            o.shape_key_clear()
        for m in list(o.modifiers):
            o.modifiers.remove(m)
        M = o.matrix_world.copy()
        o.parent = None
        o.data.transform(M)
        o.matrix_world = Matrix.Identity(4)
        if M.determinant() < 0:
            o.data.flip_normals()
    body = meshes[0]
    if len(meshes) > 1:
        for o in meshes:
            if not o.data.uv_layers:
                o.data.uv_layers.new(name="UVMap")
            o.data.uv_layers[0].name = "UVMap"
        with bpy.context.temp_override(object=body, active_object=body, selected_objects=meshes, selected_editable_objects=meshes):
            bpy.ops.object.join()
    for o in list(objs):
        try:
            if o is not body and o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        except ReferenceError:
            pass
    body.name = "autorig_body"
    return body, left


def orient(body, front, height):
    """Turn the model about the vertical so that it looks along -Y, centre it, feet on z = 0, scale to `height` metres.
    front: None (find out from the feet) or the axis the model looks along now: "-y", "+y", "-x", "+x"."""
    me = body.data
    co = coords(me)
    if len(co) > 400000:
        co = co[:: len(co) // 200000]
    turn = 0.0
    if front:
        turn = {"-y": 0.0, "+y": math.pi, "+x": -math.pi / 2, "-x": math.pi / 2}[front.lower()]
    else:
        ext = co.max(0) - co.min(0)
        if ext[1] > ext[0] * 1.15:                      # the arms spread along Y: a quarter turn brings them to X
            turn = math.pi / 2
            co = co @ np.array(Matrix.Rotation(turn, 3, "Z")).T
        lo, hi = co.min(0), co.max(0)
        H = hi[2] - lo[2]
        foot = co[co[:, 2] < lo[2] + 0.05 * H]
        shank = co[(co[:, 2] > lo[2] + 0.08 * H) & (co[:, 2] < lo[2] + 0.16 * H)]
        if len(foot) > 10 and len(shank) > 10:
            toes = 0.5 * (foot[:, 1].min() + foot[:, 1].max()) - 0.5 * (shank[:, 1].min() + shank[:, 1].max())
            if toes > 0.004 * H:                        # the feet point along +Y: half a turn
                turn += math.pi
    co = coords(me)
    R = Matrix.Rotation(turn, 4, "Z")
    if abs(turn) > 1e-6:
        me.transform(R)
        co = coords(me)
    lo, hi = co.min(0), co.max(0)
    H = hi[2] - lo[2]
    if H <= 1e-9:
        raise RigError("the model is flat")
    mid = co[(co[:, 2] > lo[2] + 0.2 * H) & (co[:, 2] < lo[2] + 0.7 * H)]
    cx = 0.5 * (mid[:, 0].min() + mid[:, 0].max()) if len(mid) else 0.5 * (lo[0] + hi[0])
    cy = 0.5 * (mid[:, 1].min() + mid[:, 1].max()) if len(mid) else 0.5 * (lo[1] + hi[1])
    k = (height / H) if height else (1.7 / H if (H > 4.0 or H < 0.2) else 1.0)
    me.transform(Matrix.Scale(k, 4) @ Matrix.Translation(Vector((-cx, -cy, -lo[2]))))
    me.update()
    return math.degrees(turn), k


# ----------------------------------------------------------------------------- 2. fewer triangles
def base_image(ob):
    """The image behind the base colour of the object's first textured material, or None."""
    for m in ob.data.materials:
        if m is None or not m.use_nodes:
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        node = bsdf.inputs["Base Color"].links[0].from_node if bsdf and bsdf.inputs["Base Color"].links else None
        hops = 0
        while node is not None and node.type != "TEX_IMAGE" and hops < 6:
            node = next((i.links[0].from_node for i in node.inputs if i.links and i.type == "RGBA"), None)
            hops += 1
        if node is not None and node.type == "TEX_IMAGE" and node.image:
            return node.image
    return None


def rebake(body, dense, size, face_z=None):
    """New UV map for the reduced mesh, texture baked from the dense original (base colour, no light).
    Every island gets the same texel density, except the head (everything above face_z): a story camera goes close to
    faces, so they get 1.6 times the density."""
    me = body.data
    H = float(coords(me)[:, 2].max())
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    co = coords(me)
    n = len(me.polygons)
    loops = np.empty(n, dtype=np.int32)
    me.polygons.foreach_get("loop_total", loops)
    start = np.empty(n, dtype=np.int32)
    me.polygons.foreach_get("loop_start", start)
    centre = np.empty(n * 3, dtype=np.float64)
    me.polygons.foreach_get("center", centre)
    head = (centre.reshape(-1, 3)[:, 2] > face_z) if face_z else np.zeros(n, dtype=bool)
    deselect_all()
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    ts = bpy.context.scene.tool_settings
    sync = ts.use_uv_select_sync
    ts.use_uv_select_sync = True

    def project(mask):
        bpy.ops.object.mode_set(mode="OBJECT")
        me.polygons.foreach_set("select", mask)
        me.update()
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)

    two = bool(head.any() and not head.all())
    project(~head if two else np.ones(n, dtype=bool))
    if two:
        project(head)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    if two:
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.empty(len(me.loops) * 2, dtype=np.float64)
        me.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        which = np.repeat(head, loops)                   # loops are stored face after face
        uv[which] = (uv[which] - 0.5) * 1.6 + 0.5
        me.uv_layers[0].data.foreach_set("uv", uv.reshape(-1))
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    ts.use_uv_select_sync = sync
    img = bpy.data.images.new("baked", size, size, alpha=False)
    mat = bpy.data.materials.new("Body")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    for nd in nt.nodes:
        nd.select = False
    tex.select = True
    nt.nodes.active = tex
    me.materials.clear()
    me.materials.append(mat)
    scene = bpy.context.scene
    engine = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    dense.hide_render = False
    dense.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    try:
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, use_selected_to_active=True, cage_extrusion=0.005 * H,
                            max_ray_distance=0.02 * H, margin=12, use_clear=True)
    finally:
        scene.render.engine = engine
        deselect_all()
    img.pack()
    return img


def open_edges(me):
    """Share of the edges that belong to one face only (0 for a closed surface)."""
    if not len(me.edges) or not len(me.loops):
        return 1.0
    e = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("edge_index", e)
    return float((np.bincount(e, minlength=len(me.edges)) == 1).sum()) / len(me.edges)


def swap_mesh(ob, me):
    old = ob.data
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


def remesh(body, dense, max_tris, over=2.5):
    """Rebuild the surface of `dense` on `body` as one closed skin of compact triangles, in two steps:
      - a fine voxel mesh (1/400 of the height, so that fingers stay apart) that the remesher thins out itself where
        the surface is flat ("adaptivity": it merges whole blocks of voxels, the triangles stay compact) down to
        `over` times the budget; the adaptivity that just does that is searched for
      - a collapse for the rest. A collapse puts the triangles where the shape needs them (round heads stay round),
        but taken too far it leaves needles along every smooth limb - at a factor of 2.5 it does not.
    -> True when it worked"""
    H = float(coords(dense.data)[:, 2].max())
    goal = int(max_tris * over)

    def run(adaptivity):
        swap_mesh(body, dense.data.copy())
        r = body.modifiers.new("Remesh", "REMESH")
        r.mode = "VOXEL"
        r.voxel_size = H / 400.0
        r.adaptivity = adaptivity
        r.use_smooth_shade = True
        apply_modifier(body, r)
        return tri_count(body.data)

    n = run(1.0)
    if n < 500:
        return False
    if n <= goal:
        lo, hi, last = 0.0, 1.0, 1.0
        for _ in range(7):
            mid = 0.5 * (lo + hi)
            n, last = run(mid), mid
            if n > goal:
                lo = mid
            else:
                hi = mid
        if last != hi:
            n = run(hi)
    t = body.modifiers.new("Triangulate", "TRIANGULATE")
    apply_modifier(body, t)
    sm = body.modifiers.new("Smooth", "SMOOTH")         # takes the voxel grain off (creases such as an armpit come out jagged)
    sm.factor = 0.5
    sm.iterations = 3
    apply_modifier(body, sm)
    n = tri_count(body.data)
    if n > max_tris:
        d = body.modifiers.new("Decimate", "DECIMATE")
        d.ratio = max_tris * 0.985 / float(n)
        d.use_collapse_triangulate = True
        apply_modifier(body, d)
    return True


def reduce(body, max_tris, spec, warnings):
    """-> triangles before, after, how, a copy of the dense original when its texture has to be baked onto the result"""
    me = body.data
    before = tri_count(me)
    dense, how = None, "kept"
    if max_tris and before > max_tris:
        img = base_image(body)
        bake = img is not None and spec.get("bake", True)
        plain = img is None and len(me.materials) <= 1          # nothing that a new surface could lose
        how = "collapse"
        if before > 2 * max_tris and (bake or plain):
            dense = body.copy()
            dense.data = me.copy()
            dense.name = "autorig_dense"
            bpy.context.scene.collection.objects.link(dense)
            dense.hide_render = True
            if spec.get("remesh", True) and open_edges(me) < 0.005:
                if remesh(body, dense, max_tris):
                    how = "remesh"
                else:
                    swap_mesh(body, dense.data.copy())
                    warnings.append("auto-rig: the voxel remesh gave no usable mesh, thinned the original out instead")
            me = body.data
            if not bake:
                dm = dense.data
                bpy.data.objects.remove(dense, do_unlink=True)
                bpy.data.meshes.remove(dm)
                dense = None
        if how == "collapse":
            d = body.modifiers.new("Decimate", "DECIMATE")
            d.ratio = max_tris * 0.985 / float(before)
            d.use_collapse_triangulate = True
            apply_modifier(body, d)
            if "custom_normal" in me.attributes:        # normals of the dense source, smeared by the collapse: shade from the faces
                me.attributes.remove(me.attributes["custom_normal"])
    _tidy(me)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()
    return before, tri_count(me), how, dense


def bake_from(body, dense, spec, face_z, warnings):
    src = base_image(dense)
    size = int(min(max(src.size[0], src.size[1], 256), spec.get("max_texture") or 2048))
    baked = False
    try:
        rebake(body, dense, size, face_z)
        baked = True
    except RuntimeError as e:
        warnings.append("auto-rig: could not bake the texture onto the reduced mesh (%s); kept the old UV map, look at the "
                        "previews for smeared details" % str(e).strip().splitlines()[-1])
    dm = dense.data
    bpy.data.objects.remove(dense, do_unlink=True)
    bpy.data.meshes.remove(dm)
    bpy.context.view_layer.update()
    return baked


def _tidy(me):
    """Doubles, slivers and stray points confuse the skinning."""
    if tri_count(me) > 400000:
        return
    size = float(coords(me)[:, 2].max()) or 1.0
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 2e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=size * 1e-6)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()


def keep_main_part(body, warnings):
    """Floating crumbs inside or around the model (3D generators leave them) would get random weights: drop them."""
    me = body.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen = [False] * len(bm.verts)
    parts = []
    for v in bm.verts:
        if seen[v.index]:
            continue
        stack, comp = [v], []
        seen[v.index] = True
        while stack:
            a = stack.pop()
            comp.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if not seen[b.index]:
                    seen[b.index] = True
                    stack.append(b)
        parts.append(comp)
    if len(parts) > 1:
        parts.sort(key=len, reverse=True)
        small = [p for p in parts[1:] if len(p) < 0.01 * len(bm.verts)]
        if small:
            bmesh.ops.delete(bm, geom=[v for p in small for v in p], context="VERTS")
            warnings.append("auto-rig: removed %d small loose pieces (%d vertices)" % (len(small), sum(len(p) for p in small)))
            bm.to_mesh(me)
    n = len(parts)
    bm.free()
    me.update()
    return n


# ----------------------------------------------------------------------------- 3. joints from cross-sections
def sample_surface(me, n=300000, seed=7):
    """Points spread evenly over the surface (the vertices of a decimated mesh are too few and too uneven to measure)."""
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tri = np.empty(nt * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    co = coords(me)
    a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rng = np.random.default_rng(seed)
    idx = rng.choice(nt, size=n, p=area / area.sum())
    u, v = rng.random(n), rng.random(n)
    flip = u + v > 1.0
    u[flip], v[flip] = 1.0 - u[flip], 1.0 - v[flip]
    return a[idx] + (b[idx] - a[idx]) * u[:, None] + (c[idx] - a[idx]) * v[:, None]


def _mid(v, lo=2.0, hi=98.0):
    a, b = np.percentile(v, [lo, hi])
    return 0.5 * (a + b), b - a


def find_legs(P, H, notes):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    dz = H / 160.0

    def split(zc):
        """x of the middle of the gap between the legs at this height, or None when there is no gap."""
        xs = np.sort(x[np.abs(z - zc) < dz])
        if len(xs) < 40:
            return None
        d = np.diff(xs)
        ok = (xs[:-1] < 0.08 * H) & (xs[1:] > -0.08 * H)
        if not ok.any():
            return None
        i = int(np.argmax(np.where(ok, d, 0.0)))
        if d[i] < 0.006 * H or i < 10 or len(xs) - i - 1 < 10:
            return None
        return 0.5 * (xs[i] + xs[i + 1])

    crotch, seen, zc = None, 0, 0.015 * H
    while zc < 0.62 * H:
        if split(zc) is not None:
            seen += 1
        elif seen >= 3 and split(zc + dz) is None and split(zc + 2 * dz) is None:
            crotch = zc - dz
            break
        zc += dz
    if crotch is None or crotch < 0.06 * H:
        notes.append("legs: no gap between the legs found, using standard proportions")
        crotch = 0.47 * H
        legs_apart = False
    else:
        legs_apart = True

    def leg(zc, s, band=1.0):
        g = split(zc) if legs_apart else 0.0
        g = 0.0 if g is None else g
        m = (np.abs(z - zc) < dz * band) & ((x - g) * s > 0)
        return m

    out = {"crotch": crotch}
    for name, s in SIDES:
        zs = np.arange(dz, crotch * 0.95, dz)
        depth = []
        for zc in zs:
            m = leg(zc, s)
            depth.append(_mid(y[m])[1] if m.sum() > 8 else 0.0)
        depth = np.array(depth)
        low = depth[zs < 0.35 * crotch]
        up = depth[(zs > 0.45 * crotch) & (zs < 0.85 * crotch)]
        foot_d = float(low.max()) if len(low) else 0.0
        shank_d = float(np.median(up)) if len(up) else foot_d
        ankle = 0.14 * crotch
        if shank_d > 0 and foot_d > 1.25 * shank_d:
            thr = 0.5 * (foot_d + shank_d)
            top = int(np.argmax(depth[zs < 0.35 * crotch]))
            for i in range(top, len(zs)):
                if depth[i] < thr:
                    ankle = float(zs[i])
                    break
        ankle = min(max(ankle, 0.06 * crotch, 0.012 * H), 0.45 * crotch)
        hip_z = crotch + 0.13 * (crotch - ankle)
        knee_z = ankle + 0.5 * (hip_z - ankle)

        def centre(zc, band=2.0):
            m = leg(zc, s, band)
            if m.sum() < 8:
                return None
            return Vector((_mid(x[m])[0], _mid(y[m])[0], zc))

        c_hip = centre(min(0.86 * crotch, crotch - 2 * dz)) or Vector((s * 0.09 * H, 0.0, 0.0))
        c_knee = centre(knee_z) or c_hip
        c_shank = centre(ankle + 0.3 * (knee_z - ankle)) or c_knee
        g_foot = (split(0.5 * ankle) or 0.0) if legs_apart else 0.0
        foot = P[(z < ankle) & ((x - g_foot) * s > 0)]
        toe_y = float(np.percentile(foot[:, 1], 0.5)) if len(foot) > 8 else c_shank.y - 0.08 * H
        if toe_y > c_shank.y - 0.01 * H:
            toe_y = c_shank.y - 0.05 * H
        front = foot[foot[:, 1] < c_shank.y] if len(foot) > 8 else foot
        fx = float(_mid(front[:, 0])[0]) if len(front) > 8 else c_shank.x
        ball_z = min(0.4 * ankle, 0.02 * H)
        out["thigh_" + name] = Vector((c_hip.x, c_hip.y, hip_z))
        out["calf_" + name] = Vector((c_knee.x, c_knee.y, knee_z))
        out["foot_" + name] = Vector((c_shank.x, c_shank.y, ankle))
        out["ball_" + name] = Vector((fx, c_shank.y + 0.6 * (toe_y - c_shank.y), ball_z))
        out["toe_" + name] = Vector((fx, toe_y, ball_z))
    return out


def trace_arm(P, H, s):
    """Walk from the finger tips towards the middle of the body in slabs across X. In every slab the arm is the run of
    points (in z) that continues the arm of the slab before; where that run becomes as tall as the torso, the arm has
    merged with the body: the armpit.
    -> rows [X, y centre, z centre, thickness in z, width in y, z low, z high, size of the whole slab] ascending in X,
       X of the armpit, X of the finger tips, width of a slab"""
    X, y, z = P[:, 0] * s, P[:, 1], P[:, 2]
    m = X > 0
    X, y, z = X[m], y[m], z[m]
    tip = float(X.max())
    dx, bz = H / 150.0, H / 200.0
    order = np.argsort(X)
    X, y, z = X[order], y[order], z[order]
    rows, seed = [], None
    k = 0
    while True:
        x1 = tip - k * dx
        x0 = x1 - dx
        k += 1
        if x0 < 0.02 * H:
            break
        a, b = np.searchsorted(X, [x0, x1])
        zz, yy = z[a:b], y[a:b]
        if len(zz) < 6:
            if rows:
                break                                    # a gap in X: a floating hand, a prop ...
            tip = x0
            k = 0
            continue
        lo = float(zz.min())
        nb = int((float(zz.max()) - lo) / bz) + 1
        hist = np.bincount(np.minimum(((zz - lo) / bz).astype(int), nb - 1), minlength=nb)
        i0 = int(min(max(((float(np.median(zz)) if seed is None else seed) - lo) / bz, 0), nb - 1))
        if hist[i0] == 0:
            near = np.nonzero(hist)[0]
            i0 = int(near[np.argmin(np.abs(near - i0))])
        ia = ib = i0
        while ia > 0 and (hist[ia - 1] > 0 or (ia > 1 and hist[ia - 2] > 0)):
            ia -= 1
        while ib < nb - 1 and (hist[ib + 1] > 0 or (ib < nb - 2 and hist[ib + 2] > 0)):
            ib += 1
        z_lo, z_hi = lo + ia * bz, lo + (ib + 1) * bz
        run = (zz >= z_lo) & (zz <= z_hi)
        yc, ty = _mid(yy[run], 1.0, 99.0)
        whole = (float(zz.max()) - lo) + (float(yy.max()) - float(yy.min()))
        rows.append([0.5 * (x0 + x1), yc, 0.5 * (z_lo + z_hi), z_hi - z_lo, ty, z_lo, z_hi, whole])
        seed = 0.5 * (z_lo + z_hi)
    R = np.array(rows[::-1])
    tall = R[:, 3] > 0.2 * H if len(R) else np.zeros(0, dtype=bool)
    n = 0
    while n < len(R) and tall[n]:
        n += 1
    if n < 2 or len(R) - n < 8:
        raise RigError("could not tell the %s arm from the body: the auto-rig needs a T- or A-pose with both arms away from the "
                       "body (or give the joints in the spec, see autorig.py)" % ("left" if s > 0 else "right"))
    pit = float(R[n - 1, 0] + 0.5 * dx)
    return R[n:], pit, tip, dx


def find_arm(P, H, s, name, notes):
    R, pit, tip, dx = trace_arm(P, H, s)
    Xs = R[:, 0]

    def line(X):
        return Vector((s * X, float(np.interp(X, Xs, R[:, 1])), float(np.interp(X, Xs, R[:, 2]))))

    inner = R[Xs < pit + 0.5 * (tip - pit)]
    t_arm = float(np.median(inner[:, 3])) if len(inner) else float(np.median(R[:, 3]))
    # the torso below the arm: how far out does it reach where a hanging arm would be?
    X, z = P[:, 0] * s, P[:, 2]
    side = X > 0
    Xp, zp = X[side], z[side]
    k = np.clip(((Xp - pit) / dx).astype(int), 0, len(R) - 1)
    in_arm = (Xp > pit) & (zp >= R[k, 5] - 0.005 * H) & (zp <= R[k, 6] + 0.005 * H)
    Xt, zt = Xp[~in_arm], zp[~in_arm]
    z_sh = line(pit + 1.5 * dx).z
    length = tip - pit
    clear = 0.0
    for zc in np.arange(z_sh - length, z_sh - 0.6 * t_arm, H / 120.0):
        m = np.abs(zt - zc) < H / 160.0
        if m.sum() > 20:
            clear = max(clear, float(np.percentile(Xt[m], 99.5)) - (z_sh - zc) * math.tan(IDLE_ARM))
    base = pit - 0.2 * t_arm

    def wrist_from(x_sh):
        """Walking outwards, the forearm gets thinner until the hand begins: the wrist is the thinnest place before the
        arm widens again by a tenth. No such place (mitten, fist): three quarters of the way to the finger tips."""
        L = tip - x_sh
        m = (Xs > x_sh + 0.35 * L) & (Xs < x_sh + 0.9 * L)
        if m.sum() < 5:
            return x_sh + 0.75 * L
        own = R[m, 3] + R[m, 4]
        size = np.where(R[m, 7] < 1.5 * own, R[m, 7], own)   # beyond the body the whole slab is arm (spread fingers are several runs)
        size = np.convolve(np.pad(size, 1, mode="edge"), np.ones(3) / 3.0, mode="valid")
        xs = Xs[m]
        best = 0
        for i in range(1, len(size)):
            if size[i] < size[best]:
                best = i
            elif size[i] > 1.1 * size[best]:
                return float(min(max(xs[best], x_sh + 0.5 * L), x_sh + 0.85 * L))
        return x_sh + 0.75 * L

    x_wr = wrist_from(base)
    x_sh = max(base, min(clear + 0.15 * t_arm, pit + 0.4 * (x_wr - pit)))
    if x_sh > base + 0.02 * H:
        notes.append("%s shoulder moved out by %.1f%% of the height so that a hanging arm clears the body" % (name, 100.0 * (x_sh - base) / H))
        x_wr = max(x_wr, x_sh + 0.3 * (tip - x_sh))
    x_el = x_sh + 0.53 * (x_wr - x_sh)
    sh = line(max(x_sh, float(Xs[0])))
    sh.x = s * x_sh
    out = {"upperarm_" + name: sh, "lowerarm_" + name: line(x_el), "hand_" + name: line(x_wr), "tip_" + name: line(float(Xs[-1])),
           "_t_" + name: t_arm, "_arm_" + name: in_arm, "_side_" + name: side}
    out["tip_" + name].x = s * tip
    return out


def find_joints(P, notes):
    """P: surface points of the upright model (looks along -Y, floor at 0). -> {joint name: Vector} + measurements."""
    H = float(P[:, 2].max())
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    J = find_legs(P, H, notes)
    torso = np.ones(len(P), dtype=bool)
    for name, s in SIDES:
        a = find_arm(P, H, s, name, notes)
        idx = np.nonzero(a.pop("_side_" + name))[0]
        torso[idx[a.pop("_arm_" + name)]] = False
        J.update(a)
    Tx, Ty, Tz = x[torso], y[torso], z[torso]
    dz = H / 120.0

    def cy(zc):
        m = (np.abs(Tz - zc) < dz) & (np.abs(Tx) < 0.5 * max(abs(J["upperarm_l"].x), abs(J["upperarm_r"].x)))
        return float(_mid(Ty[m])[0]) if m.sum() > 12 else 0.0

    z_sh = 0.5 * (J["upperarm_l"].z + J["upperarm_r"].z)
    t_arm = 0.5 * (J.pop("_t_l") + J.pop("_t_r"))
    z_hip = 0.5 * (J["thigh_l"].z + J["thigh_r"].z)
    z_p = min(z_hip + 0.015 * H, z_sh - 0.05 * H)
    if z_sh - z_p < 0.08 * H:
        raise RigError("shoulders and hips came out at almost the same height; give the joints in the spec")
    # the neck: narrowest place between the shoulders and the top
    zs = np.arange(z_sh + 0.7 * t_arm, H - 0.08 * H, H / 200.0)
    w = []
    for zc in zs:
        m = np.abs(z - zc) < H / 200.0
        w.append(float(np.percentile(np.abs(x[m]), 99.0)) if m.sum() > 12 else 0.0)
    w = np.array(w)
    neck_z = None
    if len(w) > 6:
        ws = np.convolve(w, np.ones(3) / 3.0, mode="same")
        ws[0], ws[-1] = w[0], w[-1]
        i = int(np.argmin(ws[1:-1])) + 1
        if ws[i] < 0.85 * ws[i:].max() and ws[i] < 0.85 * ws[:i + 1].max():
            neck_z = float(zs[i])
    if neck_z is None:
        notes.append("head: no neck found (the body runs into the head), using a fixed share above the shoulders")
        z_n = z_sh + 0.2 * (H - z_sh)
        z_h = z_sh + 0.45 * (H - z_sh)
    else:
        z_n = neck_z - 0.4 * (neck_z - z_sh)
        z_h = neck_z + 0.1 * (H - neck_z)
    J["pelvis"] = Vector((0.0, cy(z_p), z_p))
    J["spine"] = Vector((0.0, cy(z_p + 0.35 * (z_sh - z_p)), z_p + 0.35 * (z_sh - z_p)))
    J["chest"] = Vector((0.0, cy(z_p + 0.7 * (z_sh - z_p)), z_p + 0.7 * (z_sh - z_p)))
    J["neck"] = Vector((0.0, cy(z_n), z_n))
    J["head"] = Vector((0.0, cy(z_h), z_h))
    J["top"] = Vector((0.0, J["head"].y, H))
    for name, s in SIDES:
        sh = J["upperarm_" + name]
        J["clavicle_" + name] = Vector((0.2 * sh.x, sh.y, sh.z - 0.04 * (z_sh - z_p)))
    return J, {"height": H, "crotch": J.pop("crotch"), "shoulder_z": z_sh, "neck_z": neck_z, "arm_thickness": t_arm}


def apply_overrides(J, given):
    for key, v in (given or {}).items():
        J[key] = Vector(v)
    for key, v in (given or {}).items():                 # a joint given for the left side only is mirrored
        if key.endswith("_l") and (key[:-2] + "_r") not in given:
            J[key[:-2] + "_r"] = Vector((-v[0], v[1], v[2]))
    return J


# ----------------------------------------------------------------------------- 4. bones and weights
BONES = [  # name, head joint, tail joint, parent
    ("hips", "pelvis", "spine", None), ("spine", "spine", "chest", "hips"), ("chest", "chest", "neck", "spine"),
    ("neck", "neck", "head", "chest"), ("head", "head", "top", "neck"),
] + [b for n, _ in SIDES for b in [
    ("shoulder." + n, "clavicle_" + n, "upperarm_" + n, "chest"), ("upperarm." + n, "upperarm_" + n, "lowerarm_" + n, "shoulder." + n),
    ("lowerarm." + n, "lowerarm_" + n, "hand_" + n, "upperarm." + n), ("hand." + n, "hand_" + n, "tip_" + n, "lowerarm." + n),
    ("thigh." + n, "thigh_" + n, "calf_" + n, "hips"), ("calf." + n, "calf_" + n, "foot_" + n, "thigh." + n),
    ("foot." + n, "foot_" + n, "ball_" + n, "calf." + n), ("toes." + n, "ball_" + n, "toe_" + n, "foot." + n)]]


def build_armature(J, name="autorig"):
    ad = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, ad)
    bpy.context.scene.collection.objects.link(arm)
    deselect_all()
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    H = J["top"].z
    for bone, a, b, parent in BONES:
        eb = ad.edit_bones.new(bone)
        head, tail = J[a].copy(), J[b].copy()
        if (tail - head).length < 0.004 * H:
            tail = head + Vector((0, 0, 0.01 * H))
        eb.head, eb.tail = head, tail
        if parent:
            eb.parent = ad.edit_bones[parent]
        eb.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def bone_segments(arm):
    return [(b.name, np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones]


def distance_weights(body, arm, only=None):
    """Weights from the distance to the bones, smoothed over the surface. only: vertex indices to fill (default: all)."""
    me = body.data
    co = coords(me)
    segs = bone_segments(arm)
    D = np.empty((len(co), len(segs)))
    for j, (_, a, b) in enumerate(segs):
        ab = b - a
        t = np.clip(((co - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        D[:, j] = np.linalg.norm(co - (a + t[:, None] * ab), axis=1)
    W = 1.0 / (D ** 4 + (0.002 * co[:, 2].max()) ** 4)
    cut = np.sort(W, axis=1)[:, -3][:, None]
    W[W < cut] = 0.0
    W /= W.sum(1, keepdims=True)
    ed = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ed)
    ed = ed.reshape(-1, 2)
    deg = np.bincount(ed.reshape(-1), minlength=len(co)).astype(np.float64)[:, None]
    for _ in range(6):
        S = np.zeros_like(W)
        np.add.at(S, ed[:, 0], W[ed[:, 1]])
        np.add.at(S, ed[:, 1], W[ed[:, 0]])
        W = 0.5 * W + 0.5 * S / np.maximum(deg, 1.0)
    groups = {n: (body.vertex_groups.get(n) or body.vertex_groups.new(name=n)) for n, _, _ in segs}
    which = range(len(co)) if only is None else only
    for i in which:
        row = W[i]
        top = np.argsort(-row)[:4]
        tot = float(row[top].sum()) or 1.0
        for j in top:
            if row[j] > 1e-4:
                groups[segs[j][0]].add([int(i)], float(row[j] / tot), "REPLACE")


def unweighted(body):
    return [v.index for v in body.data.vertices if not any(g.weight > 1e-6 for g in v.groups)]


def heat(ob, arm):
    """Blender's automatic weights (bone heat). -> share of the vertices that got weights"""
    deselect_all()
    ob.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except RuntimeError:
        pass
    deselect_all()
    n = len(ob.data.vertices)
    return 1.0 - len(unweighted(ob)) / float(max(n, 1))


def clear_skin(ob, arm):
    for g in list(ob.vertex_groups):
        ob.vertex_groups.remove(g)
    for m in list(ob.modifiers):
        if m.type == "ARMATURE":
            ob.modifiers.remove(m)
    if ob.parent is arm:
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)


def proxy_weights(body, arm):
    """Bone heat needs a closed, clean surface and generated meshes rarely are one (holes, folds, shared edges). So:
    rebuild the shape as a closed voxel mesh, skin that, and give every vertex of the real mesh the weights of the
    nearest point ON the copy's surface (interpolated inside its triangle - taking them from the nearest vertices
    instead leaves steps in the weights, and steps turn into ridges when a joint bends). -> True when it worked"""
    from mathutils.bvhtree import BVHTree
    from mathutils.interpolate import poly_3d_calc
    H = float(coords(body.data)[:, 2].max())
    proxy = body.copy()
    proxy.data = body.data.copy()
    proxy.name = "autorig_proxy"
    bpy.context.scene.collection.objects.link(proxy)
    clear_skin(proxy, arm)
    bm = bmesh.new()
    bm.from_mesh(proxy.data)
    rim = [e for e in bm.edges if e.is_boundary]
    if rim:
        bmesh.ops.holes_fill(bm, edges=rim, sides=0)
    bm.to_mesh(proxy.data)
    bm.free()
    r = proxy.modifiers.new("Remesh", "REMESH")
    r.mode = "VOXEL"
    r.voxel_size = H / 150.0
    r.adaptivity = 0.0
    apply_modifier(proxy, r)
    t = proxy.modifiers.new("Triangulate", "TRIANGULATE")
    apply_modifier(proxy, t)
    pm = proxy.data
    ok = len(pm.vertices) > 500 and heat(proxy, arm) > 0.98
    if ok:
        names = [b.name for b in arm.data.bones]
        col = {g.index: names.index(g.name) for g in proxy.vertex_groups if g.name in names}
        W = np.zeros((len(pm.vertices), len(names)))
        for v in pm.vertices:
            for g in v.groups:
                if g.group in col:
                    W[v.index, col[g.group]] = g.weight
        pco = [v.co.copy() for v in pm.vertices]
        tris = [tuple(p.vertices) for p in pm.polygons]
        tree = BVHTree.FromPolygons(pco, tris)
        groups = {}
        for v in body.data.vertices:
            loc, _, fi, _ = tree.find_nearest(v.co)
            if fi is None:
                continue
            tri = tris[fi]
            k = poly_3d_calc([pco[i] for i in tri], loc)
            row = W[tri[0]] * k[0] + W[tri[1]] * k[1] + W[tri[2]] * k[2]
            tot = float(row.sum())
            if tot <= 1e-9:
                continue
            for j in np.nonzero(row / tot > 1e-3)[0]:
                g = groups.get(j)
                if g is None:
                    g = groups[j] = body.vertex_groups.new(name=names[j])
                g.add([v.index], float(row[j] / tot), "REPLACE")
    bpy.data.objects.remove(proxy, do_unlink=True)
    bpy.data.meshes.remove(pm)
    return ok


TRUNK = ("hips", "spine", "chest", "neck", "head")


def smooth_weights(body, arm):
    """Bone heat draws rather sharp borders between bones. That is fine for a thin arm, but on a big round body every
    border shows as a crease as soon as the bones move a little. And a vertex may keep only four bones: where six meet
    (chest, neck, head, spine, two shoulders) cutting off the smallest picks different bones from one vertex to the
    next, and the surface turns rough. So:
      - blur all weights over the surface a little (2.5% of the height)
      - the trunk (hips ... head) is a chain: every vertex gets a place along that chain (blurred much more, 6%) and
        shares its trunk weight between the two neighbouring bones only. The trunk then bends like one soft piece, and
        with at most two trunk bones there is room for two limb bones in the four."""
    me = body.data
    names = [g.name for g in body.vertex_groups]
    if not names or not len(me.edges):
        return 0.0
    n = len(me.vertices)
    W = np.zeros((n, len(names)))
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    co = coords(me)
    H = float(co[:, 2].max())
    ed = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ed)
    ed = ed.reshape(-1, 2)
    edge = float(np.median(np.linalg.norm(co[ed[:, 0]] - co[ed[:, 1]], axis=1))) or 1.0
    src = np.concatenate([ed[:, 0], ed[:, 1]])
    dst = np.concatenate([ed[:, 1], ed[:, 0]])
    order = np.argsort(dst, kind="stable")
    src, dst = src[order], dst[order]
    has = np.unique(dst)
    starts = np.searchsorted(dst, has)
    deg = np.diff(np.append(starts, len(dst)))[:, None].astype(np.float64)

    def blur(M, times):
        for _ in range(times):
            S = np.add.reduceat(M[src], starts, axis=0) / deg
            M[has] = 0.5 * M[has] + 0.5 * S
        return M

    def times(radius):
        return int(min(max(round((radius / edge) ** 2), 1), 200))

    W = blur(W, times(0.025 * H))
    trunk = [names.index(nm) for nm in TRUNK if nm in names]
    if len(trunk) > 1:
        T = W[:, trunk]
        share = T.sum(1)
        T = blur(T.copy(), times(0.06 * H))
        place = (T * np.arange(len(trunk))).sum(1) / np.maximum(T.sum(1), 1e-9)
        k = np.clip(np.floor(place).astype(int), 0, len(trunk) - 2)
        f = np.clip(place - k, 0.0, 1.0)
        T[:] = 0.0
        rows = np.arange(n)
        T[rows, k] = (1.0 - f) * share
        T[rows, k + 1] = f * share
        W[:, trunk] = T
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for g in list(body.vertex_groups):
        body.vertex_groups.remove(g)
    groups = [body.vertex_groups.new(name=nm) for nm in names]
    top = np.argsort(-W, axis=1)[:, :4]
    kept = np.take_along_axis(W, top, axis=1)
    for i in range(n):
        tot = float(kept[i].sum()) or 1.0
        for j, w in zip(top[i], kept[i]):
            if w / tot > 2e-3:
                groups[int(j)].add([i], float(w / tot), "REPLACE")
    return float(np.percentile(1.0 - kept.sum(1), 99.9))     # what the four-bone limit cut off, at the worst vertices


def refine(body, max_tris, rounds=6):
    """Split the edges that reach across a joint, the worst first, as far as the triangle budget goes.
    Thinning a smooth arm fifty-fold leaves long needle triangles along it. When the shoulder bends, the skin should
    curve, but a needle stays a straight chord, and next to a neighbour that starts a little further along it shows
    as a ridge (4 mm high on a 1 m character - it looks like fur). How far a chord is off grows with its length times
    the change of the skin weights along it, so that is what an edge is judged by; weight that moves between the
    bones of the trunk counts less, because the trunk bends little. The new vertices get the weights and texture
    coordinates in between. -> triangles added"""
    me = body.data
    start = tri_count(me)
    if max_tris - start < 8 or not body.vertex_groups:
        return 0
    H = float(coords(me)[:, 2].max())
    still = {g.index: (0.3 if g.name in TRUNK else 0.5 if g.name.startswith("shoulder") else 1.0) for g in body.vertex_groups}
    bm = bmesh.new()
    bm.from_mesh(me)
    dl = bm.verts.layers.deform.verify()
    for _ in range(rounds):
        room = (max_tris - sum(len(f.verts) - 2 for f in bm.faces)) // 2      # an edge between two triangles adds two
        if room < 4:
            break
        scored = []
        for e in bm.edges:
            a, b = e.verts
            wa, wb = a[dl], b[dl]
            d = 0.5 * sum(still.get(k, 1.0) * abs(wa.get(k, 0.0) - wb.get(k, 0.0)) for k in set(wa.keys()) | set(wb.keys()))
            score = d * (a.co - b.co).length
            if score > 0.002 * H:
                scored.append((score, e.index, e))
        if not scored:
            break
        scored.sort(key=lambda t: (-t[0], t[1]))
        bmesh.ops.subdivide_edges(bm, edges=[t[2] for t in scored[:room]], cuts=1, use_grid_fill=False)
        odd = [f for f in bm.faces if len(f.verts) > 3]
        if odd:
            bmesh.ops.triangulate(bm, faces=odd)
        bm.edges.index_update()
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()
    return tri_count(me) - start


def skin(body, arm, warnings):
    method = "automatic (bone heat)"
    if heat(body, arm) < 0.98:
        clear_skin(body, arm)
        if proxy_weights(body, arm):
            method = "automatic (bone heat on a closed voxel copy, carried over)"
        else:
            clear_skin(body, arm)
            distance_weights(body, arm)
            method = "distance to the bones (automatic weights found no solution)"
            warnings.append("auto-rig: Blender's automatic weights found no solution for this mesh; used distance weights - check the test pose")
    loose = unweighted(body)
    if loose:
        distance_weights(body, arm, loose)
        method += ", %d vertices by distance" % len(loose)
    cut = smooth_weights(body, arm)
    method += "; smoothed, four bones per vertex cut off at most %.1f%%" % (100.0 * cut)
    if not any(m.type == "ARMATURE" and m.object == arm for m in body.modifiers):
        body.parent = arm
        body.matrix_parent_inverse = Matrix.Identity(4)
        mod = body.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
    return method


# ----------------------------------------------------------------------------- the whole thing
def rig(objs, spec, warnings, log=print):
    """objs: what the importer made (no armature among them). -> ([armature, mesh], info for the report)"""
    body, left = gather(objs, spec.get("drop", []))
    turn, k = orient(body, spec.get("front"), spec.get("height"))
    budget = spec.get("max_tris") or 30000
    before, after, how, dense = reduce(body, budget * 17 // 20, spec, warnings)     # the rest goes to refine()
    parts = keep_main_part(body, warnings)
    log("auto-rig: %d -> %d triangles (%s), turned %.0f deg, scale %.4f, %d part(s)" % (before, tri_count(body.data), how, turn, k, parts))
    notes = []
    given = spec.get("joints") or {}
    try:
        J, measures = find_joints(sample_surface(body.data), notes)
    except RigError:
        need = [b for bone in BONES for b in bone[1:3]]
        if not all(n in apply_overrides({}, given) for n in need):
            raise
        J, measures = {}, {"height": float(coords(body.data)[:, 2].max())}
        notes.append("joints: all taken from the spec")
    J = apply_overrides(J, given)
    baked = False
    if dense is not None:
        z_sh = 0.5 * (J["upperarm_l"].z + J["upperarm_r"].z)
        baked = bake_from(body, dense, spec, z_sh + 0.3 * (J["top"].z - z_sh), warnings)
        if baked:
            notes.append("texture: baked from the dense original onto a new UV map (the head with 1.6 times the texel density)")
    arm = build_armature(J)
    method = skin(body, arm, warnings)
    added = refine(body, budget)
    if added:
        notes.append("refined where it bends: %d triangles added along the joints" % added)
    for n in notes:
        log("auto-rig:", n)
    log("auto-rig: weights:", method)
    info = {"tris_source": before, "tris": tri_count(body.data), "reduced_by": how, "texture_baked": baked, "turned_deg": round(turn, 1),
            "scale": round(k, 5), "weights": method,
            "notes": notes, "left_out": left, "measures": {a: (round(b, 4) if isinstance(b, float) else b) for a, b in measures.items()},
            "joints": {n: [round(c, 4) for c in v] for n, v in sorted(J.items())}}
    return [arm, body], info


def rig_overlay(J, radius):
    """Small spheres on the joints and sticks along the bones, for a picture of where the auto-rig put them."""
    mat = bpy.data.materials.new("autorig_marks")
    mat.diffuse_color = (1.0, 0.1, 0.1, 1.0)
    bm = bmesh.new()
    for n, p in J.items():
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=radius, matrix=Matrix.Translation(p))
    for bone, a, b, parent in BONES:
        d = J[b] - J[a]
        if d.length < 1e-6:
            continue
        M = Matrix.Translation(0.5 * (J[a] + J[b])) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=radius * 0.35, radius2=radius * 0.35, depth=d.length, matrix=M)
    me = bpy.data.meshes.new("autorig_marks")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new("autorig_marks", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.show_in_front = True
    return ob
