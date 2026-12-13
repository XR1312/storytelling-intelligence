#!/usr/bin/env python3
"""Characters (pipeline step 6): downloaded model -> standard skeleton -> skeletal mesh in the Unreal project.

    python chars.py inspect <model.glb|.fbx> <out_dir>            what is in the file: bones, meshes, attachments, colours
    python chars.py build <spec.json> [--folder /Game/...] [--models models.json] [--no-import]

`build` runs blender/rebind.py (see there for the spec), imports the FBX on the project's standard skeleton, creates
one material instance per material slot (M_SI_Character: texture or flat colour) and records the numbers a level needs
for this character (capsule size, stride, head framing ...) in a models registry:

    models.json   {"<model name>": {"mesh": "/Game/.../SK_x", "capsule_half": .., "capsule_radius": .., "stride": ..,
                                    "head_offset": .., "chin_z": .., "head_size": .., "body_top": .., "emote_z": ..,
                                    "height_cm": ..}}

Stories refer to a character model by that name ("model": "npc_basic").
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from silib.ue import Editor  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TOOLS))
REBIND = os.path.join(TOOLS, "blender", "rebind.py")
SKEL = "/Game/Characters/Mannequins/Meshes/SK_Mannequin"
SKEL_MESH = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
MASTER = "/Game/SI/World/Materials/M_SI_Character"
SKM = "EditorToolset.SkeletalMeshToolset"
TEX = "EditorToolset.TextureToolset"
PARAMS = os.path.join(os.path.dirname(TOOLS), "params", "models.json")
# numbers of the standard mannequin itself (what a character gets when nothing else is known)
STANDARD = {"capsule_half": 90.0, "capsule_radius": 34.0, "stride": 1.0, "head_offset": 0.0, "chin_z": 0.0, "head_size": 0.0, "body_top": 0.0,
            "emote_z": 0.0, "height_cm": 180.0}


def library():
    with open(os.path.join(os.path.dirname(TOOLS), "params", "character_library.json"), encoding="utf-8") as f:
        return json.load(f)


def fetch(ref, cache_dir=None, log=print):
    """Download a model of the character library once: "kaykit/Mage" -> local file (.cache/dl/<library>/<file>)."""
    import urllib.request
    lib, _, model = ref.partition("/")
    libs = library()["libraries"]
    if lib not in libs or model not in libs[lib]["models"]:
        raise RuntimeError("unknown library model %r; known: %s" % (ref, ", ".join("%s/%s" % (l, m) for l in libs for m in libs[l]["models"])))
    L = libs[lib]
    d = cache_dir or os.path.join(ROOT, ".cache", "dl", lib)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, L["models"][model]["file"])
    if not os.path.exists(path) or os.path.getsize(path) < 1000:
        urllib.request.urlretrieve(L["base_url"] + L["models"][model]["file"], path)
        log("downloaded %s (%s, %s)" % (ref, L["title"], L["license"]))
    lic = os.path.join(d, "LICENSE.txt")
    if L.get("license_url") and not os.path.exists(lic):
        try:
            urllib.request.urlretrieve(L["license_url"], lic)
        except Exception as e:      # the licence text is a courtesy copy; the model itself is what matters
            log("  WARN could not fetch the licence text:", e)
    return path


def find_blender():
    for p in (os.environ.get("BLENDER_EXE"), r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
              r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe", r"C:\Program Files\Blender Foundation\Blender\blender.exe"):
        if p and os.path.exists(p):
            return p
    raise RuntimeError("Blender not found; set the environment variable BLENDER_EXE to blender.exe")


def run_blender(args, marker="RESULT_JSON:", timeout=900):
    cmd = [find_blender(), "--background", "--factory-startup", "--python", REBIND, "--"] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    for line in r.stdout.splitlines():
        if line.startswith(marker):
            return json.loads(line[len(marker):])
    err = [l for l in r.stdout.splitlines() if l.startswith("RESULT_ERROR:")]
    tail = "\n".join(r.stdout.splitlines()[-25:])
    raise RuntimeError("Blender re-bind failed: %s\n%s\n%s" % (err[0][13:] if err else "no result", tail, r.stderr[-1500:]))


def standard_skeleton(ed, cache_dir=None):
    """FBX of the project's standard skeleton (exported once from the open editor project)."""
    cache_dir = cache_dir or os.path.join(ROOT, ".cache", "skel")
    fbx = os.path.join(cache_dir, "SKM_Manny_Simple.fbx")
    if os.path.exists(fbx):
        return fbx
    os.makedirs(cache_dir, exist_ok=True)
    ed.py(r'''
task = unreal.AssetExportTask()
task.set_editor_property("object", unreal.load_asset(%r))
task.set_editor_property("filename", %r)
task.set_editor_property("automated", True)
task.set_editor_property("prompt", False)
task.set_editor_property("replace_identical", True)
o = unreal.FbxExportOption()
o.set_editor_property("level_of_detail", False)
o.set_editor_property("collision", False)
o.set_editor_property("ascii", False)
task.set_editor_property("options", o)
if not unreal.Exporter.run_asset_export_task(task):
    raise RuntimeError("could not export the standard skeleton")
"ok"
''' % (SKEL_MESH, fbx))
    return fbx


def inspect(model, out_dir):
    return run_blender(["--inspect", os.path.abspath(model), os.path.abspath(out_dir)])


def rebind(spec, preview=True):
    """spec: see blender/rebind.py. Paths may be relative to the current directory. -> report"""
    spec = dict(spec)
    for k in ("source", "skeleton", "out"):
        spec[k] = os.path.abspath(spec[k]).replace("\\", "/")
    os.makedirs(spec["out"], exist_ok=True)
    path = os.path.join(spec["out"], spec["name"] + ".spec.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)
    return run_blender([path] + (["--preview"] if preview else []))


def import_character(ed, report, folder, name=None, skeleton=SKEL, master=MASTER, log=None):
    """FBX + textures of a re-bound character -> skeletal mesh asset on the standard skeleton. -> model entry"""
    name = name or report["name"]
    src = os.path.dirname(report["fbx"])
    ed.py("E.ensure_dir(%r)\nE.ensure_dir(%r)\n'ok'" % (folder, folder + "/Materials"))
    ed.call(SKM, "ImportFile", {"folderPath": folder, "assetName": name, "sourceFile": os.path.abspath(report["fbx"]).replace("\\", "/"),
                                "skeleton": ed.ref(skeleton), "bImportMaterials": False, "bImportTextures": False, "bImportAnimations": False,
                                "bCreatePhysicsAsset": False, "bReplaceExisting": True, "bSave": True})
    mats = {}
    tex_assets = {}
    for slot, m in report["materials"].items():
        m = dict(m)
        if m.get("texture"):
            fn = m["texture"]
            if fn not in tex_assets:
                tname = os.path.splitext(fn)[0]
                ed.call(TEX, "ImportFile", {"folderPath": folder + "/Textures", "assetName": tname, "sourceFile": os.path.join(src, fn).replace("\\", "/"),
                                            "bReplaceExisting": True, "bSave": True})
                tex_assets[fn] = "%s/Textures/%s" % (folder, tname)
            m["texture_asset"] = tex_assets[fn]
        mats[slot] = m
    mesh = "%s/%s" % (folder, name)
    r = ed.py_json("E.finish_character", {"mesh": mesh, "name": name, "folder": folder, "materials": mats, "master": master})
    if not r["skeleton"].startswith(skeleton):
        raise RuntimeError("%s was imported on %s instead of the standard skeleton" % (mesh, r["skeleton"]))
    missing = [s for s in mats if s not in r["assigned"]]
    if missing:
        raise RuntimeError("%s: material slots %s were not found on the imported mesh (it has %s)" % (mesh, missing, r["slots"]))
    # the importer converts metres to centimetres; a mesh a hundred times too small / large means that went wrong
    h = 2.0 * r["extent"][2]
    if not (0.5 * report["full_height_cm"] < h < 2.0 * report["full_height_cm"]):
        raise RuntimeError("%s is %.1f cm tall after import, expected about %.1f: unit conversion failed" % (mesh, h, report["full_height_cm"]))
    # what an earlier version of this character left behind (other source model, other parts) and nothing uses any more
    keep = ["%s/Materials/MI_%s_%s" % (folder, name, re.sub(r"[^A-Za-z0-9_]", "_", sl)) for sl in mats] + list(tex_assets.values())
    try:
        gone = ed.py_json("E.prune_character", {"name": name, "folder": folder, "keep": keep})
        if gone and log:
            log("removed %d unused assets of an earlier %s: %s" % (len(gone), name, ", ".join(g.split("/")[-1] for g in gone)))
    except Exception as e:      # tidying up must never fail a build
        if log:
            log("  WARN could not remove unused assets of %s: %s" % (name, e))
    entry = {"mesh": mesh}
    for k in ("capsule_half", "capsule_radius", "stride", "head_offset", "chin_z", "head_size", "body_top", "emote_z", "height_cm"):
        entry[k] = report[k]
    entry["morphs"] = r.get("morphs") or report.get("morphs", [])
    entry["tris"] = report["tris"]
    return entry


def load_models(path=None):
    path = path or PARAMS
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def register(model, entry, path=None):
    path = path or PARAMS
    models = load_models(path)
    models[model] = entry
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(models, f, ensure_ascii=False, indent=1)
    return models


def build(spec, folder, models_path=None, ed=None, do_import=True, preview=True, log=print):
    """One character from spec to a registered model. spec["model"] (default: spec["name"]) is the name stories use."""
    ed = ed or Editor()
    spec = dict(spec)
    spec.setdefault("skeleton", standard_skeleton(ed))
    if str(spec.get("source", "")).startswith("lib:"):
        spec["source"] = fetch(spec["source"][4:], log=log)
    model = spec.pop("model", None) or spec["name"]
    rep = rebind(spec, preview)
    for w in rep.get("warnings", []):
        log("WARN", w)
    log("re-bound %s: %d tris, height %.0f cm (%.0f with attachments), stride %.2f" % (rep["name"], rep["tris"], rep["height_cm"], rep["full_height_cm"], rep["stride"]))
    if not do_import:
        return rep, None
    entry = import_character(ed, rep, folder, spec["name"], log=log)
    register(model, entry, models_path)
    log("imported", entry["mesh"], "as model", repr(model))
    return rep, entry


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inspect")
    a.add_argument("model")
    a.add_argument("out")
    a = sub.add_parser("build")
    a.add_argument("spec")
    a.add_argument("--folder", default="/Game/Stories/Shared/Characters")
    a.add_argument("--models", default=None, help="models registry to update (default: pipeline/params/models.json)")
    a.add_argument("--no-import", action="store_true")
    a.add_argument("--port", type=int, default=int(os.environ.get("UE_MCP_PORT", "8000")))
    args = ap.parse_args()
    if args.cmd == "inspect":
        info = inspect(args.model, args.out)
        print(json.dumps({k: v for k, v in info.items() if k != "bones"}, ensure_ascii=False, indent=1))
        print("bones:", " ".join(info["bones"]))
    else:
        from silib.project import game_path
        with open(args.spec, encoding="utf-8") as f:
            spec = json.load(f)
        base = os.path.dirname(os.path.abspath(args.spec))
        for k in ("source", "out", "skeleton"):
            if k in spec and not os.path.isabs(spec[k]):
                spec[k] = os.path.join(base, spec[k])
        rep, entry = build(spec, game_path(args.folder), args.models, Editor(args.port), not args.no_import)
        print(json.dumps(entry or {k: rep[k] for k in ("fbx", "tris", "height_cm", "stride")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
