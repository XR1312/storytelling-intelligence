"""《奶蛙下班记》场景三：公司楼下 —— 傍晚六点零五分，天还没黑。

南边是中正科技的大楼（灯火通明），楼前一片小广场，东侧是门卫亭；往北走到河边步道，
栏杆外是河，对岸是城市的剪影，太阳正落在河的那一头（golden_hour 时在北偏西 30 度、高 12 度；
sunset 时在北偏西 15 度、高 4 度）。
米制，x 向东，y 向北。街面比关卡的地平面高 P = 0.9 m，这样河面可以低于步道。

三个网格：SM_Street（脚下的街，带碰撞）、SM_StreetCity（身后的楼）、SM_StreetFar（河、对岸、晚霞，无碰撞）。
"""
import math
import os

import sibl as S

out = S.args()
S.reset()

# ----------------------------------------------------------------------------- materials
S.mat("pave", (0.50, 0.50, 0.52), rough=0.9, noise=0.3)
S.mat("pave2", (0.62, 0.52, 0.44), rough=0.9, noise=0.3)
S.mat("stone", (0.66, 0.65, 0.62), rough=0.85, noise=0.2)
S.mat("river", (0.10, 0.13, 0.22), rough=0.08, noise=0.05)
S.mat("glitter", (1.0, 0.6, 0.3), rough=0.2, emit=(1.0, 0.5, 0.2), emit_strength=5.0, noise=0.0)
S.mat("tower", (0.36, 0.40, 0.48), rough=0.6, noise=0.12)
S.mat("tower2", (0.44, 0.42, 0.44), rough=0.7, noise=0.15)
S.mat("win_lit", (1.0, 0.9, 0.65), rough=0.4, emit=(1.0, 0.85, 0.55), emit_strength=3.0, noise=0.0)
S.mat("win_cold", (0.75, 0.88, 1.0), rough=0.4, emit=(0.7, 0.85, 1.0), emit_strength=2.6, noise=0.0)
S.mat("win_dark", (0.10, 0.13, 0.18), rough=0.2, noise=0.0)
S.mat("lobby", (1.0, 0.92, 0.75), rough=0.3, emit=(1.0, 0.86, 0.6), emit_strength=2.2, noise=0.0)
S.mat("fascia", (0.10, 0.10, 0.12), rough=0.5, noise=0.04)
S.mat("metal", (0.55, 0.57, 0.60), rough=0.35, metal=1.0, noise=0.06)
S.mat("rail", (0.20, 0.22, 0.25), rough=0.5, noise=0.05)
S.mat("white", (0.92, 0.92, 0.90), rough=0.5, noise=0.05)
S.mat("blue", (0.18, 0.36, 0.66), rough=0.5, noise=0.05)
S.mat("red", (0.85, 0.16, 0.14), rough=0.5, noise=0.04)
S.mat("wood", (0.50, 0.33, 0.20), rough=0.7, noise=0.25)
S.mat("bark", (0.30, 0.22, 0.16), rough=0.95, noise=0.3)
S.mat("leaf", (0.24, 0.42, 0.20), rough=0.9, noise=0.35)
S.mat("soil", (0.22, 0.17, 0.12), rough=1.0, noise=0.3)
S.mat("lamp", (1.0, 0.92, 0.75), rough=0.5, emit=(1.0, 0.8, 0.5), emit_strength=6.0, noise=0.0)
S.mat("skyline", (0.20, 0.20, 0.28), rough=0.9, noise=0.1)
S.mat("skyline_win", (1.0, 0.85, 0.55), rough=0.5, emit=(1.0, 0.8, 0.45), emit_strength=2.0, noise=0.0)
S.mat("glass", (0.70, 0.86, 0.95), rough=0.08, alpha=0.4, noise=0.0)
S.mat("black", (0.05, 0.05, 0.06), rough=0.4, noise=0.03)
# clouds that burn (火烧云): mostly their own light, so they stay vivid whatever the mood does
S.mat("cloud_red", (0.5, 0.1, 0.06), rough=1.0, emit=(1.0, 0.13, 0.05), emit_strength=1.6, noise=0.0)
S.mat("cloud_orange", (0.6, 0.25, 0.1), rough=1.0, emit=(1.0, 0.33, 0.08), emit_strength=1.7, noise=0.0)
S.mat("cloud_pink", (0.6, 0.25, 0.25), rough=1.0, emit=(1.0, 0.28, 0.24), emit_strength=1.2, noise=0.0)
S.mat("cloud_violet", (0.35, 0.2, 0.35), rough=1.0, emit=(0.50, 0.20, 0.38), emit_strength=0.85, noise=0.0)
S.mat("bike_yellow", (0.98, 0.78, 0.12), rough=0.5, noise=0.05)
S.mat("bike_blue", (0.15, 0.55, 0.85), rough=0.5, noise=0.05)

P = 0.9                                                  # street level
NY = 7.9                                                 # the river edge (railing)
SY = -8.2                                                # the front of the office tower

# ----------------------------------------------------------------------------- ground, river, far bank
FAR = 175.0                                              # width of the river
town = [S.box("street", (90.0, 36.0, P), (0, NY - 18.0, 0), material="pave"),
        S.box("promenade", (90.0, 3.0, 0.02), (0, NY - 1.5, P), material="pave2"),
        S.box("kerb", (90.0, 0.28, 0.1), (0, NY - 0.02, P), material="stone"),
        S.box("plaza_axis", (5.0, 12.6, 0.015), (0, -1.7, P), material="stone")]
far = [S.box("river", (700.0, FAR, 0.05), (0, NY + FAR / 2, 0.02), material="river"),
       S.box("bank", (700.0, 60.0, P), (0, NY + FAR + 30.0, 0), material="pave")]
# skyline on the far bank: low and far away, with a gap where the sun goes down (x = -75 .. -20)
SKY = ((-300, 26, 30), (-268, 22, 18), (-240, 20, 38), (-214, 24, 24), (-186, 20, 44), (-160, 22, 28), (-136, 18, 36), (-112, 20, 20),
       (-92, 16, 30), (-70, 14, 5), (-52, 18, 3.5), (-32, 14, 6), (-10, 18, 32), (12, 20, 22), (36, 22, 42), (62, 20, 26), (86, 22, 34),
       (112, 20, 18), (136, 24, 40), (164, 20, 24), (190, 22, 32), (218, 24, 20), (246, 22, 36), (276, 26, 26), (304, 24, 30))
for i, (x, w, h) in enumerate(SKY):
    h *= 0.75
    y = NY + FAR + 8.0 + (i % 3) * 7.0
    far.append(S.box("sky%d" % i, (w, 12.0, h), (x, y, P), material="skyline"))
    for r in range(int(h // 5.0)):
        for c in range(int(w // 4.0)):
            if (r * 3 + c * 5 + i) % 3 == 0:
                far.append(S.box("sky%d_w%d_%d" % (i, r, c), (1.8, 0.1, 2.2), (x - w / 2 + 2.0 + c * 4.0, y - 6.06, P + 3.0 + r * 5.0), material="skyline_win"))
# the burning clouds: long thin streaks far beyond the other bank (seen edge-on, 3 to 12 degrees above the horizon):
# crimson at the bottom, orange, pink, and a little violet on top. The lowest band leaves a gap where the sun goes down
# (15 degrees west of north, 4 degrees high: x = -190 .. -100 at this distance), or the clouds would hide the sun itself
#          x     y     z   length depth thick  material
CLOUDS = ((-305, 520,  30,  230,  40,  4.0, "cloud_red"), (32, 560,  34,  260,  44,  4.5, "cloud_red"), (250, 540,  31,  200,  40,  4.0, "cloud_red"),
          (-330, 500,  52,  190,  40,  5.0, "cloud_orange"), (-150, 530,  58,  250,  46,  5.5, "cloud_orange"), (30, 510,  50,  210,  40,  5.0, "cloud_orange"),
          (230, 520,  56,  180,  36,  5.0, "cloud_orange"), (-230, 480,  80,  220,  44,  6.0, "cloud_orange"), (-40, 500,  88,  240,  46,  6.0, "cloud_pink"),
          (140, 470,  78,  190,  40,  5.5, "cloud_pink"), (-340, 460, 104,  180,  40,  6.0, "cloud_pink"), (-130, 450, 112,  230,  46,  6.5, "cloud_pink"),
          (60, 440, 106,  200,  42,  6.0, "cloud_violet"), (260, 450,  96,  170,  38,  6.0, "cloud_violet"))
for i, (x, y, z, w, d, t, m) in enumerate(CLOUDS):
    far.append(S.sphere("cloud%d" % i, r=0.5, loc=(x, NY + y, z), material=m, n=10, scale=(w, d, t)))
    k = 1 if i % 2 else -1
    far.append(S.sphere("cloud%d_b" % i, r=0.5, loc=(x + k * w * 0.3, NY + y + 8.0, z + t * 0.45), material=m, n=10, scale=(w * 0.55, d * 0.8, t * 0.8)))
S.export_set("SM_StreetFar", far, out, collide=False)

# the sun's path on the water: only there while the sun is down at the horizon (the story shows it at the sunset)
glitter = []
for i in range(16):
    t = 5.0 + i * 5.5
    glitter.append(S.box("glitter%d" % i, (2.6 - i * 0.08, 0.22 + 0.03 * (i % 3), 0.012), (-1.2 - 0.259 * t + (0.5 if i % 2 else -0.4), NY + 0.966 * t, 0.07), material="glitter"))
S.export_prop("glitter", glitter, out, pivot=(0, NY, 0), collide=False, interact=False, hidden=True)

# ----------------------------------------------------------------------------- the office tower and its neighbours
TW, TH = 22.0, 37.0
city = [S.box("tower", (TW, 11.0, TH), (0, SY - 5.5, P), material="tower")]
for r in range(10):
    for c in range(10):
        dark = (r * 7 + c * 3) % 23 == 0                # almost every window is lit: nobody has gone home
        cold = (r + c * 2) % 5 == 0
        city.append(S.box("tw_%d_%d" % (r, c), (1.6, 0.06, 1.9), (-9.9 + c * 2.2, SY + 0.03, P + 5.7 + r * 3.1),
                          material="win_dark" if dark else ("win_cold" if cold else "win_lit")))
# entrance: canopy with an LED fascia, lobby glass, two pillars
town += [S.box("canopy", (6.6, 2.6, 0.46), (0, SY + 1.3, P + 2.5), material="fascia"),
         S.box("lobby", (5.2, 0.06, 2.4), (0, SY + 0.04, P + 0.05), material="lobby"),
         S.box("lobby_bar_v", (0.08, 0.1, 2.4), (0, SY + 0.08, P + 0.05), material="rail"),
         S.box("lobby_bar_h", (5.2, 0.1, 0.08), (0, SY + 0.08, P + 1.9), material="rail"),
         S.box("step", (6.6, 1.0, 0.06), (0, SY + 0.5, P), material="stone")]
for sx in (-1, 1):
    town.append(S.cyl("pillar%d" % sx, 0.16, 2.5, (sx * 3.0, SY + 2.3, P), material="stone", n=12))
for i, (x, w, d, h, m) in enumerate(((-20.5, 15.0, 12.0, 24.0, "tower2"), (20.5, 15.0, 12.0, 28.0, "tower2"), (-37.0, 14.0, 12.0, 18.0, "tower"), (37.0, 14.0, 12.0, 20.0, "tower"))):
    city.append(S.box("side%d" % i, (w, d, h), (x, SY - d / 2 - 0.6, P), material=m))
    for r in range(int(h // 3.4) - 1):
        for c in range(int(w // 2.4)):
            if (r * 5 + c * 3 + i) % 3 != 0:
                city.append(S.box("side%d_w%d_%d" % (i, r, c), (1.5, 0.06, 1.7), (x - w / 2 + 1.35 + c * 2.4, SY - 0.57, P + 3.6 + r * 3.4), material="win_lit"))

S.export_set("SM_StreetCity", city, out)

# ----------------------------------------------------------------------------- the guard's booth and the barrier
GX, GY = 7.6, 1.2
town += [S.box("booth", (1.8, 1.8, 2.15), (GX, GY, P), material="white", bevel=0.02),
         S.box("booth_band", (1.84, 1.84, 0.36), (GX, GY, P + 1.62), material="blue"),
         S.box("booth_roof", (2.3, 2.3, 0.1), (GX, GY, P + 2.15), material="fascia"),
         S.box("booth_win", (0.04, 1.1, 0.75), (GX - 0.9, GY, P + 0.8), material="lobby"),
         S.box("booth_sill", (0.16, 1.3, 0.05), (GX - 0.95, GY, P + 0.76), material="metal"),
         S.box("barrier_post", (0.3, 0.3, 0.95), (GX + 1.5, GY + 1.6, P), material="white", bevel=0.02)]
for k in range(8):
    town.append(S.box("barrier_arm%d" % k, (0.5, 0.07, 0.1), (GX + 1.9 + k * 0.5, GY + 1.6, P + 0.78), material="red" if k % 2 == 0 else "white"))

# ----------------------------------------------------------------------------- the riverside: railing, trees, benches
for i in range(-22, 23):
    town.append(S.box("rail_post%d" % i, (0.07, 0.07, 0.74), (i * 2.0, NY - 0.12, P), material="rail"))
town += [S.box("rail_top", (90.0, 0.09, 0.06), (0, NY - 0.12, P + 0.72), material="rail"),
         S.box("rail_mid", (90.0, 0.05, 0.04), (0, NY - 0.12, P + 0.38), material="rail")]
TREES = ((-12.0, 4.9, 4.6), (-7.2, 4.9, 4.2), (5.6, 4.9, 4.4), (10.5, 4.9, 4.8), (-9.5, -6.2, 4.0), (12.0, -5.6, 4.2), (-11.5, -1.0, 4.4))
for i, (x, y, h) in enumerate(TREES):
    town.append(S.box("planter%d" % i, (1.3, 1.3, 0.3), (x, y, P), material="stone", bevel=0.02))
    town.append(S.box("planter_soil%d" % i, (1.1, 1.1, 0.02), (x, y, P + 0.3), material="soil"))
    town += S.tree("tree%d" % i, h=h, loc=(x, y, P + 0.3), kind="round", trunk="bark", leaf="leaf", seed=11 + i)


def bench(name, x, y):
    p = [S.box(name + "_seat", (1.5, 0.42, 0.06), (x, y, P + 0.3), material="wood", bevel=0.01),
         S.box(name + "_back", (1.5, 0.06, 0.34), (x, y - 0.2, P + 0.4), rot=(8, 0, 0), material="wood", bevel=0.01)]
    for sx in (-1, 1):
        p.append(S.box(name + "_leg%d" % sx, (0.06, 0.4, 0.3), (x + sx * 0.62, y, P), material="rail"))
    return p


def bike(name, x, y, color):
    """A shared bike standing east-west (two wheels, a frame, a saddle, a handlebar)."""
    p = []
    for k, dx in enumerate((-0.36, 0.36)):
        p.append(S.torus("%s_wheel%d" % (name, k), R=0.2, r=0.022, loc=(x + dx, y, P + 0.22), rot=(90, 0, 0), material="black", n=12, m=4))
    p += [S.box(name + "_frame", (0.6, 0.035, 0.05), (x, y, P + 0.42), rot=(0, 12, 0), material=color, base=False),
          S.box(name + "_down", (0.42, 0.035, 0.05), (x + 0.1, y, P + 0.32), rot=(0, -38, 0), material=color, base=False),
          S.box(name + "_seatpost", (0.035, 0.035, 0.3), (x - 0.22, y, P + 0.36), material=color),
          S.box(name + "_saddle", (0.2, 0.1, 0.04), (x - 0.24, y, P + 0.66), material="black", bevel=0.01),
          S.box(name + "_stem", (0.035, 0.035, 0.36), (x + 0.3, y, P + 0.4), material=color),
          S.box(name + "_bar", (0.04, 0.42, 0.035), (x + 0.3, y, P + 0.76), material="black"),
          S.box(name + "_basket", (0.2, 0.28, 0.16), (x + 0.47, y, P + 0.56), material="rail")]
    return p


for k in range(7):
    town += bike("bike%d" % k, -7.4, -4.9 + k * 0.55, "bike_yellow" if k % 3 else "bike_blue")
for k in range(4):
    town.append(S.cyl("bollard%d" % k, 0.07, 0.55, ((-4.8, -2.4, 2.4, 4.8)[k], 4.3, P), material="rail", n=8))      # none of them in the sunset shot

town += bench("bench0", -5.6, 6.5)
town += bench("bench1", 6.2, 6.5)

S.export_set("SM_Street", town, out)
S.blocker("edge", [(-13.6, SY + 0.9), (13.6, SY + 0.9), (13.6, NY - 0.3), (-13.6, NY - 0.3)], h=4.0)

# ----------------------------------------------------------------------------- props
# street lamps along the promenade (one mesh, four lamps)
for i, x in enumerate((-9.8, -3.6, 3.4, 8.3)):
    pos = (x, NY - 0.55, P)
    lamp = [S.cyl("lamp_pole", 0.05, 2.7, pos, material="rail", n=8, r2=0.035),
            S.cyl("lamp_foot", 0.11, 0.25, pos, material="rail", n=8, r2=0.06),
            S.box("lamp_arm", (0.05, 0.6, 0.05), (pos[0], pos[1] - 0.25, P + 2.68), material="rail"),
            S.sphere("lamp_head", 0.17, (pos[0], pos[1] - 0.5, P + 2.6), "lamp", n=10, scale=(1.0, 1.0, 0.7))]
    S.export_prop("lamp%d" % i, lamp, out, pivot=pos, mesh="SM_StreetLamp", interact=False, light=(1.0, 0.78, 0.5, 5.0, 7.0, True), light_z=2.45)
# the coin telescope at the railing: look at the sunset
TX, TY = 0.1, NY - 0.75
scope = [S.cyl("scope_foot", 0.2, 0.05, (TX, TY, P), material="rail", n=12),
         S.cyl("scope_pole", 0.055, 0.62, (TX, TY, P), material="rail", n=10),
         S.box("scope_yoke", (0.2, 0.12, 0.12), (TX, TY, P + 0.62), material="metal", bevel=0.02),
         S.cyl("scope_tube", 0.1, 0.5, (TX, TY - 0.2, P + 0.82), rot=(-90, 0, 0), material="blue", n=14, r2=0.12),
         S.cyl("scope_lens", 0.105, 0.03, (TX, TY + 0.3, P + 0.82), rot=(-90, 0, 0), material="black", n=14),
         S.box("scope_coin", (0.12, 0.1, 0.16), (TX + 0.17, TY, P + 0.5), material="red", bevel=0.01)]
S.export_prop("scope", scope, out, pivot=(TX, TY, P), prompt="看晚霞", radius=2.2)

# ----------------------------------------------------------------------------- lettering
S.text3d("tower_sign", "中正科技", (0, SY + 0.12, P + 4.45), size=1.0, face=(0, 0), color=(1.0, 0.55, 0.12), font="display", depth=0.08, glow=1.2)
S.text3d("led_ticker", "今日自愿加班：全员", (0, SY + 2.62, P + 2.73), size=0.27, face=(0, 0), color=(1.0, 0.16, 0.1), font="display", depth=0.01, glow=1.6)
S.text3d("booth_sign", "门卫", (GX - 0.93, GY, P + 1.8), size=0.24, face=(0.0, GY), color=(1.0, 1.0, 1.0), font="display", depth=0.01, glow=0.4)

# ----------------------------------------------------------------------------- lights, markers
S.light("entrance_light", (0, SY + 1.6, P + 2.3), color=(1.0, 0.86, 0.62), intensity=7.0, radius=7.0, shadows=False)
S.light("booth_light", (GX - 1.3, GY, P + 1.5), color=(1.0, 0.88, 0.66), intensity=3.0, radius=4.5, shadows=False)

# out of the door, facing the river: far enough from the camera under the canopy (cam_street) to be seen from head to foot
# between the letterbox bars
S.marker("m_out", (-0.9, -1.4, P), face=(-0.9, 5.0))
S.marker("m_out_juan", (1.5, -1.2, P), face=(1.5, 5.0))
S.marker("m_guard", (GX - 1.5, GY + 0.1, P), face=(0.0, GY))                 # the old guard, in front of his booth
S.marker("m_meet", (GX - 4.6, GY - 0.2, P), face=(GX - 1.5, GY + 0.1))       # 3.1 m from him
S.marker("m_rail", (-1.95, NY - 0.95, P), face=(-1.95, NY + 5.0))            # left of the setting sun as cam_sunset sees it
S.marker("m_rail_juan", (1.5, NY - 0.95, P), face=(1.5, NY + 5.0))
# the establishing shot looks out from under the entrance canopy: the dark edge of the building above, two small figures
# stepping out, the plaza, the river, and the low sun on the left
S.marker("cam_street", (0.4, SY + 0.45, P + 1.9), face=(-0.6, 8.0, P + 1.3), kind="camera", fov=72)
S.marker("cam_building", (0.5, 2.2, P + 0.6), face=(0.0, SY, P + 8.5), kind="camera", fov=78)
# from behind the two at the railing, low: both backs, the sun between them, the burning clouds above
S.marker("cam_sunset", (0.6, 1.2, P + 0.45), face=(-2.55, 31.2, P + 2.9), kind="camera", fov=50)
S.marker("cam_final", (0.4, -3.4, P + 2.4), face=(-2.2, NY + 40.0, P - 0.74), kind="camera", fov=50)

S.save_layout(out, "street", name="公司楼下", ground={"color": [0.30, 0.31, 0.33], "color2": [0.36, 0.37, 0.39]}, backdrop="none",
              mood="golden_hour", bounds=[-13.8, SY + 0.6, 13.8, NY], figure=1.3)
S.preview(os.path.join(out, "preview_1.png"), cam=(-16, -4, 12), target=(0, 2, 1), lens=24)
S.preview(os.path.join(out, "preview_2.png"), cam=(10, 22, 9), target=(0, -4, 4), lens=24)
S.preview(os.path.join(out, "preview_top.png"), cam=(0, 0, 40), target=(0, 0, 0), lens=30)
