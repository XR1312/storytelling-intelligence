"""Step 9 of the template build: the showcase level /Game/SI/Maps/L_SI_Template.

The template's own map is built exactly like a story level (pipeline step 7): a Blender model script makes the
scene, silib.level imports it and places everything, silib.script compiles the showcase 台本 into a DataTable.
"""
import json
import os
import subprocess
import sys

from tb import HERE, ROOT, BuildError
from build_world import find_blender

sys.path.insert(0, os.path.join(ROOT, "pipeline", "tools"))
from silib import level, script, voice  # noqa: E402
from silib.ue import Editor  # noqa: E402

SHOW = "/Game/SI/Showcase"
MAP = "/Game/SI/Maps/L_SI_Template"
OUT = os.path.join(ROOT, ".cache", "scenes", "template")
STORY = os.path.join(HERE, "showcase", "story.json")


def model(keep=False):
    lay = os.path.join(OUT, "template.layout.json")
    if keep and os.path.exists(lay):
        return lay
    os.makedirs(OUT, exist_ok=True)
    r = subprocess.run([find_blender(), "--background", "--factory-startup", "--python", os.path.join(HERE, "blender", "scene_template.py"), "--", OUT],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if "SIBL_RESULT" not in r.stdout:
        raise BuildError("scene_template failed:\n" + r.stdout[-3000:] + r.stderr[-3000:])
    return lay


def build(ed, keep=False):
    lay_path = model(keep)
    lay, rep = level.import_scene(ed, lay_path, SHOW)
    ed.log("scene", {"materials": rep["materials"], "meshes": len(rep["meshes"])})
    with open(STORY, encoding="utf-8") as f:
        story = json.load(f)
    spec = {
        "map": MAP, "root": SHOW,
        "sky": {"mood": lay.get("mood", "day_clear"), "clouds": True},
        "ground": lay.get("ground"), "backdrop": lay.get("backdrop", "mountains"),
        "scenes": [{"id": "template", "layout": lay}],
        "cast": script.cast_spec(story),
        "puzzles": story.get("puzzles", []),
        "director": {"beats": SHOW + "/Data/DT_SI_Showcase", "title": story["title"], "subtitle": story.get("subtitle", ""),
                     "intro": story.get("intro", ""), "credits": story.get("credits", ""), "menu": True,
                     "menu_bgm": script.library_sound("bgm", story.get("menu_bgm", "ancient_calm"))},
    }
    # voices of the showcase lines (online text-to-speech; without a network the showcase is simply silent)
    files, failed = voice.synthesize(script.voice_lines(story), os.path.join(ROOT, ".cache", "audio", "showcase_voice"), log=ed.log)
    if failed:
        ed.log("  WARN %d showcase lines have no voice (network?)" % len(failed))
    audio = voice.import_sounds(ed, files, SHOW + "/Audio/Voice", log=ed.log) if files else {}
    # the script table first (the Director of the new level points at it)
    rows, problems = script.compile_story(story, layouts=[lay], audio=audio)
    for p in problems:
        ed.log("  script:", p)
    if any(p.startswith("ERROR") for p in problems):
        raise BuildError("showcase script has errors")
    ed.fill_table(SHOW + "/Data", "DT_SI_Showcase", "/Game/SI/Data/S_SI_Beat", rows)
    ed.log("beats", len(rows))
    r = level.build_level(ed, spec)
    ed.log("level", r)
    return r


if __name__ == "__main__":
    build(Editor(), keep="--keep" in sys.argv)
