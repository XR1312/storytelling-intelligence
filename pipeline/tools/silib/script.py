"""Pipeline step 3 (台本): validate a story script and compile it into Director beats (rows of S_SI_Beat).

story.json (written by the LLM, reviewed by the user):
{
  "id": "chengtiansi", "title": "记承天寺夜游", "subtitle": "...", "intro": "...", "credits": "...",
  "player": "sushi",
  "characters": [{"id": "sushi", "name": "苏轼", "voice": "zh-CN-YunjianNeural", "model": "...", "at": "m_bed", ...}],
  "scenes":     [{"id": "bedroom", "name": "卧房", "mood": "indoor_warm", ...}],
  "puzzles":    [{"id": "pz_poem", "kind": "Order", "props": {...}}],
  "beats":      [{"type": "Say", "actor": "sushi", "to": "zhang", "text": "...", "shot": "MCU", "expr": "happy"}, ...]
}

Beat keys: type, id (label), actor, target (aliases: to, at), text, sound, wait, duration; everything else is a
parameter of that beat type (see BEATS). Macros (Scene / Interact / Reach / Puzzle) expand to several beats.
"""
import hashlib
import json
import math
import os
import re

try:
    from . import fonts
except ImportError:                       # run as a plain script
    import fonts

HERE = os.path.dirname(os.path.abspath(__file__))
PARAMS_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "params")

SHOTS = ["CU", "MCU", "MS", "FS", "WS", "EST", "LOW", "HIGH", "TOP", "BACK", "SIDE", "OTS", "TWO", "POV", "CAM", "FREE", "PLAYER"]
MOVES = ["PushIn", "PullOut", "OrbitL", "OrbitR", "CraneUp", "CraneDown", "PanL", "PanR", "TiltUp", "TiltDown", "TruckL", "TruckR"]
MOODS = ["day_clear", "golden_hour", "sunset", "dusk", "night_moon", "night_dark", "overcast", "indoor_warm", "dream"]
EMOTES = ["exclaim", "question", "dots", "heart", "anger", "sweat", "music", "idea", "sleep", "star", "cry", "laugh", "gloom", "shock"]
EXPRS = ["neutral", "happy", "laugh", "angry", "sad", "cry", "surprised", "confused", "think", "shy", "awkward", "tired", "proud", "idea",
         "shock", "love", "speechless"]
PROP_EVENTS = ["show", "hide", "on", "off", "toggle", "open", "close", "rotate", "raise", "slide", "destroy", "emote", "stop",
               "activate", "solve", "reset", "mood", "moodtime"]
CAM = ["shot", "cam", "fixed", "blend", "az", "el", "dist", "fov", "focus", "flip", "move", "amount", "time", "follow"]
TITLE_FONTS = ["title", "display", "fun"]      # story.title_font: the font of the title screen and the title cards

# type -> (required fields, optional fields, parameters)
BEATS = {
    "Say":           (["actor", "text"], ["target", "sound", "duration"], CAM + ["name", "expr", "gesture", "noface"]),
    "Narrate":       (["text"], ["actor", "target", "sound", "duration"], CAM),
    "Choice":        ([], ["text"], ["opt1", "opt2", "opt3", "opt4", "goto1", "goto2", "goto3", "goto4", "flag", "auto"]),
    "Shot":          ([], ["actor", "target", "duration"], CAM),
    "CameraRelease": ([], [], ["blend"]),
    "Move":          (["actor", "target"], [], ["run", "radius", "noface"]),
    "Face":          (["actor", "target"], ["duration"], []),
    "LookAt":        (["actor"], ["target"], []),
    "Gesture":       (["actor"], [], ["gesture"]),
    "Expression":    (["actor"], [], ["expr"]),
    "Emote":         (["actor"], [], ["emote"]),
    "Teleport":      (["actor", "target"], [], []),
    "Show":          (["actor"], [], []),
    "Hide":          (["actor"], [], []),
    "Event":         (["actor"], [], ["event", "param"]),
    "Objective":     ([], ["text", "target"], []),
    "WaitInteract":  (["target"], ["text"], ["waypoint", "keep"]),
    "WaitReach":     (["target"], [], ["radius", "waypoint"]),
    "WaitPuzzle":    (["target"], ["text"], ["waypoint"]),
    "Control":       ([], [], ["on"]),
    "Wait":          (["duration"], [], []),
    "WaitAdvance":   ([], [], []),
    "Goto":          (["target"], [], []),
    "Branch":        (["target"], [], ["flag", "equals", "min", "not"]),
    "SetFlag":       ([], [], ["flag", "value", "add"]),
    "Give":          (["text"], [], ["item"]),
    "BGM":           ([], ["sound"], ["fade", "volume", "layer"]),
    "SFX":           (["sound"], ["actor"], ["volume"]),
    "Mood":          ([], [], ["mood", "time"]),
    "Fade":          ([], ["duration"], ["to"]),
    "Title":         (["text"], ["duration"], ["sub"]),
    "Toast":         (["text"], ["duration"], []),
    "Label":         ([], [], []),
    "End":           ([], [], []),
}
MACROS = ["Scene", "Interact", "Reach", "Puzzle"]
INTERACTIVE = {"WaitInteract", "WaitReach", "WaitPuzzle", "Choice"}
ALIASES = {"to": "target", "at": "target", "label": "target", "puzzle": "target"}
BUILTIN_MODELS = {
    "mannequin_manny": "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple",
    "mannequin_quinn": "/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple",
    "npc_basic": "/Game/SI/Characters/NPC/SK_SI_NPC",
}


def gestures():
    try:
        with open(os.path.join(PARAMS_DIR, "gestures.json"), encoding="utf-8") as f:
            return sorted(json.load(f).keys())
    except OSError:
        return []


_AUDIO = None


def audio_catalog():
    """params/audio.json: the sounds every project has (the template's audio library)."""
    global _AUDIO
    if _AUDIO is None:
        try:
            with open(os.path.join(PARAMS_DIR, "audio.json"), encoding="utf-8") as f:
                _AUDIO = json.load(f)
        except OSError:
            _AUDIO = {}
    return _AUDIO


def library_sound(kind, name):
    """Asset path of a library sound, or None. kind: sfx | amb | bgm; names are not case sensitive."""
    cat = audio_catalog()
    for k in cat.get(kind, {}):
        if k.lower() == str(name).lower():
            if kind == "bgm" and k not in cat.get("template_bgm", []):
                return None                      # a preset that is composed per story, not shipped with the template
            return cat["paths"][kind].replace("<name>", k)
    return None


def voice_key(voice, text, rate="+0%", pitch="+0Hz"):
    """Stable asset name of a synthesized line: same voice + text -> same file (cache across runs)."""
    h = hashlib.sha1(("%s|%s|%s|%s" % (voice, rate, pitch, text)).encode("utf-8")).hexdigest()[:10]
    return "V_" + h


def _s(v):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def _norm(b):
    """Canonical form of one authored beat: aliases resolved, Choice options flattened."""
    b = dict(b)
    for a, k in ALIASES.items():
        if a == "to" and b.get("type") == "Fade":
            continue                      # Fade: to = target opacity of the black screen (1 = black)
        if a in b:
            if k in b and b[k] != b[a]:
                raise ValueError("beat has both '%s' and '%s'" % (a, k))
            b[k] = b.pop(a)
    if "options" in b:
        for i, o in enumerate(b.pop("options")[:4]):
            if isinstance(o, str):
                o = {"text": o}
            b["opt%d" % (i + 1)] = o.get("text", "")
            if o.get("goto"):
                b["goto%d" % (i + 1)] = o["goto"]
    return b


def expand(story):
    """Authored beats -> list of (row_name, canonical beat, source index). Macros become several beats."""
    scenes = [s["id"] for s in story.get("scenes", [])]
    out = []
    first_scene = True
    for i, raw in enumerate(story.get("beats", [])):
        b = _norm(raw)
        t = b.get("type")
        base = b.get("id") or "b%03d" % (i + 1)
        if t not in MACROS:
            out.append((base, b, i))
            continue
        sub = []
        if t == "Scene":
            fade = float(b.get("fade", 1.0))
            if not first_scene:
                sub.append({"type": "Fade", "to": 1, "duration": fade, "wait": True})
            else:
                sub.append({"type": "Fade", "to": 1, "duration": 0.01, "wait": False})
            sub.append({"type": "CameraRelease", "blend": 0})
            sub.append({"type": "Objective", "text": ""})
            for sid in scenes:
                sub.append({"type": "Show" if sid == b.get("scene") else "Hide", "actor": sid})
            for who in b.get("hide", []):
                sub.append({"type": "Hide", "actor": who})
            for who, where in (b.get("place") or {}).items():
                sub.append({"type": "Teleport", "actor": who, "target": where})
                sub.append({"type": "Show", "actor": who})
            for who in b.get("show", []):
                sub.append({"type": "Show", "actor": who})
            if b.get("mood"):
                sub.append({"type": "Mood", "mood": b["mood"], "time": 0})
            if "bgm" in b:
                sub.append({"type": "BGM", "sound": b["bgm"] or None, "fade": 1.5})
            if "amb" in b:
                sub.append({"type": "BGM", "sound": b["amb"] or None, "layer": "amb", "fade": 1.5})
            if b.get("shot"):
                sh = dict(b["shot"]) if isinstance(b["shot"], dict) else {"shot": b["shot"]}
                sh.setdefault("actor", story.get("player", "player"))
                sub.append(dict({"type": "Shot"}, **sh))
            sub.append({"type": "Wait", "duration": 0.35})
            sub.append({"type": "Fade", "to": 0, "duration": max(fade, 0.6), "wait": not b.get("title")})
            if b.get("title"):
                sub.append({"type": "Title", "text": b["title"], "sub": b.get("sub", ""), "duration": float(b.get("title_time", 3.2)), "wait": True})
            first_scene = False
        elif t == "Interact":
            if b.get("objective"):
                sub.append({"type": "Objective", "text": b["objective"], "target": b["target"]})
            w = {"type": "WaitInteract", "target": b["target"], "text": b.get("prompt", b.get("text", ""))}
            for k in ("waypoint", "keep"):
                if k in b:
                    w[k] = b[k]
            sub.append(w)
            sub.append({"type": "Objective", "text": ""})
        elif t == "Reach":
            if b.get("objective"):
                sub.append({"type": "Objective", "text": b["objective"], "target": b["target"]})
            w = {"type": "WaitReach", "target": b["target"]}
            for k in ("waypoint", "radius"):
                if k in b:
                    w[k] = b[k]
            sub.append(w)
            sub.append({"type": "Objective", "text": ""})
        elif t == "Puzzle":
            sub.append({"type": "WaitPuzzle", "target": b["target"], "text": b.get("objective", b.get("text", ""))})
            sub.append({"type": "Objective", "text": ""})
        for j, sb in enumerate(sub):
            # the first row of a macro carries the label so Goto / Choice can jump to it
            out.append((base if j == 0 else "%s_%d" % (base, j), _norm(sb), i))
    return out


def ids_of(story, layouts=()):
    """Everything a beat may refer to: {id: kind}."""
    ids = {"player": "character"}
    for c in story.get("characters", []):
        ids[c["id"]] = "character"
    for s in story.get("scenes", []):
        ids[s["id"]] = "scene"
    for p in story.get("puzzles", []):
        ids[p["id"]] = "puzzle"
    for lay in layouts:
        for p in lay.get("props", []):
            ids[p["id"]] = "prop"
        for l in lay.get("lights", []):
            ids[l["id"]] = "light"
        for m in lay.get("markers", []):
            ids[m["id"]] = "marker"
        for t in lay.get("texts", []):
            ids[t["id"]] = "text"
    return ids


def compile_story(story, layouts=None, audio=None, root=None):
    """-> (rows, problems). rows are ready for the S_SI_Beat DataTable; problems are 'ERROR ...' / 'WARN ...' strings.
    layouts: scene layouts (dicts) for id checking (None = skip that check).
    audio:   {logical sound name or voice key: asset path} of imported sounds (None = no sound column)."""
    problems = []
    rows = []
    try:
        beats = expand(story)
    except (ValueError, KeyError, TypeError) as e:
        return [], ["ERROR cannot read beats: %s" % e]
    ids = ids_of(story, layouts or [])
    marks = {m["id"]: m for lay in (layouts or []) for m in lay.get("markers", [])}
    chars = {c["id"]: c for c in story.get("characters", [])}
    player = story.get("player")
    if not player or player not in chars:
        problems.append("ERROR story.player must name one of the characters (the character the audience plays)")
    if story.get("title_font") and story["title_font"] not in TITLE_FONTS:
        problems.append("ERROR story.title_font '%s' is not one of %s" % (story["title_font"], ", ".join(TITLE_FONTS)))
    for line in str(story.get("intro") or "").split("\n"):
        width = sum(1.0 if ord(ch) > 0x2E7F else 0.55 for ch in line)       # full-width characters count 1, Latin about half
        if width > 20:
            problems.append("WARN story.intro: the line '%s…' is about %d characters wide; the title screen wraps after 20 "
                            "(break it yourself with \\n so no single character is left on a line of its own)" % (line[:10], round(width)))
    names = [n for n, _, _ in beats]
    dup = {n for n in names if names.count(n) > 1}
    for n in sorted(dup):
        problems.append("ERROR duplicate beat id: %s" % n)
    labels = set(names)
    gest = set(gestures())
    narrator = (story.get("narrator") or {})

    def err(row, msg):
        problems.append("ERROR %s: %s" % (row, msg))

    def warn(row, msg):
        problems.append("WARN %s: %s" % (row, msg))

    def who(row, v, kinds, what):
        if v == player:
            return "player"
        if layouts is not None and v not in ids:
            err(row, "%s '%s' does not exist (characters, props, markers, scenes and puzzles must be declared)" % (what, v))
        elif v in ids and kinds and ids[v] not in kinds:
            err(row, "%s '%s' is a %s, expected %s" % (what, v, ids[v], "/".join(kinds)))
        return v

    for row, b, src in beats:
        t = b.get("type")
        if t not in BEATS:
            err(row, "unknown beat type '%s' (known: %s)" % (t, ", ".join(list(BEATS) + MACROS)))
            continue
        req, opt, par = BEATS[t]
        for k in req:
            if b.get(k) in (None, ""):
                err(row, "%s needs '%s'" % (t, k))
        r = {"Name": row, "Type": t, "Actor": "None", "Target": "None", "Text": "", "Sound": "None", "bWait": bool(b.get("wait", True)),
             "Duration": float(b.get("duration", 0.0) or 0.0), "Params": {}}
        if b.get("actor"):
            kinds = ("character",) if t in ("Say", "Move", "Face", "LookAt", "Gesture", "Expression", "Emote") else None
            r["Actor"] = who(row, b["actor"], kinds, "actor")
        if b.get("target"):
            if t in ("Goto", "Branch"):
                if b["target"] not in labels:
                    err(row, "jump target '%s' is not the id of any beat" % b["target"])
                r["Target"] = b["target"]
            else:
                kinds = ("puzzle",) if t == "WaitPuzzle" else None
                r["Target"] = who(row, b["target"], kinds, "target")
        if b.get("text") is not None:
            r["Text"] = str(b["text"])
        for k, v in b.items():
            if k in ("type", "id", "actor", "target", "text", "sound", "wait", "duration", "note"):
                continue
            if k not in par:
                warn(row, "'%s' is not a parameter of %s (ignored by the Director)" % (k, t))
            if v is None:
                continue
            r["Params"][k] = _s(v)
        P = r["Params"]
        # ---- vocabulary checks
        if "shot" in P and P["shot"] not in SHOTS:
            err(row, "unknown shot '%s' (known: %s)" % (P["shot"], ", ".join(SHOTS)))
        if P.get("shot") == "CAM" and not P.get("cam"):
            err(row, "shot CAM needs cam=<camera marker id>")
        if "cam" in P:
            who(row, P["cam"], ("marker",), "camera marker")
            mk = marks.get(P["cam"]) or {}
            if mk.get("fov") and "fov" not in P:          # the lens chosen where the camera marker was placed
                P["fov"] = _s(mk["fov"])
            if mk.get("focus") and "focus" not in P and P.get("fixed") == "1":      # ... and what it was aimed at
                P["focus"] = _s(mk["focus"])
        if P.get("fixed") == "1" and P.get("shot") != "CAM":
            warn(row, "fixed=true only applies to shot CAM (a camera marker)")
        if "move" in P and P["move"] not in MOVES:
            err(row, "unknown camera move '%s' (known: %s)" % (P["move"], ", ".join(MOVES)))
        if "mood" in P and P["mood"] not in MOODS:
            err(row, "unknown mood '%s' (known: %s)" % (P["mood"], ", ".join(MOODS)))
        if "emote" in P and P["emote"] not in EMOTES:
            err(row, "unknown emote '%s' (known: %s)" % (P["emote"], ", ".join(EMOTES)))
        if "expr" in P and P["expr"] not in EXPRS:
            err(row, "unknown expression '%s' (known: %s)" % (P["expr"], ", ".join(EXPRS)))
        if "gesture" in P and gest and P["gesture"] not in gest and P["gesture"] != "stop":
            err(row, "unknown gesture '%s' (known: %s)" % (P["gesture"], ", ".join(sorted(gest))))
        if t == "Gesture" and not P.get("gesture"):
            err(row, "Gesture needs gesture=<name>")
        if t == "Event":
            if not P.get("event"):
                err(row, "Event needs event=<name>")
            elif P["event"] not in PROP_EVENTS:
                warn(row, "event '%s' is not one of the built-in events (%s)" % (P["event"], ", ".join(PROP_EVENTS)))
        if t == "Choice":
            n = len([k for k in P if k.startswith("opt")])
            if n < 2:
                err(row, "Choice needs at least two options")
            for k in [k for k in P if k.startswith("goto")]:
                if P[k] not in labels:
                    err(row, "choice %s '%s' is not the id of any beat" % (k, P[k]))
        if t in ("Say", "Narrate") and len(r["Text"]) > 64:
            warn(row, "line has %d characters: split lines longer than ~60 so they fit the dialogue box and the voice stays lively" % len(r["Text"]))
        if t == "Title" and len(r["Text"].replace(" ", "")) > 9:
            warn(row, "title has %d characters: more than 9 is drawn smaller; move detail into the subtitle (sub)" % len(r["Text"]))
        for txt in ([r["Text"]] if t in ("Say", "Narrate", "Title", "Toast", "Objective", "Choice", "Give") else []) + [P[k] for k in P if k.startswith("opt") or k in ("sub", "name")]:
            miss = fonts.missing(txt, "body")
            if miss:
                err(row, "the template fonts cannot draw %s: rewrite the text (it would show as empty boxes)" % " ".join("'%s'" % c for c in miss))
        # ---- sound
        snd = b.get("sound")
        if t in ("Say", "Narrate") and not snd:
            c = chars.get(b.get("actor")) if t == "Say" else None
            voice = (c or {}).get("voice") if t == "Say" else narrator.get("voice")
            if voice and r["Text"]:
                src_c = c or narrator
                snd = voice_key(voice, r["Text"], src_c.get("rate", "+0%"), src_c.get("pitch", "+0Hz"))
        if snd and audio is not None:
            kind = "sfx" if t == "SFX" else (("amb" if P.get("layer") == "amb" else "bgm") if t == "BGM" else None)
            if snd in audio:
                r["Sound"] = audio[snd]
            elif kind and library_sound(kind, snd):
                r["Sound"] = library_sound(kind, snd)
            else:
                warn(row, "sound '%s' has not been generated / imported yet" % snd)
        rows.append(r)
    problems += lint(story, beats)
    return rows, problems


def lint(story, beats=None):
    """The 'not a slide show' check (台本不能是播PPT): interaction density, camera and acting variety."""
    beats = beats if beats is not None else expand(story)
    out = []
    lines = [b for _, b, _ in beats if b.get("type") in ("Say", "Narrate")]
    inter = [b for _, b, _ in beats if b.get("type") in INTERACTIVE]
    if not lines:
        return out
    need = max(3, len(lines) // 10)
    if len(inter) < need:
        out.append("ERROR interaction: %d interactive beats (WaitInteract / WaitReach / WaitPuzzle / Choice) for %d lines; need at least %d — "
                   "let the player walk somewhere, pick something up, solve something or choose" % (len(inter), len(lines), need))
    run, worst, worst_at = 0, 0, None
    for name, b, _ in beats:
        if b.get("type") in ("Say", "Narrate"):
            run += 1
            if run > worst:
                worst, worst_at = run, name
        elif b.get("type") in INTERACTIVE or b.get("type") == "Goto":
            run = 0                                  # a Goto ends a branch: the lines after it belong to another path
    if worst > 9:
        out.append("ERROR pacing: %d lines in a row without any interaction (ending at %s); break it up (max 9)" % (worst, worst_at))
    elif worst > 6:
        out.append("WARN pacing: %d lines in a row without interaction (ending at %s)" % (worst, worst_at))
    types = {b.get("type") for _, b, _ in beats}
    if not ({"WaitPuzzle"} & types):
        out.append("WARN no puzzle in this story: consider one of the puzzle templates (Sequence / Toggle / Code / Order)")
    shots = [b.get("shot") for _, b, _ in beats if b.get("shot")]
    if len(set(shots)) < 4:
        out.append("WARN camera: only %d different shots; use the shot vocabulary (wide to establish, OTS / MCU for dialogue, CU for emotion)" % len(set(shots)))
    moves = [b for _, b, _ in beats if b.get("move")]
    if len(moves) < 2:
        out.append("WARN camera: fewer than two camera moves (PushIn / OrbitL / CraneUp ...)")
    acted = [b for b in lines if b.get("gesture") or b.get("expr")] + [b for _, b, _ in beats if b.get("type") in ("Gesture", "Expression", "Emote")]
    if len(acted) * 4 < len(lines):
        out.append("WARN acting: only %d gestures / expressions for %d lines; characters should not just stand and talk" % (len(acted), len(lines)))
    if not ({"Move"} & types):
        out.append("WARN staging: no character ever walks (Move)")
    if not ({"Mood", "BGM"} & types):
        out.append("WARN no Mood / BGM beat: lighting and music never change")
    # two characters on one marker stand inside each other
    player = story.get("player")
    reach = {b.get("target") for _, b, _ in beats if b.get("type") == "WaitReach"}
    start = {c.get("at"): c["id"] for c in story.get("characters", []) if c.get("at")}
    for name, b, _ in beats:
        if b.get("type") in ("Move", "Teleport") and b.get("actor") not in (player, "player") and b.get("target") in reach:
            out.append("WARN %s: %s goes to '%s', which is also where the player is sent (WaitReach): they would stand inside each other; "
                       "give the character a marker of its own next to it" % (name, b.get("actor"), b.get("target")))
    # a character sent ahead with wait=false may still be on its way when the player arrives: it must be put on its
    # mark (a Move that waits) before it turns and talks, or the shot is framed on wherever it happens to be
    ahead, passed = {}, set()
    for name, b, _ in beats:
        t, a = b.get("type"), b.get("actor")
        if t == "Move" and b.get("wait") is False:
            ahead[a] = (name, b.get("target"))
            passed.discard(a)
        elif t in ("Move", "Teleport", "Hide"):
            ahead.pop(a, None)
            passed.discard(a)
        elif t in ("WaitReach", "WaitInteract"):
            passed |= set(ahead)
        elif t in ("Say", "Face", "Gesture") and a in passed:
            out.append("WARN %s: %s was sent ahead with wait=false (%s) and the player's arrival does not wait for it; put a Move to '%s' "
                       "without wait=false before this beat, so it stands on its mark when it turns and talks" % (name, a, ahead[a][0], ahead[a][1]))
            passed.discard(a)
            ahead.pop(a, None)
    seen = {}
    for c in story.get("characters", []):
        if c.get("at"):
            if c["at"] in seen:
                out.append("WARN characters %s and %s both start at marker '%s'" % (seen[c["at"]], c["id"], c["at"]))
            seen[c["at"]] = c["id"]
    return out


def stats(story):
    beats = expand(story)
    c = {}
    for _, b, _ in beats:
        c[b.get("type")] = c.get(b.get("type"), 0) + 1
    lines = [b for _, b, _ in beats if b.get("type") in ("Say", "Narrate")]
    chars = sum(len(b.get("text", "")) for b in lines)
    return {"beats": len(beats), "lines": len(lines), "characters": chars, "interactive": sum(c.get(t, 0) for t in INTERACTIVE),
            "minutes_estimate": round((chars / 4.5 + 6 * sum(c.get(t, 0) for t in INTERACTIVE) + 2 * len(beats) * 0.3) / 60.0, 1), "by_type": c}


def voice_lines(story):
    """Every spoken line that needs TTS: [{key, voice, rate, pitch, text, who}] (deduplicated)."""
    chars = {c["id"]: c for c in story.get("characters", [])}
    narrator = story.get("narrator") or {}
    seen, out = set(), []
    for _, b, _ in expand(story):
        if b.get("type") not in ("Say", "Narrate") or b.get("sound") or not b.get("text"):
            continue
        c = chars.get(b.get("actor")) if b["type"] == "Say" else narrator
        if not c or not c.get("voice"):
            continue
        key = voice_key(c["voice"], b["text"], c.get("rate", "+0%"), c.get("pitch", "+0Hz"))
        if key in seen:
            continue
        seen.add(key)
        out.append({"key": key, "voice": c["voice"], "rate": c.get("rate", "+0%"), "pitch": c.get("pitch", "+0Hz"), "text": b["text"],
                    "who": b.get("actor", "narrator")})
    return out


def model_registry(extra=None):
    """Character models a story can name: the template's own (pipeline/params/models.json, written by the character
    tool) plus `extra` = {model name or character id: asset path | {"mesh": ..., "capsule_half": ..., "stride": ...}}."""
    reg = {k: {"mesh": v} for k, v in BUILTIN_MODELS.items()}
    p = os.path.join(PARAMS_DIR, "models.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for k, v in json.load(f).items():
                reg[k] = dict(reg.get(k, {}), **v)
    for k, v in (extra or {}).items():
        reg[k] = dict(reg.get(k, {}), **(v if isinstance(v, dict) else {"mesh": v}))
    return reg


def cast_spec(story, models=None):
    """story characters -> cast entries of a level spec (mesh, capsule, stride, head framing, speeds)."""
    reg = model_registry(models)
    out = []
    for c in story.get("characters", []):
        player = c["id"] == story.get("player")
        e = {"id": c["id"], "name": c.get("name", c["id"]), "player": player, "at": c.get("at"), "hidden": bool(c.get("hidden", False))}
        m = reg.get(c["id"]) or reg.get(c.get("model") or "") or {}
        if m.get("mesh"):
            e["mesh"] = m["mesh"]
        scale = float(c.get("scale") or 1.0)
        if c.get("height"):          # metres; the model is scaled as a whole
            scale = float(c["height"]) * 100.0 / float(m.get("height_cm", 180.0))
        if abs(scale - 1.0) > 1e-3:
            e["scale"] = round(scale, 3)
        for k in ("capsule_half", "capsule_radius", "emote_z", "head_offset", "chin_z", "head_size", "body_top", "stride"):
            if m.get(k) is not None:
                e[k] = round(float(m[k]) * scale, 3)
        # shorter legs, shorter and quicker steps: natural walking speed goes with the square root of leg length
        stride = float(e.get("stride", scale))
        k = math.sqrt(max(stride, 0.05))
        e["stride"] = round(stride, 3)
        e["walk"] = round((300.0 if player else 150.0) * k)
        e["run"] = round((520.0 if player else 420.0) * k)
        for k in ("walk", "run", "emote_z", "capsule_half", "capsule_radius", "anim_class", "stride", "head_offset", "chin_z", "head_size", "body_top"):
            if c.get(k) is not None:
                e[k] = c[k]
        out.append(e)
    return out


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
