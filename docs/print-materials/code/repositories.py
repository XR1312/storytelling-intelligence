# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "fonttools==4.69.1", "pillow==13.0.0", "reportlab==4.4.9", "svglib==2.5.0",
#     "qrcode==8.2", "pypdfium2>=4.30,<6", "zxing-cpp==3.2.2",
# ]
# ///
"""生成 brochure 的 A4 流程图、仓库与封面页，回读成品中的二维码。"""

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

PRINT_MATERIALS = Path(__file__).resolve().parents[1]
SOURCE = PRINT_MATERIALS / "source" / "SI-flowchat.svg"
BRAND = PRINT_MATERIALS.parent / "brand"
OUTPUT = PRINT_MATERIALS / "brochure-SI-flowchat-repositories-A4.pdf"
FLOW_TITLE = "workflow 的管线示意图"
FLOW_NOTE = "详细描述见 project brief"
REPO_TITLE = "项目仓库"
TAGLINE = "AI 驱动的自动化游戏剧情制作"
RELEASE = "本项目源码、发行包（含游戏 demo）已公开发布"
BACK_HINT = "项目地址见背面"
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
COLUMN = WIDTH / 3
MARGIN = 7 * mm
RULE = HEIGHT - 35.5 * mm
QR_SIZE = 36.5 * mm


def draw_qr(page, url, x, center):
    """以 (x, center) 为中心，四周保留四个模块宽的白边。"""
    qr = qrcode.QRCode(version=6, error_correction=qrcode.constants.ERROR_CORRECT_Q, border=4)
    qr.add_data(url, optimize=0)
    qr.make(fit=False)
    cells = qr.get_matrix()
    unit = QR_SIZE / len(cells)
    page.saveState()
    page.translate(x - QR_SIZE / 2, center + QR_SIZE / 2)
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


def centered(page, x, y, runs):
    """混排一行文字，避免长网址或封面文案越过折线。"""
    width = sum(page.stringWidth(value, face, size) for value, face, size, _ in runs)
    if width > COLUMN - 2 * MARGIN:
        raise ValueError(f"单行文字超出栏宽：{''.join(run[0] for run in runs)}")
    text = page.beginText(x - width / 2, y)
    for value, face, size, color in runs:
        text.setFont(face, size)
        text.setFillColor(color)
        text.textOut(value)
    page.drawText(text)


def draw_rule(page, left):
    page.setStrokeColor(NAVY)
    page.setLineWidth(1.04)
    page.line(left, RULE, left + COLUMN - 2 * MARGIN, RULE)
    page.setStrokeColor(GOLD)
    page.setLineWidth(3.1)
    page.line(left, RULE, left + 13 * mm, RULE)


def draw_workflow(page):
    # 两行共用左边距，基线分别与中栏的标题和邀请语对齐。
    for value, font, size, color, top in (
        (FLOW_TITLE, "label", 18, NAVY, 16.3 * mm),
        (FLOW_NOTE, "sans", 13, BLUE, 28.95 * mm),
    ):
        if page.stringWidth(value, font, size) > COLUMN - 2 * MARGIN:
            raise ValueError(f"流程图上方文字超出栏宽：{value}")
        page.setFont(font, size)
        page.setFillColor(color)
        page.drawString(MARGIN, HEIGHT - top, value)
    draw_rule(page, MARGIN)

    # 流程图自带左右留白，按原 SVG 宽高比整体缩放。
    width = 91 * mm
    draw_svg(page, SOURCE, (COLUMN - width) / 2, 45.5 * mm, width)


def draw_invitation(page, left, right):
    y = HEIGHT - 27.5 * mm
    star = page.beginPath()
    for i in range(10):
        angle = math.pi * i / 5
        radius = (2.4 if i % 2 == 0 else 1.18) * mm
        point = (left + 2.3 * mm + radius * math.sin(angle), y + radius * math.cos(angle))
        if i == 0:
            star.moveTo(*point)
        else:
            star.lineTo(*point)
    star.close()
    page.setFillColor(GOLD)
    page.drawPath(star, stroke=0, fill=1)
    text = page.beginText(left + 6.4 * mm, y - 1.45 * mm)
    for run in re.findall(r"[A-Za-z]+|[^A-Za-z]+", INVITATION):
        highlight = run.isascii() and run.isalpha()
        text.setFont("label" if highlight else "sans", 11.8)
        text.setFillColor(PURPLE if highlight else NAVY)
        text.textOut(run)
    if text.getX() > right:
        raise ValueError("邀请语超出栏宽")
    page.drawText(text)


def draw_repos(page):
    left, right = COLUMN + MARGIN, 2 * COLUMN - MARGIN
    draw_svg(page, BRAND / "si-logo.svg", left - 0.6 * mm, 7.4 * mm, 51 * mm)
    page.setFillColor(NAVY)
    page.setFont("label", 18)
    page.drawRightString(right, HEIGHT - 16.3 * mm, REPO_TITLE)
    draw_invitation(page, left, right)
    draw_rule(page, left)

    x = WIDTH / 2
    row_height = (RULE - 6.5 * mm) / len(REPOS)
    for i, (label, url) in enumerate(REPOS):
        top = RULE - i * row_height
        if i:
            page.setStrokeColor(HexColor("#CDD4E1"))
            page.setLineWidth(0.6)
            page.line(left, top, right, top)
        title, bracket, note = label.partition("（")
        centered(page, x, top - 8.4 * mm, [
            (title, "label", 14.4, PURPLE),
            (bracket + note, "sans", 10, NAVY),
        ])
        draw_qr(page, url, x, top - 28 * mm)
        centered(page, x, top - 50 * mm, [(url, "url", 9.1, BLUE)])
        # 整行都可点击，点击区域不越过上下分隔线。
        page.linkURL(url, (left, top - row_height, right, top), thickness=0)


def draw_cover(page):
    x = WIDTH - COLUMN / 2
    size = 62 * mm
    # 将标志和下方三行文字作为整体居中，保留原来的行距。
    lines = (
        (TAGLINE, "label", 15.4, NAVY, 12.5 * mm),
        (RELEASE, "sans", 10.6, NAVY, 26.5 * mm),
        (BACK_HINT, "label", 11.4, PURPLE, 34.5 * mm),
    )
    top = (HEIGHT - size - lines[-1][-1]) / 2
    draw_svg(page, BRAND / "si-square.svg", x - size / 2, top, size)
    for value, font, points, color, offset in lines:
        centered(page, x, HEIGHT - top - size - offset, [(value, font, points, color)])


def render(font_dir):
    register_fonts(
        REPO_TITLE + FLOW_TITLE + FLOW_NOTE + TAGLINE + RELEASE + BACK_HINT + INVITATION
        + "".join(label for label, _ in REPOS),
        font_dir,
    )
    pdfmetrics.registerFont(TTFont("url", str(font_dir / "calibri.ttf")))
    stream = BytesIO()
    page = Canvas(stream, pagesize=(WIDTH, HEIGHT), initialFontName="label", lang="zh-CN")
    page.setTitle("Storytelling Intelligence | 游戏剧情制作流程与项目仓库")
    page.setAuthor("王新锐")
    page.setViewerPreference("PrintScaling", "None")

    # A4 横向三等分，折线分别位于距左边 99 mm、198 mm 处。
    page.setLineWidth(0.5)
    page.setStrokeColor(HexColor("#CCD2DF"))
    for fold in (COLUMN, 2 * COLUMN):
        page.line(fold, 7 * mm, fold, HEIGHT - 7 * mm)
    draw_workflow(page)
    draw_repos(page)
    draw_cover(page)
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
        expected = [
            [FLOW_TITLE, FLOW_NOTE],
            [REPO_TITLE, INVITATION, *(line for repo in REPOS for line in repo)],
            [TAGLINE, RELEASE, BACK_HINT],
        ]
        text = page.get_textpage()
        try:
            for i, lines in enumerate(expected):
                actual = text.get_text_bounded(i * COLUMN, 0, (i + 1) * COLUMN, HEIGHT)
                if actual.splitlines() != lines:
                    raise ValueError(f"第 {i + 1} 栏文字或换行不符：{actual!r}")
        finally:
            text.close()
        preview = page.render(scale=150 / 72).to_pil()
        codes = zxingcpp.read_barcodes(preview, formats=zxingcpp.BarcodeFormat.QRCode)
        decoded = [code.text for code in sorted(codes, key=lambda code: code.position.top_left.y)]
        if decoded != [url for _, url in REPOS]:
            raise ValueError(f"二维码回读与原网址不符：{decoded}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT, help="目标 PDF 路径，默认 %(default)s")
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
