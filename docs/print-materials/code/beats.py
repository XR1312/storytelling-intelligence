# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "fonttools==4.69.1", "pillow==13.0.0", "reportlab==4.4.9", "svglib==2.5.0",
#     "qrcode==8.2", "pypdfium2>=4.30,<6", "zxing-cpp==3.2.2",
# ]
# ///
"""从两个 Demo 的台本、编译器和《奶蛙下班记》实机截图生成 A3 节拍技术海报。"""

import argparse
import json
import os
import re
import sys
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
import qrcode
import zxingcpp
from fonts import register_fonts
from reportlab.graphics import renderPDF
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from svglib.svglib import svg2rlg

PRINT_MATERIALS = Path(__file__).resolve().parents[1]
ROOT = PRINT_MATERIALS.parents[1]
SHOTS = PRINT_MATERIALS / "source" / "beats"
OUTPUT = PRINT_MATERIALS / "SI-beats-DSL-A3.pdf"
REPO = "https://github.com/XR1312/storytelling-intelligence/blob/master/"
REFERENCE = REPO + "pipeline/docs/script-format.md"
sys.path.insert(0, str(ROOT / "pipeline/tools"))
from silib import script

WIDTH, HEIGHT = landscape(A3)
INK = "#192344"
TEXT = "#1C2B49"
DULL = "#435473"
PURPLE = "#553385"
BLUE = "#215A9B"
GOLD = "#FFBD4B"
PAPER = "#FFFFFF"
RULE = "#C3CDDD"
LEFT, RIGHT = 14, 406
QUOTE = "它输入门禁密码，走出了公司。"


def load_demo(name):
    story = script.load(ROOT / "stories" / name / "story.json")
    rows, notes = script.compile_story(story)
    if errors := [s for s in notes if s.startswith("ERROR")]:
        raise ValueError(errors)
    return story, rows, (story["title"], len(story["beats"]), len(rows))


def example():
    """只在台本、节拍表和门禁示例一致时出图。"""
    _, _, chengtian = load_demo("chengtian")
    story, rows, naiwa = load_demo("naiwa")
    folder = ROOT / "stories/naiwa"
    if QUOTE not in (folder / "story.txt").read_text(encoding="utf8"):
        raise ValueError("请核对门禁段落的故事原文")
    puzzle = next(p for p in story["puzzles"] if p["id"] == "pz_gate")
    i = next(i for i, b in enumerate(story["beats"])
             if b["type"] == "Puzzle" and b["target"] == puzzle["id"])
    macro, event = story["beats"][i:i+2]
    gate = [r for r, (_, _, src) in zip(rows, script.expand(story)) if i-1 <= src <= i+1]
    if not (
        [r["Type"] for r in gate] == ["Narrate", "WaitPuzzle", "Objective", "Event"]
        and gate[0]["Params"].get("cam") == "cam_sign"
        and gate[0]["Params"].get("move") == "PushIn"
        and gate[1]["Target"] == puzzle["id"] and puzzle["props"]["answer"] == "1800"
        and not gate[2]["Text"]
        and gate[3]["Actor"] == "office_door" and gate[3]["Params"]["event"] == "open"
    ):
        raise ValueError("门禁逻辑已变化，请重新核对实机截图与解说")
    return [chengtian, naiwa], macro, event, gate


# 坐标使用毫米，以左上角为原点。文字的 y 坐标是基线。
def rect(c, x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x * mm, HEIGHT - (y + h) * mm, w * mm, h * mm, stroke=0, fill=1)


def line(c, x1, y1, x2, y2, color=RULE, weight=0.7):
    c.setLineWidth(weight)
    c.setStrokeColor(HexColor(color))
    c.line(x1 * mm, HEIGHT - y1 * mm, x2 * mm, HEIGHT - y2 * mm)


def polygon(c, coords, color):
    path = c.beginPath()
    for n, (x, y) in enumerate(coords):
        (path.lineTo if n else path.moveTo)(x * mm, HEIGHT - y * mm)
    path.close()
    c.setFillColor(HexColor(color))
    c.drawPath(path, stroke=0, fill=1)


def label(c, x, y, value, size, font="sans", color=TEXT, *, end=RIGHT):
    right = x + stringWidth(value, font, size) / mm
    if right > end + 0.02:
        raise ValueError(f"{value} 右端 {right:.2f} mm，超过 {end} mm")
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    c.drawString(x * mm, HEIGHT - y * mm, value)
    return right


def shot(c, number, x, y, width, height, top_px, image_width=None):
    """按原像素比例将完整实机图置入 PDF 的裁切窗口。"""
    path = c.beginPath()
    path.rect(x * mm, HEIGHT - (y + height) * mm, width * mm, height * mm)
    c.saveState()
    c.clipPath(path, stroke=0)
    w = image_width or width
    h = w * 720 / 1280
    c.drawImage(str(SHOTS / f"{number:03}.png"), x * mm,
                HEIGHT - (y + h - top_px * w / 1280) * mm, w * mm, h * mm)
    c.restoreState()


def masthead(c):
    shot(c, 73, 222, 0, 198, 64, 119, image_width=212)
    polygon(c, [(0, 0), (248, 0), (237.9, 64), (0, 64)], INK)
    polygon(c, [(247, 0), (248.7, 0), (238.6, 64), (236.9, 64)], GOLD)
    logo = svg2rlg(str(ROOT / "docs/brand/si-logo-dark.svg"))
    scale = 49 * mm / logo.width
    c.saveState()
    c.translate(13.4 * mm, HEIGHT - 6.6 * mm - logo.height * scale)
    c.scale(scale, scale)
    renderPDF.draw(logo, c, 0, 0)
    c.restoreState()
    line(c, 68, 9, 68, 16.5, "#7786A7", 0.9)
    label(c, 74, 14.6, "AI 驱动的自动化游戏剧情制作", 13.2, "sans", "#E2E8F7")
    x = label(c, 13, 41.7, "节拍", 52, "label", GOLD)
    x = label(c, x + 3, 41, "Beat", 36, "GZ", GOLD)
    line(c, x + 8, 27.5, x + 8, 42.1, "#8694B2", 1.4)
    label(c, x + 16, 41, "让剧情等一等玩家", 42, "label", PAPER, end=234)
    label(c, LEFT, 55.2, "一个节拍就是一条可执行的剧情指令。导演蓝图用它调度对白、镜头、走位和交互。",
          14.7, "sans", PAPER, end=234)


def scene(c):
    rect(c, LEFT, 71.1, 1.5, 7.2, GOLD)
    x = label(c, 19, 77.5, "《奶蛙下班记》原文", 15, "label", PURPLE)
    label(c, x + 3, 77.6, f"“{QUOTE}”", 20.2, "strong", INK)
    note = "实机画面    /    中正科技办公区"
    label(c, RIGHT - stringWidth(note, "label", 12) / mm, 77, note, 12, "label", DULL)
    frames = [
        (75, 87, "镜头给出线索", ("Narrate",), "镜头推近告示牌，旁白提示密码就是下班时间。"),
        (77, 67, "玩家输入密码", ("WaitPuzzle",), "玩家可以反复尝试。密码没输对，剧情就停在这一拍。"),
        (78, 72, "答对，门才打开", ("Objective", "Event"), "玩家输入 1800 后，游戏清除任务提示，打开办公室的门。"),
    ]
    for i, (number, crop, title, opcode, caption) in enumerate(frames):
        x = LEFT + i * 132
        shot(c, number, x, 82.5, 128, 54.6, crop)
        edge = label(c, x, 146.4, title, 17.6, "label", INK)
        line(c, edge + 4, 141.7, edge + 4, 146.6, GOLD, 2.5)
        # 箭头使用绘制的线条，英文指令保留等宽字体。
        px = edge + 8
        for j, part in enumerate(opcode):
            if j:
                line(c, px + 2, 144.7, px + 7, 144.7, PURPLE, 1.3)
                polygon(c, [(px+6.5, 143.6), (px+8.5, 144.7), (px+6.5, 145.8)], PURPLE)
                px += 10.5
            px = label(c, px, 146, part, 14.3, "CB", PURPLE, end=x+128)
        label(c, x, 155.1, caption, 12.75, "sans", TEXT, end=x+128)
    line(c, LEFT, 162.2, RIGHT, 162.2, "#8593AF", 0.9)


def code_example(c, macro, event):
    label(c, LEFT, 175.6, "用节拍 DSL 写台本", 20.5, "label", INK)
    label(c, LEFT, 185.6, "我们为剧情设计了一套领域专用语言（DSL）。", 13.3, end=151)
    label(c, LEFT, 193.3, "AI 和作者用 JSON 指定要解的谜题和要开的门。", 13.3, end=151)
    rect(c, LEFT, 200, 137.5, 54, INK)
    label(c, 19, 208, "story.json", 12, "CB", PAPER)
    label(c, 107, 208, "beats[] 数组节选", 11.5, "sans", "#C6D3ED", end=150)
    line(c, 19, 211.5, 146.5, 211.5, "#516184")
    # 保留两条指令的全部字段，仅调整 JSON 的空白和缩进。
    lines = []
    for obj in [macro, event]:
        fields = [f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in obj.items()]
        lines += ["{" + ", ".join(fields[:2]) + ",", " " + fields[2] + "}"]
    lines[1] += ","
    if json.loads("[" + "\n".join(lines) + "]") != [macro, event]:
        raise ValueError("示例和原台本不同")
    for y, row in zip((220.2, 228, 239.8, 247.6), lines):
        x = 19
        for match in re.finditer(r'"[^"]*"|[^"]+', row):
            chunk = match[0]
            color = "#E6EDFF"
            if chunk.startswith('"'):
                color = "#94D8FF" if row[match.end():].startswith(":") else GOLD
            for run in re.findall(r"[\x20-\x7E]+|[^\x20-\x7E]+", chunk):
                x = label(c, x, y, run, 12.15 if run.isascii() else 11.55,
                          "CB" if run.isascii() else "sans", color, end=148)


def compiled(c, gate):
    x = 162
    edge = label(c, x, 175.6, "编译成节拍表", 20.5, "label", INK)
    label(c, edge + 5, 175.1, "DT_Naiwa", 14, "CB", PURPLE)
    label(c, x, 185.6, "编译器核对指令和对象引用，生成一行一拍的表。", 13.3, end=285)
    label(c, x, 193.3, "宏指令 Puzzle 展开为两拍，Event 占一拍。", 13.3, end=285)
    cols = (x + 3.5, x + 32, x + 73)
    rect(c, x, 200, 122, 11.5, "#E9EDF6")
    for pos, name in zip(cols, ("行名", "节拍类型", "执行内容")):
        label(c, pos, 207.6, name, 11.9, "label", DULL)
    rect(c, x, 211.5, 122, 28.4, "#F5F2FB")
    rect(c, x, 211.5, 1.2, 28.4, PURPLE)
    rect(c, x, 239.9, 122, 14.2, "#F0F6FC")
    rect(c, x, 239.9, 1.2, 14.2, BLUE)
    for i, (row, meaning) in enumerate(zip(gate[1:], ["等玩家输对密码", "清除任务提示", "向门发送 open"])):
        y = 220.5 + i * 14.2
        label(c, cols[0], y, row["Name"], 12.6, "CB", DULL)
        label(c, cols[1], y, row["Type"], 13.2, "CB", PURPLE if i < 2 else BLUE)
        label(c, cols[2], y, meaning, 12.6, end=284)
    line(c, x + 3.5, 225.7, 281, 225.7, "#D9D5E5")


def director(c):
    x = 295
    label(c, x, 175.6, "门为什么不会误开？", 20.5, "label", INK)
    label(c, x, 185.6, "导演蓝图 BP_SI_Director 逐行执行节拍。", 13.3)
    label(c, x, 193.3, "收到解谜成功信号 OnSolved 后，它检查两点。", 13.3)
    for i, question in enumerate(("剧情还在等待解谜吗？", "信号来自门禁谜题 pz_gate 吗？")):
        y = 208.6 + i * 14
        c.setFillColor(HexColor(GOLD))
        c.circle((x + 3.7) * mm, HEIGHT - (y - 1.8) * mm, 3.65 * mm, stroke=0, fill=1)
        label(c, x + 2.35, y - 0.14, str(i+1), 12.3, "GB", INK)
        label(c, x + 11, y, question, 14.4, "label", INK)
    line(c, x, 230.5, RIGHT, 230.5)
    label(c, x, 240.3, "两个条件同时满足，导演才执行下一拍。", 13.5, "label", PURPLE)
    label(c, x, 249.2, "这段判断写在 director.dsl 的 HandleSolved 中。", 12.4, "sans", DULL)


def reference_qr(c):
    # 在纸上提供通往台本语法文档的入口，电子版的整块区域均可点击。
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(REFERENCE, optimize=0)
    qr.make()
    cells = qr.get_matrix()
    size = 26.5
    pitch = size / len(cells)
    left, top = RIGHT - size, 266
    rect(c, left, top, size, size, PAPER)
    path = c.beginPath()
    for i, row in enumerate(cells):
        for match in re.finditer("1+", "".join("1" if cell else "0" for cell in row)):
            path.rect((left + match.start() * pitch) * mm, HEIGHT - (top + (i+1) * pitch) * mm,
                      len(match[0]) * pitch * mm, pitch * mm)
    c.setFillGray(0)
    c.drawPath(path, stroke=0, fill=1)
    label(c, 331, 277.2, "扫码看台本语法", 15.3, "label", INK, end=378)
    label(c, 331, 285.1, "script-format.md", 12.2, "CB", BLUE, end=378)
    c.linkURL(REFERENCE, (329*mm, HEIGHT-293*mm, RIGHT*mm, HEIGHT-265*mm), thickness=0)


def footer(c, stats):
    rect(c, 0, 261.5, 420, 35.5, "#EDF1F9")
    line(c, LEFT, 261.5, RIGHT, 261.5, "#BAC6DE")
    rect(c, LEFT, 260.7, 21, 1.6, GOLD)
    label(c, LEFT, 276.5, "同一套导演蓝图，两种故事", 16.6, "label", INK)
    label(c, LEFT, 285.7, f"{len(script.BEATS)} 种基础节拍    /    {len(script.MACROS)} 种宏指令",
          13.4, "sans", DULL)
    for x, (name, commands, beats) in zip((116, 222), stats):
        line(c, x - 8, 270, x - 8, 288, "#B4C2D8")
        label(c, x - 2, 275.8, f"《{name}》", 14.6, "label", INK)
        edge = label(c, x, 286.2, str(commands), 18.8, "label", PURPLE)
        edge = label(c, edge+2, 286, "条台本指令生成", 12.5)
        edge = label(c, edge+2, 286.2, str(beats), 18.8, "label", PURPLE)
        label(c, edge + 2, 286, "个节拍", 12.5, end=x+96)
    line(c, 321, 270, 321, 288, "#B4C2D8")
    reference_qr(c)


def render(font_dir):
    stats, macro, event, gate = example()
    register_fonts(Path(__file__).read_text(encoding="utf8") +
                   json.dumps([stats, macro, event], ensure_ascii=False), font_dir)
    stream = BytesIO()
    c = Canvas(stream, pagesize=(WIDTH, HEIGHT), initialFontName="label", lang="zh-CN")
    c.setAuthor("王新锐")
    c.setTitle("Storytelling Intelligence | 节拍 Beat 与剧情 DSL")
    c.setViewerPreference("PrintScaling", "None")
    masthead(c)
    scene(c)
    code_example(c, macro, event)
    compiled(c, gate)
    director(c)
    for x, right, path in [
        (LEFT, 151.5, "stories/naiwa/story.json"),
        (162, 284, "pipeline/tools/silib/script.py"),
        (295, RIGHT, "template-src/dsl/director.dsl"),
    ]:
        c.linkURL(REPO + path, (x*mm, HEIGHT-254*mm, right*mm, HEIGHT-166*mm), thickness=0)
    footer(c, stats)
    c.showPage()
    c.save()
    return stream.getvalue()


def verify(data):
    with pdfium.PdfDocument(data) as doc:
        if len(doc) != 1 or any(abs(got-want) > 0.05 for got, want in
                                zip(doc[0].get_size(), (WIDTH, HEIGHT))):
            raise ValueError("尺寸应为单页横向 A3")
        page = doc[0]
        text = page.get_textpage()
        try:
            contents = text.get_text_bounded()
            for item in [QUOTE, "BP_SI_Director", "WaitPuzzle", "OnSolved", "pz_gate", "office_door"]:
                if item not in contents:
                    raise ValueError(f"未找到 {item}")
        finally:
            text.close()
        preview = page.render(scale=150 / 72).to_pil()
        decoded = zxingcpp.read_barcodes(preview, formats=zxingcpp.BarcodeFormat.QRCode)
        if [code.text for code in decoded] != [REFERENCE]:
            raise ValueError("台本语法二维码校验失败")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument(
        "--font-dir", type=Path, default=Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    )
    args = parser.parse_args()
    if args.output.suffix.lower() != ".pdf":
        parser.error("--output 必须指定 PDF 文件")
    data = render(args.font_dir)
    verify(data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"台本、节拍表、A3 尺寸和二维码均已核对。已生成 {args.output}")
