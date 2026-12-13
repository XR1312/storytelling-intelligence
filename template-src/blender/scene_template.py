"""Model script of the template's showcase scene (模板展示场): a small plaza with one of everything.

It is also the reference example of a pipeline step-5 "model script":
    blender --background --factory-startup --python scene_template.py -- <out_dir> [--tier pc|mobile]
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline", "tools", "blender"))
import sibl as S  # noqa: E402

out = S.args()
S.reset()

# ----------------------------------------------------------------------------- materials (flat colours, PBR numbers)
S.mat("stone", (0.42, 0.41, 0.39), rough=0.9, noise=0.25)
S.mat("stone_dark", (0.22, 0.22, 0.23), rough=0.85, noise=0.2)
S.mat("wood", (0.33, 0.19, 0.10), rough=0.7, noise=0.2)
S.mat("wood_red", (0.45, 0.09, 0.07), rough=0.6, noise=0.12)
S.mat("tile", (0.12, 0.14, 0.17), rough=0.55, noise=0.15)
S.mat("bark", (0.20, 0.14, 0.09), rough=0.95, noise=0.3)
S.mat("leaf", (0.13, 0.30, 0.10), rough=0.9, noise=0.35)
S.mat("leaf_dark", (0.07, 0.20, 0.10), rough=0.9, noise=0.35)
S.mat("rock", (0.30, 0.30, 0.31), rough=0.95, noise=0.3)
S.mat("gold", (0.83, 0.62, 0.22), rough=0.35, metal=1.0, noise=0.05)
S.mat("bronze", (0.35, 0.24, 0.12), rough=0.45, metal=1.0, noise=0.1)
S.mat("paper_glow", (0.95, 0.80, 0.55), rough=0.8, emit=(1.0, 0.62, 0.28), emit_strength=6.0, noise=0.0)
S.mat("cloth", (0.60, 0.12, 0.10), rough=0.85, noise=0.1)
S.mat("lacquer", (0.035, 0.03, 0.03), rough=0.35, noise=0.05)

# ----------------------------------------------------------------------------- the set (static, one merged mesh)
set_parts = []
# plaza: a low stone disc with a darker rim, steps down to the ground
set_parts.append(S.cyl("plaza", r=9.0, h=0.12, material="stone", n=48))
set_parts.append(S.torus("plaza_rim", R=9.0, r=0.14, loc=(0, 0, 0.08), material="stone_dark", n=48, m=6))
set_parts.append(S.cyl("plaza_inlay", r=2.2, h=0.13, material="stone_dark", n=32))

# pavilion at the north side (+Y): four red pillars, a curved tiled roof, a stone base
PX, PY = 0.0, 11.5
set_parts.append(S.box("pav_base", (6.4, 5.2, 0.35), (PX, PY, 0), material="stone", bevel=0.03))
set_parts.append(S.stairs("pav_steps", w=2.6, steps=2, rise=0.175, run=0.34, loc=(PX, PY - 2.6 - 0.68, 0), material="stone"))
for sx in (-1, 1):
    for sy in (-1, 1):
        set_parts.append(S.cyl("pav_pillar", r=0.16, h=3.0, loc=(PX + sx * 2.6, PY + sy * 2.0, 0.35), material="wood_red", n=12))
        set_parts.append(S.box("pav_plinth", (0.5, 0.5, 0.16), (PX + sx * 2.6, PY + sy * 2.0, 0.35), material="stone_dark"))
set_parts.append(S.box("pav_beam", (6.0, 4.8, 0.22), (PX, PY, 3.35), material="wood_red"))
set_parts.append(S.roof("pav_roof", 5.6, 4.4, 1.5, loc=(PX, PY, 3.57), material="tile", eave=0.9, curve=1.7, lift=0.45))
set_parts.append(S.sphere("pav_finial", r=0.16, loc=(PX, PY, 5.15), material="gold", n=10))

# a gate frame on the east side (+X); the two door leaves are separate props (they open)
GX = 12.0
for sy in (-1, 1):
    set_parts.append(S.box("gate_post", (0.4, 0.4, 3.2), (GX, sy * 1.5, 0), material="wood_red", bevel=0.02))
set_parts.append(S.box("gate_lintel", (0.5, 3.9, 0.35), (GX, 0, 3.2), material="wood_red", bevel=0.02))
set_parts.append(S.roof("gate_roof", 0.9, 4.4, 0.55, loc=(GX, 0, 3.55), material="tile", eave=0.45, curve=1.6, lift=0.2))
for sy in (-1, 1):
    set_parts.append(S.wall("gate_wall", (GX, sy * 1.7), (GX, sy * 8.0), h=2.3, t=0.35, material="stone"))
    set_parts.append(S.box("gate_wall_cap", (0.55, 6.3, 0.14), (GX, sy * 4.85, 2.3), material="tile"))

# sign post (the lettering itself is a Text 3D actor in Unreal)
set_parts.append(S.box("sign_post_l", (0.12, 0.12, 2.3), (-5.2, 6.0, 0.12), material="wood"))
set_parts.append(S.box("sign_post_r", (0.12, 0.12, 2.3), (-2.8, 6.0, 0.12), material="wood"))
set_parts.append(S.box("sign_board", (2.7, 0.08, 0.9), (-4.0, 6.0, 1.5), material="lacquer", bevel=0.01))
set_parts.append(S.box("sign_frame", (2.86, 0.06, 1.06), (-4.0, 6.03, 1.42), material="wood"))

# stone table of the "order" puzzle, west side
set_parts.append(S.box("tablet_base", (1.5, 0.7, 0.3), (-8.0, 0.0, 0.12), rot=(0, 0, 90), material="stone_dark", bevel=0.02))

# greenery around the plaza
for i, (x, y, h, kind) in enumerate([(-11, 9, 6.0, "round"), (9.5, 10.5, 5.2, "round"), (-12.5, -5, 7.0, "cypress"), (-10.5, -9.5, 6.2, "cypress"),
                                     (5, -13, 5.5, "pine"), (-3, -14, 6.5, "pine"), (14.5, -9, 5.8, "round"), (15, 9, 6.4, "cypress")]):
    set_parts += S.tree("tree%d" % i, h, (x, y, 0), kind, leaf="leaf" if kind == "round" else "leaf_dark", seed=i)
set_parts += S.scatter(lambda i, x, y: S.rock("rock%d" % i, 0.35 + 0.25 * (i % 3), (x, y, 0.05), seed=i), 12, (-16, -16, 16, 16), seed=3,
                       avoid=[(0, 0, 10.0), (PX, PY, 5.0), (GX, 0, 3.0)], min_dist=2.5)
set_parts += S.scatter(lambda i, x, y: S.blob("bush%d" % i, 0.55, (x, y, 0.35), "leaf", 1, 0.3, i, (1.2, 1.2, 0.8)), 10, (-15, -15, 15, 15), seed=8,
                       avoid=[(0, 0, 10.2), (PX, PY, 5.2), (GX, 0, 3.0)], min_dist=3.0)
S.export_set("SM_TemplateSet", set_parts, out)


# ----------------------------------------------------------------------------- props (things the story talks about)
def lantern(pid, x, y, yaw=0.0):
    """Stone lantern with a paper light box: SI_Event on / off / toggle."""
    parts = [
        S.cyl(pid + "_foot", r=0.28, h=0.12, loc=(x, y, 0.12), material="stone_dark", n=10),
        S.cyl(pid + "_post", r=0.09, h=0.85, loc=(x, y, 0.24), material="stone", n=8),
        S.box(pid + "_tray", (0.5, 0.5, 0.07), (x, y, 1.09), material="stone_dark"),
        S.box(pid + "_glow", (0.3, 0.3, 0.34), (x, y, 1.16), material="paper_glow"),
        S.roof(pid + "_cap", 0.42, 0.42, 0.22, loc=(x, y, 1.5), material="stone_dark", eave=0.12, curve=1.5, lift=0.05, n=6),
    ]
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(S.box(pid + "_bar", (0.035, 0.035, 0.34), (x + sx * 0.16, y + sy * 0.16, 1.16), material="wood"))
    S.export_prop(pid, parts, out, pivot=(x, y, 0.12), yaw=yaw, mesh="SM_Lantern", prompt="点灯",
                  light=(1.0, 0.62, 0.3, 10.0, 7.0, False), light_z=1.33, glow="paper_glow", sound="Ignite")


for i, (x, y) in enumerate([(-4.2, -6.2), (0.0, -7.6), (4.2, -6.2)]):
    lantern("lantern_%d" % (i + 1), x, y)


def bell(pid, x, y, size):
    """A bronze bell on a wooden frame. Three sizes share one look but are three meshes (different silhouettes)."""
    h = 1.75
    parts = [
        S.box(pid + "_l", (0.1, 0.1, h), (x - 0.5 * size - 0.15, y, 0.12), material="wood"),
        S.box(pid + "_r", (0.1, 0.1, h), (x + 0.5 * size + 0.15, y, 0.12), material="wood"),
        S.box(pid + "_top", (size + 0.6, 0.12, 0.1), (x, y, 0.12 + h), material="wood"),
        S.lathe(pid + "_bell", [(0.0, 0.0), (0.42 * size, 0.0), (0.40 * size, 0.08 * size), (0.33 * size, 0.38 * size), (0.30 * size, 0.62 * size),
                                 (0.18 * size, 0.80 * size), (0.0, 0.84 * size)], loc=(x, y, 0.12 + h - 0.12 - 0.84 * size), material="bronze", n=20),
        S.cyl(pid + "_hook", r=0.02, h=0.14, loc=(x, y, 0.12 + h - 0.13), material="bronze", n=6),
    ]
    S.export_prop(pid, parts, out, pivot=(x, y, 0.12), prompt="敲钟", collide=True, sound="Bell")


bell("bell_small", 5.6, 5.2, 0.55)
bell("bell_mid", 7.0, 3.4, 0.8)
bell("bell_big", 7.9, 1.2, 1.1)

# a chest (code lock puzzle): body + lid are one prop for simplicity
cx, cy = -6.6, -3.4
chest = [
    S.box("chest_body", (0.9, 0.6, 0.45), (cx, cy, 0.12), material="wood", bevel=0.02),
    S.cyl("chest_lid", r=0.3, h=0.9, loc=(cx - 0.45, cy, 0.57), rot=(0, 90, 0), material="wood", n=16, base=True),
    S.box("chest_band1", (0.08, 0.64, 0.5), (cx - 0.28, cy, 0.12), material="gold"),
    S.box("chest_band2", (0.08, 0.64, 0.5), (cx + 0.28, cy, 0.12), material="gold"),
    S.box("chest_lock", (0.14, 0.05, 0.16), (cx, cy - 0.32, 0.42), material="gold"),
]
S.export_prop("chest", chest, out, pivot=(cx, cy, 0.12), yaw=35.0, prompt="打开箱子", examine="一只上了密码锁的木箱。")

# stone tablet (order puzzle)
tablet = [S.box("tablet_slab", (1.2, 0.16, 1.5), (-8.0, 0.0, 0.42), rot=(0, 0, 90), material="stone", bevel=0.03)]
S.export_prop("tablet", tablet, out, pivot=(-8.0, 0.0, 0.42), prompt="查看石碑", examine="石碑上的字迹被打乱了。")

# gate leaves: each one hinged on its post (pivot = hinge) so SI_Event "open" swings it
for sy, pid, ang in ((-1, "gate_left", -100.0), (1, "gate_right", 100.0)):
    leaf = [S.box(pid + "_panel", (0.08, 1.28, 2.9), (GX, sy * 0.66, 0.05), material="wood_red", bevel=0.01),
            S.box(pid + "_bar1", (0.1, 1.2, 0.08), (GX, sy * 0.66, 0.9), material="wood"),
            S.box(pid + "_bar2", (0.1, 1.2, 0.08), (GX, sy * 0.66, 2.1), material="wood"),
            S.sphere(pid + "_knob", r=0.06, loc=(GX - 0.07, sy * 0.14, 1.45), material="gold", n=8)]
    S.export_prop(pid, leaf, out, pivot=(GX, sy * 1.3, 0.0), open_angle=ang, interact=False, sound="Door" if sy < 0 else None)

# a small gift the guide hands over at the end (starts hidden)
gift = [S.box("gift_box", (0.28, 0.28, 0.2), (0.0, 9.6, 1.0), material="cloth", bevel=0.01), S.box("gift_band", (0.3, 0.06, 0.21), (0.0, 9.6, 1.0), material="gold")]
S.export_prop("gift", gift, out, prompt="拿起", hidden=True, collide=False)

# ----------------------------------------------------------------------------- markers: where characters stand, where cameras are
S.marker("m_start", (0.0, -3.0), face=(0.0, 2.0), kind="spawn")
S.marker("m_guide", (0.0, 1.6), face=(0.0, -3.0))
S.marker("m_center", (0.0, -0.6), face=(0.0, 1.6))
S.marker("m_lanterns", (0.0, -5.6), face=(0.0, -7.6))
S.marker("m_bells", (5.3, 2.2), face=(7.0, 3.4))
S.marker("m_bells_guide", (6.3, 0.2), face=(5.3, 2.2))        # the guide never shares a marker with the player
S.marker("m_chest", (-5.6, -2.9), face=(cx, cy))
S.marker("m_tablet", (-6.7, 0.0), face=(-8.0, 0.0))
S.marker("m_gate", (10.2, 0.0), face=(GX, 0.0))
S.marker("m_pavilion", (0.0, 9.0), face=(0.0, 11.5))
S.marker("m_guide_pav", (0.9, 9.9), face=(0.0, 9.0))
S.marker("cam_menu", (-9.5, -12.0, 3.2), face=(1.0, 4.0, 1.6), kind="camera")
S.marker("cam_wide", (9.0, -11.0, 4.5), face=(0.0, 1.0, 1.2), kind="camera")
S.marker("cam_gate", (5.5, -4.2, 2.3), face=(GX, 0.0, 1.5), kind="camera")

# ----------------------------------------------------------------------------- lights and lettering
S.light("pav_lamp", (PX, PY, 3.0), color=(1.0, 0.75, 0.5), intensity=14.0, radius=9.0)
S.text3d("sign_text", "故事叙述模板", (-4.0, 5.94, 1.5), size=0.34, yaw=0.0, color=(0.95, 0.78, 0.36), font="title", glow=0.35)
S.text3d("tablet_text", "庭下如积水空明", (-7.9, 0.0, 1.3), size=0.2, face=(0.0, 0.0), color=(0.12, 0.12, 0.13), font="body", vertical=True)

S.save_layout(out, "template", name="模板展示场", ground={"color": [0.16, 0.24, 0.10], "size": 400.0}, backdrop="mountains", mood="day_clear",
              bounds=[-20, -20, 20, 20])
S.preview(os.path.join(out, "preview_1.png"), cam=(-13, -17, 9), target=(0, 1, 1.2))
S.preview(os.path.join(out, "preview_2.png"), cam=(15, -6, 4), target=(4, 4, 1.2))
S.preview(os.path.join(out, "preview_top.png"), cam=(0, -0.5, 42), target=(0, 0, 0), lens=30)
