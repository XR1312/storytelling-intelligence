"""Step 9: basic gestures (基本角色动作) — authored procedurally in Blender, imported onto the standard skeleton.

  1. export the mannequin mesh + idle animation from the editor (FBX)          -> .cache/skel
  2. headless Blender runs blender/make_gestures.py (analytic IK key poses)     -> .cache/gestures/A_SI_<name>.fbx
  3. import every FBX as an AnimSequence on SK_Mannequin                        -> /Game/SI/Characters/Anims
  4. fill DT_SI_Gestures and hook it to BP_SI_Character
"""
import json
import os
import subprocess
import sys

from tb import TB, HERE, ROOT

ANIMS = "/Game/SI/Characters/Anims"
SKEL = "/Game/Characters/Mannequins/Meshes/SK_Mannequin"
MESH = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
IDLE = "/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle"
D = "/Game/SI/Data"

# gestures that take the whole body (played on DefaultSlot); everything else is layered from the spine up
FULL_BODY = set()
# 中文说明，供剧本编写（LLM）挑选
DOC = {
    "wave": "挥手打招呼/告别", "shrug": "摊手耸肩（无奈、不知道）", "nod": "点头", "shake": "摇头", "bow": "鞠躬",
    "cup_hands": "拱手作揖（古风行礼）", "point": "抬手指向前方", "think": "托腮思考", "cheer": "举双手欢呼", "clap": "鼓掌",
    "talk": "说话时的手势", "sigh": "叹气垂肩", "no": "摆手拒绝", "scratch": "挠头（尴尬）", "hands_hips": "叉腰",
    "pickup": "俯身伸手（拾取/操作）", "give": "伸手递出/邀请", "surprise": "吃惊后仰抬手", "laugh": "捧腹大笑", "angry": "握拳生气",
}


def find_blender():
    for p in (os.environ.get("BLENDER_EXE"), r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
              r"C:\Program Files\Blender Foundation\Blender\blender.exe"):
        if p and os.path.exists(p):
            return p
    raise RuntimeError("Blender not found; set BLENDER_EXE")


def build(t, regenerate=True):
    skel_dir = os.path.join(ROOT, ".cache", "skel")
    out_dir = os.path.join(ROOT, ".cache", "gestures")
    os.makedirs(skel_dir, exist_ok=True)
    mesh_fbx, idle_fbx = os.path.join(skel_dir, "SKM_Manny_Simple.fbx"), os.path.join(skel_dir, "MM_Idle.fbx")
    if not (os.path.exists(mesh_fbx) and os.path.exists(idle_fbx)):
        t.py(r'''
def export(asset_path, fn, anim=False):
    task = unreal.AssetExportTask()
    task.set_editor_property("object", unreal.load_asset(asset_path))
    task.set_editor_property("filename", fn)
    task.set_editor_property("automated", True)
    task.set_editor_property("prompt", False)
    task.set_editor_property("replace_identical", True)
    o = unreal.FbxExportOption()
    o.set_editor_property("level_of_detail", False)
    o.set_editor_property("collision", False)
    o.set_editor_property("ascii", False)
    if anim:
        o.set_editor_property("export_preview_mesh", False)
    task.set_editor_property("options", o)
    if not unreal.Exporter.run_asset_export_task(task):
        raise RuntimeError("export failed: " + asset_path)
export(%r, %r)
export(%r, %r, True)
"ok"
''' % (MESH, mesh_fbx, IDLE, idle_fbx))
        t.log("exported standard skeleton ->", skel_dir)
    if regenerate or not os.path.exists(os.path.join(out_dir, "gestures.json")):
        cmd = [find_blender(), "--background", "--factory-startup", "--python", os.path.join(HERE, "blender", "make_gestures.py"),
               "--", mesh_fbx, idle_fbx, out_dir]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if "RESULT_JSON:" not in r.stdout:
            raise RuntimeError("Blender gesture bake failed:\n" + r.stdout[-3000:] + r.stderr[-2000:])
        t.log("baked gestures ->", out_dir)
    with open(os.path.join(out_dir, "gestures.json"), encoding="utf-8") as f:
        info = json.load(f)
    r = t.py(r'''
E.ensure_dir(%(dst)r)
done = {}
for name in %(names)r:
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", %(src)r + "/A_SI_" + name + ".fbx")
    task.set_editor_property("destination_path", %(dst)r)
    task.set_editor_property("destination_name", "A_SI_" + name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    ui = unreal.FbxImportUI()
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
    ui.set_editor_property("original_import_type", unreal.FBXImportType.FBXIT_ANIMATION)
    ui.set_editor_property("import_mesh", False)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("import_animations", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("create_physics_asset", False)
    ui.set_editor_property("skeleton", E.load(%(skel)r))
    ad = ui.get_editor_property("anim_sequence_import_data")
    ad.set_editor_property("animation_length", unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("import_bone_tracks", True)
    ad.set_editor_property("remove_redundant_keys", False)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 30)
    task.set_editor_property("options", ui)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = [str(p) for p in task.get_editor_property("imported_object_paths")]
    a = unreal.load_asset(%(dst)r + "/A_SI_" + name) if E.exists(%(dst)r + "/A_SI_" + name) else None
    done[name] = {"paths": paths, "len": round(a.get_play_length(), 3) if a else None, "cls": a.get_class().get_name() if a else None}
E.j(done)
''' % {"dst": ANIMS, "src": out_dir.replace("\\", "/"), "names": list(info), "skel": SKEL})
    bad = [n for n, v in r.items() if v["cls"] != "AnimSequence"]
    if bad:
        raise RuntimeError("gesture import failed for %s: %s" % (bad, {n: r[n] for n in bad}))
    for n, v in r.items():
        t.log("  A_SI_%s  %.2fs" % (n, v["len"]))
    rows = [{"Name": n, "Anim": "/Script/Engine.AnimSequence'%s/A_SI_%s.A_SI_%s'" % (ANIMS, n, n), "bUpperBody": n not in FULL_BODY, "bLoop": False,
             "BlendIn": 0.25, "BlendOut": 0.3, "PlayRate": 1.0} for n in info]
    t.fill_table(D, "DT_SI_Gestures", D + "/S_SI_Gesture", rows)
    t.py(r'''
c = E.cdo("/Game/SI/Characters/BP_SI_Character")
c.set_editor_property("gestures", E.load("/Game/SI/Data/DT_SI_Gestures"))
E.load("/Game/SI/Characters/BP_SI_Character").modify()
E.compile_bp("/Game/SI/Characters/BP_SI_Character"); E.save("/Game/SI/Characters/BP_SI_Character")
"ok"
''')
    # reference for script writers (pipeline params)
    params = os.path.join(ROOT, "pipeline", "params")
    os.makedirs(params, exist_ok=True)
    with open(os.path.join(params, "gestures.json"), "w", encoding="utf-8") as f:
        json.dump({n: {"说明": DOC.get(n, ""), "seconds": info[n]["seconds"], "upper_body": n not in FULL_BODY} for n in info}, f, ensure_ascii=False, indent=1)
    return r


if __name__ == "__main__":
    build(TB(), regenerate="--keep" not in sys.argv)
