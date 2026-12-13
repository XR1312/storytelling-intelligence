#!/usr/bin/env python3
"""si — the command line of the Storytelling Intelligence pipeline (story text -> playable RPG story).

    python si.py new      <story dir> --id chengtian --title "记承天寺夜游" [--text story.txt] [--tier pc|mobile] [--mode auto|step]
    python si.py check    <story dir>                    validate the script (台本) without Unreal: ids, vocabulary, pacing
    python si.py fetch    <library>/<model>              download a character model of params/character_library.json
    python si.py chars    <story dir> [--force] [--only a,b] [--no-import]      step 6: characters -> standard skeleton -> Unreal
    python si.py scenes   <story dir> [--force] [--only a,b] [--no-import]      step 5: Blender model scripts -> Unreal
    python si.py audio    <story dir> [--force]                                 step 4: voices + background music -> Unreal
    python si.py level    <story dir>                                           step 7/8: beats table + level
    python si.py build    <story dir> [--force]          chars + scenes + audio + level
    python si.py qa       <story dir> [--speed 2] [--timeout 900] [--start <beat id>] [--no-shots]     step 9: automatic playtest
    python si.py export   <story dir> [--dest dir]       step 10a: cut a self-contained Unreal project (template + this story)
    python si.py package  <story dir> [--out dir]        step 10b: cook + package a Windows release build
    python si.py selftest <story dir> [--timeout 900]    step 10c: the packaged game plays itself; screenshots are collected
    python si.py status   <story dir>                    what has been built so far

All Unreal steps talk to the editor that has the storytelling template project open (MCP server, default port 8000,
or --port / UE_MCP_PORT).  Exit code 0 = the step succeeded.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from silib import story as S  # noqa: E402


def editor(args):
    from silib.ue import Editor
    return Editor(args.port, verbose=False)


def only(args):
    return [x for x in (args.only or "").split(",") if x] or None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=int(os.environ.get("UE_MCP_PORT", "8000")))
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("new")
    a.add_argument("story")
    a.add_argument("--id", required=True)
    a.add_argument("--title", default="")
    a.add_argument("--text", help="file with the story text")
    a.add_argument("--tier", default="pc", choices=["pc", "mobile"])
    a.add_argument("--mode", default="auto", choices=["auto", "step"])
    a = sub.add_parser("fetch")
    a.add_argument("ref")
    for name in ("check", "level", "status", "export", "package"):
        a = sub.add_parser(name)
        a.add_argument("story")
        if name == "export":
            a.add_argument("--dest")
        if name == "package":
            a.add_argument("--dest")
            a.add_argument("--out")
    for name in ("chars", "scenes"):
        a = sub.add_parser(name)
        a.add_argument("story")
        a.add_argument("--force", action="store_true")
        a.add_argument("--only")
        a.add_argument("--no-import", action="store_true")
    for name in ("audio", "build"):
        a = sub.add_parser(name)
        a.add_argument("story")
        a.add_argument("--force", action="store_true")
    a = sub.add_parser("qa")
    a.add_argument("story")
    a.add_argument("--speed", type=float, default=2.0)
    a.add_argument("--timeout", type=float, default=900.0)
    a.add_argument("--start")
    a.add_argument("--no-shots", action="store_true")
    a.add_argument("--out")
    a = sub.add_parser("selftest")
    a.add_argument("story")
    a.add_argument("--timeout", type=float, default=900.0)
    a.add_argument("--game")
    args = ap.parse_args()

    try:
        if args.cmd == "new":
            text = ""
            if args.text:
                with open(args.text, encoding="utf-8") as f:
                    text = f.read()
            st = S.new(args.story, args.id, args.title, text, args.tier, args.mode)
            print("new story workspace:", st.dir)
            return 0
        if args.cmd == "fetch":
            from silib import chars
            print(chars.fetch(args.ref))
            return 0
        st = S.Story(args.story)
        if args.cmd == "check":
            ok, problems, stats = S.check(st)
            for p in problems:
                print(p)
            print(json.dumps(stats, ensure_ascii=False))
            print("OK" if ok else "FAILED")
            return 0 if ok else 1
        if args.cmd == "status":
            lays = st.layouts()
            print(json.dumps({"id": st.id, "root": st.root, "map": st.map, "tier": st.tier, "project": st.project,
                              "scenes": {s: (s in lays) for s in st.scene_ids()}, "models": sorted(st.models()),
                              "sounds": len(st.audio()), "export": os.path.isdir(S.export_dir(st)),
                              "package": os.path.isdir(os.path.join(S.package_dir(st), "Windows"))}, ensure_ascii=False, indent=1))
            return 0
        if args.cmd == "chars":
            S.step_chars(st, None if args.no_import else editor(args), args.force, only(args), not args.no_import)
        elif args.cmd == "scenes":
            S.step_scenes(st, None if args.no_import else editor(args), args.force, only(args), not args.no_import)
        elif args.cmd == "audio":
            S.step_audio(st, editor(args), args.force)
        elif args.cmd == "level":
            S.step_level(st, editor(args))
        elif args.cmd == "build":
            S.step_build(st, editor(args), args.force)
        elif args.cmd == "qa":
            r = S.step_qa(st, editor(args), args.out, args.speed, args.timeout, args.start, not args.no_shots)
            print("finished=%s beats=%d seconds=%s" % (r["finished"], r["beats_run"], r["seconds"]))
            for w in r["warnings"]:
                print("WARN ", w)
            for e in r["errors"]:
                print("ERROR", e)
            for s in r.get("sheets", []):
                print("sheet", s)
            return 0 if r["finished"] and not r["errors"] else 1
        elif args.cmd == "export":
            r = S.step_export(st, editor(args), args.dest)
            print(json.dumps({k: r[k] for k in ("project", "copied", "mb", "plugins", "missing")}, ensure_ascii=False))
        elif args.cmd == "package":
            S.step_package(st, args.dest, args.out)
        elif args.cmd == "selftest":
            r = S.step_selftest(st, args.game, timeout=args.timeout)
            print(json.dumps({k: r[k] for k in ("menu", "finished", "exit", "seconds", "screenshots", "warnings", "errors") if k in r}, ensure_ascii=False))
            for s in r.get("sheets", []):
                print("sheet", s)
            return 0 if r["finished"] and not r["errors"] else 1
        return 0
    except S.StoryError as e:
        print("ERROR", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
