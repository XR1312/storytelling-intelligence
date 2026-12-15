"""《奶蛙下班记》场景二：中正科技的办公室 —— 早会、周报，和下午六点整。

一间开放式办公室（13 m x 9 m）：东墙是白板和讲台，江杰时站在上面开早会；白板上画着一张又大又圆的饼；
北墙三扇大窗，窗外是城市，傍晚的太阳从这里斜照进来；中间一排背靠背的工位，同事们趴在桌上；
西墙是出口：门、门禁打卡机，和一块写着“下班时间 18:00（仅供参考）”的牌子。
米制，x 向东，y 向北。角色都不高（1.1 ~ 1.5 m），家具按 0.8 的比例做。
"""
import math
import os

import sibl as S

out = S.args()
S.reset()

# ----------------------------------------------------------------------------- materials
S.mat("wall", (0.84, 0.86, 0.88), rough=0.95, noise=0.08)
S.mat("carpet", (0.27, 0.33, 0.42), rough=0.98, noise=0.3)
S.mat("ceiling", (0.90, 0.90, 0.90), rough=0.95, noise=0.05)
S.mat("trim", (0.30, 0.32, 0.36), rough=0.5, noise=0.05)
S.mat("panel", (1.0, 1.0, 1.0), rough=0.6, emit=(1.0, 0.98, 0.94), emit_strength=3.0, noise=0.0)
S.mat("desk", (0.93, 0.92, 0.89), rough=0.5, noise=0.05)
S.mat("leg", (0.22, 0.23, 0.26), rough=0.45, noise=0.05)
S.mat("screen_div", (0.36, 0.50, 0.66), rough=0.95, noise=0.2)
S.mat("black", (0.05, 0.05, 0.06), rough=0.4, noise=0.03)
S.mat("screen", (0.10, 0.16, 0.26), rough=0.2, emit=(0.35, 0.6, 1.0), emit_strength=1.6, noise=0.0)
S.mat("screen_doc", (0.9, 0.92, 0.95), rough=0.2, emit=(0.9, 0.93, 1.0), emit_strength=1.4, noise=0.0)
S.mat("chair", (0.16, 0.17, 0.2), rough=0.8, noise=0.1)
S.mat("stage", (0.55, 0.20, 0.18), rough=0.95, noise=0.2)
S.mat("board", (0.97, 0.97, 0.95), rough=0.25, noise=0.02)
S.mat("metal", (0.62, 0.64, 0.67), rough=0.35, metal=1.0, noise=0.06)
S.mat("pancake", (0.93, 0.70, 0.32), rough=0.7, noise=0.25)
S.mat("pancake_rim", (0.70, 0.42, 0.16), rough=0.7, noise=0.2)
S.mat("marker_red", (0.85, 0.14, 0.12), rough=0.5, noise=0.0)
S.mat("marker_blue", (0.16, 0.32, 0.75), rough=0.5, noise=0.0)
S.mat("plant", (0.22, 0.50, 0.24), rough=0.85, noise=0.25)
S.mat("pot", (0.88, 0.88, 0.86), rough=0.7, noise=0.1)
S.mat("water", (0.45, 0.72, 0.95), rough=0.1, alpha=0.55, noise=0.0)
S.mat("white", (0.93, 0.93, 0.90), rough=0.45, noise=0.04)
S.mat("glass", (0.70, 0.86, 0.95), rough=0.08, alpha=0.35, noise=0.0)
S.mat("city", (0.55, 0.60, 0.68), rough=0.9, emit=(0.55, 0.60, 0.70), emit_strength=0.3, noise=0.15)     # their shaded side faces the office
S.mat("city_win", (0.95, 0.85, 0.55), rough=0.5, emit=(1.0, 0.82, 0.45), emit_strength=1.2, noise=0.0)
S.mat("led_red", (0.9, 0.1, 0.08), rough=0.4, emit=(1.0, 0.12, 0.08), emit_strength=3.0, noise=0.0)
S.mat("led_green", (0.1, 0.8, 0.3), rough=0.4, emit=(0.15, 1.0, 0.4), emit_strength=3.0, noise=0.0)
S.mat("plate", (0.96, 0.96, 0.94), rough=0.5, noise=0.03)
S.mat("skin", (0.95, 0.78, 0.64), rough=0.8, noise=0.05)
S.mat("hair", (0.10, 0.08, 0.07), rough=0.8, noise=0.1)
for i, c in enumerate(((0.45, 0.47, 0.52), (0.20, 0.27, 0.45), (0.42, 0.48, 0.30), (0.52, 0.24, 0.26))):
    S.mat("hoodie%d" % i, c, rough=0.95, noise=0.2)
S.mat("paper", (0.97, 0.95, 0.88), rough=0.9, noise=0.04)

Z = 0.03
W, D, H = 13.0, 9.0, 3.0
X0, X1, Y0, Y1 = -W / 2, W / 2, -D / 2, D / 2

# ----------------------------------------------------------------------------- the room
WINS = (1.2, 5.2, 9.2)                                   # three windows in the north wall, 2.6 m wide
room = S.room("office", (W, D, H), (0, 0, Z), wall="wall", floor="carpet", ceiling="ceiling", trim="trim",
              openings=[("N", s, 2.6, 0.75, 2.35) for s in WINS] + [("W", 1.35, 1.1, 0.0, 2.0)])   # door: y -3.15 .. -2.05
frame = []
for i, s in enumerate(WINS):
    cx = X0 + s + 1.3
    frame.append(S.box("win%d_v" % i, (0.04, 0.05, 1.6), (cx, Y1, Z + 0.75), material="trim"))
    frame.append(S.box("win%d_h" % i, (2.6, 0.05, 0.04), (cx, Y1, Z + 1.75), material="trim"))
frame.append(S.box("skirt_s", (W, 0.03, 0.1), (0, Y0 + 0.015, Z), material="trim"))
frame.append(S.box("skirt_e", (0.03, D, 0.1), (X1 - 0.015, 0, Z), material="trim"))
room += S.shell(frame)

# ceiling light panels
for i, x in enumerate((-4.2, 0.0, 4.2)):
    for j, y in enumerate((-2.2, 2.2)):
        room += S.shell([S.box("panel%d_%d" % (i, j), (1.5, 0.75, 0.03), (x, y, Z + H - 0.035), material="panel")])

# the stage and the whiteboard on the east wall
room.append(S.box("stage", (2.3, 5.4, 0.12), (X1 - 1.15, 0.2, Z), material="stage", bevel=0.01))
BY, BZ = 0.9, Z + 0.78                                   # whiteboard: centre y, bottom edge
board = []
board.append(S.box("wb", (0.04, 3.4, 1.4), (X1 - 0.04, BY, BZ), material="board"))
for k, (sy, sz, ly, lz) in enumerate(((3.5, 0.05, 0, 0), (3.5, 0.05, 0, 1.4), (0.05, 1.5, -1.7, -0.02), (0.05, 1.5, 1.7, -0.02))):
    board.append(S.box("wb_frame%d" % k, (0.06, sy, sz), (X1 - 0.05, BY + ly, BZ + lz), material="metal"))
board.append(S.box("wb_tray", (0.1, 1.2, 0.03), (X1 - 0.1, BY, BZ - 0.02), material="metal"))
# ... on it: the future, as drawn by the boss — one big round pancake (画大饼), shining
PX, PY, PZ = X1 - 0.065, BY + 0.85, BZ + 0.72
board.append(S.cyl("pancake", 0.44, 0.012, (PX, PY, PZ), rot=(0, -90, 0), material="pancake", n=28))
board.append(S.torus("pancake_rim", R=0.44, r=0.022, loc=(PX - 0.008, PY, PZ), rot=(0, 90, 0), material="pancake_rim", n=28, m=6))
for k in range(10):
    a = math.radians(k * 36 + 18)
    board.append(S.box("pancake_ray%d" % k, (0.008, 0.022, 0.13), (PX, PY + math.cos(a) * 0.52, PZ + math.sin(a) * 0.52),
                      rot=(math.degrees(a) - 90, 0, 0), material="marker_red", base=True))
for k, (dy, dz, r) in enumerate(((-0.14, 0.12, 0.05), (0.12, 0.16, 0.035), (0.02, -0.16, 0.045), (0.2, -0.06, 0.03), (-0.2, -0.1, 0.03))):
    board.append(S.cyl("pancake_dot%d" % k, r, 0.006, (PX - 0.012, PY + dy, PZ + dz), rot=(0, -90, 0), material="pancake_rim", n=10))
# ... and a chart that only knows one direction
for k, hgt in enumerate((0.5, 0.34, 0.22, 0.14)):          # seen from the room, +y is on the left: it rises to the right
    board.append(S.box("chart_bar%d" % k, (0.01, 0.16, hgt), (PX, BY - 1.4 + k * 0.26, BZ + 0.16), material="marker_blue"))
board.append(S.box("chart_axis", (0.01, 1.2, 0.02), (PX, BY - 1.02, BZ + 0.14), material="black"))
board.append(S.box("chart_arrow", (0.01, 1.25, 0.035), (PX, BY - 1.02, BZ + 0.62), rot=(-24, 0, 0), material="marker_red", base=False))
room += S.one_sided(board, toward=(0.0, BY, 1.5))             # the wall behind it can be looked through from outside

# the bench of desks: row A (people sit on the north side) and row B (south side), back to back
DESKS_X = (-4.3, -2.7, -1.1)
YA, YB = 1.25, 0.55                                      # centre lines of the two rows of desk tops
DH = 0.56                                                # height of a desk top


def desk(name, x, y, side, doc=False):
    """side = +1: the worker sits north of it; -1: south."""
    p = [S.box(name + "_top", (1.5, 0.7, 0.04), (x, y, Z + DH), material="desk", bevel=0.008),
         S.box(name + "_l0", (0.04, 0.62, DH), (x - 0.7, y, Z), material="leg"),
         S.box(name + "_l1", (0.04, 0.62, DH), (x + 0.7, y, Z), material="leg")]
    my = y - side * 0.2                                  # the monitor stands near the partition
    p.append(S.box(name + "_mstand", (0.16, 0.12, 0.012), (x, my, Z + DH + 0.04), material="black"))
    p.append(S.box(name + "_mneck", (0.03, 0.03, 0.12), (x, my, Z + DH + 0.05), material="black"))
    p.append(S.box(name + "_mon", (0.56, 0.03, 0.33), (x, my, Z + DH + 0.15), material="black"))
    p.append(S.box(name + "_scr", (0.52, 0.006, 0.29), (x, my + side * 0.018, Z + DH + 0.17), material="screen_doc" if doc else "screen"))
    p.append(S.box(name + "_kb", (0.36, 0.12, 0.015), (x, y + side * 0.12, Z + DH + 0.04), material="black"))
    return p


def chair(name, x, y, side):
    return [S.cyl(name + "_col", 0.03, 0.3, (x, y, Z), material="leg", n=8),
            S.cyl(name + "_foot", 0.2, 0.03, (x, y, Z), material="leg", n=10),
            S.box(name + "_seat", (0.42, 0.42, 0.06), (x, y, Z + 0.3), material="chair", bevel=0.02),
            S.box(name + "_back", (0.4, 0.05, 0.42), (x, y + side * 0.2, Z + 0.4), material="chair", bevel=0.02)]


def sleeper(name, x, y, side, k):
    """A colleague who never went home: sitting, slumped over the desk, head on the folded arms."""
    hood = "hoodie%d" % (k % 4)
    dy = -side                                           # towards the desk
    p = [S.sphere(name + "_body", 0.2, (x, y + dy * 0.1, Z + 0.56), hood, n=12, scale=(1.0, 1.15, 1.35), rot=(side * 28, 0, 0)),
         S.sphere(name + "_head", 0.185, (x + 0.03, y + dy * 0.42, Z + DH + 0.2), "skin", n=14, scale=(1.0, 1.0, 0.95)),
         S.sphere(name + "_hair", 0.195, (x + 0.03, y + dy * 0.39, Z + DH + 0.225), "hair", n=14, scale=(1.0, 1.0, 0.9)),
         S.box(name + "_arms", (0.62, 0.14, 0.08), (x, y + dy * 0.5, Z + DH + 0.04), material=hood, bevel=0.03),
         S.box(name + "_legs", (0.3, 0.34, 0.12), (x, y + dy * 0.14, Z + 0.3), material="leg", bevel=0.03)]
    return p


room.append(S.box("partition", (4.9, 0.04, 0.42), (-2.7, 0.9, Z + DH + 0.04), material="screen_div"))
# row A (window side): two sleepers, and at the east end Juan's desk. His chair is pushed aside (he works standing) and his way
# there from the morning meeting never crosses the intern's way to the south side of the bench.
for k, x in enumerate(DESKS_X):
    room += desk("deskA%d" % k, x, YA, +1)
    if k < 2:
        room += chair("chairA%d" % k, x, YA + 0.72, +1)
        room += sleeper("sleepA%d" % k, x, YA + 0.72, +1, k)
room += chair("chairA2", DESKS_X[2] + 1.0, YA + 0.5, +1)
for k, x in enumerate(DESKS_X[:2]):
    room += desk("deskB%d" % k, x, YB, -1)
    room += chair("chairB%d" % k, x, YB - 0.72, -1)
    room += sleeper("sleepB%d" % k, x, YB - 0.72, -1, 2 + k)
# the intern's desk (row B, east end): only the table, the computer is a prop
room += [S.box("deskB2_top", (1.5, 0.7, 0.04), (DESKS_X[2], YB, Z + DH), material="desk", bevel=0.008),
         S.box("deskB2_l0", (0.04, 0.62, DH), (DESKS_X[2] - 0.7, YB, Z), material="leg"),
         S.box("deskB2_l1", (0.04, 0.62, DH), (DESKS_X[2] + 0.7, YB, Z), material="leg"),
         S.box("deskB2_papers", (0.24, 0.32, 0.05), (DESKS_X[2] + 0.5, YB - 0.08, Z + DH + 0.04), rot=(0, 0, -8), material="paper")]

# water dispenser, printer cabinet, plants
WX, WY = 1.4, Y0 + 0.3
room += [S.box("disp_body", (0.34, 0.34, 0.9), (WX, WY, Z), material="white", bevel=0.015),
         S.cyl("disp_bottle", 0.14, 0.34, (WX, WY, Z + 0.93), material="water", n=14),
         S.cyl("disp_neck", 0.05, 0.05, (WX, WY, Z + 0.89), material="water", n=10),
         S.box("disp_tap", (0.05, 0.03, 0.04), (WX - 0.06, WY + 0.18, Z + 0.62), material="led_red"),
         S.box("disp_tap2", (0.05, 0.03, 0.04), (WX + 0.06, WY + 0.18, Z + 0.62), material="marker_blue")]
room += [S.box("cab", (1.3, 0.45, 0.6), (3.6, Y0 + 0.3, Z), material="desk", bevel=0.01),
         S.box("printer", (0.5, 0.38, 0.22), (3.4, Y0 + 0.3, Z + 0.6), material="white", bevel=0.02),
         S.box("printer_tray", (0.34, 0.2, 0.015), (3.4, Y0 + 0.55, Z + 0.68), rot=(-12, 0, 0), material="paper"),
         S.box("cab_boxes", (0.3, 0.3, 0.24), (4.0, Y0 + 0.3, Z + 0.6), material="pancake")]
for i, (x, y) in enumerate(((X0 + 0.5, Y1 - 0.5), (X1 - 0.45, Y0 + 0.45), (X0 + 0.5, 0.3))):
    room.append(S.lathe("pot%d" % i, [(0.13, 0.0), (0.18, 0.3), (0.19, 0.32), (0.0, 0.32)], (x, y, Z), material="pot", n=12))
    for j, (dx, dy, hh) in enumerate(((0.0, 0.0, 0.9), (0.1, 0.05, 0.7), (-0.09, 0.06, 0.62), (0.03, -0.1, 0.55))):
        room.append(S.sphere("leaf%d_%d" % (i, j), 0.5, (x + dx, y + dy, Z + 0.32 + hh * 0.55), "plant", n=8, scale=(0.22, 0.22, hh)))

# the city outside the windows: a mesh of its own, and nothing in the direction of the low evening sun (30 degrees
# west of north) so that at six o'clock it shines through the whole office
city = []
for i, (x, y, w, h) in enumerate(((-3.5, 30.0, 8.0, 26.0), (5.0, 23.0, 6.0, 15.0), (13.0, 27.0, 7.0, 22.0), (22.0, 31.0, 8.0, 18.0),
                                  (31.0, 25.0, 8.0, 20.0), (-33.0, 24.0, 8.0, 16.0), (-44.0, 31.0, 8.0, 22.0))):
    city.append(S.box("city%d" % i, (w, 5.0, h), (x, y, -6.0), material="city"))
    for r in range(int(h // 2.6)):
        for c in range(int(w // 1.6)):
            if (r * 5 + c * 3 + i) % 3 != 0:
                city.append(S.box("city%d_w%d_%d" % (i, r, c), (0.75, 0.06, 1.0), (x - w / 2 + 0.95 + c * 1.6, y - 2.52, -5.0 + r * 2.6), material="city_win"))
S.export_set("SM_OfficeCity", city, out, collide=False)

S.export_set("SM_Office", room, out)

# plates behind the lettering
plates = [S.box("sign_plate", (0.02, 2.1, 0.62), (X0 + 0.012, -0.72, Z + 1.34), material="plate"),
          S.box("sign_edge", (0.024, 2.16, 0.05), (X0 + 0.014, -0.72, Z + 1.96), material="led_red"),
          S.cyl("logo_pancake", 0.34, 0.03, (-1.95, Y0 + 0.03, Z + 2.0), rot=(-90, 0, 0), material="pancake", n=24),
          S.torus("logo_rim", R=0.34, r=0.03, loc=(-1.95, Y0 + 0.05, Z + 2.0), rot=(90, 0, 0), material="pancake_rim", n=24, m=6)]
S.export_set("SM_OfficeSigns", S.one_sided(plates, toward=(0, 0, 1.5)), out, collide=False)

# ----------------------------------------------------------------------------- props
# the intern's computer: the weekly report is written here
PCX = DESKS_X[2]
pc = [S.box("pc_stand", (0.16, 0.12, 0.012), (PCX, YB + 0.2, Z + DH + 0.04), material="black"),
      S.box("pc_neck", (0.03, 0.03, 0.12), (PCX, YB + 0.2, Z + DH + 0.05), material="black"),
      S.box("pc_mon", (0.56, 0.03, 0.33), (PCX, YB + 0.2, Z + DH + 0.15), material="black"),
      S.box("pc_scr", (0.52, 0.006, 0.29), (PCX, YB + 0.182, Z + DH + 0.17), material="screen_doc"),
      S.box("pc_kb", (0.36, 0.12, 0.015), (PCX, YB - 0.12, Z + DH + 0.04), material="black"),
      S.lathe("pc_mug", [(0.035, 0.0), (0.042, 0.01), (0.042, 0.09), (0.036, 0.09), (0.034, 0.015)], (PCX - 0.5, YB - 0.05, Z + DH + 0.04), material="led_green", n=12)]
S.export_prop("pc", pc, out, pivot=(PCX, YB - 0.35, Z), collide=False, prompt="写周报", radius=1.9)

# the glass door to the lift lobby (hinged on its north jamb, opens outward) and the card reader beside it
door = [S.box("door_glass", (0.03, 1.06, 1.9), (X0, -2.6, Z + 0.04), material="glass"),
        S.box("door_f0", (0.05, 1.08, 0.07), (X0, -2.6, Z), material="trim"),
        S.box("door_f1", (0.05, 1.08, 0.07), (X0, -2.6, Z + 1.9), material="trim"),
        S.box("door_f2", (0.05, 0.07, 1.97), (X0, -2.085, Z), material="trim"),
        S.box("door_f3", (0.05, 0.07, 1.97), (X0, -3.115, Z), material="trim"),
        S.box("door_bar", (0.05, 0.04, 0.5), (X0 + 0.05, -3.0, Z + 0.8), material="metal")]
S.export_prop("office_door", door, out, pivot=(X0, -2.06, Z), interact=False, open_angle=100.0, sound="Door")
reader = [S.box("reader_body", (0.06, 0.24, 0.34), (X0 + 0.035, -1.62, Z + 0.86), material="black", bevel=0.01),
          S.box("reader_screen", (0.01, 0.18, 0.09), (X0 + 0.068, -1.62, Z + 1.07), material="screen"),
          S.box("reader_led", (0.012, 0.05, 0.025), (X0 + 0.068, -1.62, Z + 1.03), material="led_red")]
for r in range(3):
    for c in range(3):
        reader.append(S.box("reader_key%d%d" % (r, c), (0.01, 0.035, 0.03), (X0 + 0.068, -1.675 + c * 0.055, Z + 0.89 + r * 0.045), material="metal"))
S.export_prop("reader", reader, out, pivot=(X0 + 0.04, -1.62, Z), collide=False, prompt="打卡下班", radius=1.9)

# ----------------------------------------------------------------------------- lettering (Text 3D in Unreal)
S.text3d("slogan", "今天睡地板　明天当老板", (X1 - 0.03, BY, Z + 2.52), size=0.27, face=(0.0, BY), color=(0.82, 0.10, 0.08), font="title", depth=0.012, glow=0.2)
S.text3d("wb_future", "未来", (X1 - 0.07, BY - 0.25, BZ + 0.98), size=0.36, face=(0.0, BY - 0.25), color=(0.82, 0.12, 0.10), font="fun", depth=0.004, glow=0.1)
S.text3d("sign_time", "下班时间 18:00", (X0 + 0.03, -0.72, Z + 1.7), size=0.2, face=(0.0, -0.72), color=(0.10, 0.12, 0.16), font="display", depth=0.006, glow=0.1)
S.text3d("sign_note", "（仅供参考）", (X0 + 0.03, -0.72, Z + 1.47), size=0.12, face=(0.0, -0.72), color=(0.45, 0.47, 0.50), font="body", depth=0.004, glow=0.1)
S.text3d("exit_sign", "出口", (X0 + 0.03, -2.6, Z + 2.25), size=0.2, face=(0.0, -2.6), color=(0.2, 0.95, 0.45), font="display", depth=0.01, glow=0.8)
S.text3d("logo", "中正科技", (-0.3, Y0 + 0.03, Z + 2.0), size=0.5, face=(-0.3, 0.0), color=(0.93, 0.52, 0.12), font="display", depth=0.03, glow=0.25)
S.text3d("logo_sub", "用画饼改变世界", (-0.6, Y0 + 0.03, Z + 1.48), size=0.17, face=(-0.6, 0.0), color=(0.35, 0.37, 0.42), font="display", depth=0.006, glow=0.1)
S.text3d("zzz", "Zzz", (DESKS_X[1] + 0.25, YA + 0.5, Z + 1.35), size=0.2, face=(0.2, 3.9), color=(0.55, 0.75, 1.0), font="fun", depth=0.01, glow=0.5)

# ----------------------------------------------------------------------------- lights, markers
for i, x in enumerate((-4.2, 0.0, 4.2)):
    S.light("office_light%d" % i, (x, 0.0, Z + H - 0.4), color=(1.0, 0.97, 0.92), intensity=10.0, radius=8.5, shadows=(i == 1))

S.marker("m_in", (X0 + 1.2, -2.6), face=(0.0, -2.6))                         # just came in
S.marker("m_boss", (X1 - 1.2, -0.9, 0.15), face=(0.0, -0.9))                 # on the stage, beside the whiteboard
S.marker("m_listen", (2.0, -1.6), face=(X1 - 1.2, -0.9))                     # the morning meeting
S.marker("m_juan", (2.0, 1.3), face=(X1 - 1.2, -0.9))
S.marker("m_seat", (PCX, YB - 1.05), face=(PCX, YB))                         # at the intern's desk
S.marker("m_juan_desk", (DESKS_X[2], YA + 1.15), face=(DESKS_X[2], YA))
# the boss comes over. South-east of the intern, so that no camera on the line between the two ends up under a desk
S.marker("m_boss_desk", (PCX + 2.4, YB - 2.6), face=(PCX, YB - 1.05))
S.marker("m_exit", (X0 + 1.15, -1.75), face=(X0, -1.62))                     # at the card reader
S.marker("m_exit_juan", (X0 + 4.0, -2.2), face=(X0 + 1.15, -1.75))
S.marker("cam_office", (-8.6, -7.6, 4.7), face=(1.5, 0.9, 0.7), kind="camera", fov=60)
S.marker("cam_board", (0.9, 0.5, 1.45), face=(X1, 0.45, 1.5), kind="camera", fov=52)
S.marker("cam_gold", (0.6, -4.2, 1.1), face=(-3.4, 2.6, 1.0), kind="camera", fov=62)                # into the evening sun
S.marker("cam_exit", (-0.5, 0.2, 1.6), face=(-6.0, -2.2, 0.8), kind="camera", fov=64)
S.marker("cam_nod", (6.1, 1.6, 1.25), face=(2.0, -0.15, 0.8), kind="camera", fov=60)                  # the audience, seen from beside the boss (he stays out of frame)
S.marker("cam_sign", (-4.2, -0.9, 1.35), face=(X0, -0.9, 1.5), kind="camera", fov=50)
S.marker("cam_sleep", (0.2, 3.9, 1.55), face=(-2.9, 1.75, 0.8), kind="camera", fov=50)                # from the window side: the row of sleepers

S.save_layout(out, "office", name="中正科技", ground={"color": [0.30, 0.31, 0.33], "color2": [0.36, 0.37, 0.39]}, backdrop="none",
              mood="day_clear", bounds=[X0 - 0.1, Y0 - 0.1, X1 + 0.1, Y1 + 0.1], figure=1.3)
S.preview(os.path.join(out, "preview_1.png"), cam=(-8.6, -7.6, 4.7), target=(1.5, 0.9, 0.7), lens=22)
S.preview(os.path.join(out, "preview_2.png"), cam=(9.0, -9.0, 8.0), target=(0, 0, 0.8), lens=30)
S.preview(os.path.join(out, "preview_top.png"), cam=(0, -0.2, 17), target=(0, 0, 0), lens=30)
