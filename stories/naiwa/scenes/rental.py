"""《奶蛙下班记》场景一：出租屋 —— 清晨六点半，闹钟响了。

一间小小的单间：靠西墙一张单人床，床头柜上是闹钟；南墙一张书桌，桌上放着手机和笔记本电脑；
东南角一台小冰箱，上面放着温奶器；东墙是房门，北墙一扇窗，早晨的太阳从这里照进来。
米制，x 向东，y 向北。主角奶蛙只有 1.1 m 高，家具按 0.8 的比例做。
"""
import math
import os

import sibl as S

out = S.args()
S.reset()

# ----------------------------------------------------------------------------- materials
S.mat("wall", (0.86, 0.80, 0.68), rough=0.95, noise=0.12)
S.mat("floor", (0.56, 0.40, 0.25), rough=0.6, noise=0.25)
S.mat("ceiling", (0.90, 0.88, 0.82), rough=0.95, noise=0.05)
S.mat("trim", (0.93, 0.92, 0.88), rough=0.6, noise=0.05)
S.mat("wood", (0.62, 0.43, 0.24), rough=0.6, noise=0.2)
S.mat("wood_dark", (0.30, 0.19, 0.11), rough=0.55, noise=0.15)
S.mat("white", (0.93, 0.93, 0.90), rough=0.45, noise=0.04)
S.mat("sheet", (0.92, 0.90, 0.84), rough=0.95, noise=0.1)
S.mat("quilt", (0.45, 0.72, 0.52), rough=0.95, noise=0.15)
S.mat("pillow", (0.98, 0.93, 0.80), rough=0.95, noise=0.08)
S.mat("rug", (0.93, 0.62, 0.36), rough=0.98, noise=0.3)
S.mat("metal", (0.55, 0.57, 0.60), rough=0.35, metal=1.0, noise=0.06)
S.mat("black", (0.05, 0.05, 0.06), rough=0.4, noise=0.03)
S.mat("screen", (0.10, 0.16, 0.26), rough=0.2, emit=(0.35, 0.6, 1.0), emit_strength=1.6, noise=0.0)
S.mat("red", (0.85, 0.16, 0.14), rough=0.45, noise=0.05)
S.mat("yellow", (0.98, 0.78, 0.22), rough=0.5, noise=0.05)
S.mat("curtain", (0.55, 0.74, 0.86), rough=0.95, noise=0.15)
S.mat("plant", (0.22, 0.50, 0.24), rough=0.85, noise=0.25)
S.mat("pot", (0.80, 0.46, 0.30), rough=0.8, noise=0.15)
S.mat("lamp", (1.0, 0.95, 0.85), rough=0.6, emit=(1.0, 0.86, 0.62), emit_strength=4.0, noise=0.0)
S.mat("city", (0.55, 0.60, 0.68), rough=0.9, emit=(0.55, 0.60, 0.70), emit_strength=0.3, noise=0.15)     # their shaded side faces the room
S.mat("city_win", (0.95, 0.85, 0.55), rough=0.5, emit=(1.0, 0.82, 0.45), emit_strength=1.2, noise=0.0)
S.mat("paper", (0.97, 0.95, 0.88), rough=0.9, noise=0.04)
S.mat("bubble_w", (0.95, 0.95, 0.95), rough=0.4, emit=(1.0, 1.0, 1.0), emit_strength=1.6, noise=0.0)
S.mat("bubble_g", (0.45, 0.85, 0.45), rough=0.4, emit=(0.4, 1.0, 0.45), emit_strength=1.6, noise=0.0)
S.mat("bubble_bar", (0.2, 0.3, 0.45), rough=0.4, emit=(0.3, 0.5, 0.9), emit_strength=1.0, noise=0.0)
S.mat("milk", (0.99, 0.99, 0.96), rough=0.3, noise=0.0)
S.mat("warm_off", (0.95, 0.55, 0.25), rough=0.4, emit=(1.0, 0.45, 0.15), emit_strength=0.6, noise=0.0)

Z = 0.03
W, D, H = 5.0, 4.2, 2.7

# ----------------------------------------------------------------------------- the room
room = S.room("room", (W, D, H), (0, 0, Z), wall="wall", floor="floor", ceiling="ceiling", trim="trim",
              openings=[("N", 1.6, 1.8, 0.85, 1.95),       # window: x -0.9 .. 0.9
                        ("E", 0.5, 0.95, 0.0, 1.95)])      # door: y 0.65 .. 1.6
frame = [S.box("win_bar_v", (0.035, 0.04, 1.1), (0.0, 2.1, Z + 0.85), material="trim"),
         S.box("win_bar_h", (1.8, 0.04, 0.035), (0.0, 2.1, Z + 1.42), material="trim"),
         S.box("curtain_l", (0.34, 0.07, 1.4), (-1.12, 2.03, Z + 0.72), material="curtain"),
         S.box("curtain_r", (0.34, 0.07, 1.4), (1.12, 2.03, Z + 0.72), material="curtain"),
         S.cyl("curtain_rod", 0.016, 2.8, (-1.4, 2.03, Z + 2.14), rot=(0, 90, 0), material="metal", n=8),
         S.box("skirt_s", (W, 0.03, 0.1), (0, -2.085, Z), material="trim"),
         S.box("skirt_w", (0.03, D, 0.1), (-2.485, 0, Z), material="trim")]
room += S.shell(frame)

# rug, ceiling lamp
room.append(S.cyl("rug", 1.05, 0.012, (0.15, -0.1, Z), material="rug", n=24))
room.append(S.cyl("lamp_shade", 0.24, 0.1, (0, 0, Z + H - 0.12), material="lamp", n=16, r2=0.16))

# the bed along the west wall (head to the south)
room.append(S.box("bed_frame", (1.0, 1.95, 0.26), (-1.95, -0.85, Z), material="wood", bevel=0.015))
room.append(S.box("bed_mat", (0.94, 1.88, 0.12), (-1.95, -0.85, Z + 0.26), material="sheet", bevel=0.03))
room.append(S.box("bed_quilt", (0.98, 1.15, 0.1), (-1.95, -0.5, Z + 0.36), rot=(0, 0, 4), material="quilt", bevel=0.04))
room.append(S.box("bed_pillow", (0.6, 0.34, 0.11), (-1.95, -1.55, Z + 0.38), material="pillow", bevel=0.04))
room.append(S.box("bed_head", (1.0, 0.06, 0.62), (-1.95, -1.83, Z + 0.2), material="wood_dark"))

# bedside cabinet (the alarm clock stands on it)
CX, CY = -2.12, 0.55
room.append(S.box("cab", (0.5, 0.5, 0.46), (CX, CY, Z), material="wood", bevel=0.012))
room.append(S.box("cab_drawer", (0.02, 0.4, 0.16), (CX + 0.25, CY, Z + 0.24), material="wood_dark"))
room.append(S.sphere("cab_knob", 0.02, (CX + 0.27, CY, Z + 0.32), "metal", n=8))

# wardrobe in the north-west corner
room.append(S.box("wardrobe", (0.95, 0.5, 1.75), (-1.95, 1.82, Z), material="white", bevel=0.01))
room.append(S.box("wardrobe_gap", (0.012, 0.02, 1.6), (-1.95, 1.565, Z + 0.07), material="wood_dark"))
for sx in (-1, 1):
    room.append(S.box("wardrobe_h%d" % sx, (0.02, 0.03, 0.2), (-1.95 + sx * 0.07, 1.555, Z + 0.85), material="metal"))

# desk on the south wall with a laptop, a mug, a stack of paper; a stool
DX, DY = 0.55, -1.76
room.append(S.box("desk_top", (1.3, 0.6, 0.04), (DX, DY, Z + 0.54), material="wood", bevel=0.01))
for i, (dx, dy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
    room.append(S.box("desk_leg%d" % i, (0.05, 0.05, 0.54), (DX + dx * 0.6, DY + dy * 0.25, Z), material="white"))
T = Z + 0.58
room.append(S.box("laptop_base", (0.36, 0.25, 0.016), (DX - 0.2, DY + 0.02, T), material="metal"))
room.append(S.box("laptop_lid", (0.36, 0.016, 0.24), (DX - 0.2, DY - 0.115, T + 0.01), rot=(-14, 0, 0), material="metal"))
room.append(S.box("laptop_screen", (0.32, 0.006, 0.2), (DX - 0.2, DY - 0.1, T + 0.03), rot=(-14, 0, 0), material="screen"))
room.append(S.lathe("mug", [(0.035, 0.0), (0.042, 0.01), (0.042, 0.09), (0.036, 0.09), (0.034, 0.015)], (DX + 0.48, DY - 0.1, T), material="yellow", n=12))
room.append(S.box("papers", (0.22, 0.3, 0.035), (DX + 0.45, DY + 0.12, T), rot=(0, 0, 9), material="paper"))
room.append(S.cyl("stool", 0.19, 0.34, (DX - 0.95, DY + 0.3, Z), material="wood_dark", n=14, r2=0.16))

# a potted plant by the window, a calendar sheet on the wall
room.append(S.lathe("pot", [(0.11, 0.0), (0.16, 0.22), (0.17, 0.24), (0.0, 0.24)], (1.9, 1.7, Z), material="pot", n=12))
for i, (dx, dy, hh) in enumerate(((0.0, 0.0, 0.62), (0.09, 0.04, 0.5), (-0.08, 0.05, 0.46), (0.02, -0.09, 0.42))):
    room.append(S.sphere("leaf%d" % i, 0.5, (1.9 + dx, 1.7 + dy, Z + 0.24 + hh * 0.55), "plant", n=8, scale=(0.2, 0.2, hh)))

# the city outside the window: a mesh of its own. The morning sun stands 30 degrees west of north and only 12 degrees
# high, so nothing may stand in that direction or the room would lie in shadow
city = []
for i, (x, y, w, h) in enumerate(((-1.5, 31.0, 6.0, 24.0), (5.5, 24.0, 7.0, 19.0), (13.5, 21.0, 6.0, 13.0), (21.5, 27.0, 7.0, 16.0),
                                  (-31.0, 23.0, 8.0, 15.0), (-41.0, 30.0, 8.0, 20.0))):
    city.append(S.box("city%d" % i, (w, 5.0, h), (x, y, -1.0), material="city"))
    for r in range(int(h // 2.4)):
        for c in range(int(w // 1.5)):
            if (r * 7 + c * 3 + i) % 3 != 0:
                city.append(S.box("city%d_w%d_%d" % (i, r, c), (0.7, 0.06, 1.0), (x - w / 2 + 0.9 + c * 1.5, y - 2.52, 0.6 + r * 2.4), material="city_win"))
S.export_set("SM_RentalCity", city, out, collide=False)

# the mini fridge in the south-east corner (the bottle warmer stands on it)
FX, FY = 2.08, -1.62
room += [S.box("fridge_body", (0.62, 0.6, 1.05), (FX, FY, Z), material="white", bevel=0.02),
         S.box("fridge_gap", (0.02, 0.58, 0.012), (FX - 0.31, FY, Z + 0.68), material="black"),
         S.box("fridge_h1", (0.03, 0.03, 0.22), (FX - 0.33, FY - 0.2, Z + 0.3), material="metal"),
         S.box("fridge_h2", (0.03, 0.03, 0.14), (FX - 0.33, FY - 0.2, Z + 0.78), material="metal"),
         S.box("fridge_note", (0.008, 0.16, 0.16), (FX - 0.315, FY + 0.12, Z + 0.38), rot=(6, 0, 0), material="yellow")]

S.export_set("SM_Rental", room, out)

# ----------------------------------------------------------------------------- props
# the alarm clock: red, two bells, it is ringing
AX, AY, AZ = CX + 0.02, CY, Z + 0.46
alarm = [S.cyl("alarm_body", 0.085, 0.05, (AX + 0.025, AY, AZ + 0.105), rot=(0, 90, 0), material="red", n=18),
         S.cyl("alarm_face", 0.07, 0.008, (AX + 0.076, AY, AZ + 0.105), rot=(0, 90, 0), material="paper", n=18),
         S.box("alarm_hand1", (0.006, 0.008, 0.05), (AX + 0.086, AY, AZ + 0.105), material="black"),
         S.box("alarm_hand2", (0.006, 0.04, 0.008), (AX + 0.086, AY + 0.018, AZ + 0.105), material="black")]
for sy in (-1, 1):
    alarm.append(S.sphere("alarm_bell%d" % sy, 0.036, (AX + 0.05, AY + sy * 0.055, AZ + 0.2), "yellow", n=10, scale=(1, 1, 0.7)))
    alarm.append(S.cyl("alarm_foot%d" % sy, 0.008, 0.035, (AX + 0.05, AY + sy * 0.05, AZ), material="metal", n=6))
S.export_prop("alarm", alarm, out, pivot=(AX + 0.05, AY, AZ), yaw=0.0, collide=False, prompt="关闹钟", radius=1.9)

# the bottle warmer on the mini fridge: tonight's milk goes in, timer set to half past six
warmer = [S.cyl("warmer_base", 0.1, 0.11, (FX, FY, Z + 1.05), material="white", n=16, r2=0.115),
          S.cyl("warmer_ring", 0.118, 0.018, (FX, FY, Z + 1.16), material="warm_off", n=16),
          S.box("warmer_dial", (0.012, 0.05, 0.035), (FX - 0.106, FY, Z + 1.09), material="black"),
          S.lathe("milk_bottle", [(0.045, 0.0), (0.05, 0.01), (0.05, 0.13), (0.03, 0.17), (0.03, 0.2), (0.036, 0.2), (0.036, 0.215), (0.0, 0.215)],
                  (FX, FY, Z + 1.13), material="milk", n=12),
          S.cyl("milk_cap", 0.034, 0.022, (FX, FY, Z + 1.342), material="red", n=12)]
S.export_prop("warmer", warmer, out, pivot=(FX - 0.31, FY, Z), collide=False, prompt="热奶", radius=1.9,
              light=(1.0, 0.5, 0.2, 1.2, 1.6, False), light_z=1.2)

# the phone stands in a dock on the desk, screen towards the room: the work group is buzzing
PHX, PHY, TILT = DX + 0.2, DY - 0.02, 15.0
SN, CS = math.sin(math.radians(TILT)), math.cos(math.radians(TILT))


def on_screen(name, dx, u, size, material, lift=0.009):
    """A flat piece on the phone's screen: dx to the right (seen from the room), u up along the screen."""
    return S.box(name, (size[0], 0.003, size[1]), (PHX - dx, PHY + lift - u * SN, T + 0.03 + u * CS), rot=(TILT, 0, 0), material=material)


phone = [S.box("phone_dock", (0.11, 0.08, 0.03), (PHX, PHY - 0.01, T), material="white", bevel=0.006),
         S.box("phone_body", (0.085, 0.012, 0.17), (PHX, PHY, T + 0.025), rot=(TILT, 0, 0), material="black"),
         on_screen("phone_screen", 0.0, 0.004, (0.075, 0.155), "screen", lift=0.007),
         on_screen("phone_bar", 0.0, 0.14, (0.075, 0.018), "bubble_bar"),
         on_screen("phone_b1", -0.012, 0.1, (0.046, 0.026), "bubble_w"),
         on_screen("phone_b2", -0.006, 0.064, (0.058, 0.026), "bubble_w"),
         on_screen("phone_b3", 0.016, 0.028, (0.036, 0.022), "bubble_g")]
S.export_prop("phone", phone, out, pivot=(PHX, PHY, T), collide=False, prompt="看手机", radius=1.9)

# the door (hinged on its north jamb, opens outward)
door = [S.box("door_leaf", (0.05, 0.93, 1.92), (2.5, 1.125, Z), material="white", bevel=0.008),
        S.box("door_panel", (0.06, 0.6, 0.7), (2.5, 1.125, Z + 1.0), material="trim"),
        S.sphere("door_knob", 0.035, (2.455, 0.76, Z + 0.95), "metal", n=10)]
S.export_prop("door", door, out, pivot=(2.5, 1.59, Z), prompt="出门", open_angle=-105.0, sound="Door", radius=1.8)

# lettering: a slogan the tenant wrote for itself, the day on the calendar
S.text3d("poster", "今日宜准点下班", (DX, -2.07, Z + 1.55), size=0.17, face=(DX, 0.0), color=(0.85, 0.22, 0.18), font="fun", depth=0.006, glow=0.12)
S.text3d("calendar", "周一", (2.47, -0.45, Z + 1.5), size=0.24, face=(0.0, -0.45), color=(0.15, 0.2, 0.3), font="fun", depth=0.006, glow=0.1)
note = [S.box("poster_paper", (1.45, 0.012, 0.34), (DX, -2.088, Z + 1.38), material="paper"),
        S.box("calendar_paper", (0.012, 0.62, 0.5), (2.488, -0.45, Z + 1.25), material="paper"),
        S.box("calendar_top", (0.016, 0.62, 0.09), (2.486, -0.45, Z + 1.68), material="red")]
S.export_set("SM_RentalNotes", S.one_sided(note, toward=(0, 0, 1.4)), out, collide=False)

# ----------------------------------------------------------------------------- lights, markers
S.light("ceiling_lamp", (0, 0, Z + H - 0.3), color=(1.0, 0.9, 0.74), intensity=9.0, radius=7.0, shadows=True)

S.marker("m_bed", (-1.05, -0.2), face=(0.6, 0.0), kind="spawn")          # just got up, facing the room: the title screen and the first line show the face
S.marker("m_mid", (0.3, 0.2), face=(0.3, -2.0))
S.marker("m_door", (1.75, 1.12), face=(2.5, 1.12))
S.marker("m_desk", (1.18, -1.05), face=(PHX, PHY))                      # reading the phone (standing beside the camera's line, not in it)
S.marker("m_warmer", (1.42, -1.0), face=(FX, FY))                       # at the bottle warmer
S.marker("cam_room", (2.3, -1.9, 2.35), face=(-1.2, 0.5, 0.55), kind="camera", fov=80)
S.marker("cam_menu", (2.3, -1.9, 1.75), face=(-0.43, 1.02, 0.75), kind="camera", fov=74)       # title screen: the frog on the left third, the menu in the middle
S.marker("cam_alarm", (-1.25, 1.15, 0.75), face=(-2.1, 0.55, 0.58), kind="camera", fov=40)
S.marker("cam_door", (-0.6, -0.4, 1.2), face=(2.5, 1.12, 0.85), kind="camera", fov=55)
S.marker("cam_phone", (0.60, -1.0, 0.98), face=(PHX, PHY, T + 0.13), kind="camera", fov=46)         # an insert: what the reader sees, the screen square on
S.marker("cam_warmer", (3.3, -0.9, 1.5), face=(1.7, -1.35, 1.05), kind="camera", fov=46)      # from outside the room: the walls only have an inside

S.save_layout(out, "rental", name="出租屋", ground={"color": [0.30, 0.31, 0.33], "color2": [0.36, 0.37, 0.39]}, backdrop="none",
              mood="golden_hour", bounds=[-2.6, -2.2, 2.6, 2.2], figure=1.1)
S.preview(os.path.join(out, "preview_1.png"), cam=(2.3, -1.9, 2.4), target=(-0.8, 0.3, 0.5), lens=18)
S.preview(os.path.join(out, "preview_2.png"), cam=(6.5, -6.0, 6.0), target=(0, 0, 0.8), lens=35)
S.preview(os.path.join(out, "preview_top.png"), cam=(0, -0.2, 10), target=(0, 0, 0), lens=30)
