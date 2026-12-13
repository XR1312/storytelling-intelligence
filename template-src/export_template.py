"""Cut the storytelling template out of the authoring project as a project of its own (.cache/export/SI_Template).

    python template-src/export_template.py [dest]

Everything under /Game/SI goes along (also the sounds, fonts and materials the showcase level itself never uses:
stories refer to them by name), plus the built-in character models of the script vocabulary, plus whatever those
depend on (the mannequin skeleton, its locomotion animations and rigs, the input actions of the third person template).
Stories (/Game/Stories) and anything else in the authoring project stay behind.
"""
import os
import sys

from tb import ROOT

sys.path.insert(0, os.path.join(ROOT, "pipeline", "tools"))
from silib import project, script, story  # noqa: E402
from silib.ue import Editor  # noqa: E402

MAP = "/Game/SI/Maps/L_SI_Template"
LIST = r'''
ar = unreal.AssetRegistryHelpers.get_asset_registry()
E.j(sorted(set(str(a.package_name) for a in ar.get_assets_by_path("/Game/SI", recursive=True))))
'''


def main():
    dest = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, ".cache", "export", "SI_Template")
    ed = Editor()
    story.normal_play(ed, MAP)                  # the showcase must start with its title menu, not on autopilot
    roots = [p for p in ed.py(LIST) if p != MAP]
    roots += sorted(set(script.BUILTIN_MODELS.values()))
    r = project.export_project(ed, dest, "SI_Template", [MAP], title="Storytelling Intelligence 模板", extra_roots=roots,
                               description="storytelling template: UI, sky, dynamic lighting, standard skeleton, basic actions, camera, puzzles")
    stray = [p for p in ed.py(project.CLOSURE % {"roots": [MAP] + roots})["game"] if p.startswith("/Game/Stories/")]
    print("template assets under /Game/SI: %d; exported packages: %d (%.1f MB); plugins: %s" % (len(roots), r["copied"], r["mb"], r["plugins"]))
    for p in r["missing"]:
        print("MISSING", p)
    for p in stray:
        print("STRAY (the template must not depend on a story)", p)
    for p in r["unknown_refs"]:
        print("unknown reference", p)
    return 1 if r["missing"] or stray else 0


if __name__ == "__main__":
    sys.exit(main())
