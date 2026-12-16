# 宣传页排版

安装 [uv](https://docs.astral.sh/uv/) 后，在仓库根目录运行以下命令。排版脚本要求 Python 3.12 或更高版本，`uv` 会按脚本开头的声明准备运行环境。首次运行需要下载依赖。

默认生成的 PDF 保存在 `docs/print-materials/` 下。各脚本都支持 `--output preview.pdf`，可将预览另存到当前工作目录，保留原 PDF。

## brochure 三折页

[A4 合订版](../brochure-A4.pdf) 和 [压缩版](../brochure-A4-compressed.pdf) 的页序相同。

1. [项目简介](../brochure-project_brief_v3-A4.pdf) 由 [A3 项目简介](../brochure-project_brief_v3-A3.pdf) 等比例缩至横向 A4。
2. [流程图、项目仓库与封面](../brochure-SI-flowchat-repositories-A4.pdf) 原尺寸为横向 A4。

以下两个脚本分别生成单页。更新单页后，如需同步合订版，请先将项目简介缩至 A4，再按上面的顺序合并两页并更新压缩版。

### A3 项目简介

运行 [brief.py](brief.py) 生成 [brochure-project_brief_v3-A3.pdf](../brochure-project_brief_v3-A3.pdf)。

```powershell
uv run docs/print-materials/code/brief.py
```

脚本读取 [原稿](../source/project_brief_v3.md) 后，在临时目录中排版。页数、尺寸、文字顺序、嵌入字体、栏边距和配图数量全部通过检查后，脚本才会替换原 PDF。

仅 `brief.py` 支持 `--check`，可单独校验已有 PDF，不写入文件。

左栏使用 [宣传片封面](../../../promo/cover.jpg)，右栏从 [海报 PPTX](../../poster/SI-poster.pptx) 读取 `ppt/media/image12.png`。如果重新保存海报后图片编号改变，请检查 `brief.py` 顶部的 `SCREENSHOT`。

这份版式按第 3 版原稿的 39 个非空行设计。调整段落结构或手动换行处的措辞时，请同步检查 `brief.py` 中的 `HEADINGS`、`split_at` 和三个分栏绘制函数。改稿后建议先用 `--output` 导出预览，检查断行和配图。

### A4 流程图与项目仓库

运行 [repositories.py](repositories.py) 生成 [brochure-SI-flowchat-repositories-A4.pdf](../brochure-SI-flowchat-repositories-A4.pdf)。三栏各宽 99 毫米，按实际大小打印后可沿两条浅色竖线折叠。

```powershell
uv run docs/print-materials/code/repositories.py
```

左栏在 [流程图](../source/SI-flowchat.svg) 上方放置左对齐的标题和小一号的说明文字。中栏使用 [横版标志](../../brand/si-logo.svg)，列出 GitHub、Gitee 和清华大学 GitLab 三个仓库。二维码、可点击链接和印刷网址都由脚本中的同一组地址生成。右栏为封面，将 62 毫米宽的 [方形标志](../../brand/si-square.svg) 与下方三行文字整体居中。

更新宣传页时，修改 `repositories.py` 顶部的对应设置，再运行上面的命令。

| 设置 | 用途 |
| --- | --- |
| `FLOW_TITLE`、`FLOW_NOTE` | 左栏流程图上方的横排标题和说明文字 |
| `REPO_TITLE`、`INVITATION` | 中栏标题和邀请语 |
| `REPOS` | 三个仓库的标签和完整网址，按从上到下的顺序排列 |
| `TAGLINE`、`RELEASE`、`BACK_HINT` | 右栏封面的项目介绍、发布说明和背面提示，每项一行 |

脚本在写入 PDF 前检查页数、A4 横向尺寸、各栏文字和换行，再以 150 dpi 渲染页面，逐个解码二维码并与 `REPOS` 中的网址核对。校验不检查仓库的网络可访问性。

## A3 节拍与剧情 DSL

运行 [beats.py](beats.py) 生成 [横向 A3 节拍技术海报](../SI-beats-DSL-A3.pdf)。

```powershell
uv run docs/print-materials/code/beats.py
```

脚本调用项目的 [台本编译器](../../../pipeline/tools/silib/script.py)，从两个 Demo 的 `story.json` 统计台本指令和展开后的节拍数量。海报里的 JSON 和节拍表取自 [《奶蛙下班记》台本](../../../stories/naiwa/story.json) 的门禁段落。导演等待谜题完成的判断见 [director.dsl](../../../template-src/dsl/director.dsl) 的 `HandleSolved`。

[实机截图](../source/beats/) 取自 `stories/naiwa/qa/packaged/`。073、075、077、078 分别是奶蛙挥手、下班时间告示、密码界面和开门画面。编号是截图序号。更新剧情后请按画面内容核对截图，并检查 `masthead()` 和 `scene()` 中的裁切位置。

写入前会检查门禁指令的展开顺序、页面尺寸、关键文字和二维码。电子版下半页的三个栏目可分别点击查看台本、编译器和导演蓝图源文件。

## A3 账单与模型用量

运行 [bills.py](bills.py) 生成单页横向 `bills-usage-A3.pdf`。左栏上方并排放置 ChatGPT 订阅发票与付款收据，中间用大括号说明两部分项目开销，下方列出 Claude API 的模型用量和费用。右栏按日期分三行排列六张 API 充值收据。API 费用为不完全统计。

```powershell
uv run docs/print-materials/code/bills.py
```

脚本读取本地 `source/bills/` 中的八张单页 PDF，以及 `usage.xlsx` 的 `usage` 工作表。版式按现有凭证和一行七列的用量数据设计。脚本仅在拼版副本中收紧订阅凭证的页脚留白，写入前会核对页面尺寸、账单文字和表格内容。

成品保留账单上的个人和付款信息。Git 已忽略源文件目录和默认输出文件。若用 `--output` 另存，请留意新路径是否也受忽略规则保护。

## 字体

各脚本默认从 Windows 系统字体目录加载字体，也可加上 `--font-dir "D:\Fonts"` 指定目录。仓库中无需保存字体副本。

- 各份印刷品都通过 [fonts.py](fonts.py) 加载 `NotoSerifSC-VF.ttf`、`NotoSansSC-VF.ttf`、`georgiab.ttf`、`georgiaz.ttf` 和 `consolab.ttf`。
- A4 宣传页还需要 `calibri.ttf` 排印仓库网址。
