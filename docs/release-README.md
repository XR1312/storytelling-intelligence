# Storytelling Intelligence（SI）发行包

**AI 驱动的自动化游戏剧情制作——从故事文本到交互式可玩 RPG 剧情，赋能文化传播传承与游戏剧情创作的大众化**

给它一段故事文字，它产出一个可以走动、对话、选择、解谜的 Unreal Engine 3D 剧情游戏。
这个发行包含两部分：这条流水线本身（workflow、十个步骤的 skill、工具、参数、模板）和它的两个示例；
两个示例另外打包成可以双击就玩的 Windows 游戏（`demo-1-chengtian-windows-x86_64`、`demo-2-naiwa-windows-x86_64`）。

## 包里有什么

| 目录 | 内容 |
|---|---|
| `demo-1-chengtian-windows-x86_64/` | 《记承天寺夜游》的 Windows 发行版（苏轼原文 85 字）：解压后双击 `记承天寺夜游.bat`，不需要安装 Unreal |
| `demo-2-naiwa-windows-x86_64/` | 《奶蛙下班记》的 Windows 发行版（原创的打工人小故事，虚构）：双击 `奶蛙下班记.bat` |
| `pipeline/workflows/` | 把十个步骤串起来的 Claude Code workflow 脚本和说明 |
| `pipeline/skills/` | 每个步骤一个 skill（`si-01-intake` … `si-10-package`），外加总流程 `si-storytelling` |
| `pipeline/tools/` | 流水线的工具：命令行入口 `si.py`、台本编译器、Blender 建模与骨骼重绑定工具、Unreal 关卡搭建、配音与声音合成、自动试玩、打包 |
| `pipeline/params/` | 参数：两档画质的面数区间、人物模型库、手势、音色、声音库、字体覆盖范围 |
| `pipeline/docs/` | 台本格式、站位与镜头规则、场景建模工具、模板说明、参数说明、工具清单 |
| `template/SI_Template/` | storytelling 模板（Unreal Engine 5.9 项目，纯蓝图）：界面、天空与动态光照、地面、远山、标准骨架、基本动作、基础 NPC、摄像机动作、四种解谜模板，以及一张展示关卡 |
| `stories/` | 两个示例的故事工作区（故事原文、设定、台本、场景建模脚本、人物规格，以及示例二用的模型 `naiwa.fbx`）——流水线每一步的真实产物，可以当范例读，也可以重新构建 |
| `docs/` | 《人的价值》（这个项目里人做了什么）、《展位指南》（展示时怎么操作、怎么讲） |

两个 demo 单独打包（各约 0.6 GB），和项目包分开下载：只想玩的人不必下载模板和流水线。

## 三种用法

**1. 只想玩。** 解压 `demo-1-chengtian-windows-x86_64` 或 `demo-2-naiwa-windows-x86_64`，双击里面的 `.bat`（同名 `.exe` 就在同一层）。每个约 6~7 分钟。
带“（自动演示）”的那个会让游戏自己演一遍并循环，适合放在展位上；每个 demo 文件夹里有一页 `README.txt`，写了操作和运行要求。
需要 64 位 Windows 10/11 和支持 DirectX 12 的独立显卡；如果提示缺少运行库，运行 demo 目录里的
`Engine/Extras/Redist/en-us/vc_redist.x64.exe`。展位上的操作和讲解见 `docs/展位指南.md`。

**2. 想看模板。** 用 Unreal Engine 5.9 打开 `template/SI_Template/SI_Template.uproject`，运行展示关卡 `L_SI_Template`。
模板里每样东西在哪、怎么扩展，见 `pipeline/docs/template.md`。

**3. 想用它做一个新故事。**

1. 准备环境：Unreal Engine 5.9、Blender（在 5.3 上测试）、Python 3（`pip install numpy pillow edge-tts imageio-ffmpeg jsonschema`）、
   Claude Code；最后一步打包发行版还需要 Visual Studio 的 C++ 工具链。完整清单见 `pipeline/docs/tools.md`。
2. 用 Unreal 打开模板项目，保持编辑器开着（流水线通过编辑器自带的 MCP 服务操作它）。
3. 把 `pipeline/skills/` 下的各个文件夹复制到本目录的 `.claude/skills/`，在本目录启动 Claude Code，
   对它说“把这个故事做成游戏”并给出故事文本、玩家扮演谁、审阅模式（自动 / 逐步）和画质档（电脑 / 手机）。
   它会按 `si-storytelling` 这个总流程一步一步做；也可以让它“用 workflow 跑”，脚本是 `pipeline/workflows/si-storytelling.js`。
4. 不经过 AI 也能重跑已有的示例：

```bash
python pipeline/tools/si.py check stories/chengtian      # 台本体检
python pipeline/tools/si.py build stories/chengtian      # 人物 + 场景 + 声音 + 关卡
python pipeline/tools/si.py qa    stories/chengtian      # 自动试玩，输出截图
```

## 这个包里没有什么

发行包不含项目源码（源码见项目主页）。具体来说，没有放进来的是：生成模板用的脚本、开发用的 Unreal 工程、示例的构建缓存与试玩截图。`pipeline/tools/` 是流水线运行时要调用的工具，属于交付物，所以保留；
如果只需要“工具清单”，看 `pipeline/docs/tools.md`。

## 素材来源与许可

| 素材 | 来源 | 许可 |
|---|---|---|
| 人物模型的底模（苏轼、张怀民、江杰时、李云龙、王警卫、基础 NPC） | KayKit Character Pack: Adventurers（Kay Lousberg） | CC0 1.0 |
| 示例二主角“奶蛙”的模型（`stories/naiwa/assets/naiwa.fbx`，随示例工作区提供） | 作者提供；流水线只做了减面和绑定 | CC0 1.0 |
| 人物的改色、服饰部件、重绑定，全部场景与道具模型 | 流水线用 Blender 脚本生成 | 本项目 |
| 字体 | 霞鹜文楷、马善政毛笔楷书、站酷快乐体、得意黑 | SIL OFL 1.1 |
| 配音 | Microsoft Edge 在线语音合成（经 `edge-tts`） | 在线服务，使用须遵守其条款；公开发布前请自行确认 |
| 音效、环境声、配乐 | 流水线用程序合成 | 本项目 |
| 标准骨架、行走动画、小白人 | Unreal Engine 自带的第三人称模板内容 | Unreal Engine 最终用户许可协议（只能随 Unreal 项目使用） |

《记承天寺夜游》原文为苏轼作品（公有领域）；游戏里的对白和旁白是在原文基础上的演绎。
《奶蛙下班记》的故事纯属虚构，与任何现实中的人物、公司无关；主角“奶蛙”用的是作者提供的模型（见上表）。

本项目自己的部分以 MIT 许可发布（见 `LICENSE`）。

## 已知的限制

- 只做一种类型：Unreal Engine 的 3D 角色扮演剧情，没有战斗。
- 人物动作限于“基本动作”（走、跑、转身、20 个手势、表情）；台本里不会出现模板做不出来的动作。
- 场景和道具目前由 AI 写 Blender 脚本建模；“3D 生成模型”这条路线只验证了导入环节。
- “手机”画质档只验证了建模预算和渲染设置，没有在手机上打包运行过；发行版只有 Windows。
- 一个 6 分钟的故事从文本到发行版需要几个小时，其中大部分是反复试玩和修改。
