"""Step 2 of the template build: import open-licensed CJK fonts (UMG + Text3D)."""
import os
from tb import TB, ROOT

FONTS = [
    # asset name, source file (under .cache/fonts), role
    ("SI_Body", "LXGWWenKai-Medium.ttf"),       # 霞鹜文楷: dialogue / body text  (OFL 1.1)
    ("SI_Title", "MaShanZheng-Regular.ttf"),    # 马善政毛笔楷书: calligraphic titles (OFL 1.1)
    ("SI_Fun", "ZCOOLKuaiLe-Regular.ttf"),      # 站酷快乐体: playful UI          (OFL 1.1)
    ("SI_Display", "smiley/SmileySans-Oblique.ttf"),  # 得意黑: display           (OFL 1.1)
]

CODE = r'''
FALLBACK = "SI_Body"
def import_font(name, src):
    folder = "/Game/SI/UI/Fonts"
    E.ensure_dir(folder)
    face_path = folder + "/FF_" + name
    font_path = folder + "/F_" + name
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    if not E.exists(face_path):
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", src)
        task.set_editor_property("destination_path", folder)
        task.set_editor_property("destination_name", "FF_" + name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)
        task.set_editor_property("factory", unreal.FontFileImportFactory())
        tools.import_asset_tasks([task])
    face = E.load(face_path)
    if not E.exists(font_path):
        font = tools.create_asset("F_" + name, folder, unreal.Font, unreal.FontFactory())
    else:
        font = E.load(font_path)
    comp = font.get_editor_property("composite_font")
    have = comp.export_text()
    want_fb = name != FALLBACK and E.exists(folder + "/FF_" + FALLBACK)
    if ("FF_" + name) in have.split("FallbackTypeface")[0] and (("FF_" + FALLBACK) in have.split("FallbackTypeface")[-1].split("SubTypefaces")[0]) == want_fb \
            and font.get_editor_property("font_cache_type") == unreal.FontCacheType.RUNTIME:
        return "unchanged"                      # never touch a font that is already right (see the note in build())
    CHANGED.append(name)
    font.set_editor_property("font_cache_type", unreal.FontCacheType.RUNTIME)
    # FCompositeFont is not reflected field-by-field in Python: fill it through its text form.
    # glyphs the face lacks (e.g. "·" in the calligraphic title font) come from the body font instead of showing boxes
    fb = folder + "/FF_" + FALLBACK
    text = '(DefaultTypeface=(Fonts=((Name="Regular",Font=(FontFaceAsset="/Script/Engine.FontFace\'%s.%s\'"))))' % (face_path, "FF_" + name)
    if name != FALLBACK and E.exists(fb):
        text += ',FallbackTypeface=(Typeface=(Fonts=((Name="Regular",Font=(FontFaceAsset="/Script/Engine.FontFace\'%s.%s\'")))),ScalingFactor=1.0)' % (fb, "FF_" + FALLBACK)
    comp.import_text(text + ")")
    font.set_editor_property("composite_font", comp)
    E.save(face); E.save(font)
    return font.get_editor_property("composite_font").export_text()[:230]
out = {}
CHANGED = []
for name, src in FONTS:
    out[name] = import_font(name, src)
out["changed"] = CHANGED
E.j(out)
'''


def build(t):
    fonts = [(n, os.path.join(ROOT, ".cache", "fonts", f.replace("/", os.sep))) for n, f in FONTS]
    for n, p in fonts:
        if not os.path.exists(p):
            raise SystemExit("missing font file: " + p)
    res = t.py("FONTS = %r\n" % fonts + CODE)
    print(res)
    if isinstance(res, dict) and res.get("changed"):
        # Text 3D keeps pointers into a font it has already drawn with: changing that font asset in the same editor
        # session and then building Text 3D lettering crashes the editor (seen with UE 5.9). A fresh session is safe.
        print("NOTE fonts changed (%s): restart the Unreal editor before building levels that contain Text 3D lettering" % ", ".join(res["changed"]))
    write_coverage(fonts)


def write_coverage(fonts):
    """pipeline/params/fonts.json: which characters every template font can draw. The script check (step 3) uses it so
    that lettering in the scene (Text 3D has no fallback font) and titles never show an empty box."""
    import json
    import sys
    sys.path.insert(0, os.path.join(ROOT, "pipeline", "tools"))
    from silib import fonts as F
    roles = {"SI_Body": "body", "SI_Title": "title", "SI_Fun": "fun", "SI_Display": "display"}
    info = {"SI_Body": "霞鹜文楷 LXGW WenKai Medium (OFL 1.1)：对话、正文、界面；其余字体缺字时的回退字体",
            "SI_Title": "马善政毛笔楷书 Ma Shan Zheng (OFL 1.1)：标题、匾额", "SI_Fun": "站酷快乐体 ZCOOL KuaiLe (OFL 1.1)：俏皮的界面文字",
            "SI_Display": "得意黑 Smiley Sans (OFL 1.1)：展示用标题"}
    out = {"note": "模板字体的字符覆盖范围（由模板的字体构建脚本生成，脚本属于项目源码，不在发行包里）。ranges 为 Unicode 码位闭区间。界面文字缺字时回退到 body；场景中的 Text 3D 文字没有回退，缺字会显示为空白。",
           "fonts": {}}
    for n, p in fonts:
        cps = F.codepoints(p)
        out["fonts"][roles[n]] = {"asset": "/Game/SI/UI/Fonts/F_" + n, "file": os.path.basename(p), "about": info[n], "glyphs": len(cps), "ranges": F.to_ranges(cps)}
    with open(os.path.join(ROOT, "pipeline", "params", "fonts.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print("fonts.json:", {k: v["glyphs"] for k, v in out["fonts"].items()})


if __name__ == "__main__":
    build(TB())
