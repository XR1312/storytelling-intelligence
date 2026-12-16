"""Assemble the release packages under dist/ (no build sources: see docs/release-README.md, "这个包里没有什么").

    python tools/make_dist.py [--version 1.0.0] [--zip] [--no-tools] [--no-stories] [--no-main] [--no-demos]

Writes, under dist/:
    StorytellingIntelligence-<version>/   the project itself: template, pipeline, example workspaces, documents
    demo-<n>-<id>-windows-x86_64/                  one folder per demo: the packaged game, its launchers, a short README

The demos ship separately from the project package: someone who only wants to play downloads one demo (~0.6 GB),
not everything; --zip puts a zip next to each folder.

Inputs (all produced by the pipeline before this script runs):
    .cache/export/SI_Template                  the storytelling template project   (si export of the template map)
    .cache/pkg/<Project>/Windows               packaged demos                      (si.py package stories/<id>)
    pipeline/  docs/  stories/<id>/            workflow, skills, tools, parameters, documents, example workspaces

The script only copies; it refuses to run when an input is missing, and prints what it left out.
"""
import argparse
import json
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "StorytellingIntelligence"
SKIP_DIRS = {"__pycache__", ".git", "Saved", "Intermediate", "DerivedDataCache", "Binaries", "build", "qa", ".cache"}
SKIP_EXT = {".pyc", ".pdb", ".log"}
STORED = {".pak", ".ucas", ".utoc", ".png", ".jpg", ".mp3", ".ogg", ".exe", ".dll", ".bk2", ".mp4"}   # already compressed
STORY_FILES = ("story.txt", "design.md", "settings.json", "story.json")
STORY_DIRS = ("scenes", "characters", "assets")     # assets: source models the author supplied (their licence, their call)
LOGO = "si-square.svg"


def copy_tree(src, dst, skip_dirs=SKIP_DIRS, skip_ext=SKIP_EXT):
    """Copy a folder; returns (files, bytes)."""
    n = size = 0
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        rel = os.path.relpath(root, src)
        out = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(out, exist_ok=True)
        for f in files:
            if os.path.splitext(f)[1].lower() in skip_ext:
                continue
            shutil.copy2(os.path.join(root, f), os.path.join(out, f))
            n += 1
            size += os.path.getsize(os.path.join(root, f))
    return n, size


def stories():
    """[(story dir, id, title, project, story)] of every story workspace, in package order (demo-1, demo-2, ...)."""
    out = []
    base = os.path.join(ROOT, "stories")
    for d in sorted(os.listdir(base)):
        sj, st = os.path.join(base, d, "story.json"), os.path.join(base, d, "settings.json")
        if os.path.exists(sj) and os.path.exists(st):
            with open(sj, encoding="utf-8") as f:
                story = json.load(f)
            with open(st, encoding="utf-8") as f:
                settings = json.load(f)
            out.append((os.path.join(base, d), story["id"], story.get("title", d), settings["project"], story))
    return out


def demo_folder(i, sid):
    return "demo-%d-%s-windows-x86_64" % (i, sid)


def launcher(path, project, extra=""):
    # ASCII only inside the file: cmd.exe reads batch files in the console code page
    with open(path, "w", encoding="ascii", newline="") as f:
        f.write('@echo off\r\ncd /d "%%~dp0"\r\nstart "" "%s.exe"%s\r\n' % (project, (" " + extra) if extra else ""))


def demo_readme(path, story, project, version):
    """A one-page card for the demo folder: what it is, how to run it, which keys, what to install."""
    title = story.get("title", story["id"])
    lines = [title, ""]
    if story.get("subtitle"):
        lines += [story["subtitle"], ""]
    if story.get("intro"):
        lines += [story["intro"], ""]
    lines += [
        "%d 个场景，一局约六七分钟。整个游戏离线运行，不需要安装 Unreal。" % len(story.get("scenes", [])),
        "",
        "开始：双击“%s.bat”。" % title,
        "展位 / 无人值守：双击“%s（自动演示）.bat”，或者让标题画面闲置一会儿——游戏会自己演一遍，演完接着循环。" % title,
        "",
        "操作：WASD 移动 · 鼠标 转动视角 · Shift 跑 · E 交互 · 空格 / 回车 / 左键 继续对话 · 数字键 1–4 选选项 · Esc 暂停",
        "",
        "要求：64 位 Windows 10/11，支持 DirectX 12 的独立显卡。",
        "提示缺少运行库时，运行本目录下的 Engine\\Extras\\Redist\\en-us\\vc_redist.x64.exe。",
        "",
        "故事是怎么做出来的、模板、流水线、素材来源与许可：见项目发行包 %s-%s（解压后看 README.md）。" % (NAME, version),
        "",
    ]
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:      # BOM: the old Notepad still reads it right
        f.write("\n".join(lines))


def zip_folder(folder, zpath):
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        for root, _, files in os.walk(folder):
            for f in files:
                p = os.path.join(root, f)
                arc = os.path.join(os.path.basename(folder), os.path.relpath(p, folder))
                z.write(p, arc, zipfile.ZIP_STORED if os.path.splitext(f)[1].lower() in STORED else zipfile.ZIP_DEFLATED)
    print("zip %s  %.1f MB" % (zpath, os.path.getsize(zpath) / 1048576.0))


def fresh(folder):
    if os.path.isdir(folder):
        shutil.rmtree(folder)                  # only ever our own output folder under dist/
    os.makedirs(folder)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="1.0.0")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist"))
    ap.add_argument("--zip", action="store_true", help="also write a zip next to each folder")
    ap.add_argument("--no-tools", action="store_true", help="leave pipeline/tools out of the project package (the tool list docs/tools.md stays)")
    ap.add_argument("--no-stories", action="store_true", help="leave the example story workspaces out of the project package")
    ap.add_argument("--no-main", action="store_true", help="do not build the project package (only the demos)")
    ap.add_argument("--no-demos", action="store_true", help="do not build the demo packages")
    a = ap.parse_args()

    template = os.path.join(ROOT, ".cache", "export", "SI_Template")
    sts = stories()
    missing = []
    if not a.no_main and not os.path.exists(os.path.join(template, "SI_Template.uproject")):
        missing.append(template)
    if not a.no_demos:
        for _, sid, _, project, _ in sts:
            if not os.path.exists(os.path.join(ROOT, ".cache", "pkg", project, "Windows", project + ".exe")):
                missing.append(os.path.join(ROOT, ".cache", "pkg", project, "Windows", project + ".exe"))
    for f in ("docs/release-README.md", "docs/人的价值.md", "docs/展位指南.md", "LICENSE"):
        if not os.path.exists(os.path.join(ROOT, f)):
            missing.append(f)
    if missing:
        print("missing inputs:\n  " + "\n  ".join(missing))
        return 1

    # ---------------------------------------------------------------- the project package
    if not a.no_main:
        dest = os.path.join(a.out, "%s-%s" % (NAME, a.version))
        fresh(dest)
        report = []

        def add(label, n, size):
            report.append((label, n, size))
            print("%-34s %6d files %9.1f MB" % (label, n, size / 1048576.0))

        with open(os.path.join(ROOT, "docs", "release-README.md"), encoding="utf-8") as f:
            readme = f.read()
        logo = os.path.join(ROOT, "docs", "brand", LOGO)
        if os.path.exists(logo):                # the project mark on top of the README, when the repository has one
            os.makedirs(os.path.join(dest, "docs", "brand"))
            shutil.copy2(logo, os.path.join(dest, "docs", "brand", LOGO))
            readme = '<h1 align="center">\n  <img src="docs/brand/%s" alt="Storytelling Intelligence" width="256">\n</h1>\n\n' % LOGO + readme
        with open(os.path.join(dest, "README.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(readme)
        shutil.copy2(os.path.join(ROOT, "LICENSE"), os.path.join(dest, "LICENSE"))
        os.makedirs(os.path.join(dest, "docs"), exist_ok=True)
        for f in ("人的价值.md", "展位指南.md"):
            shutil.copy2(os.path.join(ROOT, "docs", f), os.path.join(dest, "docs", f))

        skip = set(SKIP_DIRS) | ({"tools"} if a.no_tools else set())
        add("pipeline/", *copy_tree(os.path.join(ROOT, "pipeline"), os.path.join(dest, "pipeline"), skip))

        n = size = 0
        for sub in ("Content", "Config"):
            x, y = copy_tree(os.path.join(template, sub), os.path.join(dest, "template", "SI_Template", sub))
            n, size = n + x, size + y
        shutil.copy2(os.path.join(template, "SI_Template.uproject"), os.path.join(dest, "template", "SI_Template", "SI_Template.uproject"))
        add("template/SI_Template/", n + 1, size)

        if not a.no_stories:
            n = size = 0
            for sdir, sid, _, _, _ in sts:
                out = os.path.join(dest, "stories", sid)
                os.makedirs(out)
                for f in STORY_FILES:
                    if os.path.exists(os.path.join(sdir, f)):
                        shutil.copy2(os.path.join(sdir, f), os.path.join(out, f))
                        n += 1
                        size += os.path.getsize(os.path.join(sdir, f))
                for sub in STORY_DIRS:
                    if os.path.isdir(os.path.join(sdir, sub)):
                        x, y = copy_tree(os.path.join(sdir, sub), os.path.join(out, sub))
                        n, size = n + x, size + y
            add("stories/ (example workspaces)", n, size)

        total = sum(r[2] for r in report)
        print("%-34s %6d files %9.1f MB   -> %s" % ("total", sum(r[1] for r in report), total / 1048576.0, dest))
        left = ["template-src/ (how the template is generated)", "UE_Third_Person/ (authoring project)", "stories/*/build, qa (caches, screenshots)",
                "tools/ (this script)"] + (["pipeline/tools/"] if a.no_tools else []) + (["stories/"] if a.no_stories else [])
        print("left out: " + "; ".join(left) + "; the demos ship as their own folder each")
        if a.zip:
            zip_folder(dest, os.path.join(a.out, "%s-%s.zip" % (NAME, a.version)))

    # ---------------------------------------------------------------- one package per demo
    if not a.no_demos:
        for i, (_, sid, title, project, story) in enumerate(sts, 1):
            folder = demo_folder(i, sid)
            dest = os.path.join(a.out, folder)
            fresh(dest)
            game = os.path.join(ROOT, ".cache", "pkg", project, "Windows")
            n, size = copy_tree(game, dest, skip_dirs={"Saved"})
            launcher(os.path.join(dest, title + ".bat"), project)
            launcher(os.path.join(dest, title + "（自动演示）.bat"), project, "-siauto")
            demo_readme(os.path.join(dest, "README.txt"), story, project, a.version)
            print("%-34s %6d files %9.1f MB   -> %s" % (folder, n + 3, size / 1048576.0, dest))
            if a.zip:
                zip_folder(dest, os.path.join(a.out, folder + ".zip"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
