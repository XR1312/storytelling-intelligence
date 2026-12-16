# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "fonttools==4.69.1", "pillow==13.0.0", "reportlab==4.4.9", "svglib==2.5.0",
#     "pikepdf==10.18.4", "python-calamine==0.10.0", "pypdfium2==5.15.2",
# ]
# ///
"""将订阅凭证、模型用量和六张 API 充值收据排成单页横向 A3。"""

import argparse
import calendar
import os
import re
from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pikepdf
import pypdfium2 as pdfium
from fonts import register_fonts
from python_calamine import CalamineWorkbook
from reportlab.graphics import renderPDF
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from svglib.svglib import svg2rlg

PRINT_MATERIALS = Path(__file__).resolve().parents[1]
SOURCE = PRINT_MATERIALS / "source" / "bills"
OUTPUT = PRINT_MATERIALS / "bills-usage-A3.pdf"
LOGO = PRINT_MATERIALS.parent / "brand" / "si-logo.svg"
WIDTH, HEIGHT = landscape(A3)
NAVY, TEAL, GOLD = "#192344", "#096664", "#F5B84B"
LINE = "#C7D3DC"
TITLES = ("项目开销", "API 充值收据")
BREAKDOWN = "本项目开销由两部分构成"
EXPENSES = (
    ("ChatGPT订阅", "（上图）"),
    ("Claude API", "（下表与右图，不完全统计）"),
)
TABLE_TOP = 177  # 毫米，缩短表格各行以留出两项开销的说明区
FIELDS = (
    "模型",
    "记录数",
    "未缓存输入 Token",
    "缓存读 Token",
    "缓存写 Token",
    "输出 Token",
    "总费用（美元）",
)
FOOTER_SHIFT = 180  # 原稿中的点数，只收紧订阅凭证的页内留白


def read_usage():
    with CalamineWorkbook.from_path(SOURCE / "usage.xlsx") as book:
        rows = book.get_sheet_by_name("usage").to_python()
    if len(rows) != 2 or tuple(rows[0]) != FIELDS:
        raise ValueError("usage.xlsx 的字段或记录行数有变化，请检查排版。")
    model, *counts, cost = rows[1]
    if not model or any(int(n) != n for n in counts):
        raise ValueError("模型名称或计数有误。")
    return [model, *(f"{n:,.0f}" for n in counts), format(Decimal(str(cost)), "f")]


@dataclass
class Bill:
    path: Path
    text: str
    title: str
    detail: str
    # 原稿的裁切框以左上角为原点，单位为 PDF 点。成品位置以毫米计。
    crop: tuple
    x: float
    y: float
    width: float
    date: str = ""

    @property
    def rect(self):
        left, top, right, bottom = self.crop
        h = self.width * (bottom - top) / (right - left)
        return (
            self.x * mm,
            HEIGHT - (self.y + h) * mm,
            (self.x + self.width) * mm,
            HEIGHT - self.y * mm,
        )


def date_label(month, day, year):
    number = list(calendar.month_abbr).index(month[:3])
    return f"{year}.{number:02d}.{int(day):02d}"


def check_margins(bill, image):
    """检查白边，防止更换原稿后裁掉正文，或把页脚移到正文上。"""
    left, top, right, bottom = bill.crop
    ink = image.point(lambda pixel: 255 if pixel < 248 else 0)
    if bill.date:
        bottom += FOOTER_SHIFT
        if ink.crop((0, 725 - FOOTER_SHIFT, image.width, 726)).getbbox():
            raise ValueError(f"正文下方没有足够的留白 {bill.path.name}")
    # 顶端原有黑色装饰线横跨纸面，可随两侧白边一起缩短。
    if top and ink.crop((0, 0, image.width, top)).getbbox():
        raise ValueError(f"请检查上边距 {bill.path.name}")
    ink.paste(0, (0, top, image.width, top + 6))
    x0, y0, x1, y1 = ink.getbbox()
    if x0 < left or x1 > right or y0 < top or y1 > bottom:
        raise ValueError(f"裁切框超出账单白边 {bill.path.name}")


def read_bills():
    # 两张订阅凭证并排，其余收据按文件名中的时间序号从左到右排列。
    files = sorted(SOURCE.glob("*.pdf"))
    invoice = [p for p in files if p.name.startswith("Invoice-")]
    receipt = [p for p in files if p.name.startswith("Receipt-")]
    recharges = [p for p in files if p.name.startswith("receipt-")]
    if len(files) != 8 or len(invoice) != 1 or len(receipt) != 1 or len(recharges) != 6:
        raise ValueError("需要一张订阅发票、一张订阅收据和六张充值收据。")
    bills = []
    for i, path in enumerate(invoice + receipt + recharges):
        with pdfium.PdfDocument(path) as doc:
            if len(doc) != 1:
                raise ValueError(f"{path.name} 应为单页账单。")
            page = doc[0]
            text = page.get_textpage().get_text_bounded()
            image = page.render(scale=1).to_pil().convert("L")
        if i < 2:
            match = re.search(r"Date (?:of issue|paid) (\w+) (\d+), (\d{4})", text)
            amount = re.search(r"₱([\d,.]+) (?:due|paid)", text)
            if not match or not amount or "ChatGPT Plus" not in text:
                raise ValueError(f"请检查订阅凭证格式 {path.name}")
            title = "ChatGPT Plus " + ("发票" if i == 0 else "收据")
            crop = (16, 0, 596, 764 - FOOTER_SHIFT)
            bills.append(
                Bill(
                    path,
                    text,
                    title,
                    f"PHP {amount[1]}",
                    crop,
                    9 + 108.5 * i,
                    37,
                    101.5,
                    date_label(*match.groups()),
                )
            )
        else:
            match = re.search(r"\$([\d,.]+) USD paid on (\w+) (\d+), (\d{4})", text)
            if not match or "API Balance Recharge" not in text:
                raise ValueError(f"请检查充值收据格式 {path.name}")
            title, detail = date_label(*match.groups()[1:]), f"USD {match[1]}"
            x, y = 230 + (i % 2) * 93.5, 37 + ((i - 2) // 2) * 88.5
            bills.append(Bill(path, text, title, detail, (93, 27, 504, 372), x, y, 87.5))
        check_margins(bills[-1], image)
    return bills


def label(c, text, x, baseline, size, *, right=False, font="label", color=NAVY):
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    draw = c.drawRightString if right else c.drawString
    draw(x * mm, HEIGHT - baseline * mm, text)


def block(c, x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x * mm, HEIGHT - (y + h) * mm, w * mm, h * mm, stroke=0, fill=1)


def expense_breakdown(c):
    """在两份订阅凭证和用量表之间，用左大括号并列两项开销。"""
    mid = 157.5
    lead_size, item_size, note_size = 17.5, 17, 14.5
    lead_width = c.stringWidth(BREAKDOWN, "label", lead_size) / mm
    item_width = max(c.stringWidth(name, "label", item_size) for name, _ in EXPENSES) / mm
    note_width = max(c.stringWidth(note, "sans", note_size) for _, note in EXPENSES) / mm
    width = lead_width + 19 + item_width + note_width
    if width > 204:
        raise ValueError("开销说明超出左栏宽度。")
    left = 9 + (210 - width) / 2
    label(c, BREAKDOWN, left, mid + lead_size * 0.124, lead_size)

    # 弧线连接上下两项，尖端与左侧文字的视觉中心对齐。
    c.saveState()
    c.translate((left + lead_width + 6) * mm, HEIGHT - mid * mm)
    c.scale(mm, mm)
    brace = c.beginPath()
    brace.moveTo(7, 12)
    brace.curveTo(3.5, 12, 3.5, 10, 3.5, 7)
    brace.lineTo(3.5, 4.5)
    brace.curveTo(3.5, 1.5, 2.5, 0.5, 0, 0)
    brace.curveTo(2.5, -0.5, 3.5, -1.5, 3.5, -4.5)
    brace.lineTo(3.5, -7)
    brace.curveTo(3.5, -10, 3.5, -12, 7, -12)
    c.setStrokeColor(HexColor(GOLD))
    c.setLineWidth(0.95)
    c.setLineCap(1)
    c.setLineJoin(1)
    c.drawPath(brace, stroke=1, fill=0)
    c.restoreState()

    x = left + lead_width + 19
    for (name, note), y in zip(EXPENSES, (mid - 6.1, mid + 6.1), strict=True):
        label(c, name, x, y + item_size * 0.124, item_size, color=TEAL)
        label(c, note, x + item_width, y + note_size * 0.124, note_size, font="sans")


def usage_table(c, values):
    top = TABLE_TOP
    for i, (name, value) in enumerate(zip(FIELDS, values, strict=True)):
        h = 17 if i == 0 else 19 if i == 6 else 15
        foreground, size = NAVY, 17
        if i == 0:
            block(c, 9, top, 210, h, NAVY)
            block(c, 9, top, 1.6, h, GOLD)
            foreground, size = "#FFFFFF", 19
        elif i == 6:
            block(c, 9, top, 210, h, "#E3F1EF")
            foreground, size = TEAL, 20
        elif i > 1:
            block(c, 9, top, 210, 0.22, LINE)
        if c.stringWidth(value, "label", size) > 135 * mm:
            raise ValueError(f"{name} 超出表格栏宽。")
        mid = top + h / 2
        label(
            c, name, 15, mid + 1.9, 14.5, font="label" if i in (0, 6) else "sans", color=foreground
        )
        label(c, value, 213, mid + size * 0.124, size, right=True, color=foreground)
        top += h


def layout(font_dir, bills, values):
    captions = BREAKDOWN + "".join(name + note for name, note in EXPENSES)
    register_fonts("".join(TITLES + FIELDS) + "发票收据" + values[0] + captions, font_dir)
    buf = BytesIO()
    c = Canvas(buf, pagesize=(WIDTH, HEIGHT), initialFontName="label", lang="zh-CN")
    c.setTitle("Storytelling Intelligence | 项目开销")
    c.setViewerPreference("PrintScaling", "None")
    block(c, 224.4, 9, 0.25, 279, LINE)
    logo = svg2rlg(str(LOGO))
    scale = 55 * mm / logo.width
    c.saveState()
    c.translate(164 * mm, HEIGHT - 22 * mm)
    c.scale(scale, scale)
    renderPDF.draw(logo, c, 0, 0)
    c.restoreState()
    for x, title in zip((9, 230), TITLES):
        block(c, x, 10.2, 1.5, 9.2, GOLD)
        label(c, title, x + 5, 17.8, 21.5)
    label(c, "gptsapi.net", 411, 17.6, 15, right=True, color=TEAL)
    for b in bills:
        block(c, b.x, b.y - 10.5, b.width, 10.5, "#EDF2F7")
        label(c, b.title, b.x + 3, b.y - 3.9, 11.2)
        if b.date:
            label(c, b.date, b.x + 45, b.y - 3.9, 10.8, font="sans", color="#41586A")
        label(c, b.detail, b.x + b.width - 3, b.y - 3.9, 11.2, right=True, color=TEAL)
    expense_breakdown(c)
    usage_table(c, values)
    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def compact_footer(pdf, page):
    """仅在拼版副本中平移订阅凭证的页脚文字与分隔线，保留所有原始字形。"""
    ops = pikepdf.parse_content_stream(page)
    scale = float(ops[0].operands[0])
    # 这两份 PDF 的页脚为独立的裁切区和横线，坐标系从纸张顶端向下。
    starts = []
    for i, (args, op) in enumerate(ops):
        # 原稿在页脚之后又绘制了一层正文白底，等量缩短它，防止遮挡上移后的页码。
        if str(op) == "re" and list(args) == [0, 0, 816, 937]:
            ops[i] = ([0, 0, 816, 937 - round(FOOTER_SHIFT / 0.75)], op)
        if (str(op) == "re" and 726 < float(args[1]) * scale < 728) or (
            str(op) == "cm" and 731 < float(args[5]) * scale < 732
        ):
            starts.append(i)
    if len(starts) != 2 or any(str(ops[i - 1].operator) != "q" for i in starts):
        raise ValueError("订阅凭证页脚格式有变化，请检查留白。")
    for i in reversed(starts):
        ops.insert(i, ([1, 0, 0, 1, 0, -round(FOOTER_SHIFT / scale)], pikepdf.Operator("cm")))
    page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(ops))


def compose(base, bills):
    # 保留原始字体和图形，账单上的付款链接不带入拼版。
    output = BytesIO()
    with pikepdf.open(base) as pdf:
        for b in bills:
            with pikepdf.open(b.path) as source:
                page = source.pages[0]
                if b.date:
                    compact_footer(source, page)
                form = pdf.copy_foreign(page.as_form_xobject())
                h = float(page.mediabox[3])
                left, top, right, bottom = b.crop
                form.BBox = [left, h - bottom, right, h - top]
                pdf.pages[0].add_overlay(form, pikepdf.Rectangle(*b.rect))
        pdf.save(output)
    return output.getvalue()


def verify(data, bills, values):
    with pdfium.PdfDocument(data) as pdf:
        page = pdf[0]
        if len(pdf) != 1 or any(
            abs(x - y) > 0.05 for x, y in zip(page.get_size(), (WIDTH, HEIGHT))
        ):
            raise ValueError("成品应为一页横向 A3。")
        text = page.get_textpage()
        full = "".join(text.get_text_bounded().split())
        preview = page.render(scale=3).to_pil().convert("L")
        for b in bills:
            if full.count("".join(b.text.split())) != 1:
                raise ValueError(f"拼版后的账单文字与原稿不符 {b.path.name}")
            # 文字层仍可能被白色背景覆盖，因此还要检查每张凭证右下角的页码。
            _, bottom, right, _ = b.rect
            x, y = round(right * 3), round((HEIGHT - bottom) * 3)
            if preview.crop((x - 85, y - 32, x, y)).getextrema()[0] > 170:
                raise ValueError(f"无法在拼版中看到页码 {b.path.name}")
        title = text.get_text_bounded(9 * mm, HEIGHT - 24 * mm, 163 * mm, HEIGHT)
        if title.strip() != TITLES[0]:
            raise ValueError("左上角标题与设定不符。")
        guide = text.get_text_bounded(9 * mm, HEIGHT - TABLE_TOP * mm, 219 * mm, HEIGHT - 140 * mm)
        for phrase in (BREAKDOWN, *(name + note for name, note in EXPENSES)):
            if "".join(phrase.split()) not in "".join(guide.split()):
                raise ValueError(f"开销说明缺少文字：{phrase}")
        table = text.get_text_bounded(9 * mm, 9 * mm, 219 * mm, HEIGHT - TABLE_TOP * mm)
        expected = "".join(k + v for k, v in zip(FIELDS, values, strict=True))
        if "".join(expected.split()) not in "".join(table.split()):
            raise ValueError("成品中的用量表与工作簿不符。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument(
        "--font-dir", type=Path, default=Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    )
    args = parser.parse_args()
    if args.output.suffix.lower() != ".pdf" or SOURCE in args.output.resolve().parents:
        parser.error("--output 必须指定 source/bills 以外的 PDF 文件。")
    bills, values = read_bills(), read_usage()
    data = compose(layout(args.font_dir, bills, values), bills)
    verify(data, bills, values)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"已核对 8 张凭证与 7 个用量字段，生成 {args.output}")
