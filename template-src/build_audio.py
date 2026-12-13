"""Step 9 of the template build: the audio library (基础音效 / 环境声 / 配乐), synthesised by pipeline/tools/silib/synth.py.

  /Game/SI/Audio/SFX/S_SI_<Name>    interface and world sound effects (the script refers to them by name: "sfx": "Bell")
  /Game/SI/Audio/Amb/A_SI_<Name>    ambience loops                         ("amb": "Night")
  /Game/SI/Audio/BGM/M_SI_<Name>    a few background pieces                 ("bgm": "moonlit"); stories usually compose their own

Nothing here is recorded or downloaded: every sound is computed, so the library has no licence strings attached.
"""
import json
import os
import sys
from tb import TB, ROOT

sys.path.insert(0, os.path.join(ROOT, "pipeline", "tools"))
from silib import synth  # noqa: E402

AUDIO = "/Game/SI/Audio"
SW = "EditorToolset.SoundWaveToolset"
BGM = [("ancient_calm", 2), ("moonlit", 1), ("playful", 3), ("warm", 2)]


def import_wave(t, wav, folder, name, loop=False, volume=1.0):
    t.py("E.ensure_dir(%r)\n'ok'" % folder)
    t.call(SW, "ImportFile", {"folderPath": folder, "assetName": name, "sourceFile": os.path.abspath(wav), "bReplaceExisting": True, "bSave": True})
    return t.py('''
w = E.load(%r)
w.set_editor_property("looping", %s)
w.set_editor_property("volume", %r)
E.save(w)
E.j({"seconds": round(w.get_editor_property("duration"), 2), "channels": w.get_editor_property("num_channels")})
''' % ("%s/%s" % (folder, name), "True" if loop else "False", float(volume)))


def build(t, only=None):
    out = os.path.join(ROOT, ".cache", "audio")
    os.makedirs(out, exist_ok=True)
    n = 0
    if only in (None, "sfx"):
        for name in synth.SFX:
            p = synth.write_wav(os.path.join(out, "S_SI_%s.wav" % name), synth.sfx(name))
            import_wave(t, p, AUDIO + "/SFX", "S_SI_" + name)
            n += 1
        t.log("sfx", n)
    if only in (None, "amb"):
        for name in synth.AMB:
            p = synth.write_wav(os.path.join(out, "A_SI_%s.wav" % name), synth.amb(name, 16.0)[:, 0])
            r = import_wave(t, p, AUDIO + "/Amb", "A_SI_" + name, loop=True)
        t.log("amb", len(synth.AMB), r)
    if only in (None, "bgm"):
        for name, seed in BGM:
            p = synth.write_wav(os.path.join(out, "M_SI_%s.wav" % name), synth.bgm(name, seed, 16))
            r = import_wave(t, p, AUDIO + "/BGM", "M_SI_" + name, loop=True)
            t.log("bgm", name, r)
    # the catalogue is a pipeline parameter: scripts refer to these sounds by name ("sfx": "Bell", "amb": "Night", "bgm": "moonlit")
    cat = synth.catalog()
    cat["template_bgm"] = [n for n, _ in BGM]
    cat["paths"] = {"sfx": AUDIO + "/SFX/S_SI_<name>", "amb": AUDIO + "/Amb/A_SI_<name>", "bgm": AUDIO + "/BGM/M_SI_<name>"}
    with open(os.path.join(ROOT, "pipeline", "params", "audio.json"), "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    # the Director's interface sounds default to this library
    try:
        import build_director
        if t.exists(build_director.DIRECTOR):
            build_director.default_sounds(t)
    except Exception as e:      # the Director is built later on a fresh project
        t.log("director sounds skipped:", e)


if __name__ == "__main__":
    build(TB(), only=(sys.argv[1] if len(sys.argv) > 1 else None))
