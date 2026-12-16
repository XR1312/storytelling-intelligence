# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "fonttools==4.69.1",
#     "reportlab==4.4.9",
#     "pillow==13.0.0",
#     "pdfplumber==0.11.9",
#     "pypdf==6.21.4",
# ]
# ///
"""将 project_brief_v3.md 排成 brochure 的横向 A3 项目简介。"""

import argparse
import os
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from check import check_pdf
from fonts import register_fonts
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfgen.canvas import Canvas

PRINT_MATERIALS = Path(__file__).resolve().parents[1]
SOURCE = PRINT_MATERIALS / "source" / "project_brief_v3.md"
OUTPUT = PRINT_MATERIALS / "brochure-project_brief_v3-A3.pdf"
COVER = PRINT_MATERIALS.parents[1] / "promo/cover.jpg"
POSTER = PRINT_MATERIALS.parent / "poster/SI-poster.pptx"
SCREENSHOT = "ppt/media/image12.png"

# 按非空行计数，标题和嵌套说明也占一行。三个分栏分别从 0、13、31 开始。
HEADINGS = {
    0: "# project brief",
    2: "##### 项目性质",
    4: "##### 项目名称",
    6: "##### 项目题目",
    8: "##### 项目时间",
    10: "##### 项目背景",
    13: "##### 本项目中我设计的管线",
    31: "##### 项目结果",
    35: "##### 现场展示要求",
    37: "##### 其他",
}


def parse_markdown(markdown):
    lines = [line.strip() for line in markdown.splitlines() if line.strip()]
    if len(lines) != 39 or any(lines[i] != h for i, h in HEADINGS.items()):
        raise ValueError("原稿结构与 project_brief_v3 版式不一致，请检查非空行和章节标题")
    return [re.sub(r"^(?:#+\s+|\d+\.\s+|\*\s+)", "", line) for line in lines]


def split_at(text, marker):
    """让指定短语在下一行开头出现，保留短语本身。"""
    before, sep, after = text.partition(marker)
    if not sep:
        raise ValueError(f"找不到手动换行位置“{marker}”，请同步调整版式")
    return before, sep + after


def spacing(available, units, column):
    gap = available / units
    if gap <= 0:
        raise ValueError(f"{column}栏正文超出可用高度，请调整字号或行距")
    return gap


W, H = landscape(A3)
panel = W / 3
pad = 10 * mm
cw = panel - pad * 2
left = pad
mid = panel + pad
right = 2 * panel + pad
navy = "#192344"
ink = "#161E2D"
aux = "#374352"
teal = "#096664"
pale = "#A7C2C1"
gold = "#EDAC3E"
ochre = "#9F5518"
mist = "#CBD4D9"


def stroke(page, x, y, x2, y2, color, lw=0.6):
    page.setStrokeColor(HexColor(color))
    page.setLineWidth(lw)
    page.line(x, H - y, x2, H - y2)


def pic(page, file, x, top, w, h):
    focus = (0.5, 0.5)
    sw, sh = file.getSize()
    factor = max(w / sw, h / sh)
    rw = sw * factor
    rh = sh * factor
    ox = (rw - w) * focus[0]
    oy = (rh - h) * focus[1]
    page.saveState()
    p = page.beginPath()
    p.rect(x, H - top - h, w, h)
    page.clipPath(p, stroke=0, fill=0)
    page.drawImage(file, x - ox, H - top + oy - rh, width=rw, height=rh)
    page.restoreState()


def txt(page, x, y, s, face, size, color, space=0):
    t = page.beginText(x, H - y)
    t.setFont(face, size)
    t.setFillColor(HexColor(color))
    if space:
        t.setCharSpace(space)
    t.textOut(s)
    if space:
        t.setCharSpace(0)
    page.drawText(t)


def wtext(t, face, size):
    return fm.stringWidth(t, face, size)


def bullet(page, x, y, s=4.2):
    page.saveState()
    page.translate(x, H - y)
    page.rotate(45)
    page.setFillColor(HexColor(gold))
    page.rect(-s / 2, -s / 2, s, s, fill=1, stroke=0)
    page.restoreState()


BEGIN = "（“《【〔〈「‘『〖［[{("
END = "）”》】〕〉」’』〗］,.!?;:，。？！：、；％%)]}"
marks = "、。，；？！："
# 同一词内的相邻字尽量保持在一行。这些词来自本版文稿。
# fmt: off
KEEP_TOGETHER = {
    "领域", "依旧", "作品", "传承", "疑义", "交互", "即可", "利用", "需要", "基础",
    "人物", "参数", "两个", "调整", "模板", "模型", "如何", "建模", "同时", "制作",
    "乃至", "可以", "设计", "如果", "但是", "项目", "设定", "流动", "展示", "这样",
    "未来", "台本", "游戏", "阅读", "动作", "通过", "观众", "根据", "生成", "实现",
    "目前", "远景", "意义", "独特", "手搓", "体量", "文化", "聚焦", "情节", "解决",
    "使用", "最后", "基本", "一起", "剧情", "任务", "手动", "试图", "吸引", "身边",
    "现场", "方向", "希望", "示例", "系统", "中的", "成为", "技能", "说明", "逻辑",
    "仍然", "复杂", "推荐", "概念", "功能", "有则", "如有", "考虑", "审阅", "赋能", "选择",
}
# fmt: on


def is_cjk(s):
    return ord(s[0]) > 127 and s not in BEGIN + END + "—"


def is_latin(s):
    return s.isascii() and not s.isspace()


def splitstr(text, bold, plain, cl, accent):
    runs = []
    bf = False
    for chunk in re.split(r"(\*\*)", text):
        if chunk == "**":
            bf = not bf
            continue
        for match in re.finditer(r"[a-zA-Z0-9]+(?:[/.+-][a-zA-Z0-9+]+)*(?:\+\+|/)?|——|.", chunk):
            v = match.group()
            runs.append((v, bold if bf else plain, accent if bf else cl))
    return runs


def inter(a, b):
    if a in marks and b in END + BEGIN:
        return -0.38
    if a in END and b in END:
        return -0.36
    if a in BEGIN and b in BEGIN:
        return -0.30
    if (is_latin(a) and is_cjk(b)) or (is_cjk(a) and is_latin(b)):
        return 0.135
    return 0


class Paragraph:
    """中文避头尾、词间距和两端对齐，宽度计算以字号为单位。"""

    def __init__(
        self,
        page,
        text,
        width,
        fs,
        lead,
        color=ink,
        face="body",
        em="strong",
        accent=teal,
        justify=True,
    ):
        self.page = page
        self.fs = fs
        self.lead = lead
        items = splitstr(text, em, face, color, accent)
        self.items = items
        self.width = width
        lens = [wtext(t, f, fs) / fs for t, f, c in items]
        gap = [0] + [inter(items[i - 1][0], items[i][0]) for i in range(1, len(items))]
        self.gap = gap
        self.lens = lens
        cap = width / fs
        n = len(items)

        def hanging(s):
            if s in marks:
                return 0.41
            if s in END:
                return 0.18
            return 0

        # 动态规划选择全段的断行点，兼顾行末标点、词语完整性和末行长度。
        @lru_cache(None)
        def break_lines(start):
            if start == n:
                return (0, [])
            best = 1e7
            answer = []
            length = 0
            for j in range(start, n):
                length += lens[j] + (gap[j] if j > start else 0)
                current = items[j][0]
                nxt = items[j + 1][0] if j < n - 1 else None
                if length > cap + 1.6:
                    break
                if (
                    current in BEGIN
                    or (nxt and nxt in END + " ")
                    or (nxt and current.endswith("/") and is_latin(nxt))
                ):
                    continue
                measure = length - (lens[j] if current == " " else 0)
                diff = cap - measure
                if diff < -0.95 - hanging(current):
                    continue
                if j == n - 1:
                    penalty = (
                        0.03 * max(diff - 0.74 * cap, 0) ** 2 + max(0, 5.3 - measure) ** 2 * 0.91
                    )
                    if diff < -hanging(current):
                        penalty += 5 * (-diff - hanging(current)) ** 2
                else:
                    penalty = 1.2 * max(0, diff) ** 2 + 3 * max(0, -diff - hanging(current)) ** 2
                    if current in marks + "）》”":
                        penalty -= 0.25
                    if current == "—":
                        penalty += 1
                    if current + nxt in KEEP_TOGETHER:
                        penalty += 2.1
                        if current in "传参需交基依作利疑即":
                            penalty += 2.3
                    if current + nxt in {
                        "比如",
                        "奶娃",
                        "然而",
                        "互式",
                        "社会",
                        "现实",
                        "热梗",
                        "传承",
                        "经典",
                    }:
                        penalty += 7
                    if current == "两" and nxt == "个":
                        penalty += 4
                    if current == "个" and nxt == "demo":
                        penalty += 8
                    if current == "到" and nxt == "unreal-mcp":
                        penalty += 2
                    if current == "用" and nxt == "到":
                        penalty += 1.4
                    if current in "的这（与和或在我用如及把向也":
                        penalty += 0.35
                cost, nx = break_lines(j + 1)
                val = penalty + cost + 5
                if val < best:
                    best = val
                    answer = [(start, j if current == " " else j + 1, measure)] + nx
            return best, answer

        _, rows = break_lines(0)
        if not rows:
            raise ValueError(f"无法排入当前栏宽：{text[:24]}")
        self.rows = rows
        self.ht = lead * len(rows)
        self.justify = justify

    def draw(self, x, top):
        for num, (a, b, length) in enumerate(self.rows):
            baseline = top + (self.lead - self.fs) * 0.5 + self.fs * 0.869 + num * self.lead
            curx = x
            fs = self.fs
            last = num == len(self.rows) - 1
            end = self.items[b - 1][0]
            hang = 0.30 if end in marks else 0.14 if end in END else 0
            delta = self.width - length * fs
            if last or not self.justify:
                added = min(0, delta + hang * fs)
            else:
                added = delta + hang * fs
            step = max(-0.054 * fs, min(0.076 * fs, added / max(b - a - 1, 1)))
            # 合并字距一致的文本，英文单词内部保持原字距。
            seg = ""
            origin = 0
            prev = None
            for j in range(a, b):
                val, face, col = self.items[j]
                if j > a:
                    curx += self.gap[j] * fs + step
                chspace = step if len(val) == 1 else 0.0
                form = (face, col, chspace)
                if prev and (prev != form or self.gap[j] != 0 or len(val) > 1):
                    txt(self.page, origin, baseline, seg, prev[0], fs, prev[1], prev[2])
                    seg = ""
                if not seg:
                    origin = curx
                seg += val
                prev = form
                curx += self.lens[j] * fs
            if seg:
                txt(self.page, origin, baseline, seg, prev[0], fs, prev[1], prev[2])
            if curx - x > self.width + 0.55 * fs:
                raise ValueError(f"文字超出栏宽：{seg}")
        return top + self.ht


def head(page, x, title, note=None):
    if note is not None:
        txt(page, x, 49.7, "project ", "GB", 25.5, navy, -0.5)
        txt(page, x + wtext("project", "GB", 25.5) + 2.2, 49.7, "brief", "GZ", 25.5, ochre, -0.5)
        para = Paragraph(page, note, 194, 9.05, 12, aux, "sans", "label", teal, justify=False)
        length = para.rows[0][2] * para.fs
        para.draw(x + cw - length, 39)
    else:
        txt(page, x, 50, title, "display", 22.0, navy, 0.8)
    stroke(page, x, 63.5, x + cw, 63.5, navy, 1)
    stroke(page, x, 63.5, x + 34, 63.5, gold, 3.1)


def sub(page, x, top, title, big=False):
    sz = 17.5 if big else 14.2
    txt(page, x, top + sz * 0.88, title, "label", sz, teal, 0.35)
    return top + sz + 6


start = 76
bottom = H - pad


def draw_introduction(page, content):
    head(page, left, content[0], content[1])
    height = cw * 9 / 16
    pic(page, ImageReader(str(COVER)), left, start, cw, height)

    fs, lead = 11.4, 17.3

    def body(text):
        return Paragraph(page, text, cw, fs, lead)

    name, explanation = split_at(content[5], "（")
    sections = {
        2: [body(content[3])],
        4: [body(name), body(explanation)],
        6: [Paragraph(page, content[7], cw, 12.35, 18.3, accent=navy)],
        8: [body(content[9])],
        10: [body(content[11]), body(content[12])],
    }
    y = start + height
    total = (
        sum(p.ht for section in sections.values() for p in section) + len(sections) * (14.2 + 6) + 9
    )
    gap = spacing(bottom - y - total, len(sections), "左")
    for index, section in sections.items():
        y = sub(page, left, y + gap, content[index])
        y = section[0].draw(left, y)
        if index == 4:
            y = section[1].draw(left - fs * 0.48, y)
        elif index == 10:
            y = section[1].draw(left, y + 9)
    return y


def draw_pipeline(page, content):
    head(page, mid, content[13])
    fs, lead, inset = 10.95, 15.75, 24
    intro = Paragraph(page, content[14], cw, fs, lead)
    scope = Paragraph(page, content[15], cw, 10.7, lead, teal, "label")
    # 保持第 3、8 步的五条说明缩进，序号只计主步骤。
    notes = {19, 20, 26, 27, 28}
    breaks = {24: "（可能需要用到", 28: "以免"}
    rows = {}
    for index in range(16, 31):
        parts = split_at(content[index], breaks[index]) if index in breaks else [content[index]]
        if index in notes:
            rows[index] = [
                Paragraph(page, part, cw - inset - 11, 10.25, 14.65, aux, "sans") for part in parts
            ]
        else:
            rows[index] = [Paragraph(page, part, cw - inset, fs, lead) for part in parts]
    y = intro.draw(mid, start)
    y = scope.draw(mid, y + 10) + 11
    height = sum(p.ht for row in rows.values() for p in row)
    gap = spacing(bottom - y - height, 10 + len(notes) * 0.55, "中")
    number = 0
    last = None
    for index, row in rows.items():
        if index in notes:
            y += gap * 0.55
            bullet(page, mid + inset + 3.2, y + row[0].lead * 0.5, 3.5)
            for p in row:
                y = p.draw(mid + inset + 11, y)
        else:
            y += gap
            number += 1
            cy = y + lead / 2
            if last is not None:
                stroke(page, mid + 7.2, last + 9, mid + 7.2, cy - 9, pale, 0.62)
            last = cy
            label = f"{number:02d}"
            txt(
                page, mid + 7.2 - wtext(label, "CB", 12.3) * 0.5, cy + 4.02, label, "CB", 12.3, teal
            )
            for i, p in enumerate(row):
                y = p.draw(mid + inset - (fs * 0.44 if i else 0), y)
    return y


def draw_results(page, content):
    head(page, right, content[31])
    fs, lead = 11.55, 18.35
    intro, rest = split_at(content[36], "其一")
    first, second = split_at(rest, "其二")
    result = Paragraph(page, content[32], cw, fs, lead)
    template = Paragraph(
        page, content[33].replace("storytelling模板", "**storytelling模板**"), cw - 13, 11.15, 17.85
    )
    params = Paragraph(page, content[34].replace("相关参数", "**相关参数**"), cw - 13, 11.15, 17.85)
    demos = [
        Paragraph(page, intro, cw, 10.96, lead),
        Paragraph(page, first.replace("其一", "**其一**"), cw, fs, lead),
        Paragraph(page, second.replace("其二", "**其二**"), cw, fs, lead),
    ]
    conclusion = Paragraph(
        page, content[38].replace("独特价值与独特贡献", "**独特价值与独特贡献**"), cw, fs, lead
    )
    img_height = cw * 0.462
    total = sum(p.ht for p in [result, template, params, *demos, conclusion])
    room = bottom - start - 12 - total - 2 * (17.5 + 6) - img_height
    factor = spacing(room, 8 + 7 + 22 + 13 + 20, "右")
    y = result.draw(right, start)
    for p, space in [(template, 8), (params, 7)]:
        y += factor * space
        bullet(page, right + 4, y + 8.95, 4.95)
        y = p.draw(right + 13, y)
    y = sub(page, right, y + 22 * factor, content[35], True)
    for i, p in enumerate(demos):
        y = p.draw(right, y + (6 if i else 0))
    y += 13 * factor
    with ZipFile(POSTER) as pres:
        screen = ImageReader(BytesIO(pres.read(SCREENSHOT)))
    pic(page, screen, right, y, cw, img_height)
    y = sub(page, right, y + img_height + 20 * factor, content[37], True)
    return conclusion.draw(right, y)


def render(pdf, content):
    rl_config.useA85 = 0
    page = Canvas(
        str(pdf), pagesize=(W, H), pageCompression=1, lang="zh-CN", initialFontName="body"
    )
    page.setTitle("Storytelling Intelligence  |  Project Brief")
    page.setAuthor("王新锐")
    page.setSubject("AI驱动的自动化游戏剧情制作")
    page.setCreator("Storytelling Intelligence")
    page.setViewerPreference("PrintScaling", "None")
    for x in (panel, 2 * panel):
        stroke(page, x, pad, x, bottom, mist, 0.55)
    for draw in (draw_introduction, draw_pipeline, draw_results):
        if abs(draw(page, content) - bottom) > 0.01:
            raise ValueError(f"{draw.__name__} 未在预期位置结束")
    page.showPage()
    page.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT, help="目标 PDF 路径，默认 %(default)s")
    parser.add_argument(
        "--font-dir",
        type=Path,
        default=Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        help="包含中英文字体的目录",
    )
    parser.add_argument("--check", action="store_true", help="只检查已有 PDF，不重新排版")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.suffix.lower() != ".pdf":
        parser.error("--output 必须指向 .pdf 文件")
    markdown = SOURCE.read_text(encoding="utf-8-sig")
    if args.check:
        check_pdf(output, markdown)
        return

    content = parse_markdown(markdown)
    register_fonts(markdown, args.font_dir)
    output.parent.mkdir(parents=True, exist_ok=True)
    # 校验完成后再替换目标，原稿改动引起的排版失败不会破坏旧版。
    with TemporaryDirectory(dir=output.parent) as tmp:
        draft = Path(tmp) / output.name
        render(draft, content)
        check_pdf(draft, markdown)
        draft.replace(output)
    print(f"已生成 {output}")


if __name__ == "__main__":
    main()
