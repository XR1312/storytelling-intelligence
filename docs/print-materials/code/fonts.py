"""根据原稿生成静态字体子集，直接交给 ReportLab，不在仓库分发字体。"""

from io import BytesIO
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as PDFont

FACES = [
    ("body", "Serif", 470),
    ("strong", "Serif", 735),
    ("label", "Sans", 735),
    ("display", "Serif", 885),
    ("sans", "Sans", 470),
]
LATIN = {"GB": "georgiab.ttf", "GZ": "georgiaz.ttf", "CB": "consolab.ttf"}


def register_fonts(text: str, directory: Path) -> None:
    paths = {family: directory / f"Noto{family}SC-VF.ttf" for _, family, _ in FACES}
    missing = {
        p.name
        for p in [*paths.values(), *(directory / f for f in LATIN.values())]
        if not p.is_file()
    }
    if missing:
        raise FileNotFoundError(
            f"{directory} 缺少 {', '.join(sorted(missing))}。可用 --font-dir 指定字体目录。"
        )

    characters = text + "".join(map(chr, range(32, 127))) + "· •　「」—— 、"
    opts = Options()
    opts.layout_features = []
    opts.hinting = False
    opts.notdef_outline = True
    for name, family, weight in FACES:
        with TTFont(paths[family]) as font:
            unavailable = set(characters) - set(map(chr, font.getBestCmap())) - {"\n", "\r", "\t"}
            if unavailable:
                raise ValueError(f"{paths[family].name} 缺少字形 {''.join(sorted(unavailable))}")
            subset = Subsetter(options=opts)
            subset.populate(text=characters)
            subset.subset(font)
            instantiateVariableFont(font, {"wght": weight}, inplace=True)
            # 不同字重需有独立的 PostScript 名称，防止 ReportLab 合并字体。
            family_name = f"Noto {family} SC {weight}"
            ps_name = f"Noto{family}SC-{weight}"
            names = {
                1: family_name,
                2: "Regular",
                3: ps_name,
                4: family_name,
                6: ps_name,
                16: family_name,
                17: "Regular",
            }
            for record in font["name"].names:
                if record.nameID in names:
                    record.string = names[record.nameID].encode(record.getEncoding())
            data = BytesIO()
            font.save(data)
            data.seek(0)
            pdfmetrics.registerFont(PDFont(name, data))
    for name, filename in LATIN.items():
        pdfmetrics.registerFont(PDFont(name, str(directory / filename)))
