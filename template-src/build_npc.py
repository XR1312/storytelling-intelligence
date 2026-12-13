"""Step 12: 基础 NPC — a character downloaded from the web and re-bound to the standard skeleton.

Source: KayKit "Adventurers" character pack by Kay Lousberg (CC0 1.0), the "Mage".  The model comes with its own
41-bone rig (T-pose, chibi proportions); pipeline/tools/blender/rebind.py fits the standard skeleton to it, moves the
skin weights over and keeps hat and cape as attachments.  Result: /Game/SI/Characters/NPC/SK_SI_NPC on SK_Mannequin,
playing every animation and gesture of the template.  Stories use it as model "npc_basic".
"""
import os
import sys
import urllib.request

from tb import TB, ROOT

sys.path.insert(0, os.path.join(ROOT, "pipeline", "tools"))
from silib import chars  # noqa: E402
from silib.ue import Editor  # noqa: E402

URL = ("https://raw.githubusercontent.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/main/"
       "addons/kaykit_character_pack_adventures/Characters/gltf/Mage.glb")
FOLDER = "/Game/SI/Characters/NPC"
SPEC = {"name": "SK_SI_NPC", "model": "npc_basic", "height": 1.35, "drop": ["1H_*", "2H_*", "Spellbook*"]}


def build(t):
    src = os.path.join(ROOT, ".cache", "dl", "kaykit", "Mage.glb")
    if not os.path.exists(src):
        os.makedirs(os.path.dirname(src), exist_ok=True)
        urllib.request.urlretrieve(URL, src)
        t.log("downloaded", URL)
    ed = Editor(verbose=False)
    # the mannequins themselves, so that stories can name them too
    for name, mesh in (("mannequin_manny", "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"), ("mannequin_quinn", "/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple")):
        chars.register(name, dict(chars.STANDARD, mesh=mesh))
    spec = dict(SPEC, source=src, out=os.path.join(ROOT, ".cache", "chars", "npc_basic"))
    rep, entry = chars.build(spec, FOLDER, ed=ed, log=t.log)
    t.py(r'''
c = E.cdo("/Game/SI/Characters/BP_SI_NPC")
E.set_props(c, dict({"character_mesh": {"$asset": %(mesh)r}, "walk_speed": %(walk)r, "run_speed": %(run)r}, **%(nums)r))
E.compile_bp("/Game/SI/Characters/BP_SI_NPC"); E.save("/Game/SI/Characters/BP_SI_NPC")
"ok"
''' % {"mesh": entry["mesh"], "walk": round(150.0 * entry["stride"] ** 0.5), "run": round(420.0 * entry["stride"] ** 0.5),
       "nums": {"capsule_half_height": entry["capsule_half"], "capsule_radius": entry["capsule_radius"], "stride": entry["stride"],
                "head_offset": entry["head_offset"], "chin_z": entry["chin_z"], "head_size": entry["head_size"], "body_top": entry["body_top"],
                "emote_z": entry["emote_z"]}})
    return entry


if __name__ == "__main__":
    print(build(TB()))
