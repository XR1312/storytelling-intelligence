#!/usr/bin/env python3
"""Automated playtest (pipeline step 9, "AI自查").

Starts Play-In-Editor on the level that is open in the Unreal Editor, switches the story Director to
autopilot (the player character walks to every objective, interacts, answers choices, solves puzzles),
follows the Director's log and writes a report with one screenshot per beat:

    python qa.py --out <dir> [--timeout 300] [--speed 1.0] [--start <row>] [--no-shots] [--res 1280]

Screenshots are frame-accurate: at the telling moment of a beat (line fully typed, gesture at its peak ...)
the Director freezes game time and logs SI_QA_SHOT; this tool captures the game viewport and lets it go on.

The report lists every beat that ran, warnings (missing actors, moves that timed out and had to snap),
Blueprint runtime errors and whether the story reached its end without a soft lock.
"""
import argparse
import json
import os
import re
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from silib.uemcp import UEMcp, _save_images  # noqa: E402

SC = "SceneCaptureToolset.SceneCaptureToolset"
APP = "EditorToolset.EditorAppToolset"
LOG = "Engine.LogSubsystem"

DIRECTORS = r'''
import unreal, json
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
ds = []
if w:
    cls = unreal.load_asset("/Game/SI/Core/BP_SI_Director").generated_class()
    ds = list(unreal.GameplayStatics.get_all_actors_of_class(w, cls))
'''

# The QA switches must be on before the story's first beat, i.e. before PIE starts: they are set on the Director
# of the *editor* level (PIE copies it) and switched off again when the session has ended. (Not earlier: while a
# session runs the editor hands out no level actors, so a restore at that point silently does nothing - and a level
# saved with the autopilot on turns into a game that skips its title menu and plays itself.)
EDITOR_PREP = r'''
import unreal, json
U = unreal.EditorLoadingAndSavingUtils
cls = unreal.load_asset("/Game/SI/Core/BP_SI_Director").generated_class()
dirty = len(U.get_dirty_map_packages()) + len(U.get_dirty_content_packages())
old = []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if a.get_class() == cls:
        old.append([a.get_actor_label(), bool(a.get_editor_property("auto_pilot")), bool(a.get_editor_property("qa_shots")), str(a.get_editor_property("start_label"))])
        a.set_editor_property("auto_pilot", True)
        a.set_editor_property("qa_shots", %(shots)s)
        if %(start)r:
            a.set_editor_property("start_label", unreal.Name(%(start)r))
json.dumps({"dirty": dirty, "old": old})
'''

EDITOR_RESTORE = r'''
import unreal, json
n = 0
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if a.get_class().get_name().startswith("BP_SI_Director"):
        a.set_editor_property("auto_pilot", False)
        a.set_editor_property("qa_shots", False)
        a.set_editor_property("start_label", unreal.Name("None"))
        n += 1
n
'''

# what a level that is about to be exported must look like: [[label, auto_pilot, qa_shots, start_label]]
EDITOR_SWITCHES = r'''
import unreal, json
out = []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if a.get_class().get_name().startswith("BP_SI_Director"):
        out.append([a.get_actor_label(), bool(a.get_editor_property("auto_pilot")), bool(a.get_editor_property("qa_shots")), str(a.get_editor_property("start_label"))])
json.dumps(out)
'''

EDITOR_SAVE = "import unreal\nunreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)"

PIE_SETUP = DIRECTORS + r'''
out = {"world": bool(w), "directors": len(ds)}
if w:
    if %(speed)r != 1.0:
        # same switch the Director uses to freeze for screenshots (the console "slomo" would fight with it)
        unreal.GameplayStatics.set_global_time_dilation(w, %(speed)r)
    try:      # keyboard focus to the game: closes editor drawers that would otherwise cover the captured viewport
        unreal.WidgetLibrary.set_focus_to_game_viewport()
    except Exception as e:
        out["focus"] = str(e)[:120]
json.dumps(out)
'''

PIE_ACK = DIRECTORS + r'''
for d in ds:
    d.set_editor_property("qa_hold", False)
len(ds)
'''

PIE_STATE = DIRECTORS + r'''
out = {"world": bool(w)}
if ds:
    d = ds[0]
    out.update(running=bool(d.get_editor_property("running")), waiting=bool(d.get_editor_property("waiting")),
               kind=str(d.get_editor_property("wait_kind")), row=str(d.get_editor_property("c_row")),
               index=int(d.get_editor_property("index")))
if w:
    p = unreal.GameplayStatics.get_player_pawn(w, 0)
    if p:
        l = p.get_actor_location()
        out["player"] = [round(l.x), round(l.y), round(l.z)]
json.dumps(out)
'''

PATTERN = "SI_|Accessed None|Runtime Error|Infinite loop|runaway"
LOGDIR = "import unreal\nunreal.Paths.convert_relative_path_to_full(unreal.Paths.project_log_dir())"
# the editor throttles itself to a few frames per second when it is not the foreground window; a playtest needs real time
THROTTLE = r"""
import unreal
s = unreal.find_object(None, "/Script/UnrealEd.Default__EditorPerformanceSettings")
old = bool(s.get_editor_property("bThrottleCPUWhenNotForeground"))
s.set_editor_property("bThrottleCPUWhenNotForeground", %s)
old
"""

# ... and to three frames per second when all its windows are minimised, whatever the setting above says. A story played
# at 3 fps looks like a soft lock (a six-second line takes minutes). So: a minimised editor window is put back - behind
# all other windows and without taking the keyboard focus (Windows only; elsewhere the frame rate check below reports it).
UNMINIMISE = r"""
import ctypes, os, sys
n = 0
if sys.platform == "win32":
    u = ctypes.windll.user32
    pid = os.getpid()
    found = []
    def each(hwnd, _):
        p = ctypes.c_ulong()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(hwnd) and u.IsIconic(hwnd):
            found.append(hwnd)
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(each), 0)
    for hwnd in found:
        u.ShowWindow(ctypes.c_void_p(hwnd), 4)                                        # SW_SHOWNOACTIVATE
        u.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(1), 0, 0, 0, 0, 0x0013)   # HWND_BOTTOM, no move / size / activate
    n = len(found)
n
"""
FRAMES = "import unreal\nint(unreal.SystemLibrary.get_frame_count())"


class LogTail:
    """Follows the editor's log. Reading the log *file* costs the game nothing; asking the editor for log entries
    through MCP blocks its game thread for a few hundred milliseconds per call (the story would stutter), so that
    is only the fallback when the file cannot be found (editor on another machine)."""

    def __init__(self, c, marker):
        self.c, self.marker = c, marker
        self.path, self.pos, self.buf, self.seen = None, 0, b"", 0
        try:
            d, err = c.py(LOGDIR)
            if not err and d and os.path.isdir(str(d)):
                t_end = time.time() + 4.0
                while time.time() < t_end and self.path is None:
                    logs = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith(".log")), key=os.path.getmtime, reverse=True)
                    for f in logs[:3]:
                        with open(f, "rb") as fh:
                            data = fh.read()
                        i = data.rfind(marker.encode("ascii"))
                        if i >= 0:
                            self.path, self.pos = f, data.find(b"\n", i) + 1
                            break
                    else:
                        time.sleep(0.25)
        except OSError:
            self.path = None
        self.every = 0.08 if self.path else 0.6

    def lines(self):
        if self.path:
            with open(self.path, "rb") as fh:
                fh.seek(self.pos)
                data = fh.read()
            self.pos += len(data)
            self.buf += data
            parts = self.buf.split(b"\n")
            self.buf = parts.pop()
            return [x.decode("utf-8", "replace").rstrip("\r") for x in parts if re.search(PATTERN.encode("ascii"), x)]
        v, _, err = self.c.call(LOG, "GetLogEntries", {"maxEntries": 2000, "maxCharsPerEntry": 500, "pattern": PATTERN})
        if err or not isinstance(v, list):
            return []
        idx = max([i for i, e in enumerate(v) if self.marker in e] or [-1])
        v = v[idx + 1:] if idx >= 0 else []
        new, self.seen = v[self.seen:], len(v)
        return new


def _stamp(line):
    m = re.match(r"\[(\d+)\.(\d+)\.(\d+)-(\d+)\.(\d+)\.(\d+):(\d+)\]", line)
    if not m:
        return None
    h, mi, sec, ms = int(m.group(4)), int(m.group(5)), int(m.group(6)), int(m.group(7))
    return int(m.group(3)) * 86400 + h * 3600 + mi * 60 + sec + ms / 1000.0


def run(out_dir, port=8000, timeout=300.0, speed=1.0, shots=True, res=1280, start=None, log=print):
    os.makedirs(out_dir, exist_ok=True)
    if shots:
        # screenshots of an earlier run would mix with the new ones (row names shift when the script changes);
        # only files this module names itself are removed
        for f in os.listdir(out_dir):
            if re.match(r"^(\d{3}_.*|zzz_final|_sheet\d+)\.png$", f):
                os.remove(os.path.join(out_dir, f))
    c = UEMcp(port=port)
    c.call(APP, "StopPIE", {})
    marker = "SI_QA_MARK_" + uuid.uuid4().hex[:10]
    c.py("import unreal\nunreal.log(%r)\n" % marker)
    prep, err = c.py(EDITOR_PREP % {"shots": "True" if shots else "False", "start": start or ""})
    if err:
        raise RuntimeError("QA setup failed: %s" % prep)
    prep = json.loads(prep)
    if not prep["old"]:
        raise RuntimeError("the open level has no BP_SI_Director: nothing to play")
    if any(o[1] for o in prep["old"]):
        log("note: this level was saved with the autopilot switched on (an interrupted playtest?); it is switched off after this run")
    tail = LogTail(c, marker)
    throttle, terr = c.py(THROTTLE % "False")
    woke, werr = c.py(UNMINIMISE)
    if not werr and str(woke).isdigit() and int(woke) > 0:
        log("note: the editor window was minimised (Unreal then runs at 3 frames per second); it was put back behind the other windows")
        time.sleep(1.0)
    report = None
    try:
        report = _play(c, out_dir, timeout, speed, shots, res, tail, log)
    finally:
        c.call(APP, "StopPIE", {})
        restored = switches_off(c)
        if restored and (not prep["dirty"] or any(o[1] or o[2] for o in prep["old"])):
            c.py(EDITOR_SAVE)      # the level was clean before the run: leave it clean, with the switches off
        if not terr:
            c.py(THROTTLE % ("True" if str(throttle).lower() == "true" else "False"))
        if not restored:
            msg = "the playtest switches (autopilot) could not be switched off on the editor level: rebuild the level before exporting it"
            log("ERROR " + msg)
            if report is not None:
                report["errors"].append(msg)
        if report is not None:
            with open(os.path.join(out_dir, "qa_report.json"), "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=1)
    return report


def switches_off(c, tries=24):
    """Put the Director of the editor level back to normal play. True when the level is known to be clean."""
    for _ in range(tries):
        n, err = c.py(EDITOR_RESTORE)
        try:
            if not err and int(n) >= 1:
                left, err = c.py(EDITOR_SWITCHES)
                if not err and not any(o[1] or o[2] or o[3] != "None" for o in json.loads(left)):
                    return True
        except (TypeError, ValueError):
            pass
        time.sleep(0.25)               # the editor needs a moment after a session before it hands out level actors again
    return False


def _play(c, out_dir, timeout, speed, shots, res, tail, log):
    v, _, err = c.call(APP, "StartPIE", {"options": {"warmupSeconds": 0.3}})
    if err:
        raise RuntimeError("StartPIE failed: %s" % v)
    world = None
    for _ in range(40):
        worlds, _, _ = c.call(SC, "ListWorlds", {})
        pie = [w for w in (worlds or []) if w.get("worldType") in ("PIE", "Game")]
        if pie:
            world = pie[0]["world"]
            break
        time.sleep(0.25)
    if world is None:
        raise RuntimeError("no PIE world appeared")
    setup, err = c.py(PIE_SETUP % {"speed": speed})
    log("PIE started:", setup, "| log:", "file" if tail.path else "mcp")
    f0, e0 = c.py(FRAMES)
    t0 = time.time()
    time.sleep(1.5)
    f1, e1 = c.py(FRAMES)
    try:
        fps = (int(f1) - int(f0)) / max(time.time() - t0, 1e-3)
    except (TypeError, ValueError):
        fps = None
    if fps is not None and fps < 8.0:
        raise RuntimeError("the editor renders only %.1f frames per second, a playtest would look like a soft lock. Unreal throttles "
                           "itself when its window is minimised or the screen is locked: restore the editor window and run again" % fps)

    def capture(name):
        v, imgs, err = c.call(SC, "CaptureGameViewport", {"world": world, "maxResolution": res})
        if imgs:
            paths = _save_images(imgs, os.path.join(out_dir, name))
            return os.path.basename(paths[0]) if paths else None
        return None

    t0 = time.time()
    first = None
    beats, warnings, errors = [], [], []
    finished = False
    last_progress = time.time()
    while time.time() - t0 < timeout:
        time.sleep(tail.every)
        for e in tail.lines():
            msg = e.split("] ", 1)[-1] if "] " in e else e
            m = re.search(r"SI_BEAT (\S+) (\S+)", e)
            q = re.search(r"SI_QA_SHOT (\S+)", e)
            if m:
                st = _stamp(e)
                first = first if first is not None else st
                t = round(st - first, 2) if st is not None and first is not None else round(time.time() - t0, 2)
                beats.append({"n": len(beats) + 1, "row": m.group(1), "type": m.group(2), "t": t})
                last_progress = time.time()
            elif q:
                # the game is frozen on this beat's telling frame until we acknowledge
                rec = next((b for b in reversed(beats) if b["row"] == q.group(1)), None)
                if rec is not None and shots:
                    rec["shot"] = capture("%03d_%s_%s" % (rec["n"], re.sub(r"[^A-Za-z0-9_-]", "_", rec["row"]), rec["type"]))
                c.py(PIE_ACK)
                last_progress = time.time()
            elif "SI_WARN" in e or "SI_ERROR" in e:
                warnings.append(msg.strip())
            elif "SI_STORY_END" in e:
                finished = True
            elif "Accessed None" in e or "Runtime Error" in e or "Infinite loop" in e or "runaway" in e:
                errors.append(msg.strip()[:400])
        if finished:
            break
        if time.time() - last_progress > 75.0 / max(speed, 0.1):
            s, _ = c.py(PIE_STATE)
            try:
                state = json.loads(s) if isinstance(s, str) else (s or {})
            except Exception:
                state = {"raw": str(s)[:300]}
            errors.append("SOFT LOCK: no new beat for 75 s (game time); director state: %s" % json.dumps(state, ensure_ascii=False))
            break
    else:
        errors.append("TIMEOUT after %.0f s" % timeout)
    c.py(PIE_ACK)
    time.sleep(1.2)
    if shots:
        capture("zzz_final")
    # one more sweep so late errors are not lost
    for e in tail.lines():
        if "Accessed None" in e or "Runtime Error" in e:
            errors.append(e.split("] ", 1)[-1].strip()[:400])
        elif "SI_WARN" in e:
            warnings.append(e.split("] ", 1)[-1].strip())
    errors = list(dict.fromkeys(errors))
    warnings = list(dict.fromkeys(warnings))
    return {"finished": finished, "seconds": round(time.time() - t0, 1), "speed": speed, "beats_run": len(beats),
            "warnings": warnings, "errors": errors, "beats": beats}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=int(os.environ.get("UE_MCP_PORT", "8000")))
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--speed", type=float, default=1.0, help="time dilation; 3 plays the story three times faster")
    ap.add_argument("--res", type=int, default=1280)
    ap.add_argument("--start", default=None, help="row name to start from")
    ap.add_argument("--no-shots", action="store_true")
    a = ap.parse_args()
    r = run(a.out, a.port, a.timeout, a.speed, not a.no_shots, a.res, a.start)
    print("finished=%s beats=%d seconds=%s" % (r["finished"], r["beats_run"], r["seconds"]))
    for w in r["warnings"]:
        print("WARN ", w)
    for e in r["errors"]:
        print("ERROR", e)
    print("order:", " ".join("%s:%s" % (b["row"], b["type"]) for b in r["beats"]))
    sys.exit(0 if r["finished"] and not r["errors"] else 1)


if __name__ == "__main__":
    main()
