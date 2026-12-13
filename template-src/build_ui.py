"""Step 4: UI — Widget Blueprints only (layout from specs, logic in Graph DSL)."""
import os
from tb import TB, HERE

UI = "/Game/SI/UI"
HUD = UI + "/WBP_SI_HUD"
CHOICE = UI + "/WBP_SI_ChoiceButton"
BODY = UI + "/Fonts/F_SI_Body"
TITLE = UI + "/Fonts/F_SI_Title"
DISPLAY = UI + "/Fonts/F_SI_Display"
FUN = UI + "/Fonts/F_SI_Fun"

PANEL = (0.02, 0.025, 0.045, 0.82)
GOLD = (0.86, 0.72, 0.44, 0.95)
TEXT = (0.96, 0.94, 0.88, 1.0)
DIM = (0.78, 0.76, 0.70, 0.9)
ACCENT = (1.0, 0.82, 0.45, 1.0)
DARK = (0.05, 0.04, 0.03, 1.0)


def text(name, s="", size=24, color=TEXT, var=True, font=BODY, **kw):
    d = {"class": "TextBlock", "name": name, "text": s, "var": var, "color": color,
         "font": {"size": size, "font_asset": font, **kw.pop("font_extra", {})}}
    d.update(kw)
    return d


SOLID = (0.03, 0.035, 0.06, 0.96)
BTN = {"normal": {"color": PANEL, "radius": 12, "outline": GOLD, "outline_width": 1.5},
       "hovered": {"color": (0.30, 0.22, 0.10, 0.95), "radius": 12, "outline": ACCENT, "outline_width": 2.5},
       "pressed": {"color": (0.45, 0.33, 0.14, 1.0), "radius": 12, "outline": ACCENT, "outline_width": 2.5}}


def button(name, label, size=24, pad=(34, 10, 34, 10), label_var=False, **kw):
    d = {"class": "Button", "name": name, "var": True, "button": dict(BTN, padding=pad),
         "children": [text(name + "Text", label, size, TEXT, var=label_var)]}
    d.update(kw)
    return d


def dialog(children, min_w=560, max_w=980):
    """Dimmed screen + centred panel: the frame of every modal template widget (puzzles ...)."""
    return {"class": "CanvasPanel", "name": "Root", "children": [
        {"class": "Image", "name": "Dim", "brush": {"color": (0, 0, 0, 0.6), "radius": 0}, "slot": {"anchors": (0, 0, 1, 1), "offsets": (0, 0, 0, 0), "z": 0}},
        {"class": "Border", "name": "Panel", "brush": {"color": SOLID, "radius": 18, "outline": GOLD, "outline_width": 2.0}, "padding": (56, 36, 56, 40),
         "slot": {"anchors": (0.5, 0.5, 0.5, 0.5), "pos": (0, 0), "align": (0.5, 0.5), "auto": True, "z": 1},
         "children": [{"class": "SizeBox", "name": "Size", "size_box": {"min_w": min_w, "max_w": max_w},
                       "children": [{"class": "VerticalBox", "name": "Col", "children": children}]}]},
    ]}


def menu_button(i, label):
    return {"class": "SizeBox", "name": "Btn%dBox" % i, "var": True, "size_box": {"min_w": 400}, "slot": {"h": "center", "pad": (0, 14, 0, 0)},
            "children": [button("Btn%d" % i, label, 28, (34, 12, 34, 12), label_var=True)]}


MENU = UI + "/WBP_SI_Menu"
MENU_TREE = {"class": "CanvasPanel", "name": "Root", "children": [
    {"class": "Image", "name": "Dim", "var": True, "brush": {"color": (0, 0, 0, 1), "radius": 0}, "opacity": 0.4,
     "slot": {"anchors": (0, 0, 1, 1), "offsets": (0, 0, 0, 0), "z": 0}},
    {"class": "VerticalBox", "name": "Box", "slot": {"anchors": (0.5, 0.5, 0.5, 0.5), "pos": (0, -24), "align": (0.5, 0.5), "auto": True, "z": 1}, "children": [
        text("TitleText", "故事标题", 118, TEXT, font=TITLE, justify="center", shadow=(0, 4, 0.85), slot={"h": "center"}),
        # the same title in the other title fonts: a story picks one (Director.TitleFont -> SetTitleFont)
        text("TitleTextB", "故事标题", 108, TEXT, font=DISPLAY, justify="center", shadow=(0, 4, 0.85), slot={"h": "center"}, visibility="COLLAPSED"),
        text("TitleTextC", "故事标题", 108, TEXT, font=FUN, justify="center", shadow=(0, 4, 0.85), slot={"h": "center"}, visibility="COLLAPSED"),
        text("SubtitleText", "副标题", 28, ACCENT, justify="center", shadow=(0, 2, 0.8), slot={"h": "center", "pad": (0, 14, 0, 0)},
             font_extra={"letter_spacing": 300}),
        {"class": "SizeBox", "name": "BodySize", "size_box": {"max_w": 1040}, "slot": {"h": "center", "pad": (0, 26, 0, 22)},
         "children": [text("BodyText", "", 22, DIM, justify="center", wrap=True, shadow=(0, 2, 0.8))]},
        menu_button(0, "开始游戏"), menu_button(1, "自动演示"), menu_button(2, "退出游戏"),
    ]},
    text("FooterText", "WASD 移动   鼠标 转动视角   E 交互   空格 / 左键 继续对话   Shift 奔跑   Esc 暂停", 18, DIM, justify="center", shadow=(0, 2, 0.8),
         slot={"anchors": (0.5, 1, 0.5, 1), "pos": (0, -34), "align": (0.5, 1), "auto": True, "z": 1}),
]}

HUD_TREE = {"class": "CanvasPanel", "name": "Root", "children": [
    {"class": "Image", "name": "LetterTop", "var": True, "brush": {"color": (0, 0, 0, 1), "radius": 0},
     "visibility": "HIT_TEST_INVISIBLE", "slot": {"anchors": (0, 0, 1, 0), "offsets": (0, 0, 0, 130), "z": 5}},
    {"class": "Image", "name": "LetterBottom", "var": True, "brush": {"color": (0, 0, 0, 1), "radius": 0},
     "visibility": "HIT_TEST_INVISIBLE", "slot": {"anchors": (0, 1, 1, 1), "offsets": (0, 0, 0, 130), "align": (0, 1), "z": 5}},

    {"class": "Border", "name": "ObjectivePanel", "var": True, "brush": {"color": PANEL, "radius": 10, "outline": GOLD, "outline_width": 1.5},
     "padding": (18, 10, 22, 10), "slot": {"anchors": (0, 0, 0, 0), "pos": (44, 44), "auto": True, "z": 10},
     "children": [{"class": "HorizontalBox", "name": "ObjectiveRow", "children": [
         text("ObjectiveIcon", "◆", 20, ACCENT, var=False, slot={"pad": (0, 0, 12, 0), "v": "center"}),
         text("ObjectiveText", "任务目标", 24, TEXT, slot={"v": "center"}),
     ]}]},

    text("DemoText", "自动演示中 · 按 Esc 返回标题", 20, ACCENT, shadow=(0, 2, 0.85),
         slot={"anchors": (1, 0, 1, 0), "pos": (-44, 150), "align": (1, 0), "auto": True, "z": 11}),

    {"class": "Border", "name": "ToastPanel", "var": True, "brush": {"color": PANEL, "radius": 22, "outline": GOLD, "outline_width": 1.5},
     "padding": (30, 10, 30, 10), "slot": {"anchors": (0.5, 0, 0.5, 0), "pos": (0, 150), "align": (0.5, 0), "auto": True, "z": 12},
     "children": [text("ToastText", "获得物品", 24, ACCENT)]},

    {"class": "Border", "name": "PromptPanel", "var": True, "brush": {"color": PANEL, "radius": 24, "outline": GOLD, "outline_width": 1.5},
     "padding": (14, 8, 26, 8), "slot": {"anchors": (0.5, 1, 0.5, 1), "pos": (0, -330), "align": (0.5, 1), "auto": True, "z": 12},
     "children": [{"class": "HorizontalBox", "name": "PromptRow", "children": [
         {"class": "Border", "name": "PromptKey", "brush": {"color": ACCENT, "radius": 16}, "padding": (14, 2, 14, 2), "slot": {"pad": (0, 0, 14, 0), "v": "center"},
          "children": [text("PromptKeyText", "E", 22, DARK, var=False)]},
         text("PromptText", "查看", 24, TEXT, slot={"v": "center"}),
     ]}]},

    {"class": "VerticalBox", "name": "Waypoint", "var": True, "visibility": "HIT_TEST_INVISIBLE",
     "slot": {"anchors": (0, 0, 0, 0), "pos": (0, 0), "align": (0.5, 1), "auto": True, "z": 8},
     "children": [
         text("WaypointIcon", "◆", 30, ACCENT, var=False, justify="center", shadow=(0, 2, 0.8), slot={"h": "center"}),
         text("WaypointText", "12 米", 18, TEXT, justify="center", shadow=(0, 2, 0.8), slot={"h": "center"}),
     ]},

    {"class": "Border", "name": "NarrationPanel", "var": True, "brush": {"color": (0, 0, 0, 0.38), "radius": 18}, "padding": (40, 22, 40, 22),
     "slot": {"anchors": (0.5, 1, 0.5, 1), "pos": (0, -70), "size": (1400, 190), "align": (0.5, 1), "z": 20},
     "children": [text("NarrationText", "旁白文本", 32, TEXT, wrap=True, justify="center", shadow=(0, 2, 0.85), slot={"h": "fill", "v": "center"})]},

    {"class": "Border", "name": "DialoguePanel", "var": True, "brush": {"color": PANEL, "radius": 16, "outline": GOLD, "outline_width": 2.0},
     "padding": (40, 34, 40, 16), "slot": {"anchors": (0.5, 1, 0.5, 1), "pos": (0, -48), "size": (1320, 214), "align": (0.5, 1), "z": 20},
     "children": [{"class": "VerticalBox", "name": "DialogueBox", "children": [
         text("LineText", "对话文本", 28, TEXT, wrap=True, slot={"fill": 1.0}),
         text("HintText", "▼  空格 / 点击继续", 16, DIM, justify="right", slot={"h": "right"}),
     ]}]},

    {"class": "Border", "name": "SpeakerPanel", "var": True, "brush": {"color": (0.16, 0.11, 0.05, 0.96), "radius": 10, "outline": GOLD, "outline_width": 2.0},
     "padding": (26, 6, 26, 6), "slot": {"anchors": (0.5, 1, 0.5, 1), "pos": (-620, -246), "align": (0, 1), "auto": True, "z": 21},
     "children": [text("SpeakerText", "说话人", 26, ACCENT)]},

    {"class": "Border", "name": "ChoicePanel", "var": True, "brush": {"color": (0, 0, 0, 0.0), "radius": 0}, "padding": (0, 0, 0, 0),
     "slot": {"anchors": (0.5, 0.5, 0.5, 0.5), "pos": (0, -60), "align": (0.5, 0.5), "auto": True, "z": 30},
     "children": [{"class": "VerticalBox", "name": "ChoiceBox", "var": True}]},

    {"class": "Image", "name": "FadeImage", "var": True, "brush": {"color": (0, 0, 0, 1), "radius": 0}, "visibility": "HIT_TEST_INVISIBLE",
     "opacity": 0.0, "slot": {"anchors": (0, 0, 1, 1), "offsets": (0, 0, 0, 0), "z": 50}},

    {"class": "VerticalBox", "name": "TitlePanel", "var": True, "visibility": "HIT_TEST_INVISIBLE",
     "slot": {"anchors": (0.5, 0.42, 0.5, 0.42), "pos": (0, 0), "align": (0.5, 0.5), "auto": True, "z": 60},
     "children": [
         text("TitleText", "故事标题", 104, TEXT, font=TITLE, justify="center", shadow=(0, 4, 0.8), slot={"h": "center"}),
         text("TitleTextB", "故事标题", 96, TEXT, font=DISPLAY, justify="center", shadow=(0, 4, 0.8), slot={"h": "center"}, visibility="COLLAPSED"),
         text("TitleTextC", "故事标题", 96, TEXT, font=FUN, justify="center", shadow=(0, 4, 0.8), slot={"h": "center"}, visibility="COLLAPSED"),
         text("SubtitleText", "副标题", 30, ACCENT, justify="center", shadow=(0, 2, 0.8), slot={"h": "center", "pad": (0, 18, 0, 0)},
              font_extra={"letter_spacing": 300}),
     ]},
]}

CHOICE_TREE = {"class": "SizeBox", "name": "Box", "size_box": {"min_w": 640}, "children": [
    {"class": "Button", "name": "Btn", "var": True, "button": {
        "normal": {"color": PANEL, "radius": 12, "outline": GOLD, "outline_width": 1.5},
        "hovered": {"color": (0.30, 0.22, 0.10, 0.95), "radius": 12, "outline": ACCENT, "outline_width": 2.5},
        "pressed": {"color": (0.45, 0.33, 0.14, 1.0), "radius": 12, "outline": ACCENT, "outline_width": 2.5},
        "padding": (30, 14, 30, 14)},
     "children": [text("Label", "1.  选项", 26, TEXT)]},
]}


def build(t):
    r = t.py("E.j(E.build_widget(%r, 'WBP_SI_ChoiceButton', %r, default_font=%r))" % (UI, CHOICE_TREE, BODY))
    t.log(r)
    t.add_vars(CHOICE, [{"name": "Index", "type": "Integer"}])
    t.add_dispatchers(CHOICE, [("OnChosen", [("Index", "Integer")])])
    t.write(CHOICE, os.path.join(HERE, "dsl", "choice_button.dsl"))
    t.compile(CHOICE)

    r = t.py("E.j(E.build_widget(%r, 'WBP_SI_HUD', %r, default_font=%r))" % (UI, HUD_TREE, BODY))
    t.log({k: r[k] for k in ("path", "compiled")})
    I = "SI|Internal"
    t.add_vars(HUD, [
        {"name": "CharsPerSecond", "type": "Float", "default": "30.0", "editable": True},
        {"name": "WaypointZ", "type": "Float", "default": "120.0", "editable": True},
        {"name": "FullText", "type": "String", "category": I},
        {"name": "TypeProgress", "type": "Float", "category": I},
        {"name": "bTyping", "type": "Boolean", "category": I},
        {"name": "ActiveText", "type": "obj:/Script/UMG.TextBlock", "category": I},
        {"name": "FadeFrom", "type": "Float", "category": I},
        {"name": "FadeTo", "type": "Float", "category": I},
        {"name": "FadeDur", "type": "Float", "default": "1.0", "category": I},
        {"name": "FadeT", "type": "Float", "default": "1.0", "category": I},
        {"name": "LetterAlpha", "type": "Float", "category": I},
        {"name": "LetterTarget", "type": "Float", "category": I},
        {"name": "ToastT", "type": "Float", "category": I},
        {"name": "TitleT", "type": "Float", "category": I},
        {"name": "TitleDur", "type": "Float", "default": "3.0", "category": I},
        {"name": "bTitle", "type": "Boolean", "category": I},
        {"name": "WaypointActor", "type": "obj:/Script/Engine.Actor", "category": I},
        {"name": "bWaypoint", "type": "Boolean", "category": I},
    ])
    t.add_dispatchers(HUD, [("OnChoice", [("Index", "Integer")])])
    t.add_fns(HUD, ["UpdateWaypoint"])
    t.write(HUD, os.path.join(HERE, "dsl", "hud.dsl"))
    t.compile(HUD)
    r = t.py("E.j(E.build_widget(%r, 'WBP_SI_Menu', %r, default_font=%r))" % (UI, MENU_TREE, BODY))
    t.add_dispatchers(MENU, [("OnButton", [("Index", "Integer")])])
    t.write(MENU, os.path.join(HERE, "dsl", "menu.dsl"))
    t.compile(MENU)
    t.py("E.widget_png(%r, %r)" % (MENU, os.path.join(os.environ.get("TEMP", "."), "si_menu_preview.png")))

    out = os.path.join(os.environ.get("TEMP", "."), "si_hud_preview.png")
    t.py("E.widget_png(%r, %r)" % (HUD, out))
    t.log("preview", out)


if __name__ == "__main__":
    build(TB())
