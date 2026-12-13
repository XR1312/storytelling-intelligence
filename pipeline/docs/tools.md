# 工具清单

流水线 = 大模型（读故事、写设定和台本、写建模脚本、看截图挑毛病）+ 下面这些确定性的工具（把大模型写出来的数据变成游戏）。
大模型只产出**数据和脚本**；蓝图、关卡、配音、打包都由工具生成，所以同一份台本每次得到同样的结果。

## 1. 需要安装的软件

| 软件 | 版本（本项目实测） | 用途 | 备注 |
|---|---|---|---|
| Unreal Engine | 5.9 | 模板工程、导入、搭关卡、试玩、打包 | 需要打开编辑器自带的 MCP 服务（实验性 Toolsets 插件：`EditorToolset`、`BlueprintToolsets`、`AnimBlueprintToolset`、`SceneCaptureToolset`、Python 脚本），默认地址 `http://127.0.0.1:8000/mcp` |
| Visual Studio（C++ 工具链） | 2026 社区版（MSVC 14.50）；最低版本以 Unreal 5.9 的要求为准 | 仅第 10 步打包需要 | 项目本身没有 C++ 代码；因为启用了默认不开的 `Text3D` 插件，Unreal 打包时要编译一个游戏可执行文件。只做到试玩为止可以不装 |
| Blender | 5.3 | 场景建模（脚本）、人物改造与重绑定 | 无界面运行：`blender --background --factory-startup --python …`；`si.py` 会自动查找常见安装位置，找不到时设环境变量 `BLENDER_EXE` |
| Python | 3.12 及以上（实测 3.14） | 运行 `si.py` | 依赖见下 |
| Claude Code（或任何能读写文件、执行命令的大模型智能体） | — | 执行 skill 和 workflow | skill 在 `pipeline/skills/`，workflow 在 `pipeline/workflows/` |

Python 依赖（`pip install numpy pillow edge-tts imageio-ffmpeg jsonschema`）：

| 包 | 用途 |
|---|---|
| `numpy` | 合成背景音乐、音效、环境声（`silib/synth.py`） |
| `pillow` | 试玩截图拼成联系表（`silib/sheet.py`） |
| `edge-tts` | 配音（微软在线语音合成，免费，需要联网） |
| `imageio-ffmpeg` | 自带 ffmpeg，把配音转成 Unreal 能导入的 wav |
| `jsonschema` | 校验配置文件 |

Unreal 工程里需要启用的插件：`Text3D`（场景里的字）、`FullBodyIK`（脚步贴地）、`ControlRig`。导出的发布工程只带这几个。

## 2. 在线资源

| 资源 | 用途 | 许可 |
|---|---|---|
| KayKit Character Pack: Adventurers（Kay Lousberg） | 人物模型库（第 6 步下载现成模型） | CC0 |
| edge-tts 中文音色 14 个 | 角色配音、旁白 | 在线服务，生成的语音用于本课程展示 |
| 霞鹜文楷、马善政毛笔楷书、站酷快乐体、得意黑 | 界面与场景文字 | SIL OFL 1.1 |
| Unreal 第三人称模板的小白人（Manny / Quinn）及其动画 | 标准骨架、走跑动画 | Unreal Engine EULA（只能随 Unreal 工程/游戏分发） |

背景音乐、音效、环境声、贴图、远山、基础 NPC 以外的全部美术都是本项目用脚本生成的，没有第三方素材。
其他可用的人物模型库（Quaternius、Mixamo、Poly Pizza）记在 `params/character_library.json`，需要手动下载。

## 3. 场景建模的三条路线（第 5 步）

1. **3D 生成模型**（策划书的首选）：大模型写提示词 → 生成 `.glb` → `S.load_model()` 放进场景。本项目只验证了“导入一个外部模型并参与导出”这一环，
   没有接入具体的生成服务（免费的在线服务不稳定，展位上也不能依赖联网）。
2. **参考图 → 模型**：同上，换成图生 3D 的服务。
3. **Blender 脚本建模**（本项目两个示例实际使用的路线）：大模型用 `sibl` 场景工具包写建模脚本，无界面运行 Blender 得到网格、站位、机位、灯光和预览图。
   好处是可重复、可精确控制尺寸和面数、离线可用。见 `scene-kit.md`。

## 4. 命令行 `pipeline/tools/si.py`

```
python si.py new      <故事目录> --id naiwa --title "奶蛙下班记" --text story.txt --tier pc --mode auto     第 1 步：建故事目录
python si.py check    <故事目录>                 第 3 步：台本体检（不需要 Unreal）
python si.py audio    <故事目录>                 第 4 步：配音 + 背景音乐
python si.py scenes   <故事目录> [--only a,b] [--no-import]      第 5 步：运行建模脚本 → 导入 Unreal
python si.py fetch    kaykit/Mage                第 6 步：下载模型库里的人物
python si.py chars    <故事目录>                 第 6 步：改造 + 重绑定到标准骨架 → 导入 Unreal
python si.py level    <故事目录>                 第 7、8 步：生成节拍表和关卡（场景、人物、谜题、导演、寻路网格）
python si.py build    <故事目录>                 第 4~8 步一次做完（没变的部分自动跳过）
python si.py qa       <故事目录> --speed 2       第 9 步：编辑器里自动试玩，每个节拍截图，输出联系表和报告
python si.py export   <故事目录>                 第 10 步：导出只含模板和本故事的独立工程
python si.py package  <故事目录>                 第 10 步：烘焙并打包 Windows 发布版
python si.py selftest <故事目录>                 第 10 步：发布版自己把故事从头演到尾，收集截图和日志
python si.py status   <故事目录>                 看每一步做到哪了
```

退出码 0 表示这一步成功。所有 Unreal 相关的步骤都通过 MCP 驱动**正在运行的编辑器**（打开着故事模板工程）。

## 5. 工具的组成

| 文件 | 作用 |
|---|---|
| `tools/si.py` | 命令行入口 |
| `tools/silib/script.py` | 台本的词汇表、校验、编译成节拍表（DataTable 行） |
| `tools/silib/story.py` | 各步骤的编排、增量构建（按内容哈希跳过没变的部分） |
| `tools/silib/voice.py` `synth.py` | 配音；音乐、音效合成 |
| `tools/silib/chars.py` | 下载模型、调用 Blender 重绑定、导入骨骼网格 |
| `tools/silib/level.py` | 导入场景、生成关卡、等寻路网格建好并检查每个站位能否走到 |
| `tools/silib/qa.py` `sheet.py` | 自动试玩、截图、联系表、报告 |
| `tools/silib/project.py` | 导出独立工程、打包、发布版自测 |
| `tools/silib/ue.py` `uemcp.py` | Unreal 编辑器的 MCP 客户端 |
| `tools/blender/sibl.py` `run_scene.py` | 场景建模工具包（在 Blender 里运行） |
| `tools/blender/rebind.py` | 人物改造与重绑定（在 Blender 里运行） |
| `tools/blender/autorig.py` | 没有骨骼的人物模型：减面、找关节、建骨骼、自动蒙皮（由 `rebind.py` 调用） |
| `tools/ue/si_editor.py` `si_level.py` | 在 Unreal 编辑器的 Python 里运行：建材质、摆放演员、搭关卡 |

## 6. 一个故事目录里有什么

```
stories/<id>/
  story.txt          用户输入的故事原文
  settings.json      第 1 步的选择：审阅模式（auto/step）、质量档（pc/mobile）
  design.md          第 2 步：场景设定、人物设定、改编说明
  story.json         第 3 步：台本
  characters/*.json  第 6 步：人物规格
  scenes/*.py        第 5 步：建模脚本
  build/             中间产物：网格、布局、预览图、配音、节拍表
  qa/                第 9 步：试玩截图、联系表、qa_report.json
```
