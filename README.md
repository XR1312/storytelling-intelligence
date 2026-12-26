<h1 align="center">
  <img src="docs/brand/si-square.svg" alt="Storytelling Intelligence" width="256">
</h1>

<p align="center">AI驱动的自动化游戏剧情制作</p>

**Storytelling Intelligence（SI）**：给它一段故事文字，它产出一个可以走动、对话、选择、解谜的 Unreal Engine 3D 剧情游戏。
从故事文本到交互式可玩 RPG 剧情，赋能文化传播传承与游戏剧情创作的大众化。

<a href="https://mitncpulse.dev/#repo/XR1312/storytelling-intelligence" target="_blank" rel="noopener noreferrer">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://mitncpulse.dev/badges/1494784361.svg"/>
    <img src="https://mitncpulse.dev/badges/1494784361-light.svg" alt="XR1312/storytelling-intelligence | MITNC Pulse" height="24"/>
  </picture>
</a>

* [点击查看纯手搓的 project brief](project_brief_v3.md)
* 前往 Release 下载发行包与游戏 demo
* [点击查看宣传物料电子版](docs/print-materials)

<p align="center"><a href="promo/Storytelling-Intelligence.mp4"><img src="promo/cover.jpg" alt="宣传片" width="640"></a></p>

## 两个示例

| 示例 | 原文 | 做出来的游戏 |
|---|---|---|
| 《记承天寺夜游》 | 苏轼原文 85 字 | 3 个场景、170 个节拍、42 句配音、15 处交互，约 6 分钟 |
| 《奶蛙下班记》 | 原创的打工人小故事（虚构） | 3 个场景、212 个节拍、54 句配音、15 处交互，约 7 分钟 |

两个示例各自的故事原文、设定稿、台本、场景建模脚本和人物规格都在 `stories/` 里——它们就是流水线每一步的真实产物。

## 项目海报

<p align="center">
  <a href="docs/poster/SI-poster.png">
    <img src="docs/poster/SI-poster.png" alt="Storytelling Intelligence 项目海报，介绍游戏剧情制作流程与两个可玩示例" width="640">
  </a>
</p>

## 十步流水线

每一步是一个 skill（`pipeline/skills/`），总流程是 `si-storytelling`，也可以用 workflow 脚本一次跑完（`pipeline/workflows/`）。

| 步骤 | skill | 做什么 | 产物 |
|---|---|---|---|
| 1 | `si-01-intake` | 接收故事文本，确认玩家角色、审阅模式（自动 / 逐步）、画质档（电脑 / 手机） | `story.txt`、`settings.json` |
| 2 | `si-02-story-review` | 大模型审阅故事，写场景设定和人物设定 | `design.md` |
| 3 | `si-03-script` | 写台本：站位、构图、运镜、动作、台词、交互、光影 | `story.json` |
| 4 | `si-04-audio` | AI 配音、背景音乐、环境声、音效 | 声音资产 |
| 5 | `si-05-scenes` | 场景与可交互物建模（3D 生成模型，或 Blender 脚本建模） | `scenes/*.py` → 模型 |
| 6 | `si-06-characters` | 下载现成人物模型，用 Blender 改造、重绑定到标准骨架、减面 | `characters/*.json` → 模型 |
| 7 | `si-07-level` | 在 Unreal 里从模板建关卡：导入、基本动作、动态光照、天空 | 关卡 |
| 8 | `si-08-logic` | 界面、对话、运镜、任务指引、交互、触发、解谜 | 节拍表 |
| 9 | `si-09-qa` | AI 自查：游戏自己从头玩到尾，逐节拍截图，看图找问题 | 试玩报告 |
| 10 | `si-10-package` | 打包成双击即玩的发行版，并让发行版自测一遍 | Windows 发行版 |

## 仓库里有什么

| 目录 | 内容 |
|---|---|
| `pipeline/` | 交付物本体：`skills/`（每步一个 skill）、`workflows/`、`tools/`（命令行入口 `si.py`）、`params/`、`docs/` |
| `template-src/` | storytelling 模板的生成脚本：模板里的蓝图、界面、天空、动作、解谜模板都由它生成（`build_template.py`） |
| `UE_Third_Person/` | 创作用的 Unreal Engine 5.9 工程，模板在 `Content/SI`，两个示例在 `Content/Stories` |
| `stories/` | 两个示例的故事工作区 |
| `docs/` | 《人的价值》（这个项目里人做了什么）、《展位指南》（展示时怎么操作、怎么讲）、发行包的说明、标志 |
| [`docs/poster/`](docs/poster/) | 项目海报与制作素材 |
| [`docs/print-materials/`](docs/print-materials/) | 三折页、节拍技术海报与[排版脚本](docs/print-materials/code/README.md) |
| `tools/make_dist.py` | 组装发行包到 `dist/`：一个项目包（模板 + 流水线 + 示例工作区），两个 demo 各单独一个包 |
| `promo/` | 宣传片与字幕 |

## 怎么用

环境：Windows、Unreal Engine 5.9、Blender（在 5.3 上测试）、Python 3（`pip install numpy pillow edge-tts imageio-ffmpeg jsonschema`）、
Claude Code；打包发行版还需要 Visual Studio 的 C++ 工具链。完整清单见 [`pipeline/docs/tools.md`](pipeline/docs/tools.md)。

**做一个新故事**：用 Unreal 打开工程并保持编辑器开着，把 `pipeline/skills/` 下的文件夹复制到 `.claude/skills/`，
在仓库根目录启动 Claude Code，对它说“把这个故事做成游戏”，给出故事文本、玩家扮演谁、审阅模式和画质档。

**不经过 AI 重跑示例**：

```bash
python pipeline/tools/si.py check    stories/chengtian   # 台本体检（不需要 Unreal）
python pipeline/tools/si.py build    stories/chengtian   # 人物 + 场景 + 声音 + 关卡
python pipeline/tools/si.py qa       stories/chengtian   # 自动试玩，输出逐节拍截图
python pipeline/tools/si.py export   stories/chengtian   # 切出只含“模板 + 本故事”的工程
python pipeline/tools/si.py package  stories/chengtian   # 打包 Windows 发行版
python pipeline/tools/si.py selftest stories/chengtian   # 发行版自测：标题菜单 + 自动通关
python tools/make_dist.py --zip                          # 组装发行包到 dist/
```

更多：[台本格式](pipeline/docs/script-format.md) · [站位与镜头规则](pipeline/docs/staging-rules.md) ·
[场景建模工具](pipeline/docs/scene-kit.md) · [模板说明](pipeline/docs/template.md) · [参数](pipeline/docs/params.md) ·
[人的价值](docs/人的价值.md) · [展位指南](docs/展位指南.md)

## 素材与许可

* 代码与文档以 MIT 许可发布（见 `LICENSE`）。人物底模来自 KayKit Character Pack: Adventurers（Kay Lousberg，CC0 1.0）
* 示例二主角“奶蛙”的模型由作者提供（`stories/naiwa/assets/`）[相关信息](stories/naiwa/assets/README.md)
* 字体为霞鹜文楷、马善政毛笔楷书、站酷快乐体、得意黑（SIL OFL 1.1）；配音由 edge-tts 合成；音乐与音效由脚本合成
* 场景与道具由 Blender 脚本建模
* 标准骨架与基本动作来自 Unreal Engine 自带的第三人称模板，受 Epic 的许可约束，只能随 Unreal 项目分发
* 《奶蛙下班记》的故事是为本项目写的，公司与情节均为虚构
