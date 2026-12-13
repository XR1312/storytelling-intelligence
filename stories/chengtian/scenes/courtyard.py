"""《记承天寺夜游》场景三：承天寺 · 中庭 —— "庭下如积水空明，水中藻、荇交横，盖竹柏影也"。

一方铺着浅色石板的庭院：北面大殿，东面厢房（张怀民借住处，窗里亮着灯），南面是山门内侧，
西面院墙。月亮在东南方（方位约 东偏南 35°，高 42°），所以竹丛和柏树种在庭院东南角——
它们的影子正好斜斜铺过庭院中央，这就是"水中藻荇"。石板做得光滑偏亮，月光下像一汪水。
米制，x 向东，y 向北。
"""
import math
import os
import random

import sibl as S

out = S.args()
S.reset()

# ----------------------------------------------------------------------------- materials
S.mat("grass", (0.085, 0.14, 0.06), rough=0.95, noise=0.4)
S.mat("paving", (0.58, 0.60, 0.63), rough=0.22, noise=0.10)            # pale and smooth: "积水空明"
S.mat("paving_line", (0.36, 0.37, 0.39), rough=0.4, noise=0.1)
S.mat("stone", (0.44, 0.43, 0.41), rough=0.85, noise=0.25)
S.mat("stone_dark", (0.24, 0.24, 0.25), rough=0.85, noise=0.2)
S.mat("rock", (0.30, 0.30, 0.31), rough=0.95, noise=0.3)
S.mat("earth", (0.30, 0.25, 0.18), rough=0.95, noise=0.3)
S.mat("plaster", (0.70, 0.68, 0.62), rough=0.95, noise=0.2)
S.mat("ochre", (0.55, 0.36, 0.14), rough=0.95, noise=0.22)
S.mat("tile", (0.10, 0.11, 0.13), rough=0.55, noise=0.15)
S.mat("wood", (0.30, 0.18, 0.10), rough=0.65, noise=0.2)
S.mat("wood_dark", (0.12, 0.075, 0.045), rough=0.5, noise=0.15)
S.mat("wood_red", (0.42, 0.085, 0.06), rough=0.55, noise=0.12)
S.mat("gold", (0.83, 0.62, 0.22), rough=0.35, metal=1.0, noise=0.05)
S.mat("bronze", (0.30, 0.22, 0.12), rough=0.45, metal=1.0, noise=0.12)
S.mat("bark", (0.19, 0.135, 0.09), rough=0.95, noise=0.3)
S.mat("leaf_dark", (0.06, 0.16, 0.09), rough=0.9, noise=0.35)
S.mat("bamboo", (0.30, 0.42, 0.16), rough=0.5, noise=0.15)
S.mat("bamboo_leaf", (0.16, 0.36, 0.12), rough=0.8, noise=0.25, two_sided=True)
S.mat("paper_glow", (0.95, 0.80, 0.55), rough=0.8, emit=(1.0, 0.60, 0.26), emit_strength=3.0, noise=0.0)
S.mat("paper", (0.86, 0.81, 0.68), rough=0.9, noise=0.06)
S.mat("ink", (0.03, 0.03, 0.035), rough=0.45, noise=0.04)
S.mat("ember", (0.25, 0.06, 0.03), rough=0.9, emit=(1.0, 0.3, 0.06), emit_strength=1.5, noise=0.3)

rnd = random.Random(21)
parts = []
CW, CD = 24.0, 20.0                                    # the courtyard: x -12 .. 12, y -10 .. 10

# ----------------------------------------------------------------------------- ground and paving
parts.append(S.cyl("ground", r=44.0, h=0.5, loc=(0, 0, -0.47), material="grass", n=48))
parts.append(S.box("paving", (CW - 1.0, CD - 1.0, 0.07), (0, 0, 0.0), material="paving"))
for i in range(1, 8):                                  # joints between the slabs (very flat boxes)
    x = -11.5 + i * (23.0 / 8)
    parts.append(S.box("joint_x%d" % i, (0.035, CD - 1.0, 0.004), (x, 0, 0.07), material="paving_line"))
for i in range(1, 7):
    y = -9.5 + i * (19.0 / 7)
    parts.append(S.box("joint_y%d" % i, (CW - 1.0, 0.035, 0.004), (0, y, 0.07), material="paving_line"))

# ----------------------------------------------------------------------------- buildings around the courtyard
hall, hinfo = S.hall("hall", w=13.0, d=6.5, h=3.9, platform=0.75, bays=5, roof_h=2.9, eave=1.2, lift=0.7, front="lattice", door_bay=2,
                     pillar="wood_red", wall_mat="ochre", roof_mat="tile", base="stone", trim="wood_dark")
S.place(hall, (0, 14.4, 0))                            # 大殿, front looks south onto the courtyard
parts += hall
wing, winfo = S.hall("wing", w=9.0, d=4.6, h=2.9, platform=0.3, bays=3, roof_h=1.7, eave=0.8, lift=0.3, front="lattice", door_bay=None,
                     pillar="wood", wall_mat="plaster", roof_mat="tile", base="stone", trim="wood_dark", glow="paper_glow")
S.place(wing, (15.2, 1.5, 0), yaw=-90)                 # 东厢房 (怀民's lodging): front looks west; a lamp burns inside
parts += wing
# south: the inner side of the temple gate; west: the courtyard wall with a round moon gate shape (closed)
parts += S.capped_wall("wall_s_w", (-13.5, -10.6), (-1.5, -10.6), 3.0, 0.42, "ochre", "tile")
parts += S.capped_wall("wall_s_e", (1.5, -10.6), (13.5, -10.6), 3.0, 0.42, "ochre", "tile")
parts.append(S.box("gate_lintel", (3.4, 0.6, 0.45), (0, -10.6, 2.75), material="wood_red"))
parts.append(S.box("gate_dark", (3.0, 0.1, 2.75), (0, -10.85, 0), material="wood_dark"))
parts += S.capped_wall("wall_w", (-12.6, -10.6), (-12.6, 11.0), 3.0, 0.42, "ochre", "tile")
parts += S.capped_wall("wall_n_w", (-12.6, 11.0), (-7.6, 11.0), 3.0, 0.42, "ochre", "tile")
parts += S.capped_wall("wall_e_s", (12.6, -10.6), (12.6, -3.6), 3.0, 0.42, "ochre", "tile")
parts += S.capped_wall("wall_e_n", (12.6, 6.6), (12.6, 11.0), 3.0, 0.42, "ochre", "tile")
parts += S.capped_wall("wall_n_e", (7.6, 11.0), (12.6, 11.0), 3.0, 0.42, "ochre", "tile")

# incense burner (香炉) in front of the hall
BX, BY = 0.0, 6.2
parts.append(S.box("burner_base", (1.1, 1.1, 0.32), (BX, BY, 0.07), material="stone", bevel=0.03))
parts.append(S.lathe("burner", [(0.22, 0.0), (0.42, 0.12), (0.50, 0.36), (0.44, 0.52), (0.50, 0.56), (0.47, 0.60), (0.40, 0.56)], (BX, BY, 0.62), material="bronze", n=18))
for i in range(3):
    a = math.radians(90 + i * 120)
    parts.append(S.cyl("burner_leg%d" % i, 0.05, 0.26, (BX + math.cos(a) * 0.3, BY + math.sin(a) * 0.3, 0.39), material="bronze", n=8))
parts.append(S.cyl("burner_ash", 0.4, 0.03, (BX, BY, 1.15), material="ember", n=14))

# planting beds: the south-east one carries the bamboo and the cypress of the story; rocks and a second bed for balance
parts.append(S.box("bed_se", (6.4, 4.2, 0.16), (7.0, -6.6, 0.05), material="earth", bevel=0.04))
parts.append(S.box("bed_sw", (4.2, 3.6, 0.16), (-9.0, -7.2, 0.05), material="earth", bevel=0.04))
for i, (x, y, r) in enumerate(((4.4, -5.0, 0.5), (9.9, -5.0, 0.42), (6.2, -8.4, 0.36), (-7.4, -5.8, 0.45), (-10.6, -8.6, 0.38))):
    parts.append(S.rock("bed_rock%d" % i, r, (x, y, 0.3), "rock", i + 3))
parts += S.bamboo("bamboo_sw", 5.2, (-9.4, -7.4, 0.2), seed=4, count=7, spread=0.9)
parts += S.tree("cypress_nw", 8.0, (-10.2, 7.8, 0.05), "cypress", leaf="leaf_dark", seed=3)
parts += S.tree("cypress_ne", 7.0, (10.4, 8.6, 0.05), "cypress", leaf="leaf_dark", seed=5)

S.export_set("SM_Courtyard", parts, out)
S.blocker("edge", [(-12.25, -10.3), (12.25, -10.3), (12.25, 11.0), (-12.25, 11.0)], h=4.0)      # no squeezing out between buildings
S.blocker("bed_se_edge", [(3.9, -8.6), (10.1, -8.6), (10.1, -4.6), (3.9, -4.6)], h=6.0, camera=True)   # the bamboo bed: no walking in, no camera in the leaves

# ----------------------------------------------------------------------------- props
# the bamboo and the cypress whose shadows are the "water weeds" (examined by the player: 抬头看)
bamboo = S.bamboo("bamboo_a", 6.6, (5.6, -5.6, 0.2), seed=11, count=9, spread=1.0) + S.bamboo("bamboo_b", 5.8, (7.4, -7.0, 0.2), seed=12, count=7, spread=0.8)
S.export_prop("bamboo", bamboo, out, pivot=(4.7, -4.2, 0.07), collide=False, prompt="抬头看", radius=2.6, max_tris=9000)   # pivot = where one stands to look
cypress = S.tree("cypress_a", 8.6, (9.2, -5.6, 0.2), "cypress", leaf="leaf_dark", seed=7) + S.tree("cypress_b", 7.0, (8.6, -8.0, 0.2), "cypress", leaf="leaf_dark", seed=9)
S.export_prop("cypress", cypress, out, pivot=(8.5, -4.2, 0.07), collide=False, prompt="抬头看", radius=2.6)

# stone table with paper, brush, inkstone and a small lamp: where the night gets written down
TX, TY = -5.6, -1.2
table = [S.cyl("table_foot", 0.3, 0.58, (TX, TY, 0.07), material="stone", n=10, r2=0.22),
         S.cyl("table_top", 0.72, 0.1, (TX, TY, 0.65), material="stone", n=20)]
for i, a in enumerate((35, 215)):
    table.append(S.lathe("stool%d" % i, [(0.2, 0.0), (0.27, 0.12), (0.27, 0.3), (0.2, 0.42), (0.0, 0.42)], (TX + math.cos(math.radians(a)) * 1.25, TY + math.sin(math.radians(a)) * 1.25, 0.07), material="stone", n=12))
T = 0.75
table.append(S.box("t_sheet", (0.62, 0.36, 0.006), (TX + 0.02, TY - 0.08, T), rot=(0, 0, 8), material="paper"))
table.append(S.box("t_inkstone", (0.13, 0.19, 0.03), (TX + 0.46, TY + 0.2, T), rot=(0, 0, 8), material="ink", bevel=0.008))
table.append(S.cyl("t_brush", 0.008, 0.24, (TX + 0.38, TY - 0.3, T + 0.03), rot=(90, 0, 35), material="wood_dark", n=6, base=False))
table.append(S.box("t_rest", (0.1, 0.03, 0.025), (TX + 0.38, TY - 0.3, T), rot=(0, 0, 35), material="stone_dark"))
S.export_prop("table", table, out, pivot=(TX, TY, 0.07), prompt="提笔", radius=2.2)
lamp = [S.box("lamp_base", (0.16, 0.16, 0.03), (TX - 0.42, TY + 0.3, T), material="wood_dark"),
        S.box("lamp_glow", (0.12, 0.12, 0.2), (TX - 0.42, TY + 0.3, T + 0.03), material="paper_glow"),
        S.box("lamp_top", (0.17, 0.17, 0.025), (TX - 0.42, TY + 0.3, T + 0.23), material="wood_dark")]
S.export_prop("lamp", lamp, out, collide=False, interact=False, light=(1.0, 0.62, 0.32, 2.2, 3.5, True), light_z=0.15)

# stone lanterns at the hall steps (dim: the moon is the light of this scene)
L0 = (-2.6, 9.3, 0.07)
lantern = S.lantern_stone("lantern", L0, h=1.45)
for pid, pos in (("hall_lantern_w", L0), ("hall_lantern_e", (2.6, 9.3, 0.07))):
    S.export_prop(pid, lantern, out, pivot=pos, mesh="SM_StoneLantern", interact=False, light=(1.0, 0.62, 0.30, 2.5, 5.0, True), light_z=1.05)

# the finished note appears above the table when the player has put it in order
S.text3d("hall_plaque", "大雄宝殿", (0, 14.4 - 3.25 - 0.22, 0.75 + 3.9 - 1.0), size=0.5, face=(0, 0), color=(0.92, 0.72, 0.30), font="title", depth=0.02, glow=0.35)
parts2 = [S.box("plaque", (2.9, 0.07, 0.85), (0, 14.4 - 3.25 - 0.12, 0.75 + 3.9 - 1.42), material="wood_dark")]
S.export_set("SM_CourtyardPlaque", parts2, out, collide=False)

# ----------------------------------------------------------------------------- markers
S.marker("m_enter", (0.0, -6.6), face=(0, 0), kind="spawn")
S.marker("m_zhang", (9.6, 1.5), face=(5.0, -3.0))                    # 怀民 under the eave of the east wing, looking at the moonlit yard
S.marker("m_zhang_greet", (1.9, -4.5), face=(0.0, -6.6))
S.marker("m_center", (-1.6, 0.6), face=(3.0, -3.4))                  # at the tips of the shadows, looking across them
S.marker("m_center_zhang", (0.9, 2.0), face=(3.6, -3.0))                # dialogue partners stand two body heights apart
S.marker("m_bamboo", (3.5, -3.2), face=(5.8, -5.8))                  # in front of the bamboo
S.marker("m_cypress", (7.5, -3.3), face=(9.2, -5.6))                 # in front of the cypresses
S.marker("m_zhang_join", (4.9, -2.2), face=(7.5, -3.3))
S.marker("m_stroll", (-2.2, -3.4), face=(0.5, -4.3))                # open paving: the two "idle men" talk here
S.marker("m_stroll_zhang", (0.5, -4.3), face=(-2.2, -3.4))
S.marker("m_table", (TX + 1.2, TY - 0.2), face=(TX, TY))
S.marker("m_table_zhang", (TX + 0.9, TY + 1.4), face=(TX, TY))
S.marker("cam_wide", (-4.6, -9.4, 5.6), face=(3.2, 3.0, 0.6), kind="camera", fov=62)
S.marker("cam_top", (2.2, -3.6, 14.5), face=(3.6, -2.6, 0.0), kind="camera", fov=52)
S.marker("cam_shadow", (-5.0, 3.6, 3.6), face=(2.5, -2.5, 0.0), kind="camera", fov=58)
S.marker("cam_bamboo", (1.5, -1.5, 0.45), face=(5.8, -5.8, 4.9), kind="camera", fov=62)
S.marker("cam_cypress", (6.3, -1.0, 0.5), face=(9.0, -6.6, 5.2), kind="camera", fov=62)
S.marker("cam_end", (-8.2, 5.4, 6.2), face=(-2.4, -1.8, 0.3), kind="camera", fov=52)

S.save_layout(out, "courtyard", name="承天寺 · 中庭", ground={"color": [0.06, 0.07, 0.05], "color2": [0.08, 0.09, 0.06]}, backdrop="mountains", mood="night_moon",
              bounds=[-12.3, -10.3, 12.3, 10.6], figure=1.4)
S.preview(os.path.join(out, "preview_1.png"), cam=(-16, -22, 15), target=(0, 1, 1.0), lens=28)
S.preview(os.path.join(out, "preview_2.png"), cam=(-9, -8, 2.2), target=(4, 4, 2.0), lens=24)
S.preview(os.path.join(out, "preview_top.png"), cam=(0, 0, 55), target=(0, 0.5, 0), lens=30)
