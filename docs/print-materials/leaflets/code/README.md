# 宣传页排版

安装 [uv](https://docs.astral.sh/uv/) 后，在仓库根目录运行以下命令。排版脚本要求 Python 3.12 或更高版本，`uv` 会按脚本开头的声明准备运行环境。首次运行需要下载依赖。

默认生成的 PDF 保存在 `docs/print-materials/leaflets/` 下。各脚本都支持 `--output preview.pdf`，可将预览另存到当前工作目录，保留原 PDF。

## A3 项目简介

运行 [leaflet.py](leaflet.py) 生成 [A3 横向三栏 PDF](../project_brief_v3_A3.pdf)。

```powershell
uv run docs/print-materials/leaflets/code/leaflet.py
```

脚本读取 [原稿](../source/project_brief_v3.md) 后，在临时目录中排版。页数、尺寸、文字顺序、嵌入字体、栏边距和配图数量全部通过检查后，脚本才会替换原 PDF。

仅 `leaflet.py` 支持 `--check`，可单独校验已有 PDF，不写入文件。

左栏使用 [宣传片封面](../../../../promo/cover.jpg)，右栏从 [海报 PPTX](../../poster/SI-poster.pptx) 读取 `ppt/media/image12.png`。如果重新保存海报后图片编号改变，请检查 `leaflet.py` 顶部的 `SCREENSHOT`。

这份版式按第 3 版原稿的 39 个非空行设计。调整段落结构或手动换行处的措辞时，请同步检查 `leaflet.py` 中的 `HEADINGS`、`split_at` 和三个分栏绘制函数。改稿后建议先用 `--output` 导出预览，检查断行和配图。

## A4 流程图与项目仓库

运行 [repositories.py](repositories.py) 生成 [A4 横向双栏 PDF](../SI-flowchat-repositories-A4.pdf)。

```powershell
uv run docs/print-materials/leaflets/code/repositories.py
```

左栏使用 [流程图](../source/SI-flowchat.svg)，右栏使用 [项目标志](../../../brand/si-logo.svg)，并列出 GitHub、Gitee 和清华大学 GitLab 三个仓库。二维码、可点击链接和印刷网址都由脚本中的同一组地址生成。

更新宣传页时，修改 `repositories.py` 顶部的对应设置，再运行上面的命令。

| 设置 | 用途 |
| --- | --- |
| `FLOW_TITLE` | 流程图左侧的竖排标题，英文单词与中文之间保留一个空格 |
| `RELEASE`、`INVITATION` | 项目标志下方的发布说明和邀请语 |
| `REPOS` | 三个仓库的标签和完整网址，按从上到下的顺序排列 |

脚本在写入 PDF 前检查页数和 A4 横向尺寸，再以 150 dpi 渲染页面，逐个解码二维码并与 `REPOS` 中的网址核对。校验不检查仓库的网络可访问性。

## A3 账单与模型用量

运行 [bills.py](bills.py) 生成单页横向 `bills-usage-A3.pdf`。左栏并排放大订阅发票与付款收据，下方列出模型用量和费用。右栏按日期分三行排列六张 API 充值收据。

```powershell
uv run docs/print-materials/leaflets/code/bills.py
```

脚本读取本地 `source/bills/` 中的八张单页 PDF，以及 `usage.xlsx` 的 `usage` 工作表。版式按现有凭证和一行七列的用量数据设计。脚本仅在拼版副本中收紧订阅凭证的页脚留白，写入前会核对页面尺寸、账单文字和表格内容。

成品保留账单上的个人和付款信息。Git 已忽略源文件目录和默认输出文件。若用 `--output` 另存，请留意新路径是否也受忽略规则保护。

## 字体

各脚本默认从 Windows 系统字体目录加载字体，也可加上 `--font-dir "D:\Fonts"` 指定目录。仓库中无需保存字体副本。

- 三份印刷品都通过 [fonts.py](fonts.py) 加载 `NotoSerifSC-VF.ttf`、`NotoSansSC-VF.ttf`、`georgiab.ttf`、`georgiaz.ttf` 和 `consolab.ttf`。
- A4 宣传页还需要 `calibri.ttf` 排印仓库网址。
