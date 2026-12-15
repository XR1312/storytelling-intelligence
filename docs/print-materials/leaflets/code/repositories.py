# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "fonttools==4.69.1", "pillow==13.0.0", "reportlab==4.4.9", "svglib==2.5.0",
#     "qrcode==8.2", "pypdfium2>=4.30,<6", "zxing-cpp==3.2.2",
# ]
# ///
"""把流程图和三个仓库入口排成单页横向 A4，回读成品中的二维码。"""

import argparse
import math
import os
import re
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
import qrcode
import zxingcpp
from fonts import register_fonts
from reportlab.graphics import renderPDF
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from svglib.svglib import svg2rlg

LEAFLETS = Path(__file__).resolve().parent.parent
SOURCE = LEAFLETS / "source" / "SI-flowchat.svg"
OUTPUT = LEAFLETS / "SI-flowchat-repositories-A4.pdf"
FLOW_TITLE = "workflow 的管线示意图"
RELEASE = "本项目源码、发行包（含游戏 demo）已公开发布"
INVITATION = "如果觉得本项目有帮助，欢迎点个 Star"
REPOS = (
    ("GitHub仓库", "https://github.com/XR1312/storytelling-intelligence"),
    ("Gitee仓库（国内）", "https://gitee.com/XR1312/storytelling-intelligence"),
    (
        "清华大学GitLab仓库（需用清华ID登录）",
        "https://git.tsinghua.edu.cn/wangxr26/storytelling-intelligence",
    ),
)

NAVY = HexColor("#192B53")
PURPLE = HexColor("#482373")
BLUE = HexColor("#1F4E8C")
GOLD = HexColor("#F7B84A")
WIDTH, HEIGHT = landscape(A4)


def draw_qr(page, url, x, center):
    """二维码的黑色部分宽 33.14 mm，四周另留四个模块宽的白边。"""
    qr = qrcode.QRCode(version=6, error_correction=qrcode.constants.ERROR_CORRECT_Q, border=4)
    qr.add_data(url, optimize=0)
    qr.make(fit=False)
    cells = qr.get_matrix()
    size = 39.6 * mm
    unit = size / len(cells)
    page.saveState()
    page.translate(x - qr.border * unit, center + size / 2)
    page.setFillGray(0)
    path = page.beginPath()
    # 同一行连续的深色模块合成一个矩形，保留矢量边界。
    for i, row in enumerate(cells):
        first = None
        for j, black in enumerate(row):
            if black and first is None:
                first = j
            elif not black and first is not None:
                path.rect(first * unit, -(i + 1) * unit, (j - first) * unit, unit)
                first = None
    page.drawPath(path, stroke=0, fill=1, fillMode=1)
    page.restoreState()


def draw_svg(page, path, left, top, width):
    svg = svg2rlg(str(path))
    scale = width / svg.width
    page.saveState()
    page.translate(left, HEIGHT - top - svg.height * scale)
    page.scale(scale, scale)
    renderPDF.draw(svg, page, 0, 0)
    page.restoreState()


def draw_flow_title(page):
    # 利用步骤 01 到 03 左侧的空白。英文整体顺时针旋转，中文保持正立。
    word, chinese = FLOW_TITLE.split()
    x, top, bottom = 13.5 * mm, HEIGHT - 9.2 * mm, HEIGHT - 67.7 * mm
    size = 14.2
    page.saveState()
    page.setFont("label", size)
    page.setFillColor(PURPLE)
    page.saveState()
    page.translate(x - size * 0.36, top)
    page.rotate(-90)
    page.drawString(0, 0, word)
    page.restoreState()
    y = top - page.stringWidth(word, "label", size) - 1.9 * mm
    advance = (y - bottom) / len(chinese)
    for i, character in enumerate(chinese):
        page.drawCentredString(x, y - (i + 0.5) * advance - size * 0.37, character)
    page.setStrokeColor(HexColor("#CBC2E2"))
    page.setLineWidth(0.75)
    page.line(21.5 * mm, top, 21.5 * mm, bottom)
    page.setStrokeColor(GOLD)
    page.setLineWidth(2.6)
    page.line(21.5 * mm, top, 21.5 * mm, top - 8 * mm)
    page.restoreState()


def draw_announcement(page, left, right):
    page.saveState()
    if page.stringWidth(RELEASE, "sans", 14.2) > right - left:
        raise ValueError("发布说明超出右边距")
    page.setFont("sans", 14.2)
    page.setFillColor(NAVY)
    page.drawString(left, HEIGHT - 37.2 * mm, RELEASE)

    y = HEIGHT - 43.3 * mm
    star = page.beginPath()
    for i in range(10):
        angle = math.pi * i / 5
        radius = (2.75 if i % 2 == 0 else 1.36) * mm
        point = (left + 2.65 * mm + radius * math.sin(angle), y + radius * math.cos(angle))
        if i == 0:
            star.moveTo(*point)
        else:
            star.lineTo(*point)
    star.close()
    page.setFillColor(GOLD)
    page.drawPath(star, stroke=0, fill=1)
    text = page.beginText(left + 7.7 * mm, y - 1.73 * mm)
    for run in re.findall(r"[A-Za-z]+|[^A-Za-z]+", INVITATION):
        highlight = run.isascii() and run.isalpha()
        text.setFont("label" if highlight else "sans", 14.2)
        text.setFillColor(PURPLE if highlight else NAVY)
        text.textOut(run)
    if text.getX() > right:
        raise ValueError("邀请语超出右边距")
    page.drawText(text)
    page.restoreState()


def render(font_dir):
    heading = "项目仓库"
    register_fonts(
        heading + FLOW_TITLE + RELEASE + INVITATION + "".join(label for label, _ in REPOS), font_dir
    )
    pdfmetrics.registerFont(TTFont("url", str(font_dir / "calibri.ttf")))
    stream = BytesIO()
    page = Canvas(stream, pagesize=(WIDTH, HEIGHT), initialFontName="label", lang="zh-CN")
    page.setTitle("Storytelling Intelligence | 游戏剧情制作流程与项目仓库")
    page.setAuthor("王新锐")
    page.setViewerPreference("PrintScaling", "None")

    # 左右两栏各占半张纸，正中线可作对折参考。
    flow_width = 195.4 * mm * 1024 / 1650
    draw_svg(page, SOURCE, (WIDTH / 2 - flow_width) / 2, 7.3 * mm, flow_width)
    draw_flow_title(page)
    page.setLineWidth(0.62)
    page.setStrokeColor(HexColor("#CCD2DF"))
    page.line(WIDTH / 2, 9 * mm, WIDTH / 2, HEIGHT - 9 * mm)

    left, right = WIDTH / 2 + 10 * mm, WIDTH - 10 * mm
    draw_svg(page, LEAFLETS.parents[1] / "brand/si-logo.svg", left - mm, 8.3 * mm, 82 * mm)
    page.setFillColor(NAVY)
    page.setFont("label", 20.6)
    page.drawRightString(right, HEIGHT - 22.4 * mm, heading)
    draw_announcement(page, left, right)
    rule = HEIGHT - 50.8 * mm
    page.setStrokeColor(NAVY)
    page.setLineWidth(1.04)
    page.line(left, rule, right, rule)
    page.setStrokeColor(GOLD)
    page.setLineWidth(3.1)
    page.line(left, rule, left + 16.4 * mm, rule)

    x = left + 37.25 * mm
    row_height = 51.2 * mm
    for i, (label, url) in enumerate(REPOS):
        center = rule - (i + 0.5) * row_height
        if i:
            page.setStrokeColor(HexColor("#CDD4E1"))
            page.setLineWidth(0.6)
            page.line(left, center + row_height / 2, right, center + row_height / 2)
        draw_qr(page, url, left, center)

        title, bracket, note = label.partition("（")
        lines = [
            (title, "label", 16.5, PURPLE, x, center + mm),
            (
                bracket + note,
                "sans",
                11.6,
                NAVY,
                x + page.stringWidth(title, "label", 16.5),
                center + 1.08 * mm,
            ),
            (url, "url", 10.15, BLUE, x, center - 6.1 * mm),
        ]
        for text, font, size, color, start, baseline in lines:
            if start + page.stringWidth(text, font, size) > right:
                raise ValueError(f"请调整栏宽或字号，文字超出右边距：{text}")
            if text:
                page.setFont(font, size)
                page.setFillColor(color)
                page.drawString(start, baseline, text)
        # 每个二维码、标签和网址共享同一个点击区域。
        page.linkURL(
            url, (left - 3.25 * mm, center - 20 * mm, right, center + 20 * mm), thickness=0
        )
    page.showPage()
    page.save()
    return stream.getvalue()


def verify(data):
    with pdfium.PdfDocument(data) as doc:
        page = doc[0]
        if len(doc) != 1 or any(
            abs(got - want) > 0.05 for got, want in zip(page.get_size(), (WIDTH, HEIGHT))
        ):
            raise ValueError("应为单页横向 A4")
        preview = page.render(scale=150 / 72).to_pil()
        codes = zxingcpp.read_barcodes(preview, formats=zxingcpp.BarcodeFormat.QRCode)
        decoded = [code.text for code in sorted(codes, key=lambda code: code.position.top_left.y)]
        if decoded != [url for _, url in REPOS]:
            raise ValueError(f"二维码回读与原网址不符：{decoded}")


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
    print(f"已验证三个二维码并生成 {args.output}")
