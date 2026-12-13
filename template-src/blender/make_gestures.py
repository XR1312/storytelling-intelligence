"""Author the template's basic gestures (基本角色动作) on the standard skeleton, procedurally.

Run headless:
    blender --background --factory-startup --python make_gestures.py -- <SKM_Manny_Simple.fbx> <MM_Idle.fbx> <out_dir> [--preview] [--only a,b]

Every gesture is a short list of key poses written in "character space" (outward / forward / up, centimetres,
relative to the shoulder), solved per frame with an analytic two-bone IK on the UE5 mannequin skeleton and
baked to one FBX per gesture (A_SI_<name>.fbx).  They all start and end in the stock idle pose, so they can be
layered on the upper body while the legs keep idling / walking.

Nothing here is specific to the mannequin *mesh*: any character re-bound to the standard skeleton plays the
same animations.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

FPS = 30
RIGHT, FWD, UP = Vector((-1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))   # the imported mannequin faces -Y
AX_PITCH = UP.cross(FWD)      # + leans forward
AX_YAW = FWD.cross(RIGHT)     # + turns to the character's right
AX_ROLL = UP.cross(RIGHT)     # + tilts to the character's right
SPINE = ["spine_01", "spine_02", "spine_03", "spine_04", "spine_05"]
FINGERS = ["index", "middle", "ring", "pinky"]


def cs(v, side=1.0):
    """(outward, forward, up) -> armature space. side = +1 right hand, -1 left hand."""
    return RIGHT * (v[0] * side) + FWD * v[1] + UP * v[2]


def rot_about(point, axis, deg):
    return Matrix.Translation(point) @ Quaternion(axis, math.radians(deg)).to_matrix().to_4x4() @ Matrix.Translation(-point)


def frame_from(a, b):
    """Orthonormal 3x3 whose columns are (a, b made perpendicular to a, a x b)."""
    a = a.normalized()
    b = (b - a * b.dot(a)).normalized()
    c = a.cross(b)
    m = Matrix((a, b, c))
    m.transpose()
    return m


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


class Rig:
    def __init__(self, arm, idle_basis):
        self.arm = arm
        bones = sorted(arm.data.bones, key=lambda b: len(b.parent_recursive))
        self.order = [b.name for b in bones]
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.idle = idle_basis
        self.restpos = {n: self.rest[n].to_translation() for n in self.order}
        self.side = {}
        for s, sign in (("r", 1.0), ("l", -1.0)):
            up, lo, hand = "upperarm_" + s, "lowerarm_" + s, "hand_" + s
            R = {n: self.rest[n].to_3x3() for n in (up, lo, hand)}
            u0 = (self.restpos[lo] - self.restpos[up]).normalized()
            f0 = (self.restpos[hand] - self.restpos[lo]).normalized()
            zaxis = R[up] @ Vector((0, 0, 1))
            d = {
                "sign": sign,
                "L1": (self.restpos[lo] - self.restpos[up]).length, "L2": (self.restpos[hand] - self.restpos[lo]).length,
                "l_up": R[up].inverted() @ u0, "l_lo": R[lo].inverted() @ f0,
                # the elbow hinge is the bones' local Z; which way it points relative to the bend comes from the rest pose
                "hinge": 1.0 if zaxis.dot(u0.cross(f0)) > 0 else -1.0,
            }
            g0 = (self.restpos["middle_01_" + s] - self.restpos[hand]).normalized()
            q0 = (self.restpos["index_01_" + s] - self.restpos[hand]).cross(self.restpos["pinky_01_" + s] - self.restpos[hand]).normalized()
            if q0.x * (-self.restpos[hand].x) < 0:      # the palm faces the body's midline in the A-pose
                q0 = -q0
            d["hand_local"] = R[hand].inverted() @ frame_from(g0, q0)   # local frame (fingers, palm normal, ...)
            d["palm0"] = q0
            # finger curl: sign of the local-Z rotation that brings a finger towards the palm
            f = "index_01_" + s
            Rf = self.rest[f].to_3x3()
            dir0 = (self.restpos["index_02_" + s] - self.restpos[f]).normalized()
            test = (Rf @ Quaternion((0, 0, 1), math.radians(12)).to_matrix() @ Rf.inverted()) @ dir0
            d["curl"] = 1.0 if (test - dir0).dot(q0) > 0 else -1.0
            self.side[s] = d

    # ------------------------------------------------------------------ kinematics
    def fk(self, basis):
        M = {}
        for n in self.order:
            p = self.parent[n]
            M[n] = (M[p] @ self.rest[p].inverted() @ self.rest[n] @ basis[n]) if p else (self.rest[n] @ basis[n])
        return M

    def set_world(self, basis, M, n, D):
        p = self.parent[n]
        base = (M[p] @ self.rest[p].inverted() @ self.rest[n]) if p else self.rest[n]
        basis[n] = base.inverted() @ D

    def rotate(self, basis, n, axis, deg):
        """Rotate bone n about a character-space axis through its own joint (children follow)."""
        if abs(deg) < 1e-4:
            return
        M = self.fk(basis)
        self.set_world(basis, M, n, rot_about(M[n].to_translation(), axis, deg) @ M[n])

    # ------------------------------------------------------------------ pose solver
    def solve(self, spec):
        basis = {n: m.copy() for n, m in self.idle.items()}
        sp = spec.get("spine", (0, 0, 0))
        for n in SPINE:
            self.rotate(basis, n, AX_PITCH, sp[0] / 5.0)
            self.rotate(basis, n, AX_YAW, sp[1] / 5.0)
            self.rotate(basis, n, AX_ROLL, sp[2] / 5.0)
        hd = spec.get("head", (0, 0, 0))
        for n, w in (("neck_01", 0.15), ("neck_02", 0.15), ("head", 0.7)):
            self.rotate(basis, n, AX_PITCH, hd[0] * w)
            self.rotate(basis, n, AX_YAW, hd[1] * w)
            self.rotate(basis, n, AX_ROLL, hd[2] * w)
        cl = spec.get("clav", (0, 0))
        self.rotate(basis, "clavicle_r", RIGHT.cross(UP), cl[0])
        self.rotate(basis, "clavicle_l", (-RIGHT).cross(UP), cl[1])
        M_idle = self.fk(self.idle)
        M = self.fk(basis)
        # torso delta: hand targets ride on the chest when the spine bends
        torso = (M["spine_05"].to_3x3() @ M_idle["spine_05"].to_3x3().inverted())
        for s in ("r", "l"):
            h = spec.get(s + "h")
            if h and h.get("w", 1.0) > 1e-4:
                self._arm(basis, s, h, torso, M_idle)
            self._fingers(basis, s, spec.get("curl_" + s, 0.0), spec.get("point_" + s, 0.0), spec.get("thumb_" + s, 0.0))
        return basis

    def _arm(self, basis, s, h, torso, M_idle):
        d = self.side[s]
        sign = d["sign"]
        up, lo, hand = "upperarm_" + s, "lowerarm_" + s, "hand_" + s
        w = h.get("w", 1.0)
        M = self.fk(basis)
        S = M[up].to_translation()
        idle_T = S + (M_idle[hand].to_translation() - M_idle[up].to_translation())
        T = S + torso @ cs(h["pos"], sign)
        T = lerp(idle_T, T, w)
        idle_E = (M_idle[lo].to_translation() - M_idle[up].to_translation())
        dvec = T - S
        dist = max(abs(d["L1"] - d["L2"]) + 0.5, min(dvec.length, d["L1"] + d["L2"] - 0.3))
        dh = dvec.normalized()
        pole = torso @ cs(h.get("pole", (0.5, -0.2, -0.85)), sign)
        # blend the elbow direction from where it is in the idle pose
        pole = lerp(idle_E.normalized(), pole.normalized(), w)
        pp = pole - dh * pole.dot(dh)
        if pp.length < 1e-4:
            pp = UP.cross(dh)
        pp.normalize()
        a = (d["L1"] ** 2 - d["L2"] ** 2 + dist ** 2) / (2 * dist)
        hgt = math.sqrt(max(d["L1"] ** 2 - a ** 2, 0.0))
        E = S + dh * a + pp * hgt
        Tc = S + dh * dist
        hinge = pp.cross(dh) * d["hinge"]
        u, f = (E - S).normalized(), (Tc - E).normalized()
        zl = Vector((0, 0, 1))
        Ru = frame_from(u, hinge) @ frame_from(d["l_up"], zl).inverted()
        self.set_world(basis, M, up, Matrix.Translation(S) @ Ru.to_4x4())
        M = self.fk(basis)
        Rf = frame_from(f, hinge) @ frame_from(d["l_lo"], zl).inverted()
        self.set_world(basis, M, lo, Matrix.Translation(E) @ Rf.to_4x4())
        M = self.fk(basis)
        # hand orientation (fingers / palm) blended from the idle orientation
        g = torso @ cs(h.get("fingers", (0, 1, 0)), sign)
        q = torso @ cs(h.get("palm", (0, 0, -1)), sign)
        Rh_t = frame_from(g, q) @ d["hand_local"].inverted()
        Rh_i = M_idle[hand].to_3x3()
        Rh = Rh_i.to_quaternion().slerp(Rh_t.to_quaternion(), w).to_matrix()
        self.set_world(basis, M, hand, Matrix.Translation(Tc) @ Rh.to_4x4())
        M = self.fk(basis)
        self._twist(basis, M, s, lo, hand, d["l_lo"], ("lowerarm_twist_01_" + s, "lowerarm_twist_02_" + s), w, follow_child=True)
        self._twist(basis, M, s, self.parent[up], up, d["l_up"], ("upperarm_twist_01_" + s, "upperarm_twist_02_" + s), w, follow_child=False)

    def _twist(self, basis, M, s, parent, child, axis_local, twist_bones, w, follow_child):
        """Spread the roll between two bones over the twist bones so wrist and shoulder do not candy-wrap.
        follow_child: forearm twist bones follow the hand; upper-arm twist bones stay with the clavicle."""
        rel0 = self.rest[parent].to_3x3().inverted() @ self.rest[child].to_3x3()
        rel = M[parent].to_3x3().inverted() @ M[child].to_3x3()
        if follow_child:
            ax = axis_local.normalized()                                 # in the forearm's frame
            c = (rel @ rel0.inverted()).to_quaternion()
        else:
            ax = axis_local.normalized()                                 # in the upper arm's frame
            c = (rel0.inverted() @ rel).to_quaternion()
        # swing-twist decomposition about ax
        proj = Vector((c.x, c.y, c.z)).dot(ax)
        tw = Quaternion((c.w, ax.x * proj, ax.y * proj, ax.z * proj))
        if tw.magnitude < 1e-6:
            return
        tw.normalize()
        ang = tw.angle if proj >= 0 else -tw.angle
        if ang > math.pi:
            ang -= 2 * math.pi
        owner = parent if follow_child else child
        p0, p1 = self.restpos[owner], self.restpos[child if follow_child else "lowerarm_" + s]
        for tb in twist_bones:
            if tb not in self.rest:
                continue
            t = (self.restpos[tb] - p0).dot((p1 - p0).normalized()) / max((p1 - p0).length, 1e-4)
            frac = (t * 0.9) if follow_child else -(1.0 - t) * 0.9
            relt0 = self.rest[owner].to_3x3().inverted() @ self.rest[tb].to_3x3()
            R = M[owner].to_3x3() @ Quaternion(ax, ang * frac).to_matrix() @ relt0
            cur = (M[owner] @ self.rest[owner].inverted() @ self.rest[tb] @ self.idle[tb]).to_3x3()
            R = cur.to_quaternion().slerp(R.to_quaternion(), w).to_matrix()
            pos = (M[owner] @ self.rest[owner].inverted() @ self.rest[tb]).to_translation()
            self.set_world(basis, M, tb, Matrix.Translation(pos) @ R.to_4x4())

    def _fingers(self, basis, s, curl, point, thumb):
        if abs(curl) < 1e-4 and abs(point) < 1e-4 and abs(thumb) < 1e-4:
            return
        c = self.side[s]["curl"]
        for fn in FINGERS:
            for j, k in (("01", 1.0), ("02", 1.1), ("03", 0.8)):
                deg = curl * k
                if fn == "index":
                    deg = lerp(deg, -14.0 * k, point)        # pointing: index straight whatever the others do
                n = "%s_%s_%s" % (fn, j, s)
                basis[n] = basis[n] @ Quaternion((0, 0, 1), math.radians(deg * c)).to_matrix().to_4x4()
        for j in ("02", "03"):
            n = "thumb_%s_%s" % (j, s)
            basis[n] = basis[n] @ Quaternion((0, 0, 1), math.radians(thumb * c)).to_matrix().to_4x4()


# ----------------------------------------------------------------------------- key-pose interpolation
def hand(pos, fingers=(0, 1, 0), palm=(0, 0, -1), pole=(0.5, -0.2, -0.85), w=1.0):
    return {"pos": pos, "fingers": fingers, "palm": palm, "pole": pole, "w": w}


def _mix_hand(a, b, t):
    if a is None and b is None:
        return None
    if a is None or a.get("w", 1.0) <= 0:
        a = dict(b, w=0.0)
    if b is None or b.get("w", 1.0) <= 0:
        b = dict(a, w=0.0)
    out = {}
    for k in ("pos", "fingers", "palm", "pole"):
        out[k] = tuple(lerp(Vector(a[k]), Vector(b[k]), t))
    out["w"] = lerp(a.get("w", 1.0), b.get("w", 1.0), t)
    return out


def mix(a, b, t):
    out = {}
    for k in ("spine", "head"):
        out[k] = tuple(lerp(Vector(a.get(k, (0, 0, 0))), Vector(b.get(k, (0, 0, 0))), t))
    out["clav"] = tuple(lerp(Vector(a.get("clav", (0, 0)) + (0,)), Vector(b.get("clav", (0, 0)) + (0,)), t))[:2]
    for k in ("curl_r", "curl_l", "point_r", "point_l", "thumb_r", "thumb_l"):
        out[k] = lerp(a.get(k, 0.0), b.get(k, 0.0), t)
    for k in ("rh", "lh"):
        out[k] = _mix_hand(a.get(k), b.get(k), t)
    return out


def sample(keys, t):
    if t <= keys[0][0]:
        return mix(keys[0][1], keys[0][1], 0)
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1:
            return mix(a, b, smooth((t - t0) / max(t1 - t0, 1e-6)))
    return mix(keys[-1][1], keys[-1][1], 0)


def both(h):
    return {"rh": h, "lh": h}


# ----------------------------------------------------------------------------- the gestures
# hand(pos=(outward, forward, up) from the shoulder in cm, fingers=direction the fingers point, palm=direction the palm faces)
def gestures():
    G = {}
    IDLE = {}

    # 挥手
    up_r = lambda dx: {"rh": hand((16 + dx, 14, 26), fingers=(0.25 + dx * 0.035, 0.05, 1), palm=(0, 1, 0.1), pole=(0.75, -0.1, -0.65)), "curl_r": -16, "head": (-3, 8, 4)}
    G["wave"] = dict(upper=True, keys=[(0, IDLE), (0.4, up_r(0)), (0.62, up_r(9)), (0.9, up_r(-7)), (1.18, up_r(9)), (1.46, up_r(-7)), (1.72, up_r(4)), (2.25, IDLE)])

    # 摊手（耸肩）
    sh = dict(both(hand((17, 23, -27), fingers=(0.55, 0.83, 0.05), palm=(0.1, 0, 1), pole=(0.3, -0.5, -0.8))), clav=(11, 11), head=(2, 0, 9), curl_r=-16, curl_l=-16, spine=(-2, 0, 0))
    G["shrug"] = dict(upper=True, keys=[(0, IDLE), (0.45, sh), (1.25, sh), (1.85, IDLE)])

    # 点头 / 摇头
    G["nod"] = dict(upper=True, keys=[(0, IDLE), (0.2, {"head": (17, 0, 0)}), (0.45, {"head": (-3, 0, 0)}), (0.7, {"head": (14, 0, 0)}), (0.95, {"head": (-2, 0, 0)}), (1.25, IDLE)])
    G["shake"] = dict(upper=True, keys=[(0, IDLE), (0.22, {"head": (2, 24, 0)}), (0.52, {"head": (2, -24, 0)}), (0.82, {"head": (2, 20, 0)}), (1.12, {"head": (2, -16, 0)}), (1.5, IDLE)])

    # 鞠躬
    bow = {"spine": (42, 0, 0), "head": (12, 0, 0), "rh": hand((-4, 12, -46), fingers=(0, 0.2, -1), palm=(-1, 0, 0)), "lh": hand((-4, 12, -46), fingers=(0, 0.2, -1), palm=(-1, 0, 0))}
    G["bow"] = dict(upper=True, keys=[(0, IDLE), (0.7, bow), (1.4, bow), (2.2, IDLE)])

    # 拱手作揖（古风）: 右手握拳、左手包住，置于胸前，躬身
    cup0 = {"rh": hand((-9, 31, -8), fingers=(-1, 0.25, 0.1), palm=(0, -1, 0), pole=(0.9, -0.1, -0.45)),
            "lh": hand((-8, 35, -8), fingers=(-1, 0.15, 0.15), palm=(0, -1, 0), pole=(0.9, -0.1, -0.45)), "curl_r": 55, "thumb_r": 20, "curl_l": 22}
    cup1 = dict(cup0, spine=(30, 0, 0), head=(10, 0, 0))
    G["cup_hands"] = dict(upper=True, keys=[(0, IDLE), (0.6, cup0), (1.2, cup1), (1.9, cup1), (2.5, cup0), (3.1, IDLE)])

    # 指向前方
    pt = {"rh": hand((3, 51, -3), fingers=(0, 1, 0), palm=(0, 0, -1), pole=(0.7, -0.2, -0.7)), "curl_r": 62, "point_r": 1.0, "thumb_r": 18, "spine": (3, -6, 0)}
    G["point"] = dict(upper=True, keys=[(0, IDLE), (0.4, pt), (1.4, pt), (1.95, IDLE)])

    # 思考（手托下巴）
    th = {"rh": hand((-11, 15, 13), fingers=(-0.35, -0.1, 1), palm=(-0.2, -1, 0), pole=(0.2, 0.3, -1)), "curl_r": 48, "point_r": 0.5,
          "lh": hand((-19, 19, -27), fingers=(-1, 0.1, 0.1), palm=(0, -0.3, 1), pole=(0.6, -0.3, -0.7)), "head": (7, -6, 5), "spine": (3, 0, 0)}
    G["think"] = dict(upper=True, keys=[(0, IDLE), (0.6, th), (2.3, dict(th, head=(8, -9, 6))), (3.0, IDLE)])

    # 欢呼（举双手）
    ch = lambda dz: dict(both(hand((13, 4, 46 + dz), fingers=(0.15, 0, 1), palm=(-0.2, 1, 0), pole=(0.9, 0.1, -0.2))), spine=(-7, 0, 0), head=(-10, 0, 0), curl_r=-10, curl_l=-10, clav=(8, 8))
    G["cheer"] = dict(upper=True, keys=[(0, IDLE), (0.35, ch(0)), (0.6, ch(-9)), (0.85, ch(1)), (1.1, ch(-9)), (1.35, ch(1)), (1.9, IDLE)])

    # 鼓掌
    cl = lambda gap: {"rh": hand((-17 + gap, 30, -12), fingers=(-0.35, 0.8, 0.5), palm=(-1, 0, 0.1), pole=(0.8, -0.2, -0.6)),
                      "lh": hand((-17 + gap, 30, -12), fingers=(-0.35, 0.8, 0.5), palm=(-1, 0, 0.1), pole=(0.8, -0.2, -0.6)), "curl_r": -12, "curl_l": -12, "head": (3, 0, 0)}
    keys = [(0, IDLE), (0.35, cl(9))]
    t = 0.35
    for _ in range(5):
        keys += [(t + 0.11, cl(0.6)), (t + 0.25, cl(8))]
        t += 0.25
    G["clap"] = dict(upper=True, keys=keys + [(t + 0.5, IDLE)])

    # 说话时的手势
    tk = lambda dz, dx: {"rh": hand((7 + dx, 29, -17 + dz), fingers=(0.25, 0.9, 0.3), palm=(-0.45, 0.1, 0.9), pole=(0.5, -0.4, -0.8)), "curl_r": -8, "head": (2 - dz * 0.3, 3, 0)}
    G["talk"] = dict(upper=True, keys=[(0, IDLE), (0.4, tk(0, 0)), (0.7, tk(-5, 2)), (1.0, tk(1, 5)), (1.35, tk(-4, 1)), (1.7, tk(0, 4)), (2.3, IDLE)])

    # 叹气
    sg = {"spine": (10, 0, 0), "head": (16, 0, -4), "clav": (-7, -7)}
    G["sigh"] = dict(upper=True, keys=[(0, IDLE), (0.35, {"spine": (-3, 0, 0), "head": (-5, 0, 0), "clav": (6, 6)}), (1.1, sg), (1.9, sg), (2.6, IDLE)])

    # 摆手（不不不）
    no = lambda dx: {"rh": hand((3 + dx, 34, 4), fingers=(0.1 + dx * 0.03, 0.15, 1), palm=(0, 1, 0), pole=(0.6, -0.3, -0.75)), "curl_r": -15, "head": (0, -dx * 1.3, 0)}
    G["no"] = dict(upper=True, keys=[(0, IDLE), (0.35, no(0)), (0.55, no(8)), (0.8, no(-8)), (1.05, no(8)), (1.3, no(-8)), (1.5, no(2)), (2.0, IDLE)])

    # 挠头（尴尬）
    sc = lambda d: {"rh": hand((-3 + d, -10, 32 - d * 0.5), fingers=(-0.6, -0.5, 0.5), palm=(-0.3, 0.6, -0.7), pole=(0.9, -0.2, 0.3)), "curl_r": 22, "head": (9, 4, 7), "clav": (7, 0)}
    G["scratch"] = dict(upper=True, keys=[(0, IDLE), (0.5, sc(0)), (0.72, sc(3)), (0.94, sc(0)), (1.16, sc(3)), (1.38, sc(0)), (1.6, sc(3)), (2.3, IDLE)])

    # 叉腰
    hp = dict(both(hand((1, 3, -47), fingers=(-0.5, 0.6, -0.6), palm=(-0.8, -0.2, -0.5), pole=(0.95, -0.25, -0.1))), curl_r=25, curl_l=25, spine=(-3, 0, 0), head=(-3, 0, 0))
    G["hands_hips"] = dict(upper=True, keys=[(0, IDLE), (0.5, hp), (2.2, hp), (2.8, IDLE)])

    # 弯腰拾取 / 俯身互动
    pk = {"spine": (55, -8, 0), "head": (-12, 0, 0), "rh": hand((2, 46, -22), fingers=(0, 0.95, -0.3), palm=(0, -0.3, -0.95), pole=(0.8, -0.3, -0.4)), "curl_r": -8}
    G["pickup"] = dict(upper=True, keys=[(0, IDLE), (0.6, pk), (0.85, dict(pk, curl_r=45)), (1.6, IDLE)])

    # 递东西 / 伸手
    gv = {"rh": hand((2, 44, -14), fingers=(0, 1, 0.05), palm=(-0.15, 0, 1), pole=(0.6, -0.3, -0.75)), "curl_r": -6, "spine": (5, -4, 0), "head": (3, 0, 0)}
    G["give"] = dict(upper=True, keys=[(0, IDLE), (0.5, gv), (1.5, gv), (2.1, IDLE)])

    # 吃惊（后仰、抬手）
    su = dict(both(hand((9, 25, 2), fingers=(0.2, 0.3, 1), palm=(0, 1, 0), pole=(0.75, -0.3, -0.6))), spine=(-9, 0, 0), head=(-6, 0, 0), curl_r=-16, curl_l=-16, clav=(9, 9))
    G["surprise"] = dict(upper=True, keys=[(0, IDLE), (0.18, su), (0.95, dict(su, spine=(-6, 0, 0))), (1.5, IDLE)])

    # 大笑
    la = lambda a: {"spine": (-8 + a, 0, 0), "head": (-14 + a * 0.5, 0, 0), "clav": (3 + a, 3 + a),
                    "rh": hand((-13, 21, -24), fingers=(-0.8, 0.5, 0), palm=(0.2, -1, 0), pole=(0.8, -0.3, -0.5)), "curl_r": 20}
    keys = [(0, IDLE), (0.3, la(0))]
    t = 0.3
    for _ in range(5):
        keys += [(t + 0.13, la(5)), (t + 0.26, la(0))]
        t += 0.26
    G["laugh"] = dict(upper=True, keys=keys + [(t + 0.55, IDLE)])

    # 生气（握拳）
    an = lambda d: dict(both(hand((7, 6, -45 + d), fingers=(0.05, 0.25, -1), palm=(-1, 0, 0), pole=(0.6, -0.7, -0.3))), curl_r=68, curl_l=68, thumb_r=22, thumb_l=22,
                        spine=(6, 0, 0), head=(9, 0, 0), clav=(9, 9))
    G["angry"] = dict(upper=True, keys=[(0, IDLE), (0.3, an(0)), (0.5, an(3)), (0.7, an(-1)), (0.9, an(3)), (1.1, an(-1)), (1.5, an(0)), (2.0, IDLE)])
    return G


# ----------------------------------------------------------------------------- blender plumbing
def import_fbx(path, anim):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False, ignore_leaf_bones=False, use_anim=anim)
    return [o for o in bpy.data.objects if o not in before]


def setup_preview(arm):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 300, 380
    scene.render.film_transparent = False
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (0.82, 0.82, 0.86)
    scene.display.shading.show_cavity = True
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.22, 0.25, 0.3)
    cams = []
    for name, loc in (("front", Vector((0.9, -3.4, 1.25))), ("side", Vector((-3.3, -1.0, 1.25)))):
        cd = bpy.data.cameras.new(name)
        cd.lens = 60
        cam = bpy.data.objects.new(name, cd)
        scene.collection.objects.link(cam)
        cam.location = loc
        look = Vector((0, 0, 1.12)) - loc
        cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
        cams.append(cam)
    return cams


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    mesh_fbx, idle_fbx, out_dir = argv[0], argv[1], argv[2]
    preview = "--preview" in argv
    only = None
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    objs = import_fbx(mesh_fbx, False)
    arm = next(o for o in objs if o.type == "ARMATURE")
    idle_objs = import_fbx(idle_fbx, True)
    arm2 = next(o for o in idle_objs if o.type == "ARMATURE")
    scene.frame_set(1)
    bpy.context.view_layer.update()
    idle_basis = {pb.name: pb.matrix_basis.copy() for pb in arm2.pose.bones}
    for o in idle_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    rig = Rig(arm, idle_basis)
    cams = setup_preview(arm) if preview else []
    G = gestures()
    report = {}
    for name, g in G.items():
        if only and name not in only:
            continue
        keys = g["keys"]
        dur = keys[-1][0]
        nframes = int(round(dur * FPS))
        arm.animation_data_clear()
        for f in range(nframes + 1):
            basis = rig.solve(sample(keys, f / FPS))
            for pb in arm.pose.bones:
                pb.matrix_basis = basis[pb.name]
                pb.keyframe_insert("rotation_quaternion", frame=f)
                pb.keyframe_insert("location", frame=f)
        act = arm.animation_data.action
        act.name = "A_SI_" + name
        scene.frame_start, scene.frame_end = 0, nframes
        if preview:
            times = sorted({round(t, 3) for t, _ in keys[1:-1]})
            if len(times) > 3:
                times = [times[0], times[len(times) // 2], times[-1]]
            for i, t in enumerate(times):
                scene.frame_set(int(round(t * FPS)))
                for cam in cams:
                    scene.camera = cam
                    scene.render.filepath = os.path.join(out_dir, "preview", "%s_%d_%s.png" % (name, i, cam.name))
                    bpy.ops.render.render(write_still=True)
        for o in bpy.data.objects:
            o.select_set(o is arm)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.export_scene.fbx(
            filepath=os.path.join(out_dir, "A_SI_%s.fbx" % name), use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False,
            primary_bone_axis="Y", secondary_bone_axis="X", armature_nodetype="NULL", apply_scale_options="FBX_SCALE_NONE",
            bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0, use_armature_deform_only=False)
        report[name] = {"seconds": round(dur, 2), "frames": nframes, "upper": bool(g.get("upper", True))}
    with open(os.path.join(out_dir, "gestures.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    print("RESULT_JSON:" + json.dumps(report))


if __name__ == "__main__":
    main()
