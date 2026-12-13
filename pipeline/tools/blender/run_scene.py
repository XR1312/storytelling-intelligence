"""Runs a story's scene model script inside Blender with the modelling helpers on the path:

    blender --background --factory-startup --python run_scene.py -- <scene_script.py> <out_dir> [--tier pc|mobile]

The scene script just does `import sibl as S` and `out = S.args()`.  The triangle budgets of the quality tiers come
from pipeline/params/quality.json (the numbers built into sibl are only the fallback).
"""
import json
import os
import runpy
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import sibl  # noqa: E402

try:
    with open(os.path.join(HERE, "..", "..", "params", "quality.json"), encoding="utf-8") as f:
        for name, t in json.load(f)["tiers"].items():
            sibl.TIERS[name] = {"set_tris": t["set"]["max_tris"], "prop_tris": t["prop"]["max_tris"], "segs": t["segments"]}
    sibl.set_tier("pc")
except (OSError, KeyError, ValueError) as e:
    print("run_scene: quality.json not used (%s)" % e)

argv = sys.argv[sys.argv.index("--") + 1:]
script = argv[0]
sys.path.insert(1, os.path.dirname(os.path.abspath(script)))      # scenes of one story may share a helper module
sys.argv = sys.argv[:sys.argv.index("--") + 1] + argv[1:]
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit:
    raise
except Exception:
    traceback.print_exc()
    print("SIBL_ERROR:" + traceback.format_exc().strip().splitlines()[-1])
    sys.exit(1)
