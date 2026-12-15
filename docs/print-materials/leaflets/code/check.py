"""检查项目简介的纸张尺寸、正文顺序、嵌入字体和三栏文字边距。"""

import re
from pathlib import Path

import pdfplumber
from pypdf import PdfReader
from reportlab.lib.units import mm


def check_pdf(pdf: Path, markdown: str) -> None:
    reader = PdfReader(pdf)
    if len(reader.pages) != 1:
        raise ValueError("PDF 应为单页")
    page = reader.pages[0]
    if (
        abs(float(page.mediabox.width) / mm - 420) > 0.01
        or abs(float(page.mediabox.height) / mm - 297) > 0.01
    ):
        raise ValueError("页面尺寸应为横向 A3（420 × 297 mm）")

    # 十个步骤的序号在纸上排成 01 到 10，忽略 Markdown 标记和排版空白。
    expected = "".join(
        re.sub(r"^(\d+)\. ", lambda m: m[1].zfill(2), line.strip())
        for line in markdown.splitlines()
    )
    source = re.sub(r"[#*\s]", "", expected)
    actual = re.sub(r"\s", "", page.extract_text())
    if source != actual:
        raise ValueError("PDF 正文或阅读顺序与 Markdown 不符，请检查排版脚本和原稿结构")

    fonts = page["/Resources"]["/Font"]
    for ref in fonts.values():
        font = ref.get_object()
        if "/FontFile2" not in font["/FontDescriptor"] or "/ToUnicode" not in font:
            raise ValueError(f"字体或 Unicode 映射未嵌入：{font['/BaseFont']}")

    with pdfplumber.open(pdf) as book:
        sheet = book.pages[0]
        width = sheet.width / 3
        for i in range(3):
            start, end = i * width, (i + 1) * width
            chars = [c for c in sheet.chars if start <= c["x0"] < end and c["text"].strip()]
            if not chars:
                raise ValueError(f"第 {i + 1} 栏缺少正文")
            margins = (
                min(c["x0"] for c in chars) - start,
                end - max(c["x1"] for c in chars),
                min(c["top"] for c in chars),
                sheet.height - max(c["bottom"] for c in chars),
            )
            # 10 mm 版心边界允许标点悬挂和字形外伸。
            if min(margins) <= 7.8 * mm:
                raise ValueError(f"第 {i + 1} 栏文字过于靠近纸边或折线")
        if len(sheet.images) != 2:
            raise ValueError("页面应有宣传片封面和实机截图各一张")
        dpi = [round(img["srcsize"][0] * 72 / img["width"]) for img in sheet.images]
    print(
        f"校验通过，A3 横向单页，正文 {len(actual)} 字符，嵌入字体 {len(fonts)} 组，配图 {dpi} dpi。"
    )
