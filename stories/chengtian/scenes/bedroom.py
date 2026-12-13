"""《记承天寺夜游》场景一：黄州临皋亭 · 卧房 —— "解衣欲睡，月色入户"。

一间宋式卧房：书案上一支蜡烛是唯一的光源；东墙有门和花格窗，南墙有花格窗。月亮在东南方，
蜡烛一灭，月光就穿过花格落在地上（真实的光影，不是贴图）。
米制，x 向东，y 向北。人物是三头身比例（约 1.4 m 高），家具按 0.85 的比例缩小。
"""
import os

import sibl as S

out = S.args()
S.reset()

# ----------------------------------------------------------------------------- materials
S.mat("plaster", (0.60, 0.56, 0.47), rough=0.95, noise=0.2)
S.mat("floor", (0.24, 0.155, 0.09), rough=0.55, noise=0.3)
S.mat("ceiling", (0.17, 0.115, 0.075), rough=0.9, noise=0.2)
S.mat("wood", (0.31, 0.18, 0.095), rough=0.6, noise=0.22)
S.mat("wood_dark", (0.12, 0.075, 0.045), rough=0.5, noise=0.15)
S.mat("cloth_bed", (0.58, 0.53, 0.42), rough=0.95, noise=0.2)
S.mat("cloth_blue", (0.15, 0.22, 0.36), rough=0.95, noise=0.2)
S.mat("cloth_robe", (0.20, 0.25, 0.42), rough=0.9, noise=0.15)
S.mat("paper", (0.86, 0.81, 0.68), rough=0.9, noise=0.06)
S.mat("ink", (0.03, 0.03, 0.035), rough=0.45, noise=0.04)
S.mat("bronze", (0.36, 0.25, 0.12), rough=0.42, metal=1.0, noise=0.1)
S.mat("ceramic", (0.70, 0.78, 0.75), rough=0.22, noise=0.04)
S.mat("wax", (0.92, 0.88, 0.74), rough=0.6, noise=0.02)
S.mat("flame", (1.0, 0.82, 0.45), rough=0.8, emit=(1.0, 0.55, 0.16), emit_strength=14.0, noise=0.0)
S.mat("ember", (0.25, 0.06, 0.03), rough=0.9, emit=(1.0, 0.25, 0.05), emit_strength=2.2, noise=0.3)
S.mat("rug", (0.36, 0.13, 0.10), rough=0.98, noise=0.35)
S.mat("twig", (0.16, 0.11, 0.08), rough=0.9, noise=0.2)
S.mat("blossom", (0.85, 0.45, 0.50), rough=0.8, noise=0.1)

Z = 0.03                       # the room floor sits just above the level's ground plane
W, D, H = 7.2, 5.6, 2.9

# ----------------------------------------------------------------------------- the room (set)
room = S.room("room", (W, D, H), (0, 0, Z), wall="plaster", floor="floor", ceiling="ceiling", trim="wood_dark",
              openings=[("E", 1.4, 1.2, 0.0, 1.95),        # the door (户): y 0.2 .. 1.4
                        ("E", 3.4, 1.6, 0.75, 1.85),       # east window: y -2.2 .. -0.6
                        ("S", 2.6, 2.0, 0.75, 1.85)])      # south window: x -1.0 .. 1.0
# everything that belongs to the walls is part of the shell: the camera may stand outside and look in
frame = [S.lattice("lat_e", (1.6, 1.1), (3.6, -1.4, Z + 0.75), (0, 0, 90), "wood_dark", nx=6, ny=4),
         S.lattice("lat_s", (2.0, 1.1), (0.0, -2.8, Z + 0.75), (0, 0, 0), "wood_dark", nx=8, ny=4)]
# timber frame: corner posts, wall posts, ceiling beams
for i, (x, y) in enumerate([(-3.52, -2.72), (3.52, -2.72), (3.52, 2.72), (-3.52, 2.72), (-1.8, 2.72), (1.8, -2.72), (-1.8, -2.72)]):
    frame.append(S.box("post%d" % i, (0.16, 0.16, H), (x, y, Z), material="wood_dark"))
for i, y in enumerate((-1.7, 0.0, 1.7)):
    frame.append(S.box("beam%d" % i, (W, 0.16, 0.2), (0, y, Z + H - 0.2), material="wood_dark"))
frame.append(S.box("skirt_n", (W, 0.03, 0.14), (0, 2.785, Z), material="wood_dark"))
frame.append(S.box("skirt_w", (0.03, D, 0.14), (-3.585, 0, Z), material="wood_dark"))
room += S.shell(frame)

# rug + low tea table, cushions, tea set
room.append(S.box("rug", (2.3, 1.7, 0.012), (0.3, -1.15, Z), material="rug"))
room.append(S.box("tea_top", (0.95, 0.6, 0.04), (0.3, -1.15, Z + 0.3), material="wood", bevel=0.01))
for i, (dx, dy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
    room.append(S.box("tea_leg%d" % i, (0.05, 0.05, 0.3), (0.3 + dx * 0.41, -1.15 + dy * 0.24, Z), material="wood"))
room.append(S.lathe("teapot", [(0.05, 0.0), (0.09, 0.03), (0.095, 0.08), (0.06, 0.12), (0.03, 0.13), (0.035, 0.15), (0.0, 0.16)], (0.2, -1.1, Z + 0.34), material="ceramic", n=14))
for i, (x, y) in enumerate(((0.45, -1.0), (0.5, -1.25))):
    room.append(S.lathe("cup%d" % i, [(0.02, 0.0), (0.035, 0.035), (0.037, 0.045)], (x, y, Z + 0.34), material="ceramic", n=10))
for i, (x, y) in enumerate(((0.3, -0.45), (0.3, -1.85))):
    room.append(S.cyl("cushion%d" % i, 0.27, 0.07, (x, y, Z + 0.012), material="cloth_blue", n=16))

# charcoal brazier (it is the tenth month: early winter)
room.append(S.lathe("brazier", [(0.16, 0.0), (0.22, 0.05), (0.25, 0.16), (0.22, 0.2), (0.2, 0.16)], (-0.9, 0.35, Z), material="bronze", n=14))
room.append(S.cyl("embers", 0.19, 0.03, (-0.9, 0.35, Z + 0.14), material="ember", n=12))

# flower stand with a vase of plum twigs in the north-east corner
room.append(S.box("stand_top", (0.36, 0.36, 0.04), (3.1, 2.35, Z + 0.72), material="wood_dark"))
for i, (dx, dy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
    room.append(S.box("stand_leg%d" % i, (0.04, 0.04, 0.72), (3.1 + dx * 0.14, 2.35 + dy * 0.14, Z), material="wood_dark"))
room.append(S.lathe("vase", [(0.05, 0.0), (0.1, 0.06), (0.11, 0.16), (0.05, 0.28), (0.04, 0.34), (0.055, 0.37)], (3.1, 2.35, Z + 0.76), material="ceramic", n=14))
for i, tip in enumerate(((2.85, 2.2, 1.75), (3.25, 2.05, 1.6), (3.0, 2.45, 1.9))):
    room.append(S.tube("twig%d" % i, [(3.1, 2.35, Z + 1.1), ((3.1 + tip[0]) / 2 + 0.05, (2.35 + tip[1]) / 2, Z + 1.35), tip], 0.012, "twig"))
    for k in range(3):
        t = 0.45 + 0.25 * k
        room.append(S.sphere("bloom%d_%d" % (i, k), 0.03, (3.1 + (tip[0] - 3.1) * t, 2.35 + (tip[1] - 2.35) * t, Z + 1.1 + (tip[2] - Z - 1.1) * t + 0.03), "blossom", n=8))

S.export_set("SM_Bedroom", room, out)

# ----------------------------------------------------------------------------- props the script talks about
# the door (户): hinged on its north jamb, opens outward
door = [S.box("door_leaf", (0.05, 1.16, 1.9), (3.6, 0.8, Z), material="wood")]
for z in (0.35, 1.0, 1.6):
    door.append(S.box("door_bar%d" % int(z * 10), (0.08, 1.16, 0.07), (3.6, 0.8, Z + z), material="wood_dark"))
door.append(S.torus("door_ring", R=0.05, r=0.012, loc=(3.555, 0.33, Z + 1.0), rot=(0, 90, 0), material="bronze", n=12, m=6))
S.export_prop("door", door, out, pivot=(3.6, 1.38, Z), prompt="推门", open_angle=-100.0, sound="Door", radius=1.9)

# the bed (榻) along the west wall, head to the north
bed = [S.box("bed_frame", (1.4, 2.25, 0.3), (-2.8, 1.4, Z), material="wood", bevel=0.015),
       S.box("bed_mat", (1.3, 2.15, 0.09), (-2.8, 1.4, Z + 0.3), material="cloth_bed", bevel=0.03),
       S.box("bed_quilt", (1.26, 1.15, 0.1), (-2.8, 0.95, Z + 0.37), material="cloth_blue", bevel=0.04),
       S.box("bed_pillow", (0.46, 0.2, 0.11), (-2.8, 2.25, Z + 0.39), material="ceramic", bevel=0.03),
       S.box("bed_rail_w", (0.05, 2.25, 0.5), (-3.475, 1.4, Z + 0.3), material="wood_dark"),
       S.box("bed_rail_n", (1.4, 0.05, 0.5), (-2.8, 2.5, Z + 0.3), material="wood_dark")]
S.export_prop("bed", bed, out, prompt="就寝", radius=2.1)

# clothes rack (衣架) + the robe that appears on it when Su Shi undresses
rack = [S.cyl("rack_p0", 0.028, 1.45, (-1.75, 2.5, Z), material="wood_dark", n=8), S.cyl("rack_p1", 0.028, 1.45, (-0.75, 2.5, Z), material="wood_dark", n=8),
        S.box("rack_top", (1.3, 0.05, 0.05), (-1.25, 2.5, Z + 1.42), material="wood_dark"),
        S.box("rack_low", (1.0, 0.04, 0.04), (-1.25, 2.5, Z + 0.5), material="wood_dark"),
        S.box("rack_f0", (0.06, 0.4, 0.05), (-1.75, 2.5, Z), material="wood_dark"), S.box("rack_f1", (0.06, 0.4, 0.05), (-0.75, 2.5, Z), material="wood_dark")]
S.export_prop("rack", rack, out, prompt="解衣", radius=1.7)
robe = [S.box("robe_body", (0.78, 0.09, 0.95), (-1.25, 2.5, Z + 0.5), material="cloth_robe", bevel=0.03),
        S.box("robe_sl0", (0.2, 0.1, 0.6), (-1.72, 2.5, Z + 0.84), material="cloth_robe", bevel=0.03),
        S.box("robe_sl1", (0.2, 0.1, 0.6), (-0.78, 2.5, Z + 0.84), material="cloth_robe", bevel=0.03),
        S.box("robe_sash", (0.8, 0.1, 0.07), (-1.25, 2.5, Z + 0.95), material="cloth_blue")]
S.export_prop("robe", robe, out, collide=False, hidden=True, interact=False)

# the desk (书案) under the hanging scroll, with paper, brush, inkstone, books; a round stool
DX, DY = 1.3, 2.38
desk = [S.box("desk_top", (1.5, 0.62, 0.05), (DX, DY, Z + 0.57), material="wood", bevel=0.01),
        S.box("desk_apron", (1.36, 0.5, 0.07), (DX, DY, Z + 0.5), material="wood_dark")]
for i, (dx, dy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
    desk.append(S.box("desk_leg%d" % i, (0.06, 0.06, 0.57), (DX + dx * 0.66, DY + dy * 0.24, Z), material="wood"))
T = Z + 0.62
desk.append(S.box("sheet", (0.52, 0.34, 0.006), (DX + 0.12, DY - 0.05, T), material="paper"))
for i in range(5):                                   # columns of writing
    desk.append(S.box("line%d" % i, (0.018, 0.2 + 0.03 * (i % 2), 0.002), (DX + 0.3 - i * 0.075, DY - 0.02, T + 0.006), material="ink"))
desk.append(S.box("inkstone", (0.13, 0.19, 0.03), (DX + 0.55, DY + 0.05, T), material="ink", bevel=0.008))
desk.append(S.cyl("brush", 0.008, 0.24, (DX + 0.42, DY - 0.2, T + 0.035), rot=(90, 0, 25), material="wood_dark", n=6, base=False))
desk.append(S.box("brush_rest", (0.1, 0.03, 0.03), (DX + 0.42, DY - 0.2, T), material="ceramic"))
desk.append(S.box("book0", (0.2, 0.28, 0.035), (DX - 0.5, DY + 0.08, T), material="cloth_blue"))
desk.append(S.box("book1", (0.2, 0.28, 0.035), (DX - 0.49, DY + 0.07, T + 0.035), material="cloth_blue"))
desk.append(S.cyl("roll", 0.03, 0.36, (DX - 0.2, DY + 0.2, T + 0.03), rot=(0, 90, 8), material="paper", n=8, base=False))
desk.append(S.cyl("stool", 0.2, 0.36, (DX, DY - 0.72, Z), material="wood", n=14, r2=0.17))
S.export_prop("desk", desk, out, prompt="查看书案", radius=1.7)

# the candle: the only lamp of the room; "off" blows it out
candle = [S.lathe("candle_stick", [(0.075, 0.0), (0.07, 0.015), (0.02, 0.03), (0.016, 0.15), (0.06, 0.17), (0.065, 0.185), (0.0, 0.185)], (DX - 0.52, DY - 0.2, T), material="bronze", n=12),
          S.cyl("candle_wax", 0.018, 0.13, (DX - 0.52, DY - 0.2, T + 0.185), material="wax", n=8)]
S.export_prop("candle", candle, out, pivot=(DX - 0.52, DY - 0.2, T), collide=False, prompt="吹灯",
              light=(1.0, 0.70, 0.40, 11.0, 7.5, True), light_z=0.42, radius=1.6)
flame = [S.sphere("flame", 0.5, (DX - 0.52, DY - 0.2, T + 0.345), "flame", n=8, scale=(0.028, 0.028, 0.06))]
S.export_prop("flame", flame, out, collide=False, interact=False)

# bookshelf against the west wall (south part)
SX, SY = -3.4, -1.55
shelf = [S.box("shelf_back", (0.03, 1.3, 1.6), (SX - 0.16, SY, Z), material="wood_dark"),
         S.box("shelf_l", (0.34, 0.04, 1.6), (SX, SY - 0.65, Z), material="wood"), S.box("shelf_r", (0.34, 0.04, 1.6), (SX, SY + 0.65, Z), material="wood")]
for i, z in enumerate((0.06, 0.45, 0.85, 1.25, 1.58)):
    shelf.append(S.box("shelf_b%d" % i, (0.34, 1.3, 0.035), (SX, SY, Z + z), material="wood"))
for i, (z, n) in enumerate(((0.095, 5), (0.485, 4), (0.885, 6), (1.285, 3))):
    for k in range(n):
        if (i + k) % 3 == 0:
            shelf.append(S.cyl("sroll%d_%d" % (i, k), 0.035, 0.3, (SX, SY - 0.5 + k * 0.2, Z + z + 0.035), rot=(0, 90, 0), material="paper", n=8, base=False))
        else:
            shelf.append(S.box("sbook%d_%d" % (i, k), (0.26, 0.15, 0.05 + 0.03 * ((i + k) % 2)), (SX, SY - 0.5 + k * 0.2, Z + z), material="cloth_blue" if (i + k) % 2 else "paper"))
S.export_prop("shelf", shelf, out, prompt="查看", radius=1.7,
              examine="架上的书，多半是到黄州后一笔一笔亲手抄的。")

# hanging scroll above the desk: "大江东去" (written at the Red Cliff the year before)
scroll = [S.box("scroll_paper", (0.5, 0.012, 1.25), (DX, 2.787, Z + 1.05), material="paper"),
          S.cyl("scroll_rod0", 0.022, 0.58, (DX, 2.78, Z + 1.05), rot=(0, 90, 0), material="wood_dark", n=8, base=False),
          S.cyl("scroll_rod1", 0.016, 0.54, (DX, 2.78, Z + 2.3), rot=(0, 90, 0), material="wood_dark", n=8, base=False)]
S.export_prop("scroll", scroll, out, collide=False, prompt="查看", radius=1.9,
              examine="去年游赤壁时写的：大江东去，浪淘尽，千古风流人物。")
S.text3d("scroll_text", "大江东去", (DX, 2.772, Z + 1.7), size=0.2, face=(DX, 0.0), color=(0.04, 0.04, 0.045), font="title", vertical=True, depth=0.004, glow=0.0)

# ----------------------------------------------------------------------------- markers (站位 / 机位)
S.marker("m_desk", (DX, 1.15), face=(DX, DY), kind="spawn")
S.marker("m_mid", (0.4, 0.5), face=(3.6, 0.3))
S.marker("m_bedside", (-1.75, 1.2), face=(-2.8, 1.4))
S.marker("m_door", (2.75, 0.8), face=(3.6, 0.8))
S.marker("cam_room", (-3.3, -2.5, 2.3), face=(1.2, 1.5, 0.75), kind="camera", fov=78)
S.marker("cam_menu", (-3.3, -2.5, 1.9), face=(-1.15, 0.87, 0.8), kind="camera", fov=74)        # title screen: Su Shi on the right third, the menu in the middle
S.marker("cam_moonlight", (-2.3, 2.3, 2.3), face=(1.2, -1.3, 0.0), kind="camera", fov=70)
S.marker("cam_door", (0.2, -1.9, 1.3), face=(3.6, 0.8, 0.9), kind="camera", fov=58)
S.marker("cam_rack", (1.6, -1.6, 1.5), face=(-0.7, 2.3, 0.9), kind="camera", fov=50)         # the robe on the rack, seen from inside the room

# the charcoal keeps a little red glow when the candle is out, so the room never goes black
S.light("brazier_glow", (-0.9, 0.35, Z + 0.4), color=(1.0, 0.42, 0.18), intensity=0.7, radius=3.6, shadows=False)

S.save_layout(out, "bedroom", name="临皋亭 · 卧房", ground={"color": [0.06, 0.07, 0.05], "color2": [0.08, 0.09, 0.06]}, backdrop="mountains",
              mood="indoor_warm", bounds=[-3.7, -2.9, 3.7, 2.9], figure=1.4)
S.preview(os.path.join(out, "preview_1.png"), cam=(-3.3, -2.6, 2.5), target=(0.8, 1.2, 0.6), lens=20)
S.preview(os.path.join(out, "preview_2.png"), cam=(9.0, -7.0, 7.0), target=(0, 0, 0.8), lens=35)
S.preview(os.path.join(out, "preview_top.png"), cam=(0, -0.3, 13), target=(0, 0, 0), lens=30)
