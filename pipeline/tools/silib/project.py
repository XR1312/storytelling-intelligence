"""Unreal project plumbing of the pipeline (step 7 "新建项目" and step 10 "打包为发行版").

    export_project(ed, dest, name, maps, ...)   copy everything a set of maps needs into a new, self-contained project
                                                (this is how the storytelling template and the story projects are cut
                                                out of an authoring project: no source code, Blueprint only)
    new_project(template_dir, dest, name, ...)  start a story project from the storytelling template
    package(uproject, out_dir, ...)             cook + stage + pak a Windows build with the engine's AutomationTool
    launch_editor(uproject, port)               open a project in the Unreal Editor with its MCP server on `port`

The projects are Blueprint only, but package() still needs the Visual Studio C++ toolchain: the template enables Text3D,
which the engine does not switch on by default, so AutomationTool compiles a game executable for the project.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import uuid

DEFAULT_ENGINE = r"C:\Program Files\Epic Games\UE_5.9"

CLOSURE = r'''
ar = unreal.AssetRegistryHelpers.get_asset_registry()
opt = unreal.AssetRegistryDependencyOptions(True, True, False, False, False)
seen, todo, other = set(), list(%(roots)r), set()
while todo:
    p = todo.pop()
    if p in seen:
        continue
    seen.add(p)
    for d in (ar.get_dependencies(p, opt) or []):
        d = str(d)
        if d.startswith("/Game/"):
            if d not in seen:
                todo.append(d)
        else:
            other.add(d)
P = unreal.Paths
E.j({"game": sorted(seen), "other": sorted(other),
     "content": P.convert_relative_path_to_full(P.project_content_dir()),
     "config": P.convert_relative_path_to_full(P.project_config_dir()),
     "engine": P.convert_relative_path_to_full(P.engine_dir()),
     "version": unreal.SystemLibrary.get_engine_version()})
'''

# renderer switches the template was tuned with; everything else comes from the authoring project so the look is the same
RENDER_OVERRIDES = {
    "r.AntiAliasingMethod": "4",                 # TSR: Lumen needs a temporal filter
    "r.DefaultFeature.AutoExposure": "False",    # exposure is driven by the mood table (BP_SI_Sky)
    "r.DefaultFeature.MotionBlur": "False",
    "r.DefaultFeature.LensFlare": "False",
    "r.DefaultFeature.LightUnits": "1",
    "r.CustomDepth": "1",
    "r.AllowStaticLighting": "False",
}


def engine_root(ed=None):
    """Engine directory (…/Engine). From the running editor when there is one, else UE_ROOT / the usual install paths."""
    if ed is not None:
        try:
            return os.path.normpath(ed.py("unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_dir())"))
        except Exception:
            pass
    cands = [os.environ.get("UE_ROOT"), os.path.expanduser(r"~\Epic Games\UE_5.9"), DEFAULT_ENGINE]
    cands += sorted(glob.glob(os.path.expanduser(r"~\Epic Games\UE_5*")) + glob.glob(r"C:\Program Files\Epic Games\UE_5*"), reverse=True)
    for c in cands:
        if c and os.path.exists(os.path.join(c, "Engine", "Build", "BatchFiles", "RunUAT.bat")):
            return os.path.join(c, "Engine")
        if c and os.path.exists(os.path.join(c, "Build", "BatchFiles", "RunUAT.bat")):
            return c
    raise RuntimeError("Unreal Engine not found: set UE_ROOT to the engine installation (the folder that contains Engine/)")


def plugin_index(engine):
    """{module name or content mount point: (plugin name, enabled by default)} for every engine plugin."""
    idx = {}
    for root, dirs, files in os.walk(os.path.join(engine, "Plugins")):
        ups = [f for f in files if f.endswith(".uplugin")]
        if not ups:
            continue
        dirs[:] = []                 # a plugin folder: do not look for nested ones
        name = ups[0][:-8]
        try:
            with open(os.path.join(root, ups[0]), encoding="utf-8-sig") as f:
                d = json.load(f)
        except Exception:
            continue
        on = bool(d.get("EnabledByDefault", False))
        idx[name] = (name, on)
        for m in d.get("Modules", []):
            idx.setdefault(m.get("Name", ""), (name, on))
    return idx


def _ini_section(text, section):
    out, on = [], False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            on = (s[1:-1] == section)
            continue
        if on and s and not s.startswith(";"):
            out.append(s)
    return out


def _engine_ini(src_config, default_map, game_mode, name, extra_cvars=None):
    src = ""
    p = os.path.join(src_config, "DefaultEngine.ini")
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            src = f.read()
    render = _ini_section(src, "/Script/Engine.RendererSettings")
    keys = dict(RENDER_OVERRIDES)
    keys.update(extra_cvars or {})
    kept = [l for l in render if l.split("=", 1)[0] not in keys]
    render = kept + ["%s=%s" % kv for kv in keys.items()]
    win = _ini_section(src, "/Script/WindowsTargetPlatform.WindowsTargetSettings") or [
        "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12", "-D3D12TargetedShaderFormats=PCD3D_SM5", "+D3D12TargetedShaderFormats=PCD3D_SM6"]
    m = default_map + "." + default_map.rsplit("/", 1)[-1]
    lines = ["[URL]", "GameName=" + name, "",
             "[/Script/EngineSettings.GameMapsSettings]", "EditorStartupMap=" + m, "GameDefaultMap=" + m, "TransitionMap=", "bUseSplitscreen=False",
             "GlobalDefaultGameMode=%s.%s_C" % (game_mode, game_mode.rsplit("/", 1)[-1]), "GlobalDefaultServerGameMode=None", "",
             "[/Script/Engine.RendererSettings]"] + render + ["",
             "[/Script/WindowsTargetPlatform.WindowsTargetSettings]"] + win + ["",
             "[/Script/HardwareTargeting.HardwareTargetingSettings]", "TargetedHardwareClass=Desktop", "AppliedTargetedHardwareClass=Desktop",
             "DefaultGraphicsPerformance=Scalable", "AppliedDefaultGraphicsPerformance=Scalable", "",
             ]
    return "\n".join(lines) + "\n"


def _game_ini(name, title, version, maps, description=""):
    lines = ["[/Script/EngineSettings.GeneralProjectSettings]", "ProjectID=" + uuid.uuid4().hex.upper(), "ProjectName=" + title,
             "ProjectVersion=" + version, "Description=" + description, "ProjectDisplayedTitle=NSLOCTEXT(\"[/Script/EngineSettings]\", \"%s\", \"%s\")" % (
                 uuid.uuid4().hex.upper(), title.replace('"', "'")),
             "bShouldWindowPreserveAspectRatio=True", "bAllowWindowResize=True", "bAllowClose=True", "bAllowMaximize=True", "bAllowMinimize=True", "",
             "[/Script/UnrealEd.ProjectPackagingSettings]", "BuildConfiguration=PPBC_Shipping", "bUsePakFile=True", "bUseIoStore=True",
             "bUseZenStore=False",
             "bShareMaterialShaderCode=True", "bSkipEditorContent=True", "bCookAll=False", "bCookMapsOnly=False", "IncludePrerequisites=True",
             "IncludeCrashReporter=False", "InternationalizationPreset=CJK", "bCompressed=True"]
    lines += ['+MapsToCook=(FilePath="%s")' % m for m in maps]
    lines += ['+CulturesToStage=zh-Hans', '+CulturesToStage=en', ""]
    return "\n".join(lines) + "\n"


def export_project(ed, dest, name, maps, default_map=None, title=None, version="1.0.0", extra_roots=(), game_mode="/Game/SI/Core/BP_SI_GameMode",
                   mcp=True, description="", extra_cvars=None, clean=True, log=print):
    """Cut a self-contained Unreal project out of the project that is open in the editor.

    maps         /Game/... paths of the levels the new project is about (the first one is the start-up map)
    extra_roots  more /Game/... packages to take along although no map refers to them (their dependencies come too)
    mcp          also write editor settings that start the editor's MCP server (the pipeline talks to it)
    Returns a report: files copied, plugins enabled, things that could not be found.
    """
    ed.save_all()
    info = ed.py(CLOSURE % {"roots": list(maps) + list(extra_roots)})
    content, engine = info["content"], os.path.normpath(info["engine"])
    dest = os.path.abspath(dest)
    if clean and os.path.isdir(dest):
        for sub in ("Content", "Config"):
            shutil.rmtree(os.path.join(dest, sub), ignore_errors=True)
    os.makedirs(os.path.join(dest, "Config"), exist_ok=True)
    copied, missing, size = 0, [], 0
    for pkg in info["game"]:
        rel = pkg[len("/Game/"):]
        for ext in (".uasset", ".umap"):
            src = os.path.join(content, rel.replace("/", os.sep) + ext)
            if os.path.exists(src):
                dst = os.path.join(dest, "Content", rel.replace("/", os.sep) + ext)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                copied += 1
                size += os.path.getsize(src)
                break
        else:
            missing.append(pkg)
    # levels saved "one file per actor" keep their actors next to the content tree
    for m in maps:
        rel = m[len("/Game/"):].replace("/", os.sep)
        for ext_dir in ("__ExternalActors__", "__ExternalObjects__"):
            src = os.path.join(content, ext_dir, rel)
            if os.path.isdir(src):
                shutil.copytree(src, os.path.join(dest, "Content", ext_dir, rel), dirs_exist_ok=True)

    # plugins: whatever the copied assets need and the engine does not switch on by itself
    idx = plugin_index(engine)
    plugins, unknown = {}, []
    for d in info["other"]:
        parts = d.strip("/").split("/")
        key = parts[1] if parts[0] == "Script" and len(parts) > 1 else parts[0]
        if key in ("Engine", "Script", "Game", "Temp", "Memory"):
            continue
        hit = idx.get(key)
        if hit is None:
            if parts[0] != "Script":
                unknown.append(d)
            continue
        if not hit[1]:
            plugins[hit[0]] = True
    uproject = {"FileVersion": 3, "EngineAssociation": re.match(r"\d+\.\d+", info["version"]).group(0), "Category": "", "Description": description,
                "Plugins": [{"Name": p, "Enabled": True} for p in sorted(plugins)]}
    up = os.path.join(dest, name + ".uproject")
    with open(up, "w", encoding="utf-8") as f:
        json.dump(uproject, f, indent="\t")
    default_map = default_map or maps[0]
    with open(os.path.join(dest, "Config", "DefaultEngine.ini"), "w", encoding="utf-8") as f:
        f.write(_engine_ini(info["config"], default_map, game_mode, name, extra_cvars))
    with open(os.path.join(dest, "Config", "DefaultGame.ini"), "w", encoding="utf-8") as f:
        f.write(_game_ini(name, title or name, version, maps, description))
    src_input = os.path.join(info["config"], "DefaultInput.ini")
    if os.path.exists(src_input):
        shutil.copy2(src_input, os.path.join(dest, "Config", "DefaultInput.ini"))
    if mcp:
        with open(os.path.join(dest, "Config", "DefaultEditorPerProjectUserSettings.ini"), "w", encoding="utf-8") as f:
            f.write("[/Script/ModelContextProtocol.ModelContextProtocolSettings]\nbAutoStartServer=True\n\n"
                    "[/Script/UnrealEd.EditorPerformanceSettings]\nbThrottleCPUWhenNotForeground=False\n")
    report = {"project": up, "packages": len(info["game"]), "copied": copied, "mb": round(size / 1048576.0, 1), "missing": missing,
              "plugins": sorted(plugins), "unknown_refs": unknown, "engine": engine}
    log("exported %s: %d assets, %.1f MB, plugins %s" % (up, copied, report["mb"], report["plugins"]))
    for m in missing:
        log("  WARN no file for", m)
    return report


def new_project(template_dir, dest, name, title=None):
    """Pipeline step 7: a new story project = a copy of the storytelling template under a new name."""
    ups = glob.glob(os.path.join(template_dir, "*.uproject"))
    if not ups:
        raise RuntimeError("no .uproject in " + template_dir)
    dest = os.path.abspath(dest)
    if os.path.exists(os.path.join(dest, name + ".uproject")):
        return os.path.join(dest, name + ".uproject")
    os.makedirs(dest, exist_ok=True)
    for sub in ("Content", "Config"):
        shutil.copytree(os.path.join(template_dir, sub), os.path.join(dest, sub), dirs_exist_ok=True)
    up = os.path.join(dest, name + ".uproject")
    shutil.copy2(ups[0], up)
    old = os.path.basename(ups[0])[:-9]
    for ini in ("DefaultEngine.ini", "DefaultGame.ini"):
        p = os.path.join(dest, "Config", ini)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                s = f.read()
            s = s.replace("GameName=" + old, "GameName=" + name)
            s = re.sub(r"ProjectID=\w+", "ProjectID=" + uuid.uuid4().hex.upper(), s)
            if title:
                s = re.sub(r"ProjectName=.*", "ProjectName=" + title, s)
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
    return up


def set_maps(uproject, maps, default_map=None, title=None, version=None):
    """Point a project at its story level(s): start-up map and the list of maps to cook."""
    cfg = os.path.join(os.path.dirname(uproject), "Config")
    default_map = default_map or maps[0]
    m = default_map + "." + default_map.rsplit("/", 1)[-1]
    p = os.path.join(cfg, "DefaultEngine.ini")
    with open(p, encoding="utf-8") as f:
        s = f.read()
    s = re.sub(r"EditorStartupMap=.*", "EditorStartupMap=" + m, s)
    s = re.sub(r"GameDefaultMap=.*", "GameDefaultMap=" + m, s)
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)
    p = os.path.join(cfg, "DefaultGame.ini")
    with open(p, encoding="utf-8") as f:
        lines = [l for l in f.read().splitlines() if not l.startswith("+MapsToCook=")]
    out = []
    for l in lines:
        if title and l.startswith("ProjectName="):
            l = "ProjectName=" + title
        if version and l.startswith("ProjectVersion="):
            l = "ProjectVersion=" + version
        out.append(l)
        if l.startswith("[/Script/UnrealEd.ProjectPackagingSettings]"):
            out += ['+MapsToCook=(FilePath="%s")' % x for x in maps]
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def package_command(uproject, out_dir, config="Shipping", engine=None, prereqs=True):
    engine = engine or engine_root()
    uat = os.path.join(engine, "Build", "BatchFiles", "RunUAT.bat")
    cmd = [uat, "BuildCookRun", "-nop4", "-utf8output", "-unattended", "-nocompileeditor", "-skipbuildeditor", "-cook",
           "-project=" + os.path.abspath(uproject), "-unrealexe=" + os.path.join(engine, "Binaries", "Win64", "UnrealEditor-Cmd.exe"),
           "-platform=Win64", "-installed", "-stage", "-archive", "-package", "-build", "-pak", "-iostore", "-compressed", "-nodebuginfo",
           "-archivedirectory=" + os.path.abspath(out_dir), "-clientconfig=" + config, "-nocompile", "-nocompileuat"]
    # cook to loose files, not into the Zen storage server: that path needs a server connection per host address and
    # was seen hanging forever on machines with a sleeping hotspot adapter
    cmd.append("-AdditionalCookerOptions=-SkipZenStore")
    if prereqs:
        cmd.append("-prereqs")
    return cmd


def package(uproject, out_dir, config="Shipping", engine=None, log_path=None, prereqs=True, echo=True):
    """Pipeline step 10. Returns (exit code, folder of the packaged game, problems found in the log)."""
    cmd = package_command(uproject, out_dir, config, engine, prereqs)
    stale = os.path.join(os.path.dirname(os.path.abspath(uproject)), "Saved", "Cooked", "Windows", "ue.projectstore")
    if os.path.exists(stale):          # left behind by a Zen cook: the next cook would try to reach that server
        shutil.rmtree(os.path.dirname(stale), ignore_errors=True)
    log_path = log_path or os.path.join(os.path.dirname(os.path.abspath(uproject)), "Saved", "si_package.log")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    problems = []
    with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
        lf.write(" ".join(cmd) + "\n")
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in p.stdout:
            lf.write(line)
            lf.flush()
            low = line.lower()
            if "error:" in low or "error " in low and "0 error" not in low and "warning" not in low:
                if len(problems) < 60:
                    problems.append(line.strip()[:400])
            if echo and ("BUILD SUCCESSFUL" in line or "AutomationTool exiting" in line or "********** " in line):
                print(line.rstrip())
                sys.stdout.flush()
        code = p.wait()
    name = os.path.basename(uproject)[:-9]
    game = os.path.join(os.path.abspath(out_dir), "Windows")
    return code, (game if os.path.isdir(game) else os.path.abspath(out_dir)), problems


def game_exe(game_dir):
    """The real executable of a packaged game (the .exe next to Engine/ is only a small launcher)."""
    game_dir = os.path.abspath(game_dir)
    for boot in glob.glob(os.path.join(game_dir, "*.exe")):
        name = os.path.basename(boot)[:-4]
        inner = sorted(glob.glob(os.path.join(game_dir, name, "Binaries", "Win64", name + "*.exe")))
        if inner:
            return name, inner[0]
    raise RuntimeError("no packaged game in " + game_dir)


def selftest(game_dir, out_dir, timeout=600.0, res=(1280, 720), extra=(), log=print, menu=True):
    """Pipeline step 10, last check. The packaged game is started twice:

    -simenu  like a player would start it: it must come up with its title menu, saves a picture of it and quits
             (a level saved with the autopilot on, or a wrong start-up map, fails here)
    -siqa    it plays its own story (autopilot, one screenshot per beat) and quits after the ending

    A Shipping build writes no log, so the evidence is: it quit by itself, its exit code, and the screenshots,
    which are collected into out_dir (000_menu.png, 001.png ...)."""
    import time
    name, exe = game_exe(game_dir)
    saved = [os.path.join(os.environ.get("LOCALAPPDATA", ""), name, "Saved"), os.path.join(os.path.abspath(game_dir), name, "Saved")]
    os.makedirs(out_dir, exist_ok=True)
    for f in glob.glob(os.path.join(out_dir, "*.png")):
        os.remove(f)
    window = ["-windowed", "-ResX=%d" % res[0], "-ResY=%d" % res[1], "-nosplash", "-unattended"] + list(extra)

    def play(flag, limit):
        for s in saved:                             # pictures of an earlier run would be mistaken for this one
            shutil.rmtree(os.path.join(s, "Screenshots"), ignore_errors=True)
        t0 = time.time()
        p = subprocess.Popen([exe, flag] + window, close_fds=True)
        code = None
        try:
            code = p.wait(limit)
        except subprocess.TimeoutExpired:
            p.kill()                                # our own process: it did not get to the end by itself
            p.wait(20)
        shots = []
        for s in saved:
            shots += glob.glob(os.path.join(s, "Screenshots", "**", "*.png"), recursive=True)
        shots.sort(key=os.path.getmtime)
        return code, round(time.time() - t0, 1), shots

    report = {"game": exe, "finished": False, "exit": None, "seconds": 0.0, "screenshots": 0, "warnings": [], "errors": []}
    if menu:
        code, seconds, shots = play("-simenu", 120.0)
        report["menu"] = bool(code == 0 and shots)
        if shots:
            shutil.copy2(shots[-1], os.path.join(out_dir, "000_menu.png"))
        if code is None:
            report["errors"].append("TITLE MENU: the game did not quit by itself after showing its menu (still running after 120 s)")
        elif code != 0:
            report["errors"].append("TITLE MENU: the game exited with code %s (crash?)" % code)
        elif not shots:
            report["errors"].append("TITLE MENU: the game starts without its title menu (level saved with the autopilot on? "
                                    "run the export step again: it switches the playtest switches off)")
        log("title menu: %s (%.0f s)" % ("ok" if report["menu"] else "FAILED", seconds))

    code, seconds, shots = play("-siqa", timeout)
    names = []
    for i, f in enumerate(shots):
        n = "%03d.png" % (i + 1)
        shutil.copy2(f, os.path.join(out_dir, n))
        names.append(n)
    logs = []
    for s in saved:
        logs += glob.glob(os.path.join(s, "Logs", "*.log"))
    report.update(finished=(code == 0), exit=code, seconds=seconds, screenshots=len(names))
    if logs:                                        # Development / Test builds do write a log
        newest = max(logs, key=os.path.getmtime)
        with open(newest, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "SI_WARN" in line:
                    report["warnings"].append(line.split("] ", 1)[-1].strip()[:300])
                elif "Accessed None" in line or "Runtime Error" in line or "Fatal error" in line or "Ensure condition failed" in line:
                    report["errors"].append(line.strip()[:300])
        report["log"] = newest
    if code is None:
        report["errors"].append("TIMEOUT: the game was still running after %.0f s (story soft-locked or far too slow)" % timeout)
    elif code != 0:
        report["errors"].append("the game exited with code %s (crash?)" % code)
    if not names:
        report["errors"].append("no screenshots were written")
    with open(os.path.join(out_dir, "selftest_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    return report


def launch_editor(uproject, port=8001, engine=None, extra=()):
    """Open a project in the Unreal Editor with the MCP server on `port` (a second editor can run next to another one)."""
    engine = engine or engine_root()
    exe = os.path.join(engine, "Binaries", "Win64", "UnrealEditor.exe")
    cmd = [exe, os.path.abspath(uproject), "-ModelContextProtocolStartServer", "-ModelContextProtocolPort=%d" % port] + list(extra)
    return subprocess.Popen(cmd, close_fds=True)


def game_path(s):
    """Git Bash rewrites arguments that start with /Game/ into Windows paths; undo that."""
    i = s.replace("\\", "/").find("/Game/")
    return s.replace("\\", "/")[i:] if i > 0 else s


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("export", help="cut a self-contained project out of the open editor project")
    a.add_argument("dest")
    a.add_argument("name")
    a.add_argument("--map", action="append", required=True)
    a.add_argument("--root", action="append", default=[])
    a.add_argument("--title")
    a.add_argument("--port", type=int, default=int(os.environ.get("UE_MCP_PORT", "8000")))
    a = sub.add_parser("new", help="new story project from the storytelling template")
    a.add_argument("template")
    a.add_argument("dest")
    a.add_argument("name")
    a.add_argument("--title")
    a = sub.add_parser("package", help="cook + package a Windows build")
    a.add_argument("uproject")
    a.add_argument("out")
    a.add_argument("--config", default="Shipping")
    a.add_argument("--log")
    a.add_argument("--no-prereqs", action="store_true")
    a = sub.add_parser("selftest", help="run a packaged game in self-test mode and collect its screenshots")
    a.add_argument("game", help="folder of the packaged game (contains <Name>.exe and Engine/)")
    a.add_argument("out")
    a.add_argument("--timeout", type=float, default=600.0)
    a.add_argument("--res", default="1280x720")
    a = sub.add_parser("editor", help="open a project in the editor with MCP on a port")
    a.add_argument("uproject")
    a.add_argument("--port", type=int, default=8001)
    args = ap.parse_args()
    if args.cmd == "export":
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from silib.ue import Editor
        r = export_project(Editor(args.port), args.dest, args.name, [game_path(m) for m in args.map], title=args.title,
                           extra_roots=[game_path(m) for m in args.root])
        print(json.dumps(r, ensure_ascii=False, indent=1))
    elif args.cmd == "new":
        print(new_project(args.template, args.dest, args.name, args.title))
    elif args.cmd == "package":
        code, game, problems = package(args.uproject, args.out, args.config, log_path=args.log, prereqs=not args.no_prereqs)
        for p in problems[:30]:
            print("  ", p)
        print("exit=%d game=%s" % (code, game))
        sys.exit(code)
    elif args.cmd == "selftest":
        w, h = (int(x) for x in args.res.lower().split("x"))
        r = selftest(args.game, args.out, args.timeout, (w, h))
        print(json.dumps(r, ensure_ascii=False, indent=1))
        sys.exit(0 if r["finished"] and not r["errors"] else 1)
    elif args.cmd == "editor":
        p = launch_editor(args.uproject, args.port)
        print("editor pid", p.pid)


if __name__ == "__main__":
    main()
