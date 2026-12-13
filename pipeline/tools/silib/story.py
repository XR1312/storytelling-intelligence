"""A story workspace and the pipeline steps that turn it into a playable level.

    stories/<id>/
      story.txt            the story text the user typed in                                   (step 1)
      settings.json        {"mode": "auto" | "step", "tier": "pc" | "mobile", "project": "<UE project name>"}
      design.md            settings of scenes and characters, open questions and decisions    (step 2)
      story.json           the script (台本): characters, scenes, puzzles, beats               (step 3)
      scenes/<scene>.py    one Blender model script per scene                                 (step 5)
      characters/<x>.json  one re-bind spec per character model                               (step 6)
      build/               everything generated: FBX, layouts, voices, music, registries     (reproducible, not versioned)
      qa/                  playtest screenshots and reports                                   (step 9)

Every step is a function `step_xxx(story, editor, ...)`; `si.py` is the command line for them.  Steps cache by content:
a character or scene is rebuilt only when its spec / script (or the tool behind it) changed.
"""
import glob
import hashlib
import json
import os
import re
import subprocess
import time

from . import chars, fonts, level, project, script, synth, voice

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(TOOLS))
PARAMS = os.path.join(os.path.dirname(TOOLS), "params")
RUN_SCENE = os.path.join(TOOLS, "blender", "run_scene.py")
SCENE_SPACING = 40000.0          # cm between the origins of two scenes of one level (they never see each other)


class StoryError(RuntimeError):
    pass


def camel(s):
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", str(s)) if p]
    return "".join(p[:1].upper() + p[1:] for p in parts) or "Story"


def quality(tier=None):
    with open(os.path.join(PARAMS, "quality.json"), encoding="utf-8") as f:
        q = json.load(f)
    return q["tiers"][tier or q["default"]]


def _read(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def _stamp(*parts):
    h = hashlib.sha1()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def _mtime(path):
    return int(os.path.getmtime(path)) if os.path.exists(path) else 0


class Story:
    def __init__(self, path):
        p = os.path.abspath(path)
        self.dir = p if os.path.isdir(p) else os.path.dirname(p)
        self.file = os.path.join(self.dir, "story.json")
        self.build_dir = os.path.join(self.dir, "build")
        self.reload()

    def reload(self):
        self.data = script.load(self.file) if os.path.exists(self.file) else {}
        self.settings = _read(os.path.join(self.dir, "settings.json"), {})
        self.id = self.data.get("id") or os.path.basename(self.dir)
        self.name = camel(self.id)
        self.root = "/Game/Stories/" + self.name
        self.map = "%s/Maps/L_%s" % (self.root, self.name)
        self.table = "%s/Data/DT_%s" % (self.root, self.name)
        self.tier = self.settings.get("tier", "pc")
        self.project = self.settings.get("project") or ("SI_" + self.name)
        return self

    def path(self, *a):
        return os.path.join(self.build_dir, *a)

    def scene_ids(self):
        return [s["id"] for s in self.data.get("scenes", [])]

    def scene_root(self, sid):
        """Content folder of one scene: scenes of a story may reuse mesh / material names with different content."""
        return "%s/Scenes/%s" % (self.root, camel(sid))

    def layout_path(self, sid):
        return self.path("scenes", sid, sid + ".layout.json")

    def layouts(self):
        """{scene id: layout} of the scenes that have been modelled, in story order."""
        out = {}
        for sid in self.scene_ids():
            lay = _read(self.layout_path(sid))
            if lay is not None:
                out[sid] = lay
        return out

    def models(self):
        return _read(self.path("models.json"), {})

    def audio(self):
        return _read(self.path("audio.json"), {})

    def require(self):
        if not self.data:
            raise StoryError("no story.json in %s" % self.dir)
        return self


# ----------------------------------------------------------------------------- step 3: the script
def duplicate_ids(st, lays=None):
    """Ids must be unique in the whole story (the Director finds actors by id): the same marker / prop id in two scenes,
    or an id that is also a character / scene / puzzle, is an error."""
    lays = st.layouts() if lays is None else lays
    seen, out = {}, []
    for c in st.data.get("characters", []):
        seen[c["id"]] = "character"
    for s in st.data.get("scenes", []):
        seen.setdefault(s["id"], "scene")
    for p in st.data.get("puzzles", []):
        seen.setdefault(p["id"], "puzzle")
    for sid, lay in lays.items():
        for kind in ("props", "markers", "lights", "texts"):
            for x in lay.get(kind, []):
                if x["id"] in seen:
                    out.append("ERROR id '%s' (%s of scene %s) is already used by %s: ids must be unique in the whole story" % (x["id"], kind[:-1], sid, seen[x["id"]]))
                else:
                    seen[x["id"]] = "%s of scene %s" % (kind[:-1], sid)
    return out


def check(st, log=print):
    """Validate the script without Unreal. -> (ok, problems, stats)"""
    st.require()
    lays = st.layouts()
    full = len(lays) == len(st.scene_ids())
    rows, problems = script.compile_story(st.data, layouts=list(lays.values()) if full else None, audio=None)
    problems += duplicate_ids(st, lays)
    for sid, lay in lays.items():                      # lettering in the scene: Text 3D has no fallback font
        for t in lay.get("texts", []):
            role = t.get("font", "title")
            miss = fonts.missing(t.get("text", ""), role if role in fonts.catalog() else "title")
            if miss:
                problems.append("ERROR scene %s, text '%s': the %s font cannot draw %s (Text 3D would leave a gap); use font=\"body\" or other words" % (
                    sid, t["id"], role, " ".join("'%s'" % c for c in miss)))
    for k in ("title", "subtitle", "intro", "credits"):
        miss = fonts.missing(st.data.get(k, ""), "body")
        if miss:
            problems.append("ERROR story.%s: the template fonts cannot draw %s" % (k, " ".join("'%s'" % c for c in miss)))
    if not full:
        problems.append("NOTE scenes not modelled yet (%s): ids of props / markers were not checked" %
                        ", ".join(s for s in st.scene_ids() if s not in lays))
    for s in st.scene_ids():
        if not os.path.exists(os.path.join(st.dir, "scenes", s + ".py")):
            problems.append("ERROR scene '%s' has no model script scenes/%s.py" % (s, s))
    known = set(script.model_registry(st.models()))
    specs = {os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(st.dir, "characters", "*.json"))}
    cat = voice.catalog()["voices"]
    for c in st.data.get("characters", []):
        m = c.get("model")
        if m and m not in known and m not in specs:
            problems.append("ERROR character %s: model '%s' is neither a template model nor a spec in characters/" % (c["id"], m))
        if not c.get("voice"):
            problems.append("WARN character %s has no voice: its lines will be silent" % c["id"])
        elif c["voice"] not in cat:
            problems.append("WARN character %s: voice '%s' is not in params/voices.json" % (c["id"], c["voice"]))
    stats = script.stats(st.data)
    ok = not any(p.startswith("ERROR") for p in problems)
    return ok, problems, stats


# ----------------------------------------------------------------------------- step 6: characters
def step_chars(st, ed, force=False, only=None, do_import=True, log=print):
    st.require()
    q = quality(st.tier)
    out = {}
    for f in sorted(glob.glob(os.path.join(st.dir, "characters", "*.json"))):
        stem = os.path.splitext(os.path.basename(f))[0]
        if only and stem not in only:
            continue
        spec = _read(f)
        base = os.path.dirname(f)
        model = spec.get("model") or stem
        spec["model"] = model
        spec.setdefault("name", "SK_" + camel(model))
        src = str(spec.get("source", ""))
        if src.startswith("lib:"):
            spec["source"] = chars.fetch(src[4:], log=log)
        elif src and not os.path.isabs(src):
            spec["source"] = os.path.join(base, src)
        if not os.path.exists(str(spec.get("source", ""))):
            raise StoryError("character '%s': the source model %s is missing. A model the author supplied is not part of the release "
                             "package: put the file there, or point \"source\" in %s at another model" % (model, os.path.normpath(str(spec.get("source", ""))), f))
        spec["out"] = st.path("chars", model)
        spec.setdefault("max_tris", q["character"]["max_tris"])
        spec.setdefault("max_texture", q["character"]["texture"])
        stamp = _stamp(json.dumps(spec, sort_keys=True, ensure_ascii=False), _mtime(chars.REBIND), _mtime(spec["source"]), do_import)
        sf = st.path("chars", model, ".stamp")
        have = st.models().get(model)
        if not force and os.path.exists(sf) and open(sf).read() == stamp and (not do_import or (have and ed.exists(have["mesh"]))):
            log("character %s: up to date" % model)
            out[model] = have
            continue
        rep, entry = chars.build(spec, st.root + "/Characters", st.path("models.json"), ed, do_import=do_import, log=log)
        lo, hi = q["character"]["tris_range"]
        if not (lo <= rep["tris"] <= hi):
            log("  WARN %s has %d triangles; the %s tier expects %d..%d" % (model, rep["tris"], st.tier, lo, hi))
        with open(sf, "w") as fh:
            fh.write(stamp)
        out[model] = entry or rep
    return out


# ----------------------------------------------------------------------------- step 5: scenes
def model_scene(st, sid, force=False, log=print):
    """Run the scene's Blender model script. -> (layout path, True when it actually ran)"""
    py = os.path.join(st.dir, "scenes", sid + ".py")
    if not os.path.exists(py):
        raise StoryError("scene '%s' has no model script: %s" % (sid, py))
    out = st.path("scenes", sid)
    lay = st.layout_path(sid)
    with open(py, encoding="utf-8") as f:
        src = f.read()
    stamp = _stamp(src, _mtime(os.path.join(TOOLS, "blender", "sibl.py")), st.tier)
    sf = os.path.join(out, ".stamp")
    if not force and os.path.exists(lay) and os.path.exists(sf) and open(sf).read() == stamp:
        return lay, False
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    r = subprocess.run([chars.find_blender(), "--background", "--factory-startup", "--python", RUN_SCENE, "--", py, out, "--tier", st.tier],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    res = [l for l in r.stdout.splitlines() if l.startswith("SIBL_RESULT:")]
    if not res or not os.path.exists(lay):
        raise StoryError("scene script %s failed:\n%s\n%s" % (py, "\n".join(r.stdout.splitlines()[-30:]), r.stderr[-1500:]))
    info = json.loads(res[-1][len("SIBL_RESULT:"):])
    if os.path.basename(info["layout"]) != sid + ".layout.json":
        raise StoryError("scenes/%s.py must save its layout as scene id '%s' (S.save_layout(out, \"%s\", ...))" % (sid, sid, sid))
    q = quality(st.tier)
    log("scene %s: %d meshes, %d props, %d markers, %d lights, %d triangles (%.0f s)" % (
        sid, info["meshes"], info["props"], info["markers"], info["lights"], info["tris"], time.time() - t0))
    if info["tris"] > q["scene_total_tris"]:
        log("  WARN scene %s has %d triangles; the %s tier budget is %d" % (sid, info["tris"], st.tier, q["scene_total_tris"]))
    with open(lay, encoding="utf-8") as fh:
        ld = json.load(fh)
    lamps = len(ld.get("lights", [])) + sum(1 for pr in ld.get("props", []) if pr.get("light"))
    if lamps > q["render"]["dynamic_lights_max"]:
        log("  WARN scene %s has %d dynamic lamps; the %s tier allows %d" % (sid, lamps, st.tier, q["render"]["dynamic_lights_max"]))
    with open(sf, "w") as fh:
        fh.write(stamp)
    return lay, True


def step_scenes(st, ed, force=False, only=None, do_import=True, log=print):
    st.require()
    out = {}
    for sid in st.scene_ids():
        if only and sid not in only:
            continue
        lay_path, ran = model_scene(st, sid, force, log)
        lay = level.load_layout(lay_path)
        if do_import:
            first = lay["meshes"][0]["name"] if lay.get("meshes") else None
            sroot = st.scene_root(sid)
            imported = st.path("scenes", sid, ".imported")
            stamp = open(os.path.join(st.path("scenes", sid), ".stamp")).read() + "|" + sroot
            done = os.path.exists(imported) and open(imported).read() == stamp
            if force or not done or (first and not ed.exists("%s/Meshes/%s" % (sroot, first))):
                _, rep = level.import_scene(ed, lay_path, sroot)
                with open(imported, "w") as fh:
                    fh.write(stamp)
                log("  imported %d meshes, %d materials into %s" % (len(rep["meshes"]), rep["materials"], sroot))
            else:
                log("scene %s: up to date" % sid)
        out[sid] = lay_path
    return out


# ----------------------------------------------------------------------------- step 4: voices and music
def music_names(story):
    names = []
    for _, b, _ in script.expand(story):
        if b.get("type") == "BGM" and b.get("sound") and b.get("layer") != "amb":
            names.append(b["sound"])
    if story.get("menu_bgm"):
        names.append(story["menu_bgm"])
    return sorted(set(names))


def step_audio(st, ed, force=False, do_import=True, log=print):
    """Voices for every spoken line + the background pieces the template library does not ship. -> audio map"""
    st.require()
    story = st.data
    audio = {}
    lines = script.voice_lines(story)
    files, failed = voice.synthesize(lines, st.path("voice"), log=log)
    if failed:
        log("  WARN %d lines have no voice (network?); run the step again" % len(failed))
    if do_import and files:
        audio.update(voice.import_sounds(ed, files, st.root + "/Audio/Voice", force=force, log=log))
    presets = synth.catalog()["bgm"]
    music = story.get("music") or {}
    pieces = {}
    for n in music_names(story):
        m = music.get(n) or {}
        if not m and script.library_sound("bgm", n):
            continue                                    # shipped with the template
        src = m.get("score") or m.get("preset", n)
        if isinstance(src, str) and src not in presets and not os.path.exists(os.path.join(st.dir, src)):
            log("  WARN music '%s': no preset or score of that name (presets: %s)" % (n, ", ".join(sorted(presets))))
            continue
        if isinstance(src, str) and src not in presets:
            src = os.path.join(st.dir, src)
        seed, bars = int(m.get("seed", 1)), int(m.get("bars", 16))
        name = "M_%s_%s" % (st.name, camel(n))
        wav = st.path("music", name + ".wav")
        stamp = _stamp(json.dumps(src, sort_keys=True, ensure_ascii=False) if isinstance(src, dict) else src, seed, bars, _mtime(synth.__file__))
        sf = wav + ".stamp"
        if force or not os.path.exists(wav) or not os.path.exists(sf) or open(sf).read() != stamp:
            os.makedirs(os.path.dirname(wav), exist_ok=True)
            synth.write_wav(wav, synth.bgm(src, seed, bars))
            with open(sf, "w") as fh:
                fh.write(stamp)
            log("composed %s (%s, seed %d, %d bars)" % (name, src if isinstance(src, str) else "score", seed, bars))
            pieces[n] = (name, wav, True)
        else:
            pieces[n] = (name, wav, False)
    if do_import and pieces:
        folder = st.root + "/Audio/BGM"
        fresh = {name: wav for _, (name, wav, new) in pieces.items() if new or force}
        stale = {name: wav for _, (name, wav, new) in pieces.items() if not (new or force)}
        got = {}
        if fresh:
            got.update(voice.import_sounds(ed, fresh, folder, force=True, loop=True, log=log))
        if stale:
            got.update(voice.import_sounds(ed, stale, folder, force=False, loop=True, log=log))
        for n, (name, _, _) in pieces.items():
            audio[n] = got[name]
    _write(st.path("audio.json"), audio)
    return audio


# ----------------------------------------------------------------------------- step 7 + 8: the level
def level_spec(st, audio=None):
    story = st.data
    lays = st.layouts()
    missing = [s for s in st.scene_ids() if s not in lays]
    if missing:
        raise StoryError("scenes not modelled yet: %s (run the scenes step first)" % ", ".join(missing))
    audio = audio if audio is not None else st.audio()
    scenes = []
    n = len(lays)
    for i, s in enumerate(story.get("scenes", [])):
        origin = s.get("origin") or [(i - (n - 1) / 2.0) * SCENE_SPACING, 0.0, 0.0]
        scenes.append({"id": s["id"], "origin": origin, "hidden": i > 0, "layout": lays[s["id"]], "root": st.scene_root(s["id"])})
    first = story["scenes"][0]
    lay0 = lays[first["id"]]
    q = quality(st.tier)
    bgm = story.get("menu_bgm")
    return {
        "map": st.map, "root": st.root,
        "sky": {"mood": first.get("mood") or lay0.get("mood", "day_clear"), "clouds": bool(story.get("clouds", True)) and bool(q["render"]["clouds"])},
        "ground": story.get("ground", lay0.get("ground")), "backdrop": story.get("backdrop", lay0.get("backdrop", "mountains")),
        "scenes": scenes,
        "cast": script.cast_spec(story, st.models()),
        "puzzles": story.get("puzzles", []),
        "director": {"beats": st.table, "title": story.get("title", st.id), "subtitle": story.get("subtitle", ""), "intro": story.get("intro", ""),
                     "credits": story.get("credits", ""), "menu": bool(story.get("menu", True)),
                     "menu_bgm": (audio.get(bgm) or script.library_sound("bgm", bgm)) if bgm else None,
                     "attract_delay": (story.get("booth") or {}).get("attract_delay"),
                     "title_font": story.get("title_font")},
    }


def step_level(st, ed, log=print):
    """Compile the script into the beats table and (re)build the level: scenes, cast, puzzles, Director, camera."""
    st.require()
    spec = level_spec(st)
    rows, problems = script.compile_story(st.data, layouts=[s["layout"] for s in spec["scenes"]], audio=st.audio())
    problems += duplicate_ids(st)
    for p in problems:
        log("  script:", p)
    if any(p.startswith("ERROR") for p in problems):
        raise StoryError("the script has errors; fix story.json and run again")
    ed.fill_table(st.root + "/Data", "DT_" + st.name, "/Game/SI/Data/S_SI_Beat", rows)
    r = level.build_level(ed, spec)
    for w in r.get("warnings", []):
        log("  WARN level:", w)
    log("level %s: %d beats, %d actors, scenes %s" % (st.map, len(rows), r["actors"], [s["id"] for s in r["scenes"]]))
    if r.get("nav"):
        log("  nav mesh: %d marks checked, %d cannot be walked to" % (r["nav"]["marks"], r["nav"]["unreachable"]))
    r["beats"] = len(rows)
    r["problems"] = problems
    return r


def step_build(st, ed, force=False, log=print):
    step_chars(st, ed, force, log=log)
    step_scenes(st, ed, force, log=log)
    step_audio(st, ed, force, log=log)
    return step_level(st, ed, log=log)


# ----------------------------------------------------------------------------- step 9: playtest
def open_map(ed, map_path):
    cur = ed.py("E.j(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name())")
    if str(cur).split(".")[0] != map_path:
        ed.py("E.level_sub().load_level(%r)\n'ok'" % map_path)
        time.sleep(1.0)


def step_qa(st, ed, out=None, speed=2.0, timeout=900.0, start=None, shots=True, log=print):
    from . import qa, sheet
    st.require()
    out = out or os.path.join(st.dir, "qa", "editor")
    if os.path.isdir(out):
        for f in glob.glob(os.path.join(out, "*.png")):
            os.remove(f)
    open_map(ed, st.map)
    r = qa.run(out, ed.port, timeout, speed, shots, 1280, start, log=log)
    sheets = []
    if shots:
        names = sorted(f for f in os.listdir(out) if f.lower().endswith(".png") and not f.startswith("_"))
        for i in range(0, len(names), 12):
            sheets.append(sheet.make(out, cols=4, width=480, out=os.path.join(out, "_sheet%d.png" % (i // 12 + 1)), files=names[i:i + 12]))
    r["sheets"] = sheets
    return r


# ----------------------------------------------------------------------------- step 10: release build
def normal_play(ed, map_path, log=print):
    """A level that goes into a release must start like a game: title menu first, nobody playing for the player.
    Opens the level and makes sure no playtest switch (autopilot, screenshot stops, start label) is left on its Director."""
    from . import qa
    open_map(ed, map_path)
    c = qa.UEMcp(port=ed.port)
    left, err = c.py(qa.EDITOR_SWITCHES)
    if err:
        raise StoryError("cannot inspect the Director of %s: %s" % (map_path, left))
    left = json.loads(left)
    if not left:
        raise StoryError("%s has no BP_SI_Director (build the level first)" % map_path)
    if any(o[1] or o[2] or o[3] != "None" for o in left):
        log("  WARN %s was saved with playtest switches on (autopilot); switching them off before the export" % map_path)
        if not qa.switches_off(c):
            raise StoryError("the playtest switches of %s could not be switched off; rebuild the level (si.py level)" % map_path)
        ed.py("E.level_sub().save_current_level()\n'ok'")
    return True


def export_dir(st):
    return os.path.join(ROOT, ".cache", "export", st.project)


def package_dir(st):
    return os.path.join(ROOT, ".cache", "pkg", st.project)


def render_cvars(tier=None):
    """The renderer settings of a quality tier (params/quality.json, "render") as project settings of the exported project."""
    r = quality(tier)["render"]
    lumen = r.get("gi", "lumen") == "lumen"
    cv = {"r.DynamicGlobalIlluminationMethod": "1" if lumen else "0",        # 1 = Lumen, 0 = none (sky light + lamps only)
          "r.ReflectionMethod": "1" if lumen else "2",                        # 1 = Lumen, 2 = screen space
          "r.Shadow.Virtual.Enable": "1" if r.get("shadows", "virtual") == "virtual" else "0"}
    sp = int(r.get("screen_percentage", 100))
    if sp != 100:
        cv["r.ScreenPercentage"] = str(sp)
    return cv


def step_export(st, ed, dest=None, log=print):
    st.require()
    story = st.data
    normal_play(ed, st.map, log=log)
    return project.export_project(ed, dest or export_dir(st), st.project, [st.map], title=story.get("title", st.project),
                                  description=story.get("subtitle", ""), extra_cvars=render_cvars(st.tier), log=log)


def step_package(st, dest=None, out=None, log=print):
    up = os.path.join(dest or export_dir(st), st.project + ".uproject")
    if not os.path.exists(up):
        raise StoryError("no exported project at %s (run the export step first)" % up)
    code, game, problems = project.package(up, out or package_dir(st))
    for p in problems[:20]:
        log("  ", p)
    if code != 0:
        raise StoryError("packaging failed with exit code %s; see %s" % (code, os.path.join(os.path.dirname(up), "Saved", "si_package.log")))
    log("packaged:", game)
    return game


def step_selftest(st, game=None, out=None, timeout=900.0, log=print):
    from . import sheet
    game = game or os.path.join(package_dir(st), "Windows")
    out = out or os.path.join(st.dir, "qa", "packaged")
    r = project.selftest(game, out, timeout, log=log)
    names = sorted(f for f in os.listdir(out) if f.lower().endswith(".png") and not f.startswith("_"))
    r["sheets"] = [sheet.make(out, cols=4, width=480, out=os.path.join(out, "_sheet%d.png" % (i // 12 + 1)), files=names[i:i + 12])
                   for i in range(0, len(names), 12)]
    return r


# ----------------------------------------------------------------------------- scaffolding
def new(path, sid, title="", text="", tier="pc", mode="auto"):
    os.makedirs(path, exist_ok=True)
    for d in ("scenes", "characters"):
        os.makedirs(os.path.join(path, d), exist_ok=True)
    if text or not os.path.exists(os.path.join(path, "story.txt")):
        with open(os.path.join(path, "story.txt"), "w", encoding="utf-8") as f:
            f.write(text)
    _write(os.path.join(path, "settings.json"), {"mode": mode, "tier": tier, "project": "SI_" + camel(sid)})
    sj = os.path.join(path, "story.json")
    if not os.path.exists(sj):
        _write(sj, {"id": sid, "title": title or sid, "subtitle": "", "intro": "", "credits": "", "player": "", "narrator": {"voice": "zh-CN-YunyangNeural"},
                    "characters": [], "scenes": [], "puzzles": [], "beats": []})
    with open(os.path.join(path, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("build/\nqa/\n")
    return Story(path)
