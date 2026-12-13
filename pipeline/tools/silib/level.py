"""Pipeline step 7 (host side): import scenes into Unreal and build the story level.

A level spec (JSON-able dict):
{
  "map":  "/Game/Stories/<Id>/Maps/L_<Id>",       level asset to create / rebuild
  "root": "/Game/Stories/<Id>",                    content folder of the story (Meshes, Materials, Data, Audio ...)
  "sky": {"mood": "night_moon", "clouds": true},
  "ground": {"color": [r, g, b], "color2": [...], "rough": 0.95},      omit for no ground plane
  "backdrop": "mountains" | "none",
  "scenes": [{"id": "courtyard", "origin": [x, y, z] (cm), "hidden": false, "layout": {...}}],
  "cast": [{"id": "sushi", "name": "苏轼", "player": true, "mesh": "/Game/...", "scale": 1.0, "at": "m_start", "hidden": false}],
  "puzzles": [{"id": "pz_lanterns", "kind": "Sequence|Toggle|Code|Order", "at": "<marker>", "props": {...}}],
  "director": {"beats": "/Game/.../DT_Beats", "title": "...", "subtitle": "...", "intro": "...", "credits": "...", "menu": true}
}
"""
import json
import os
import time

from .ue import Editor


def load_layout(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def import_scene(ed, layout_path, root, nanite=False):
    """Import every mesh of a layout (FBX files next to the layout JSON) and create its material instances."""
    lay = load_layout(layout_path)
    src = os.path.dirname(os.path.abspath(layout_path))
    for m in lay.get("meshes", []):
        ed.import_mesh(os.path.join(src, m["file"]), root + "/Meshes", m["name"])
        ed.log("  mesh", m["name"], m.get("tris"))
    r = ed.py_json("(lambda p: L.finish_scene(p['layout'], p['root'], p['nanite']))", {"layout": lay, "root": root, "nanite": nanite})
    # sanity: the Blender -> Unreal unit conversion (metres -> centimetres) must have happened
    for m in r.get("meshes", []):
        if max(m["size"]) < 2.0:
            raise RuntimeError("mesh %s is tiny after import (%s cm): unit conversion failed" % (m["path"], m["size"]))
    return lay, r


def build_level(ed, spec, wait_nav=True):
    """Build the level, wait until its nav mesh is generated, check that every mark can be walked to, save."""
    r = ed.py_json("L.build_level", spec)
    if wait_nav:
        st, t0 = {}, time.time()
        while time.time() - t0 < 120.0:
            time.sleep(1.0)
            st = ed.py("E.j(L.nav_status())")
            if not st.get("volumes") or (st.get("ready") and not st.get("building")):
                break
        if st.get("volumes"):
            if not st.get("ready"):
                r.setdefault("warnings", []).append("the nav mesh was not built: characters will walk in straight lines")
            else:
                time.sleep(1.0)
                nav = ed.py_json("L.nav_report", spec)
                for sid, mid in nav.get("unreachable", []):
                    r.setdefault("warnings", []).append("scene %s: mark %s cannot be walked to (a Move there ends in a snap; use Teleport, or free the way)" % (sid, mid))
                r["nav"] = {"marks": nav.get("checked", 0), "unreachable": len(nav.get("unreachable", []))}
        ed.py("E.j(L.save_level())")
    return r
