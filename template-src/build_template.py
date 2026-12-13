"""Rebuild the whole storytelling template (/Game/SI) in the Unreal project that the running editor has open.

    python template-src/build_template.py                 all steps, in order
    python template-src/build_template.py --from ui       start at a step
    python template-src/build_template.py --only sky,map  just these steps
    python template-src/build_template.py --list

Every step is a script of its own (build_<step>.py) and can be run again at any time: it changes what differs and
leaves the rest alone. The editor must be running with its MCP server on (see pipeline/docs/tools.md).

One known trap (Unreal 5.9): after fonts were imported for the FIRST time, restart the editor before building a level
that contains Text 3D (the `map` step). The `fonts` step is therefore skipped when the font assets already exist,
unless it is asked for by name with --only.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [
    ("data", "structs, enums and data tables: shots, moods, beats"),
    ("fonts", "the four open-licensed CJK fonts (UI + Text 3D)"),
    ("input", "input actions and mapping context"),
    ("core1", "interfaces, game mode, interactable, prop, scene, puzzle base"),
    ("chars", "standard skeleton characters: base, player, NPC"),
    ("ui", "widget blueprints: HUD, dialogue, choices, menu, puzzles"),
    ("camera", "the story camera rig: framings and moves"),
    ("puzzles", "puzzle templates: code, order, sequence, toggle"),
    ("director", "the Director: plays the beats table"),
    ("sky", "sky, dynamic lighting, moods, clouds"),
    ("anim", "animation blueprint: walk, run, turn, look-at, expressions"),
    ("gestures", "the 20 basic gestures"),
    ("world", "materials, ground, distant mountains, Text 3D material"),
    ("audio", "synthesised music, sound effects, ambiences"),
    ("npc", "the basic NPC (downloaded model, re-bound to the standard skeleton)"),
    ("map", "the showcase level L_SI_Template"),
]


def fonts_exist():
    sys.path.insert(0, os.path.join(HERE, "..", "pipeline", "tools"))
    from silib.ue import Editor
    try:
        return bool(Editor().exists("/Game/SI/UI/Fonts/F_SI_Body"))
    except Exception:
        return False


def main(argv):
    names = [n for n, _ in STEPS]
    if "--list" in argv:
        for n, d in STEPS:
            print("%-9s %s" % (n, d))
        return 0
    todo = list(names)
    if "--only" in argv:
        todo = [n.strip() for n in argv[argv.index("--only") + 1].split(",")]
    elif "--from" in argv:
        todo = names[names.index(argv[argv.index("--from") + 1]):]
    bad = [n for n in todo if n not in names]
    if bad:
        print("unknown step(s): %s; known: %s" % (", ".join(bad), ", ".join(names)))
        return 2
    if "fonts" in todo and "--only" not in argv and fonts_exist():
        print("fonts: already imported, skipped (run with --only fonts to redo; then restart the editor)")
        todo.remove("fonts")
    t0 = time.time()
    for n in todo:
        t1 = time.time()
        print("=== %s: %s" % (n, dict(STEPS)[n]), flush=True)
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "build_%s.py" % n)])
        if r.returncode != 0:
            print("FAILED at step '%s' (exit %d). Fix it, then: python template-src/build_template.py --from %s" % (n, r.returncode, n))
            return r.returncode
        print("    %s done in %.0f s" % (n, time.time() - t1), flush=True)
    print("template built: %d step(s) in %.0f s" % (len(todo), time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
