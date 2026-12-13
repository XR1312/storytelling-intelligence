"""《记承天寺夜游》场景二：月下小路 —— "念无与为乐者，遂至承天寺寻张怀民"。

从临皋亭门前出发，一条土路向北，经过一口水塘，通到承天寺的山门。月亮在东南方。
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
S.mat("earth", (0.36, 0.30, 0.21), rough=0.95, noise=0.3)
S.mat("stone", (0.44, 0.43, 0.41), rough=0.85, noise=0.25)
S.mat("stone_dark", (0.24, 0.24, 0.25), rough=0.85, noise=0.2)
S.mat("rock", (0.30, 0.30, 0.31), rough=0.95, noise=0.3)
S.mat("water", (0.015, 0.035, 0.05), rough=0.04, noise=0.0)
S.mat("reed", (0.34, 0.33, 0.16), rough=0.9, noise=0.2, two_sided=True)
S.mat("plaster", (0.70, 0.68, 0.62), rough=0.95, noise=0.2)
S.mat("ochre", (0.55, 0.36, 0.14), rough=0.95, noise=0.22)
S.mat("tile", (0.10, 0.11, 0.13), rough=0.55, noise=0.15)
S.mat("wood", (0.30, 0.18, 0.10), rough=0.65, noise=0.2)
S.mat("wood_dark", (0.12, 0.075, 0.045), rough=0.5, noise=0.15)
S.mat("wood_red", (0.42, 0.085, 0.06), rough=0.55, noise=0.12)
S.mat("gold", (0.83, 0.62, 0.22), rough=0.35, metal=1.0, noise=0.05)
S.mat("bark", (0.19, 0.135, 0.09), rough=0.95, noise=0.3)
S.mat("leaf", (0.11, 0.25, 0.09), rough=0.9, noise=0.35)
S.mat("leaf_dark", (0.06, 0.16, 0.09), rough=0.9, noise=0.35)
S.mat("bamboo", (0.30, 0.42, 0.16), rough=0.5, noise=0.15)
S.mat("bamboo_leaf", (0.16, 0.36, 0.12), rough=0.8, noise=0.25, two_sided=True)
S.mat("paper_glow", (0.95, 0.80, 0.55), rough=0.8, emit=(1.0, 0.60, 0.26), emit_strength=5.0, noise=0.0)
S.mat("fence", (0.42, 0.36, 0.20), rough=0.8, noise=0.25)
S.mat("moon_glow", (0.9, 0.93, 1.0), rough=0.3, emit=(0.80, 0.88, 1.0), emit_strength=1.1, noise=0.0)
S.mat("moon_halo", (0.05, 0.09, 0.14), rough=0.1, emit=(0.30, 0.42, 0.62), emit_strength=0.22, noise=0.0)

rnd = random.Random(12)
parts = []

# ----------------------------------------------------------------------------- ground, hills, the path
parts.append(S.cyl("ground", r=46.0, h=0.5, loc=(0, 2, -0.47), material="grass", n=48))
for i, (a, dist, r, hh) in enumerate([(20, 40, 13, 0.42), (75, 43, 16, 0.5), (140, 41, 12, 0.38), (200, 42, 15, 0.45), (255, 40, 12, 0.4), (320, 43, 17, 0.5)]):
    parts.append(S.blob("hill%d" % i, r, (math.cos(math.radians(a)) * dist, 2 + math.sin(math.radians(a)) * dist, -1.0), "grass", 3, 0.18, i, (1, 1, hh), flat=False))

PATH = [(0.6, -17.0), (0.6, -13.5), (-0.6, -10.0), (-2.2, -6.5), (-2.6, -3.0), (-1.6, 1.0), (0.4, 4.5), (0.8, 8.0), (0.2, 11.5), (0.0, 15.2)]
parts.append(S.path("road", PATH, width=2.3, material="earth", z=0.045, jitter=0.12, seed=3))
for i in range(26):                      # worn stones along the road
    px, py = PATH[rnd.randrange(1, len(PATH) - 1)]
    parts.append(S.rock("pebble%d" % i, rnd.uniform(0.07, 0.16), (px + rnd.uniform(-1.6, 1.6), py + rnd.uniform(-1.5, 1.5), 0.03), "rock", i, 0.5))

# ----------------------------------------------------------------------------- Su Shi's house behind the starting point (临皋亭)
house, _ = S.hall("house", w=9.0, d=4.6, h=2.9, platform=0.3, bays=3, roof_h=1.7, eave=0.8, lift=0.3, front="wall", door_bay=1,
                  pillar="wood", wall_mat="plaster", roof_mat="tile", base="stone", trim="wood_dark")
S.place(house, (0.6, -22.2, 0), yaw=180)          # its front (door) looks north, at the road
parts += house
for sx in (-1, 1):                                   # a bamboo fence on both sides of the yard gate
    for k in range(9):
        x = 0.6 + sx * (1.9 + k * 0.55)
        parts.append(S.cyl("fence_%d_%d" % (sx, k), 0.035, 1.05 + 0.08 * (k % 2), (x, -17.4, 0), material="fence", n=6))
    parts.append(S.box("fence_rail_%d" % sx, (4.7, 0.04, 0.05), (0.6 + sx * 4.1, -17.4, 0.75), material="fence"))
    parts.append(S.box("fence_rail2_%d" % sx, (4.7, 0.04, 0.05), (0.6 + sx * 4.1, -17.4, 0.35), material="fence"))
parts += S.bamboo("house_bamboo0", 5.5, (-7.4, -19.0, 0), seed=3, count=6, spread=0.7)
parts += S.bamboo("house_bamboo1", 6.2, (6.6, -19.2, 0), seed=5, count=7, spread=0.8)

# ----------------------------------------------------------------------------- the pond east of the road (the moon lies in it)
POND = (2.6, -2.6, 0.0)
parts += S.pond("pond", POND, r=3.4, water="water", bank="grass", rocks="rock", seed=4, squash=0.72)
for i, (dx, dy) in enumerate(((-2.6, 2.4), (-0.4, 3.0), (2.9, 1.9), (3.6, -0.6), (1.6, -2.9), (-3.4, -0.6))):
    parts.append(S.reeds("reeds%d" % i, (POND[0] + dx, POND[1] + dy, 0.2), count=9, h=1.25, spread=0.45, seed=i))
parts.append(S.box("pond_slab", (1.2, 0.8, 0.14), (-1.75, -2.9, 0.02), rot=(0, 0, 12), material="stone", bevel=0.03))   # a flat stone at the water's edge
# "月亮落在水塘里": the moon's image on the water (a faint glowing disc with a ring of ripples)
MX, MY = POND[0] - 0.5, POND[1] - 0.1
parts.append(S.cyl("moon_halo", 0.62, 0.003, (MX, MY, 0.071), material="moon_halo", n=24))
parts.append(S.cyl("moon_in_pond", 0.27, 0.003, (MX, MY, 0.074), material="moon_glow", n=20))
for i, (dx, dy, r) in enumerate(((0.42, 0.1, 0.07), (-0.38, -0.16, 0.055), (0.12, -0.36, 0.045))):      # "碎了，又圆了": broken glints
    parts.append(S.cyl("moon_glint%d" % i, r, 0.003, (MX + dx, MY + dy, 0.074), material="moon_glow", n=10))
    parts[-1].scale = (1.8, 0.7, 1.0)

# ----------------------------------------------------------------------------- trees
AVOID = [(p[0], p[1], 3.2) for p in PATH] + [(POND[0], POND[1], 5.2), (0.6, -22.0, 8.0), (0, 19, 9.5)]
parts += S.scatter(lambda i, x, y: S.tree("tree%d" % i, rnd.uniform(4.5, 7.0), (x, y, 0), "round", leaf="leaf" if i % 2 else "leaf_dark", seed=i), 16, (-24, -16, 24, 14), seed=7, avoid=AVOID, min_dist=4.5)
parts += S.scatter(lambda i, x, y: S.tree("pine%d" % i, rnd.uniform(6.0, 9.0), (x, y, 0), "pine", leaf="leaf_dark", seed=i), 10, (-28, -6, 28, 15), seed=11, avoid=AVOID, min_dist=5.0)
parts += S.scatter(lambda i, x, y: S.rock("rock%d" % i, rnd.uniform(0.3, 0.8), (x, y, 0.1), "rock", i), 12, (-14, -15, 14, 14), seed=5, avoid=[(p[0], p[1], 1.9) for p in PATH] + [(POND[0], POND[1], 4.6)], min_dist=2.5)
parts += S.scatter(lambda i, x, y: S.reeds("tuft%d" % i, (x, y, 0.02), count=6, h=0.5, spread=0.3, seed=i + 30), 34, (-12, -16, 12, 15), seed=9, avoid=[(p[0], p[1], 1.5) for p in PATH] + [(POND[0], POND[1], 4.4)], min_dist=1.6)
parts += S.bamboo("road_bamboo0", 6.0, (-5.4, 5.6, 0), seed=8, count=7, spread=0.8)
parts += S.bamboo("road_bamboo1", 5.4, (7.2, 10.6, 0), seed=9, count=6, spread=0.7)

# ----------------------------------------------------------------------------- the temple gate (山门) and its wall
GY = 19.0
gate, info = S.hall("gate", w=7.2, d=4.4, h=3.3, platform=0.45, bays=3, roof_h=2.0, eave=1.0, lift=0.55, front="open", back="open", sides="wall",
                    mid_door=2.3, pillar="wood_red", wall_mat="ochre", roof_mat="tile", base="stone", trim="wood_dark")
S.place(gate, (0, GY, 0))
parts += gate
parts += S.capped_wall("temple_wall_w", (-30, GY), (-3.7, GY), 2.9, 0.42, "ochre", "tile")
parts += S.capped_wall("temple_wall_e", (3.7, GY), (30, GY), 2.9, 0.42, "ochre", "tile")
parts.append(S.box("plaque", (2.0, 0.07, 0.72), (0, GY - 2.36, 0.45 + 3.3 - 1.42), material="wood_dark"))
parts.append(S.box("plaque_rim", (2.12, 0.05, 0.84), (0, GY - 2.33, 0.45 + 3.3 - 1.48), material="gold"))
for sx in (-1, 1):                                   # cypresses flanking the gate
    parts += S.tree("gate_cypress%d" % sx, 7.5, (sx * 7.4, GY - 3.2, 0), "cypress", leaf="leaf_dark", seed=20 + sx)

S.export_set("SM_MoonRoad", parts, out)
# the playable area: fence line in the south, temple wall in the north, invisible walls east and west
S.blocker("edge", [(-15.5, -17.3), (15.5, -17.3), (15.5, GY), (-15.5, GY)], h=4.0)

# ----------------------------------------------------------------------------- props
P = 0.45
LEAF_W, LEAF_H = 1.13, 2.4
for sx, pid in ((-1, "gate_l"), (1, "gate_r")):
    cx = sx * LEAF_W / 2
    leaf = [S.box(pid + "_leaf", (LEAF_W, 0.07, LEAF_H), (cx, GY, P + 0.1), material="wood_red")]
    for r in range(4):
        for c in range(3):
            leaf.append(S.sphere("%s_stud%d_%d" % (pid, r, c), 0.035, (cx + (c - 1) * 0.3, GY - 0.045, P + 0.55 + r * 0.5), "gold", n=8))
    leaf.append(S.torus(pid + "_ring", R=0.07, r=0.014, loc=(sx * 0.2, GY - 0.06, P + 1.25), rot=(90, 0, 0), material="gold", n=12, m=6))
    S.export_prop(pid, leaf, out, pivot=(sx * LEAF_W, GY, P + 0.1), prompt="叩门", open_angle=(-78.0 if sx < 0 else 78.0), sound="Door", radius=2.2)

LW = (-2.9, GY - 4.6, 0)
lantern = S.lantern_stone("lantern", LW, h=1.45)             # one mesh, placed twice
for pid, pos in (("lantern_w", LW), ("lantern_e", (2.9, GY - 4.6, 0))):
    S.export_prop(pid, lantern, out, pivot=pos, mesh="SM_StoneLantern", interact=False, light=(1.0, 0.62, 0.30, 7.0, 7.0, True), light_z=1.05)

S.text3d("plaque_text", "承天寺", (0, GY - 2.42, 0.45 + 3.3 - 1.06), size=0.46, face=(0, 0), color=(0.92, 0.72, 0.30), font="title", depth=0.02, glow=0.5)

# ----------------------------------------------------------------------------- markers
S.marker("m_road_start", (0.6, -14.6), face=(0.6, -10.0), kind="spawn")
S.marker("m_pond", (-2.3, -3.0), face=(POND[0], POND[1]))                 # on the road, at the water's edge
S.marker("m_gate", (0.0, GY - 1.35, P), face=(0, GY))
S.marker("cam_road", (-3.6, -18.9, 4.4), face=(1.5, -7.5, 0.2), kind="camera", fov=66)
S.marker("cam_moonrise", (-1.9, -11.6, 0.55), face=(1.9, -16.3, 3.65), kind="camera", fov=90)   # low and wide: the moon over the roof
S.marker("cam_pond", (-5.6, -0.4, 2.5), face=(1.0, -3.2, 0.1), kind="camera", fov=60)
S.marker("cam_gate", (3.4, 9.6, 1.1), face=(0.0, GY, 2.5), kind="camera", fov=50)
S.marker("cam_gate_close", (-0.7, GY - 6.6, 1.5), face=(0.3, GY, 1.9), kind="camera", fov=50)

S.save_layout(out, "moonroad", name="月下小路", ground={"color": [0.06, 0.07, 0.05], "color2": [0.08, 0.09, 0.06]}, backdrop="mountains", mood="night_moon",
              bounds=[-16, -19, 16, 21], figure=1.4)
S.preview(os.path.join(out, "preview_1.png"), cam=(-12, -30, 13), target=(0, 0, 1.0), lens=28)
S.preview(os.path.join(out, "preview_2.png"), cam=(4.5, 8.0, 1.6), target=(0, GY, 2.6), lens=28)
S.preview(os.path.join(out, "preview_top.png"), cam=(0, 0, 70), target=(0, 0.5, 0), lens=30)
