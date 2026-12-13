"""rebind — put a downloaded character on the standard skeleton (Storytelling Intelligence, pipeline step 6).

Run headless:
    blender --background --factory-startup --python rebind.py -- <spec.json> [--preview]
    blender --background --factory-startup --python rebind.py -- --inspect <model.glb|.fbx> <out_dir>

What it does ("重新绑定到标准骨架"):
  0. a model WITHOUT a rig (one dense mesh from a 3D generator, a sculpt ...) is reduced to the triangle budget and gets a
     simple rig first: see autorig.py (it has to stand in a T- or A-pose)
  1. imports the standard skeleton (FBX exported from the template project) and the character with its own rig
  2. matches the character's bones to the standard ones by name (hips/spine/upperarm.l/LeftArm/mixamorig:... -> pelvis/spine_0x/upperarm_l ...)
  3. PROPORTIONAL FIT: builds the standard skeleton again with the same bone names, hierarchy and bone orientations,
     but every bone's offset from its parent is scaled so that the joints land inside this character (short legs, big
     head, narrow shoulders ...).  Unreal's "Animation Scaled" translation retargeting then plays every animation of the
     standard skeleton on the character without stretching it to the proportions of the mannequin.
  4. poses the character's own rig onto that fitted skeleton (T-pose arms come down to the standard A-pose ...) and bakes it
  5. moves the skin weights over to the standard bone names; rigid attachments (hat, cape ...) follow their bone
  6. optional: repaints the texture (recolor), adds costume parts (hat, beard ...), reduces triangles
  7. exports <name>.fbx (+ textures) and <name>.rebind.json: numbers the level builder needs (capsule, stride, heights)

spec.json
  {"name": "npc_basic", "source": ".../Mage.glb", "skeleton": ".../SKM_Manny_Simple.fbx", "out": ".../build/chars/npc_basic",
   "height": 1.4,                      metres from the floor to the top of the head (attachments such as hats do not count)
   "drop": ["1H_*", "Spellbook*"],     source objects to leave out (wildcards)
   "bones": {"upperarm_l": "Arm_L"},   optional: force a match when the automatic matching fails
   "recolor": [...], "parts": [...],   optional: see RECOLOR and PARTS below
   "max_tris": 20000,                  triangle budget (an unrigged model is reduced before it is rigged, others at the end)
   "max_texture": 2048,                larger textures are scaled down to this edge length
   "front": "+y", "joints": {...},     unrigged models only: which way the model looks now / joints the auto-rig got wrong
   "bake": false, "remesh": true}      unrigged models only: keep the UV map and texture of the source / rebuild the surface
                                       as one closed skin before reducing (models made of pieces stuck into each other)

Conventions: metres, Z up, the character looks along -Y (Blender front view), its left hand is on +X.
"""
import fnmatch
import json
import math
import os
import re
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autorig  # noqa: E402

SPINE = ["spine_01", "spine_02", "spine_03", "spine_04", "spine_05"]
NECK = ["neck_01", "neck_02"]
FINGERS = ["thumb", "index", "middle", "ring", "pinky"]
UP, FWD, LEFT = Vector((0, 0, 1)), Vector((0, -1, 0)), Vector((1, 0, 0))
# the same measurements taken on the standard mannequin (so that it comes out as head_offset 0, standard framing)
STD_HEAD_H = 26.3
STD_HEAD_OFFSET = 4.8

# source bone name (lower case, side and punctuation removed) -> slot of the standard skeleton
ALIASES = {
    "pelvis": ["hips", "hip", "pelvis"],
    "head": ["head"],
    "clavicle": ["shoulder", "clavicle", "collar", "collarbone"],
    "upperarm": ["upperarm", "arm", "uparm"],
    "lowerarm": ["lowerarm", "forearm"],
    "hand": ["wrist", "hand"],
    "thigh": ["upperleg", "upleg", "thigh"],
    "calf": ["lowerleg", "leg", "calf", "shin"],
    "foot": ["foot", "ankle"],
    "ball": ["toes", "toe", "toebase", "ball"],
}
SPINE_RE = re.compile(r"(spine|chest|upperchest|torso|abdomen|waist)\d*")
NECK_RE = re.compile(r"neck\d*")
FINGER_ALIASES = {"thumb": "thumb", "index": "index", "pointer": "index", "middle": "middle", "ring": "ring", "pinky": "pinky", "little": "pinky"}
REQUIRED = ["pelvis", "head"] + [s + "_" + x for s in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot") for x in "lr"]


def log(*a):
    print("[rebind]", *a)
    sys.stdout.flush()


# ----------------------------------------------------------------------------- import
def import_model(path):
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False, ignore_leaf_bones=False, use_anim=False)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    else:
        raise RuntimeError("unsupported model format: " + ext)
    return [o for o in bpy.data.objects if o not in before]


def top_parent(o):
    while o.parent:
        o = o.parent
    return o


def classify(objs, drop):
    """-> armature, skinned meshes, rigid attachments [(object, bone name or None)], names left out."""
    arms = [o for o in objs if o.type == "ARMATURE"]
    if not arms:
        raise RuntimeError("the model has no armature (rig)")
    arm = max(arms, key=lambda a: len(a.data.bones))
    skinned, rigid, left = [], [], []
    for o in objs:
        if o.type != "MESH":
            continue
        if any(fnmatch.fnmatch(o.name, pat) for pat in drop) or not o.visible_get():
            left.append(o.name)
            continue
        if any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers):
            skinned.append(o)
            continue
        p, bone = o, None
        while p is not None and p is not arm:
            if p.parent is arm and p.parent_type == "BONE":
                bone = p.parent_bone
            p = p.parent
        if p is arm:
            rigid.append((o, bone))
        else:
            left.append(o.name)
    if not skinned:
        raise RuntimeError("no mesh is skinned to the armature " + arm.name)
    return arm, skinned, rigid, left


# ----------------------------------------------------------------------------- bone matching
def split_name(name):
    """'mixamorig:LeftForeArm' -> ('l', 'forearm');  'upperarm.r' -> ('r', 'upperarm');  'spine_02' -> (None, 'spine02')"""
    low = name.split(":")[-1].split("|")[-1].lower()
    low = re.sub(r"^(def|org|bip0?1?)[-_. ]", "", low)
    side = None
    for pat, where in ((r"^(left|right)", 0), (r"(left|right)$", 0), (r"[-_. ]([lr])$", 0), (r"^([lr])[-_. ]", 0), (r"[-_. ]([lr])[-_. ]", 0)):
        m = re.search(pat, low)
        if m:
            side = m.group(1)[0]
            low = low[:m.start()] + "_" + low[m.end():]
            break
    return side, re.sub(r"[^a-z0-9]", "", low)


def match_bones(arm, std_names, overrides):
    """-> slots {slot or slot_side: source bone}, spine [..], neck [..], target {source bone: standard bone or None}."""
    bones = sorted(arm.data.bones, key=lambda b: len(b.parent_recursive))
    slots, spine, neck, direct = {}, [], [], {}
    forced = {v: k for k, v in (overrides or {}).items()}
    for b in bones:
        if b.name in forced:
            std = forced[b.name]
            key = std if std in ("pelvis", "head") else re.sub(r"_(l|r)$", r"_\1", std)
            if std in SPINE:
                spine.append(b.name)
            elif std in NECK:
                neck.append(b.name)
            else:
                slots.setdefault(key, b.name)
            direct[b.name] = std
            continue
        side, base = split_name(b.name)
        if side is None and SPINE_RE.fullmatch(base):
            spine.append(b.name)
            continue
        if side is None and NECK_RE.fullmatch(base):
            neck.append(b.name)
            continue
        found = False
        for slot, names in ALIASES.items():
            if base in names:
                if slot in ("pelvis", "head"):
                    if side is None and slot not in slots:
                        slots[slot] = b.name
                        direct[b.name] = slot
                elif side:
                    key = "%s_%s" % (slot, side)
                    if key not in slots:
                        slots[key] = b.name
                    direct[b.name] = key      # a second match (hand below wrist) is skinned to the same standard bone
                found = True
                break
        if found or not side:
            continue
        m = re.fullmatch(r"(?:hand)?(thumb|index|pointer|middle|ring|pinky|little)0*(\d)?", base)
        if m:
            n = int(m.group(2) or 1)
            std = "%s_%02d_%s" % (FINGER_ALIASES[m.group(1)], min(max(n, 1), 3), side)
            if std in std_names:
                direct[b.name] = std
    for b in bones:                                   # same name as a standard bone (twist bones of a UE character ...)
        if b.name not in direct and b.name in std_names and b.name not in spine and b.name not in neck:
            direct[b.name] = b.name
    missing = [k for k in REQUIRED if k not in slots]
    if missing:
        raise RuntimeError("could not find these bones in the source rig: %s\nsource bones: %s\n"
                           "add them to \"bones\" in the spec, e.g. {\"upperarm_l\": \"<source bone name>\"}" % (missing, [b.name for b in bones]))
    return slots, spine, neck, direct


# ----------------------------------------------------------------------------- the proportional fit
class Std:
    """The standard skeleton as imported: rest matrices in armature space (centimetres)."""

    def __init__(self, arm):
        self.arm = arm
        bones = sorted(arm.data.bones, key=lambda b: len(b.parent_recursive))
        self.order = [b.name for b in bones]
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.len = {b.name: b.length for b in bones}
        self.P0 = {n: m.to_translation() for n, m in self.rest.items()}
        self.names = set(self.order)

    def main_ancestor(self, n, main):
        p = self.parent[n]
        while p is not None and p not in main:
            p = self.parent[p]
        return p


def fit_scales(std, J, hand_len):
    """J: joints of the character in the standard armature's space (cm, floor at z=0). -> ({bone: scale}, numbers)"""
    P0 = std.P0

    def seg(a, b):
        return P0[b] - P0[a]

    def avg_len(a, b):
        return 0.5 * ((J[a + "_l"] - J[b + "_l"]).length + (J[a + "_r"] - J[b + "_r"]).length)

    s = {}
    s["hip"] = 0.5 * abs(J["thigh_l"].x - J["thigh_r"].x) / abs(P0["thigh_l"].x)
    s["thigh"] = avg_len("calf", "thigh") / seg("thigh_l", "calf_l").length
    s["calf"] = avg_len("foot", "calf") / seg("calf_l", "foot_l").length
    s["foot"] = avg_len("ball", "foot") / seg("foot_l", "ball_l").length if "ball_l" in J and "ball_r" in J else s["calf"]
    ankle = 0.5 * (J["foot_l"].z + J["foot_r"].z)
    below = s["hip"] * seg("pelvis", "thigh_l").z + s["thigh"] * seg("thigh_l", "calf_l").z + s["calf"] * seg("calf_l", "foot_l").z
    s["pelvis"] = (ankle - below) / P0["pelvis"].z          # ankles end exactly as high above the floor as in the source
    s["shoulder"] = 0.5 * abs(J["upperarm_l"].x - J["upperarm_r"].x) / abs(P0["upperarm_l"].x)
    z_pel = s["pelvis"] * P0["pelvis"].z
    z_sh = 0.5 * (J["upperarm_l"].z + J["upperarm_r"].z)
    low = (z_sh - s["shoulder"] * seg("spine_05", "upperarm_l").z - z_pel) / seg("pelvis", "spine_05").z
    high = (J["head"].z - (z_pel + low * seg("pelvis", "spine_05").z)) / seg("spine_05", "head").z
    if not (0.15 < low < 6.0 and 0.15 < high < 10.0):      # odd rig: one scale for the whole spine
        low = high = (J["head"].z - z_pel) / seg("pelvis", "head").z
    s["spine"], s["neck"] = low, high
    s["upperarm"] = avg_len("lowerarm", "upperarm") / seg("upperarm_l", "lowerarm_l").length
    s["lowerarm"] = avg_len("hand", "lowerarm") / seg("lowerarm_l", "hand_l").length
    # wrist to fingertip of the standard hand (0.878: calibrated so that the mannequin itself comes out as exactly 1)
    std_hand = (seg("hand_l", "middle_01_l").length + seg("middle_01_l", "middle_03_l").length * 1.5) * 0.878
    s["hand"] = max(0.2, min(4.0, hand_len / std_hand)) if hand_len else s["lowerarm"]
    if abs(s["hand"] - 1.0) < 0.02:
        s["hand"] = 1.0
    incoming = {"pelvis": "pelvis", "head": "neck"}
    outgoing = {"pelvis": "pelvis", "head": "neck"}
    for n in SPINE:
        incoming[n] = outgoing[n] = "spine"
    for n in NECK:
        incoming[n] = outgoing[n] = "neck"
    for x in "lr":
        incoming.update({"clavicle_" + x: "shoulder", "upperarm_" + x: "shoulder", "lowerarm_" + x: "upperarm", "hand_" + x: "lowerarm",
                         "thigh_" + x: "hip", "calf_" + x: "thigh", "foot_" + x: "calf", "ball_" + x: "foot"})
        outgoing.update({"clavicle_" + x: "shoulder", "upperarm_" + x: "upperarm", "lowerarm_" + x: "lowerarm", "hand_" + x: "hand",
                         "thigh_" + x: "thigh", "calf_" + x: "calf", "foot_" + x: "foot", "ball_" + x: "foot"})
    scale = {}
    for n in std.order:
        if n in incoming:
            scale[n] = s[incoming[n]]
        else:
            a = std.main_ancestor(n, outgoing)
            scale[n] = s[outgoing[a]] if a else s["pelvis"]
    return scale, s


def fitted_rest(std, scale):
    F = {}
    for n in std.order:
        p = std.parent[n]
        if p is None:
            M = std.rest[n].copy()
            M.translation = std.rest[n].to_translation() * scale[n]
        else:
            L = std.rest[p].inverted() @ std.rest[n]
            L.translation = L.to_translation() * scale[n]
            M = F[p] @ L
        F[n] = M
    # IK helper bones sit on the limbs they belong to
    for ik, limb in (("ik_foot_l", "foot_l"), ("ik_foot_r", "foot_r"), ("ik_hand_gun", "hand_r"), ("ik_hand_r", "hand_r"), ("ik_hand_l", "hand_l")):
        if ik in F and limb in F:
            M = std.rest[ik].copy()
            M.translation = F[limb].to_translation()
            F[ik] = M
    return F


def apply_rest(std, F, scale):
    arm = std.arm
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for b in eb:
        b.use_connect = False
    for n in std.order:
        b = eb[n]
        length = max(std.len[n] * max(scale[n], 0.05), 0.3)
        b.matrix = F[n]
        b.length = length
    bpy.ops.object.mode_set(mode="OBJECT")


# ----------------------------------------------------------------------------- measuring the source
def world_verts(objs, group_filter=None):
    pts = []
    for o in objs:
        M = o.matrix_world
        if group_filter is None:
            pts += [M @ v.co for v in o.data.vertices]
        else:
            idx = {g.index for g in o.vertex_groups if g.name in group_filter}
            for v in o.data.vertices:
                if sum(g.weight for g in v.groups if g.group in idx) > 0.5:
                    pts.append(M @ v.co)
    return pts


def alignment(arm, skinned, slots, height, std_world):
    """4x4 that takes the source's world space into the standard armature's space (cm): upright, facing -Y, feet on z=0."""
    W = arm.matrix_world

    def joint(k):
        return W @ arm.data.bones[slots[k]].head_local

    left = joint("upperarm_l") - joint("upperarm_r")
    left.z = 0.0
    if left.length < 1e-6:
        raise RuntimeError("left and right shoulder are in the same place; cannot tell which way the character faces")
    ang = math.atan2(left.y, left.x)                      # rotate so that the character's left is +X
    R = Matrix.Rotation(-ang, 4, "Z")
    pts = world_verts(skinned)
    zs = [p.z for p in pts]
    floor, top = min(zs), max(zs)
    k = (height / (top - floor)) if height else 1.0
    mid = 0.5 * (joint("thigh_l") + joint("thigh_r"))
    A = Matrix.Scale(k, 4) @ R @ Matrix.Translation(Vector((-mid.x, -mid.y, -floor)))
    return std_world.inverted() @ A, k, top - floor


# ----------------------------------------------------------------------------- posing the source rig onto the fitted skeleton
def arc(a, b):
    a, b = a.normalized(), b.normalized()
    return a.rotation_difference(b)


def heading(v):
    return math.atan2(v.y, v.x)


def pose_plan(std, F, J, slots, spine, neck, has_ball):
    """-> {source bone: 4x4 rigid motion in the standard armature's space} for every matched bone."""
    Fp = {n: m.to_translation() for n, m in F.items()}
    plan = {}

    def place(key_or_bone, q, target, src_joint=None):
        bone = slots.get(key_or_bone, key_or_bone)
        j = src_joint if src_joint is not None else J[key_or_bone]
        plan[bone] = Matrix.Translation(target) @ q.to_matrix().to_4x4() @ Matrix.Translation(-j)

    ident = Quaternion()
    hip_shift = 0.5 * (Fp["thigh_l"] + Fp["thigh_r"]) - 0.5 * (J["thigh_l"] + J["thigh_r"])
    sh_shift = 0.5 * (Fp["upperarm_l"] + Fp["upperarm_r"]) - 0.5 * (J["upperarm_l"] + J["upperarm_r"])
    head_shift = Fp["head"] - J["head"]
    ctrl = sorted([(0.5 * (J["thigh_l"].z + J["thigh_r"].z), hip_shift), (0.5 * (J["upperarm_l"].z + J["upperarm_r"].z), sh_shift),
                   (J["head"].z, head_shift)], key=lambda c: c[0])

    def torso_shift(z):
        if z <= ctrl[0][0]:
            return ctrl[0][1]
        for (z0, d0), (z1, d1) in zip(ctrl, ctrl[1:]):
            if z <= z1:
                t = (z - z0) / max(z1 - z0, 1e-6)
                return d0.lerp(d1, t)
        return ctrl[-1][1]

    shifts = {}
    for key in ["pelvis"] + ["spine:%d" % i for i in range(len(spine))] + ["neck:%d" % i for i in range(len(neck))] + ["head"]:
        j = J[key]
        d = head_shift if key == "head" else torso_shift(j.z)
        bone = slots.get(key) or (spine[int(key[6:])] if key.startswith("spine:") else neck[int(key[5:])])
        plan[bone] = Matrix.Translation(d)
        shifts[key] = d
    for x in "lr":
        # leg: thigh and calf take the standard directions, the foot only turns about the vertical (soles stay flat)
        r_th = arc(J["calf_" + x] - J["thigh_" + x], Fp["calf_" + x] - Fp["thigh_" + x])
        r_ca = arc(r_th @ (J["foot_" + x] - J["calf_" + x]), Fp["foot_" + x] - Fp["calf_" + x]) @ r_th
        src_h = heading(J["ball_" + x] - J["foot_" + x]) if has_ball else heading(FWD)
        r_ft = Quaternion(UP, heading(Fp["ball_" + x] - Fp["foot_" + x]) - src_h)
        place("thigh_" + x, r_th, Fp["thigh_" + x])
        place("calf_" + x, r_ca, Fp["calf_" + x])
        place("foot_" + x, r_ft, Fp["foot_" + x])
        # arm
        if ("clavicle_" + x) in slots:
            r_cl = arc(J["upperarm_" + x] - J["clavicle_" + x], Fp["upperarm_" + x] - Fp["clavicle_" + x])
            place("clavicle_" + x, r_cl, Fp["clavicle_" + x])
        r_ua = arc(J["lowerarm_" + x] - J["upperarm_" + x], Fp["lowerarm_" + x] - Fp["upperarm_" + x])
        d_fa = J["hand_" + x] - J["lowerarm_" + x]
        r_fa = arc(r_ua @ d_fa, Fp["hand_" + x] - Fp["lowerarm_" + x]) @ r_ua
        d_hand = (J["tip_" + x] - J["hand_" + x]) if ("tip_" + x) in J else d_fa
        r_hand = arc(r_fa @ d_hand, Fp["middle_01_" + x] - Fp["hand_" + x]) @ r_fa
        place("upperarm_" + x, r_ua, Fp["upperarm_" + x])
        place("lowerarm_" + x, r_fa, Fp["lowerarm_" + x])
        place("hand_" + x, r_hand, Fp["hand_" + x])
    return plan


def apply_pose(arm, plan, A):
    """plan is in the standard armature's space; A takes source world space there."""
    W = arm.matrix_world
    to_std = A @ W
    order = sorted(arm.pose.bones, key=lambda pb: len(pb.bone.parent_recursive))
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for pb in order:
        if pb.name not in plan:
            continue
        rest_std = to_std @ pb.bone.matrix_local
        pb.matrix = to_std.inverted() @ (plan[pb.name] @ rest_std)
        bpy.context.view_layer.update()


def bake_pose(ob, arm):
    """Freeze the armature deformation into the mesh (shape keys are kept: each one is baked in the pose)."""
    mods = [m for m in ob.modifiers if m.type == "ARMATURE" and m.object == arm]
    if not mods:
        return
    keys = ob.data.shape_keys
    if not keys:
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
            for m in mods:
                bpy.ops.object.modifier_apply(modifier=m.name)
        return
    blocks = keys.key_blocks
    saved = [b.value for b in blocks]
    ob.show_only_shape_key = False
    baked = []
    for i in range(len(blocks)):
        for j, b in enumerate(blocks):
            b.value = 1.0 if (j == i and i > 0) else 0.0
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        baked.append(co)
        ev.to_mesh_clear()
    for b, v in zip(blocks, saved):
        b.value = v
    for m in mods:
        ob.modifiers.remove(m)
    for b, co in zip(blocks, baked):
        b.data.foreach_set("co", co)
    ob.data.vertices.foreach_set("co", baked[0])
    ob.data.update()


# ----------------------------------------------------------------------------- weights
def weight_targets(arm, direct, slots, spine, neck, spine_std, std_names):
    """source bone -> standard bone that takes its skin weights."""
    target = {}
    for b in sorted(arm.data.bones, key=lambda b: len(b.parent_recursive)):
        n = b.name
        if n in spine:
            target[n] = spine_std[spine.index(n)]
        elif n in neck:
            target[n] = NECK[min(neck.index(n), 1)]
        elif n in direct and direct[n] in std_names:
            target[n] = direct[n]
        elif b.parent is not None:
            target[n] = target[b.parent.name]
        else:
            target[n] = "pelvis"
    return target


def remap_groups(ob, target, default="pelvis"):
    me = ob.data
    names = {g.index: g.name for g in ob.vertex_groups}
    acc = [dict() for _ in me.vertices]
    for v in me.vertices:
        d = acc[v.index]
        for g in v.groups:
            if g.weight <= 1e-5:
                continue
            t = target.get(names.get(g.group))
            if t:
                d[t] = d.get(t, 0.0) + g.weight
    ob.vertex_groups.clear()
    groups = {}
    loose = 0
    for i, d in enumerate(acc):
        if not d:
            d[default] = 1.0
            loose += 1
        top = sorted(d.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in top)
        for n, w in top:
            g = groups.get(n)
            if g is None:
                g = groups[n] = ob.vertex_groups.new(name=n)
            g.add([i], w / tot, "REPLACE")
    return loose


def rigid_group(ob, bone):
    ob.vertex_groups.clear()
    g = ob.vertex_groups.new(name=bone)
    g.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")


def to_space(ob, M):
    """Bake the object's transform (then M) into its mesh; the object ends up with an identity transform and no parent."""
    full = M @ ob.matrix_world
    ob.parent = None
    ob.data.transform(full, shape_keys=True)
    ob.matrix_world = Matrix.Identity(4)
    if full.determinant() < 0:
        ob.data.flip_normals()


def join(objs, name):
    base = objs[0]
    uv = base.data.uv_layers.active.name if base.data.uv_layers.active else "UVMap"
    for o in objs:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name=uv)
        else:
            o.data.uv_layers[0].name = uv
    if len(objs) > 1:
        with bpy.context.temp_override(object=base, active_object=base, selected_objects=objs, selected_editable_objects=objs):
            bpy.ops.object.join()
    base.name = name
    base.data.name = name
    return base


# ----------------------------------------------------------------------------- materials / textures
def base_color_source(mat):
    """-> (image or None, rgba)"""
    if mat is None or not mat.use_nodes:
        return None, tuple(mat.diffuse_color) if mat else (0.8, 0.8, 0.8, 1.0)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return None, tuple(mat.diffuse_color)
    inp = bsdf.inputs["Base Color"]
    node = inp.links[0].from_node if inp.links else None
    hops = 0
    while node is not None and node.type != "TEX_IMAGE" and hops < 6:
        nxt = None
        for i in node.inputs:
            if i.links and i.type == "RGBA":
                nxt = i.links[0].from_node
                break
        node, hops = nxt, hops + 1
    if node is not None and node.type == "TEX_IMAGE" and node.image:
        return node.image, tuple(inp.default_value)
    return None, tuple(inp.default_value)


def rgb_to_hsv(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    i = m & (mx == r)
    h[i] = ((g - b)[i] / d[i]) % 6.0
    i = m & (mx == g) & (mx != r)
    h[i] = (b - r)[i] / d[i] + 2.0
    i = m & (mx == b) & (mx != r) & (mx != g)
    h[i] = (r - g)[i] / d[i] + 4.0
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    return np.stack([h * 60.0, s, mx], -1)


def hsv_to_rgb(hsv):
    h, s, v = hsv[..., 0] / 60.0, hsv[..., 1], hsv[..., 2]
    c = v * s
    x = c * (1 - np.abs(h % 2 - 1))
    z = np.zeros_like(c)
    i = np.floor(h).astype(int) % 6
    r = np.choose(i, [c, x, z, z, x, c])
    g = np.choose(i, [x, c, c, x, z, z])
    b = np.choose(i, [z, z, x, c, c, x])
    m = v - c
    return np.stack([r + m, g + m, b + m], -1)


def recolor(image, rules):
    """RECOLOR — repaint parts of the texture by colour. Each rule picks texels and changes them:
         {"hue": [240, 300]        texels whose hue (degrees) is in this range (wraps around 360), default: any
          "sat": [0.15, 1], "val": [0, 1]   and whose saturation / value are in these ranges
          "to": [h, s, v]          set hue; multiply saturation by s and value by v ...
          "set": [r, g, b]         ... or paint one flat colour (0-1, sRGB) keeping the shading of the original
         }"""
    w, h = image.size
    px = np.empty(w * h * 4, dtype=np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    hsv = rgb_to_hsv(px[:, :3].astype(np.float64))
    done = np.zeros(len(px), dtype=bool)
    for r in rules:
        m = ~done
        if "hue" in r:
            a, b = r["hue"]
            m &= ((hsv[:, 0] >= a) & (hsv[:, 0] <= b)) if a <= b else ((hsv[:, 0] >= a) | (hsv[:, 0] <= b))
        s0, s1 = r.get("sat", [0.12, 1.0] if "hue" in r else [0.0, 1.0])
        v0, v1 = r.get("val", [0.0, 1.0])
        m &= (hsv[:, 1] >= s0) & (hsv[:, 1] <= s1) & (hsv[:, 2] >= v0) & (hsv[:, 2] <= v1)
        if not m.any():
            continue
        if "set" in r:
            t = rgb_to_hsv(np.array([r["set"]], dtype=np.float64))[0]
            ref = float(np.median(hsv[m, 2])) or 1.0
            hsv[m, 0] = t[0]
            hsv[m, 1] = t[1]
            hsv[m, 2] = np.clip(hsv[m, 2] / ref * t[2], 0.0, 1.0)
        else:
            th, ts, tv = r["to"]
            hsv[m, 0] = th
            hsv[m, 1] = np.clip(hsv[m, 1] * ts, 0.0, 1.0)
            hsv[m, 2] = np.clip(hsv[m, 2] * tv, 0.0, 1.0)
        done |= m
    px[:, :3] = hsv_to_rgb(hsv).astype(np.float32)
    image.pixels.foreach_set(px.reshape(-1))
    image.update()


def save_image(image, path):
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()


def palette(image, n=10):
    """Dominant colours of a texture (for planning a recolor): [(share, [h, s, v], [r, g, b])]"""
    w, h = image.size
    px = np.empty(w * h * 4, dtype=np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(-1, 4)[::7, :3]
    q = np.round(px * 15).astype(int)
    keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    out = []
    for i in np.argsort(-counts)[:n]:
        rgb = np.array([(vals[i] >> 8) & 15, (vals[i] >> 4) & 15, vals[i] & 15]) / 15.0
        hsv = rgb_to_hsv(rgb[None, :])[0]
        out.append((round(float(counts[i]) / len(keys), 3), [round(float(hsv[0])), round(float(hsv[1]), 2), round(float(hsv[2]), 2)], [round(float(c), 2) for c in rgb]))
    return out


# ----------------------------------------------------------------------------- preview
def setup_preview(height_m, textured=True):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 420, 520
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE" if textured else "MATERIAL"
    scene.display.shading.show_cavity = False
    scene.display.shading.show_shadows = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.32, 0.36, 0.42)
    scene.view_settings.view_transform = "Standard"
    cams = {}
    c = Vector((0, 0, height_m * 0.52))
    dist = height_m * 2.5
    for name, d in (("front", Vector((0.0, -1.0, 0.08))), ("side", Vector((-1.0, 0.0, 0.08))), ("back", Vector((0.55, 1.0, 0.2))), ("q", Vector((-0.7, -1.0, 0.25)))):
        cd = bpy.data.cameras.new(name)
        cd.lens = 55
        cam = bpy.data.objects.new("cam_" + name, cd)
        scene.collection.objects.link(cam)
        cam.location = c + d.normalized() * dist
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        cams[name] = cam
    return cams


def render(cams, names, prefix):
    scene = bpy.context.scene
    out = []
    for n in names:
        scene.camera = cams[n]
        scene.render.filepath = "%s_%s.png" % (prefix, n)
        bpy.ops.render.render(write_still=True)
        out.append(scene.render.filepath)
    return out


def rig_pictures(auto, prefix):
    """Where the auto-rig put the joints: the model see-through, joints and bones in red (front and side)."""
    J = {k: Vector(v) for k, v in auto["joints"].items()}
    H = auto["measures"]["height"]
    marks = autorig.rig_overlay(J, 0.012 * H)
    cams = setup_preview(H * 1.25)                      # a T-pose is as wide as it is tall
    for c in cams.values():
        c.location.z -= 0.065 * H
    sh = bpy.context.scene.display.shading
    sh.show_xray, sh.xray_alpha = True, 0.35
    out = render(cams, ["front", "side"], prefix + "_rig")
    sh.show_xray = False
    bpy.data.objects.remove(marks, do_unlink=True)
    for c in cams.values():
        bpy.data.objects.remove(c, do_unlink=True)
    return out


def rotate_pose(arm, bone, axis, deg):
    """Rotate a pose bone about an axis given in character space (armature space) through its joint."""
    pb = arm.pose.bones[bone]
    M = pb.matrix.copy()
    p = M.to_translation()
    R = Matrix.Translation(p) @ Quaternion(axis, math.radians(deg)).to_matrix().to_4x4() @ Matrix.Translation(-p)
    pb.matrix = R @ M
    bpy.context.view_layer.update()


TEST_POSE = [("upperarm_l", (0, 1, 0), -70), ("lowerarm_l", (1, 0, 0), -60), ("upperarm_r", (1, 0, 0), -55), ("lowerarm_r", (1, 0, 0), -70),
             ("thigh_l", (1, 0, 0), -50), ("calf_l", (1, 0, 0), 65), ("thigh_r", (1, 0, 0), 22), ("head", (0, 0, 1), 28), ("spine_03", (1, 0, 0), 12)]


# ----------------------------------------------------------------------------- costume parts
class Body:
    """What a costume part needs to know about the finished character (all in metres, character space)."""

    def __init__(self, ob, arm, F):
        self.ob, self.arm = ob, arm
        self.joint = {n: m.to_translation() * 0.01 for n, m in F.items()}
        me = ob.data
        idx = {g.name: g.index for g in ob.vertex_groups}
        co = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        self.co = co.reshape(-1, 3) * 0.01
        self.top_group = []
        for v in me.vertices:
            best = max(v.groups, key=lambda g: g.weight, default=None)
            self.top_group.append(best.group if best else -1)
        self.top_group = np.array(self.top_group)
        self.idx = idx
        head = self.points("head")
        if len(head) == 0:
            head = self.co
        self.head_min, self.head_max = head.min(0), head.max(0)
        self.head_c = 0.5 * (self.head_min + self.head_max)
        self.head_w = float(self.head_max[0] - self.head_min[0])
        self.head_d = float(self.head_max[1] - self.head_min[1])
        self.head_h = float(self.head_max[2] - self.head_min[2])
        self.height = float(self.co[:, 2].max())

    def points(self, *bones):
        ids = [self.idx[b] for b in bones if b in self.idx]
        return self.co[np.isin(self.top_group, ids)]

    def front(self, z, bones=None, x=0.0, band=0.03):
        """y of the surface that faces the viewer (-Y) at height z around x."""
        pts = self.points(*bones) if bones else self.co
        m = (np.abs(pts[:, 2] - z) < band) & (np.abs(pts[:, 0] - x) < band * 2)
        return float(pts[m][:, 1].min()) if m.any() else float(pts[:, 1].min())

    def back(self, z, bones=None, x=0.0, band=0.03):
        pts = self.points(*bones) if bones else self.co
        m = (np.abs(pts[:, 2] - z) < band) & (np.abs(pts[:, 0] - x) < band * 2)
        return float(pts[m][:, 1].max()) if m.any() else float(pts[:, 1].max())

    def top(self, x, y, bones=None, band=0.03):
        """z of the surface seen from above at (x, y)."""
        pts = self.points(*bones) if bones else self.co
        m = (np.abs(pts[:, 0] - x) < band) & (np.abs(pts[:, 1] - y) < band)
        return float(pts[m][:, 2].max()) if m.any() else float(pts[:, 2].max())

    def half_width(self, z, bones=None, band=0.03):
        pts = self.points(*bones) if bones else self.co
        m = np.abs(pts[:, 2] - z) < band
        return float(np.abs(pts[m][:, 0]).max()) if m.any() else float(np.abs(pts[:, 0]).max())


PART_MATS = {}


def part_mat(name, color, rough=0.8, metal=0.0, emit=0.0):
    m = bpy.data.materials.get("P_" + name)
    if m is None:
        m = bpy.data.materials.new("P_" + name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        m.diffuse_color = (*color[:3], 1.0)
        PART_MATS[m.name] = {"color": [round(float(c), 4) for c in color[:3]], "rough": rough, "metal": metal, "emit": emit}
    return m


def _obj(name, bm, material, smooth=35.0):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(material)
    if smooth:
        bm = bmesh.new()
        bm.from_mesh(me)
        lim = math.radians(smooth)
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > lim)
        bm.to_mesh(me)
        bm.free()
    return ob


def p_box(name, size, loc, material, rot=(0, 0, 0), taper=1.0, bevel=0.0, smooth=35.0):
    """Box centred on loc; taper scales the top face (x, y)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES")
    R = Matrix.Translation(Vector(loc)) @ (Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X"))
    bmesh.ops.transform(bm, matrix=R, verts=bm.verts)
    return _obj(name, bm, material, smooth)


def p_lathe(name, profile, loc, material, n=14, scale=(1, 1, 1), rot=(0, 0, 0), cap=True, smooth=40.0):
    """Surface of revolution about Z: profile = [(radius, z), ...] bottom to top; scale squashes it (x, y, z)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((math.cos(2 * math.pi * i / n) * r, math.sin(2 * math.pi * i / n) * r, z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if cap:
        if profile[0][0] > 1e-5:
            bm.faces.new(list(reversed(rings[0])))
        if profile[-1][0] > 1e-5:
            bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    M = Matrix.Translation(Vector(loc)) @ (Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X")) @ Matrix.Diagonal((*scale, 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, material, smooth)


def p_ball(name, r, loc, material, scale=(1, 1, 1), rot=(0, 0, 0), n=12, smooth=60.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=max(6, n * 2 // 3), radius=r)
    M = Matrix.Translation(Vector(loc)) @ (Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X")) @ Matrix.Diagonal((*scale, 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _obj(name, bm, material, smooth)


PARTS = {}


def part(fn):
    PARTS[fn.__name__] = fn
    return fn


# PARTS — costume pieces a spec can add: {"kind": "<name>", ...options}. Every piece is sized from the character's own
# head / body, so the same spec line works on any model. Colours are [r, g, b] 0-1 (sRGB); each piece is skinned to one bone.
@part
def hat_dongpo(b, color=(0.03, 0.03, 0.04), trim=(0.075, 0.075, 0.095), height=0.38, width=0.5, sink=0.14):
    """东坡巾 — the tall square hat of a Song scholar: a high inner tube inside a lower wall that is open at the front."""
    c, w, d, h, top = b.head_c, b.head_w, b.head_d, b.head_h, float(b.head_max[2])
    z0 = top - sink * h
    sx, sy, sz = w * width, d * width * 0.94, h * (height + sink)
    m1, m2 = part_mat("hat", color, rough=0.9), part_mat("hat_trim", trim, rough=0.85)
    cy = c[1] + 0.03 * d
    out = [p_box("hat_inner", (sx, sy, sz), (c[0], cy, z0 + sz / 2), m1, taper=1.14, bevel=0.012 * h)]
    o, t, oz = 0.05 * w, 0.04 * w, sz * 0.64
    ox, oy = sx / 2 + o, sy / 2 + o
    for sgn in (-1.0, 1.0):
        out.append(p_box("hat_side", (t, 2 * oy, oz), (c[0] + sgn * (ox - t / 2), cy, z0 + oz / 2), m2, bevel=0.008 * h, rot=(0, sgn * 5.0, 0)))
        out.append(p_box("hat_front", (0.7 * ox, t, oz), (c[0] + sgn * 0.65 * ox, cy - oy + t / 2, z0 + oz / 2), m2, bevel=0.008 * h))
    out.append(p_box("hat_back", (2 * ox, t, oz), (c[0], cy + oy - t / 2, z0 + oz / 2), m2, bevel=0.008 * h))
    return [(ob, "head") for ob in out]


@part
def hat_futou(b, color=(0.03, 0.03, 0.04), trim=(0.075, 0.075, 0.095), wings=0.5, sink=0.3):
    """展脚幞头 — the black cap of a Song official: a round cap close to the head, a raised back, two long straight wings."""
    c, w, d, h, top = b.head_c, b.head_w, b.head_d, b.head_h, float(b.head_max[2])
    z0 = top - sink * h
    m, m2 = part_mat("hat", color, rough=0.88), part_mat("hat_trim", trim, rough=0.85)
    rx, ry = 0.455 * w, 0.47 * d
    prof = [(1.0, 0.0), (0.985, 0.12), (0.9, 0.23), (0.7, 0.32), (0.4, 0.375), (0.0, 0.395)]
    out = [p_lathe("cap", [(r, z * h) for r, z in prof], (c[0], c[1] + 0.02 * d, z0), m, n=16, scale=(rx, ry, 1.0))]
    out.append(p_box("cap_back", (0.5 * w, 0.3 * d, 0.34 * h), (c[0], c[1] + 0.2 * d, z0 + 0.36 * h), m2, taper=0.82, bevel=0.035 * h))
    for sgn in (-1.0, 1.0):
        L = wings * w
        out.append(p_box("cap_wing", (L, 0.06 * d, 0.028 * h), (c[0] + sgn * (0.2 * w + L / 2), c[1] + 0.33 * d, z0 + 0.3 * h), m2, bevel=0.006 * h))
    return [(ob, "head") for ob in out]


@part
def hair_bun(b, color=(0.05, 0.04, 0.04), size=0.2, pin=(0.75, 0.62, 0.3)):
    """发髻 — a topknot with a hairpin, for characters who go bare-headed."""
    c, w, d, h, top = b.head_c, b.head_w, b.head_d, b.head_h, float(b.head_max[2])
    m = part_mat("hair", color, rough=0.7)
    r = size * w
    out = [p_ball("bun", r, (c[0], c[1] + 0.05 * d, top + r * 0.45), m, scale=(1.0, 1.0, 0.9))]
    if pin:
        out.append(p_box("pin", (r * 3.2, r * 0.16, r * 0.16), (c[0], c[1] + 0.05 * d, top + r * 0.5), part_mat("pin", pin, rough=0.4, metal=0.6), bevel=r * 0.03))
    return [(ob, "head") for ob in out]


@part
def beard(b, color=(0.05, 0.045, 0.045), length=0.2, moustache=True, goatee=True, mouth=0.2):
    """胡须 — moustache strokes under the nose and a pointed beard on the chin. length = how far the beard hangs, as a share
    of the head height; `mouth` = height of the mouth above the chin (move it when the strokes do not sit right on a model)."""
    c, w, d, h = b.head_c, b.head_w, b.head_d, b.head_h
    chin = float(b.head_min[2])
    m = part_mat("beard", color, rough=0.8)
    out = []
    if moustache:
        z = chin + (mouth + 0.055) * h
        for sgn in (-1.0, 1.0):
            x = c[0] + sgn * 0.085 * w
            y = b.front(z, ["head"], x=x, band=0.03 * h + 0.004) - 0.004 * h
            out.append(p_ball("moustache", 0.5, (x, y, z), m, scale=(0.13 * w, 0.035 * d, 0.03 * h), rot=(0, sgn * 22.0, 0), n=10))
    if goatee:
        z1 = chin + (mouth - 0.03) * h
        L = max(length, 0.05) * h
        y = b.front(z1, ["head"], x=c[0], band=0.03 * h + 0.004) + 0.004 * d
        prof = [(0.0, -L), (0.5, -L * 0.75), (1.0, -L * 0.32), (0.9, -L * 0.05), (0.45, 0.02 * h)]
        out.append(p_lathe("goatee", prof, (c[0], y, z1), m, n=10, scale=(0.085 * w, 0.06 * d, 1.0), rot=(6.0, 0, 0)))
    return [(ob, "head") for ob in out]


@part
def sash(b, color=(0.55, 0.12, 0.1), width=0.05):
    """腰带 / 绦带 — a cloth band round the waist with a knot and two hanging ends at the front."""
    hip = b.joint["pelvis"]
    z = hip[2] + 0.02 * b.height
    m = part_mat("sash", color, rough=0.85)
    rx = b.half_width(z, ["pelvis", "spine_01", "spine_02"], band=0.04) + 0.012
    f = b.front(z, ["pelvis", "spine_01", "spine_02"], band=0.04)
    k = b.back(z, ["pelvis", "spine_01", "spine_02"], band=0.04)
    ry, cy = 0.5 * (k - f) + 0.012, 0.5 * (k + f)
    hw = width * b.height
    out = [p_lathe("sash", [(1.0, -hw / 2), (1.04, 0.0), (1.0, hw / 2)], (hip[0], cy, z), m, n=18, scale=(rx, ry, 1.0), cap=False)]
    out.append(p_ball("knot", 0.5, (hip[0], cy - ry - 0.004, z), m, scale=(hw * 1.2, hw * 0.7, hw * 1.1), n=8))
    for sgn in (-1.0, 1.0):
        out.append(p_box("sash_end", (hw * 0.55, hw * 0.2, hw * 2.6), (hip[0] + sgn * hw * 0.45, cy - ry - 0.004, z - hw * 1.5), m, rot=(0, sgn * 9.0, 0), bevel=hw * 0.04))
    return [(ob, "pelvis") for ob in out]


TORSO = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05"]


def _chest(b, share=0.5):
    """A point on the front of the torso: share 0 = hip height, 1 = just under the chin. -> (x, y of the surface, z)"""
    z = float(b.joint["pelvis"][2]) + share * (float(b.head_min[2]) - float(b.joint["pelvis"][2]))
    return float(b.joint["pelvis"][0]), b.front(z, TORSO, band=0.05), z


@part
def frog_eyes(b, color=(0.10, 0.36, 0.16), white=(0.97, 0.97, 0.92), pupil=(0.03, 0.03, 0.03), size=0.2, spread=0.24):
    """蛙眼 — two big round eyes on top of the head or hood: a hooded character becomes a frog."""
    c, w, d, h = b.head_c, b.head_w, b.head_d, b.head_h
    r = size * w
    mg, mw, mp = part_mat("frog", color, rough=0.75), part_mat("frog_eye", white, rough=0.35), part_mat("frog_pupil", pupil, rough=0.3)
    out = []
    for sgn in (-1.0, 1.0):
        x = c[0] + sgn * spread * w
        y = c[1] - 0.12 * d
        z = b.top(x, y, ["head"], band=r * 0.7) + r * 0.38
        out.append(p_ball("eye_socket", r, (x, y, z), mg))
        out.append(p_ball("eye_white", r * 0.8, (x, y - r * 0.42, z + r * 0.1), mw))
        out.append(p_ball("eye_pupil", r * 0.42, (x, y - r * 1.03, z + r * 0.12), mp, scale=(1.0, 0.45, 1.0)))
    return [(ob, "head") for ob in out]


@part
def blush(b, color=(0.96, 0.42, 0.48), size=0.08, height=0.25, spread=0.19):
    """腮红 — two pink cheeks (a child, a shy character)."""
    c, w, d, h = b.head_c, b.head_w, b.head_d, b.head_h
    chin = float(b.head_min[2])
    m = part_mat("blush", color, rough=0.9)
    z = chin + height * h
    out = []
    for sgn in (-1.0, 1.0):
        x = c[0] + sgn * spread * w
        y = b.front(z, ["head"], x=x, band=0.03 * h + 0.004) - 0.001 * d
        out.append(p_ball("blush", 0.5, (x, y, z), m, scale=(size * w * 1.5, 0.03 * d, size * w), n=10))
    return [(ob, "head") for ob in out]


@part
def bib(b, color=(0.99, 0.96, 0.86), trim=(0.97, 0.62, 0.68), size=0.1, share=0.72):
    """围兜 — a baby's bib on the chest, with a coloured rim."""
    x, y, z = _chest(b, share)
    r = size * b.height
    m, mt = part_mat("bib", color, rough=0.9), part_mat("bib_trim", trim, rough=0.9)
    out = [p_ball("bib", 0.5, (x, y - 0.004, z), m, scale=(2.0 * r, 0.03, 1.7 * r), n=14),
           p_ball("bib_rim", 0.5, (x, y + 0.002, z), mt, scale=(2.3 * r, 0.03, 2.0 * r), n=14),
           p_ball("bib_drop", 0.5, (x, y - 0.018, z - 0.1 * r), mt, scale=(0.5 * r, 0.012, 0.62 * r), n=8)]
    return [(ob, "spine_04") for ob in out]


@part
def bottle(b, color=(0.98, 0.98, 0.95), cap=(0.99, 0.74, 0.28), teat=(0.95, 0.72, 0.55), size=0.17, side=1.0):
    """奶瓶 — a baby bottle carried at the hip."""
    hip = b.joint["pelvis"]
    z = float(hip[2]) - 0.02 * b.height
    L = size * b.height
    r = L * 0.25
    x = float(hip[0]) + side * (b.half_width(z, TORSO, band=0.05) + r * 0.7)
    y = 0.5 * (b.front(z, TORSO, band=0.05) + b.back(z, TORSO, band=0.05)) - r * 0.4
    mb, mc, mt = part_mat("bottle", color, rough=0.25), part_mat("bottle_cap", cap, rough=0.5), part_mat("bottle_teat", teat, rough=0.6)
    rot = (0.0, side * 14.0, 0.0)
    out = [p_lathe("bottle", [(0.86 * r, 0.0), (r, 0.05 * L), (r, 0.58 * L), (0.82 * r, 0.66 * L), (0.66 * r, 0.7 * L)], (x, y, z), mb, n=14, rot=rot),
           p_lathe("bottle_cap", [(0.74 * r, 0.69 * L), (0.76 * r, 0.71 * L), (0.76 * r, 0.8 * L), (0.6 * r, 0.82 * L)], (x, y, z), mc, n=14, rot=rot),
           p_lathe("bottle_teat", [(0.46 * r, 0.81 * L), (0.5 * r, 0.87 * L), (0.24 * r, 0.93 * L), (0.2 * r, 1.0 * L), (0.0, 1.03 * L)], (x, y, z), mt, n=10, rot=rot)]
    return [(ob, "pelvis") for ob in out]


@part
def tie(b, color=(0.72, 0.08, 0.1), length=0.62, width=0.035):
    """领带 — knot under the chin, blade down the chest (length = share of the torso it covers)."""
    x, _, z1 = _chest(b, 0.97)
    _, _, z0 = _chest(b, 0.97 - length)
    m = part_mat("tie", color, rough=0.6)
    wd = width * b.height
    y = min(b.front(z, TORSO, band=0.04) for z in (z0, 0.5 * (z0 + z1), z1)) - 0.012
    out = [p_box("tie_knot", (wd * 1.15, 0.022, wd * 0.9), (x, y, z1 - wd * 0.45), m, taper=1.25, bevel=0.004),
           p_box("tie_blade", (wd * 1.5, 0.014, (z1 - z0) - wd), (x, y, 0.5 * (z0 + z1) - wd * 0.1), m, taper=0.62, bevel=0.003),
           p_box("tie_tip", (wd * 1.06, 0.014, wd * 1.06), (x, y, z0 + wd * 0.3), m, rot=(0, 45.0, 0), bevel=0.003)]
    return [(ob, "spine_04") for ob in out]


@part
def glasses(b, color=(0.04, 0.04, 0.05), size=0.15, height=0.4, spread=0.17, round=False):
    """眼镜 — a pair of frames in front of the eyes (height = eye line above the chin, as a share of the head height)."""
    c, w, d, h = b.head_c, b.head_w, b.head_d, b.head_h
    z = float(b.head_min[2]) + height * h
    m = part_mat("glasses", color, rough=0.35)
    s, t = size * w, 0.016 * w
    y = min(b.front(z, ["head"], x=c[0] + sgn * spread * w, band=0.03 * h + 0.004) for sgn in (-1.0, 1.0)) - 0.014 * d
    out = []
    for sgn in (-1.0, 1.0):
        x = c[0] + sgn * spread * w
        if round:
            out.append(p_lathe("rim", [(0.5 * s - t, -t / 2), (0.5 * s, -t / 2), (0.5 * s, t / 2), (0.5 * s - t, t / 2), (0.5 * s - t, -t / 2)], (x, y, z), m, n=14, rot=(90, 0, 0), cap=False))
        else:
            for dz in (-0.5, 0.5):
                out.append(p_box("rim_h", (s, t, t), (x, y, z + dz * (s * 0.72 - t)), m))
            for dx in (-0.5, 0.5):
                out.append(p_box("rim_v", (t, t, s * 0.72), (x + dx * (s - t), y, z), m))
        out.append(p_box("arm", (t, 0.36 * d, t), (x + sgn * 0.5 * s, y + 0.18 * d, z + 0.1 * s), m))
    out.append(p_box("bridge", (2 * spread * w - s, t, t), (c[0], y, z + 0.08 * s), m))
    return [(ob, "head") for ob in out]


@part
def badge(b, color=(0.13, 0.38, 0.85), card=(0.97, 0.97, 0.95), size=0.065, share=0.42):
    """工牌 — a lanyard round the neck with a card on the chest (office worker, staff, student)."""
    x, y, z = _chest(b, share)
    _, y1, z1 = _chest(b, 0.95)
    H = size * b.height
    ms, mc, mh = part_mat("lanyard", color, rough=0.7), part_mat("badge_card", card, rough=0.5), part_mat("badge_head", color, rough=0.5)
    yy = min(y, y1) - 0.012
    out = [p_box("card", (H * 0.8, 0.008, H * 1.1), (x, yy, z), mc, bevel=0.003),
           p_box("card_photo", (H * 0.34, 0.004, H * 0.38), (x, yy - 0.006, z + H * 0.2), mh),
           p_box("card_line", (H * 0.5, 0.004, H * 0.07), (x, yy - 0.006, z - H * 0.22), ms)]
    half = 0.5 * b.half_width(z1, TORSO, band=0.05)
    top = z + H * 0.55
    L = math.hypot(half, z1 - top)
    ang = math.degrees(math.atan2(half, z1 - top))
    for sgn in (-1.0, 1.0):
        out.append(p_box("strap", (0.012, 0.008, L), (x + sgn * half * 0.5, yy, 0.5 * (top + z1)), ms, rot=(0, sgn * ang, 0)))
    return [(ob, "spine_04") for ob in out]


@part
def cap(b, color=(0.08, 0.11, 0.26), band=(0.03, 0.03, 0.05), badge=(0.88, 0.72, 0.25), sink=0.2):
    """大檐帽 — a peaked cap with a badge (guard, driver, officer)."""
    c, w, d, h, top = b.head_c, b.head_w, b.head_d, b.head_h, float(b.head_max[2])
    z0 = top - sink * h
    m, mb, mg = part_mat("cap", color, rough=0.8), part_mat("cap_band", band, rough=0.6), part_mat("cap_badge", badge, rough=0.35, metal=0.8)
    rx, ry = 0.5 * w, 0.5 * d
    out = [p_lathe("cap_band", [(1.0, 0.0), (1.0, 0.09 * h)], (c[0], c[1], z0), mb, n=18, scale=(rx, ry, 1.0)),
           p_lathe("cap_crown", [(1.0, 0.09 * h), (1.16, 0.22 * h), (1.1, 0.27 * h), (0.0, 0.29 * h)], (c[0], c[1], z0), m, n=18, scale=(rx, ry, 1.0)),
           p_ball("cap_visor", 0.5, (c[0], c[1] - 0.48 * d, z0 + 0.012 * h), mb, scale=(0.78 * w, 0.42 * d, 0.03 * h), rot=(-9.0, 0, 0), n=12),
           p_ball("cap_badge", 0.5, (c[0], c[1] - ry * 1.03, z0 + 0.15 * h), mg, scale=(0.1 * w, 0.03 * d, 0.1 * h), n=8)]
    return [(ob, "head") for ob in out]


@part
def hair(b, color=(0.06, 0.05, 0.05), sink=0.34, parting=True):
    """头发 — a short cap of hair for models that come bald or lose their hair with a removed hat."""
    c, w, d, h, top = b.head_c, b.head_w, b.head_d, b.head_h, float(b.head_max[2])
    m = part_mat("hair", color, rough=0.7)
    z0 = top - sink * h
    prof = [(1.03, 0.0), (1.04, 0.1), (0.98, 0.2), (0.82, 0.29), (0.5, 0.355), (0.0, 0.375)]
    out = [p_lathe("hair", [(r, z * h) for r, z in prof], (c[0], c[1] + 0.04 * d, z0), m, n=16, scale=(0.5 * w, 0.49 * d, 1.0))]
    if parting:
        out.append(p_ball("fringe", 0.5, (c[0] + 0.1 * w, c[1] - 0.4 * d, z0 + 0.1 * h), m, scale=(0.62 * w, 0.2 * d, 0.2 * h), rot=(0, 12.0, 0), n=10))
    return [(ob, "head") for ob in out]


# ----------------------------------------------------------------------------- main
def inspect(path, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = import_model(path)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    if not any(o.type == "ARMATURE" for o in objs):
        arm, rigid, left = None, [], []
        skinned = [o for o in objs if o.type == "MESH" and o.visible_get()]
        if not skinned:
            raise RuntimeError("the model contains no mesh")
        info = {"armature": None, "bones": [], "skinned": {}, "attachments": {}, "left_out": left, "materials": {},
                "note": "no rig: rebind reduces and auto-rigs such a model (autorig.py). It has to stand upright in a T- or A-pose."}
    else:
        arm, skinned, rigid, left = classify(objs, [])
        info = {"armature": arm.name, "bones": [b.name for b in arm.data.bones], "skinned": {}, "attachments": {}, "left_out": left, "materials": {}}
    for o in skinned:
        info["skinned"][o.name] = {"verts": len(o.data.vertices), "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
                                   "shape_keys": [k.name for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else []}
    for o, b in rigid:
        info["attachments"][o.name] = {"bone": b, "verts": len(o.data.vertices)}
    for o in skinned + [r[0] for r in rigid]:
        for m in o.data.materials:
            if m and m.name not in info["materials"]:
                img, col = base_color_source(m)
                e = {"color": [round(c, 3) for c in col[:3]]}
                if img:
                    e["texture"] = [img.name, img.size[0], img.size[1]]
                    e["palette"] = palette(img)
                    save_image(img, os.path.join(out_dir, re.sub(r"[^A-Za-z0-9_]", "_", img.name) + ".png"))
                info["materials"][m.name] = e
    if arm is not None:
        try:
            slots, spine, neck, direct = match_bones(arm, set(), {})
            info["matched"] = {"slots": slots, "spine": spine, "neck": neck}
        except RuntimeError as e:
            info["match_error"] = str(e)
    pts = []
    for o in skinned:                                   # dense scans have a million vertices: a sample is enough to measure
        co = autorig.coords(o.data)
        co = co[:: max(1, len(co) // 100000)]
        M = o.matrix_world
        pts += [M @ Vector(c) for c in co]
    zs = [p.z for p in pts]
    info["height"] = round(max(zs) - min(zs), 4)
    h = max(zs) - min(zs)
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.visible_get():
            o.hide_render = True
    cams = setup_preview(h * 1.15)
    for c in cams.values():
        c.location.z += min(zs)
    info["previews"] = render(cams, ["front", "side", "back"], os.path.join(out_dir, "inspect"))
    with open(os.path.join(out_dir, "inspect.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print("RESULT_JSON:" + json.dumps(info, ensure_ascii=False))


def run(spec, preview=False):
    out_dir = spec["out"]
    name = spec["name"]
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    warnings = []

    # ---- the standard skeleton
    std_objs = import_model(spec["skeleton"])
    arm = next(o for o in std_objs if o.type == "ARMATURE")
    for o in std_objs:
        if o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    arm.name = "root"                                   # the armature object IS the root bone of the standard skeleton
    std = Std(arm)

    # ---- the character
    src_objs = import_model(spec["source"])
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    auto = None
    if not any(o.type == "ARMATURE" for o in src_objs):
        log("the model has no rig: reducing and auto-rigging it")
        src_objs, auto = autorig.rig(src_objs, spec, warnings, log)
        if preview:
            auto["previews"] = rig_pictures(auto, os.path.join(out_dir, name))
    src, skinned, rigid, left = classify(src_objs, spec.get("drop", []))
    if auto:
        left = left + auto.pop("left_out")
    src.animation_data_clear()
    for pb in src.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    slots, spine, neck, direct = match_bones(src, std.names, spec.get("bones"))
    has_ball = "ball_l" in slots and "ball_r" in slots
    A, k, src_h = alignment(src, skinned, slots, spec.get("height"), arm.matrix_world)
    to_std = A @ src.matrix_world

    def joint(bone):
        return to_std @ src.data.bones[bone].head_local

    J = {key: joint(b) for key, b in slots.items()}
    for i, b in enumerate(spine):
        J["spine:%d" % i] = joint(b)
    for i, b in enumerate(neck):
        J["neck:%d" % i] = joint(b)
    hand_len = 0.0
    for x in "lr":
        hand_bones = {b for b, t in direct.items() if t == "hand_" + x}
        kids = [c.name for c in src.data.bones[slots["hand_" + x]].children_recursive]
        pts = [A @ p for p in world_verts(skinned, hand_bones | set(kids))]
        if pts:
            hand_len += 0.5 * max((p - J["hand_" + x]).length for p in pts)
        mid = [b for b, t in direct.items() if t == "middle_01_" + x]
        if mid:
            J["tip_" + x] = joint(mid[0])
    scale, s = fit_scales(std, J, hand_len)
    F = fitted_rest(std, scale)
    Fp = {n: m.to_translation() for n, m in F.items()}
    # put the source's hips over the fitted hips so the torso is not sheared front/back
    dy = 0.5 * (Fp["thigh_l"].y + Fp["thigh_r"].y) - 0.5 * (J["thigh_l"].y + J["thigh_r"].y)
    shift = Matrix.Translation(Vector((0, dy, 0)))
    A = shift @ A
    to_std = A @ src.matrix_world
    J = {key: shift @ p for key, p in J.items()}
    # which standard spine bone takes each source spine bone: the nearest one upwards
    spine_std, used = [], -1
    for i, b in enumerate(spine):
        z = J["spine:%d" % i].z
        best = min(range(used + 1, len(SPINE)), key=lambda j: abs(Fp[SPINE[j]].z - z), default=len(SPINE) - 1)
        best = max(best, min(used + 1, len(SPINE) - 1))
        spine_std.append(SPINE[best])
        used = best
    target = weight_targets(src, direct, slots, spine, neck, spine_std, std.names)
    offsets = {key: round((Fp[key] - J[key]).length, 2) for key in J if key in Fp}
    log("scales", {a: round(b, 3) for a, b in s.items()})
    log("joint offsets cm", offsets)

    # ---- fitted standard skeleton, posed source, baked meshes
    apply_rest(std, F, scale)
    plan = pose_plan(std, F, J, slots, spine, neck, has_ball)
    apply_pose(src, plan, A)
    bpy.context.view_layer.update()
    for o in skinned:
        bake_pose(o, src)
    bpy.context.view_layer.update()
    parts = []
    for o in skinned:
        loose = remap_groups(o, target)
        if loose:
            warnings.append("%s: %d vertices had no usable weights, bound to pelvis" % (o.name, loose))
        to_space(o, A)
        parts.append(o)
    body = join(parts, name)
    b = Body(body, arm, F)                             # the bare character: measurements and anchors for costume parts
    attached = {}
    extra = []
    for o, bone in rigid:
        t = target.get(bone, "pelvis") if bone else "pelvis"
        attached[o.name] = t
        to_space(o, A)
        rigid_group(o, t)
        extra.append(o)
    if extra:
        body = join([body] + extra, name)
    for o in list(src_objs):
        try:
            if o is not body and o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        except ReferenceError:
            pass

    # ---- textures
    textures = {}
    mats = {}
    for m in body.data.materials:
        if m is None:
            continue
        img, col = base_color_source(m)
        e = {"color": [round(float(c), 4) for c in col[:3]], "rough": 0.75, "metal": 0.0}
        if img is not None:
            big = spec.get("max_texture")
            if big and img.name not in textures and max(img.size) > big:
                k2 = float(big) / max(img.size)
                img.scale(max(1, int(round(img.size[0] * k2))), max(1, int(round(img.size[1] * k2))))
            if spec.get("recolor"):
                recolor(img, spec["recolor"])
            fn = "T_%s_%s.png" % (name, re.sub(r"[^A-Za-z0-9]", "", img.name.split(".")[0]) or "base")
            if img.name not in textures:
                save_image(img, os.path.join(out_dir, fn))
                textures[img.name] = fn
            e["texture"] = textures[img.name]
        mats[m.name] = e

    # ---- costume parts (built in metres in character space, then skinned to one bone)
    added = []
    for p in spec.get("parts", []):
        fn = PARTS.get(p.get("kind"))
        if fn is None:
            raise RuntimeError("unknown part kind %r; available: %s" % (p.get("kind"), sorted(PARTS)))
        for ob, bone in fn(b, **{k2: v for k2, v in p.items() if k2 != "kind"}):
            ob.data.transform(Matrix.Scale(100.0, 4))
            rigid_group(ob, bone)
            added.append(ob)
    if added:
        body = join([body] + added, name)
    for mn, e in PART_MATS.items():
        mats[mn] = e

    # ---- bind to the fitted skeleton
    body.parent = arm
    body.matrix_parent_inverse = Matrix.Identity(4)
    body.matrix_basis = Matrix.Identity(4)
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    max_tris = spec.get("max_tris")
    if max_tris and tris > max_tris:
        d = body.modifiers.new("Decimate", "DECIMATE")
        d.ratio = max_tris / float(tris)
        with bpy.context.temp_override(object=body, active_object=body, selected_objects=[body], selected_editable_objects=[body]):
            bpy.ops.object.modifier_move_to_index(modifier=d.name, index=0)
            bpy.ops.object.modifier_apply(modifier=d.name)
        tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    bpy.context.view_layer.update()

    # ---- export
    for o in bpy.data.objects:
        o.select_set(o is arm or o is body)
    bpy.context.view_layer.objects.active = arm
    fbx = os.path.join(out_dir, name + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
        armature_nodetype="NULL", apply_scale_options="FBX_SCALE_NONE", bake_anim=False, use_armature_deform_only=False, mesh_smooth_type="FACE",
        use_mesh_modifiers=False, use_tspace=False, path_mode="COPY", embed_textures=False)

    # ---- numbers for the level builder
    co = np.empty(len(body.data.vertices) * 3, dtype=np.float64)
    body.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    full_h = float(co[:, 2].max())
    height = b.height * 100.0                          # floor to the top of the bare head
    head_h = b.head_h * 100.0
    torso = b.points("pelvis", *SPINE, "thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r")
    radius = float(np.percentile(np.abs(torso[:, 0]), 97) * 100.0) + 6.0 if len(torso) else 34.0
    stride = float(Fp["thigh_l"].z / std.P0["thigh_l"].z)
    capsule_half = max(height * 0.5, radius + 2.0)
    # standard proportions (the mannequin and look-alikes): the story camera follows the bones. Everything else is framed
    # from three landmarks - chin, top of the bare head, top of hat / hair (BP_SI_Character.GetFramePoint)
    standard = abs(full_h - 180.5) <= 6.0 and abs(stride - 1.0) <= 0.05 and abs(head_h / STD_HEAD_H - 1.0) <= 0.08
    report = {
        "name": name, "fbx": fbx, "source": spec["source"], "textures": textures, "materials": mats,
        "verts": len(body.data.vertices), "tris": tris,
        "height_cm": round(height, 1), "full_height_cm": round(full_h, 1), "head_height_cm": round(head_h, 1),
        "capsule_half": round(capsule_half, 1), "capsule_radius": round(min(max(radius, 16.0), 44.0), 1),
        "emote_z": round(full_h + 12.0, 1), "stride": round(stride, 3),
        "head_offset": round(max(b.head_c[2] * 100.0 - Fp["head"].z - STD_HEAD_OFFSET, 0.0), 1),
        "body_top": 0.0 if standard else round(full_h, 1),
        "chin_z": 0.0 if standard else round(height - head_h, 1),
        "head_size": 0.0 if standard else round(head_h, 1),
        "scales": {a2: round(v, 3) for a2, v in s.items()}, "joint_offsets_cm": offsets, "source_scale": round(k, 4), "source_height": round(src_h, 4),
        "matched": {"slots": slots, "spine": dict(zip(spine, spine_std)), "neck": neck}, "attachments": attached,
        "left_out": left, "morphs": [kb.name for kb in body.data.shape_keys.key_blocks][1:] if body.data.shape_keys else [], "warnings": warnings,
    }
    if auto:
        report["autorig"] = auto
    big = {key: v for key, v in offsets.items() if key.split("_")[0] in ("thigh", "upperarm", "head", "foot") and v > 0.08 * height}
    if big:
        warnings.append("some joints had to move far to fit the standard skeleton (cm): %s — check the preview" % big)

    if preview:
        if not textures:
            bpy.context.scene.display.shading.color_type = "MATERIAL"
        cams = setup_preview(full_h * 0.01, textured=bool(textures))
        report["previews"] = (auto or {}).get("previews", []) + render(cams, ["front", "side", "back"], os.path.join(out_dir, name))
        for bone, axis, deg in TEST_POSE:
            rotate_pose(arm, bone, Vector(axis), deg)
        report["previews"] += render(cams, ["q"], os.path.join(out_dir, name + "_pose"))
    with open(os.path.join(out_dir, name + ".rebind.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("RESULT_JSON:" + json.dumps(report, ensure_ascii=False))
    return report


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    if argv[0] == "--inspect":
        inspect(argv[1], argv[2])
        return
    with open(argv[0], encoding="utf-8") as f:
        spec = json.load(f)
    run(spec, preview="--preview" in argv)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:      # Blender exits with 0 even when the script dies: make the failure visible to the caller
        import traceback
        traceback.print_exc()
        print("RESULT_ERROR:" + str(e).replace("\n", " | "))
        sys.exit(1)
