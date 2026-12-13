---
name: si-storytelling
description: Storytelling Intelligence 总流程——把一段故事文本做成可以玩的 Unreal Engine 3D RPG 剧情（场景、人物、配音、镜头、交互、谜题，直到打包出 exe）。用户说“把这个故事做成游戏/可玩剧情”“跑一遍 SI 流程”“新建一个故事项目”时使用；它按顺序调用 si-01 … si-10 十个步骤 skill。
---

# Storytelling Intelligence（SI）总流程

把**故事文本**变成**可交互、可玩的 3D RPG 剧情**。十个步骤，每一步有自己的 skill、自己的产物和自己的验收命令；
上一步的产物是下一步的输入，全部落在一个故事工作区 `stories/<id>/` 里。

## 运行环境（开始前确认一次）

| 需要 | 说明 |
|---|---|
| Unreal Engine 5.9 | 编辑器里打开**叙事模板项目**（`template/SI_Template`，或已含模板的创作项目），并启用编辑器自带的 MCP 服务（默认 `http://127.0.0.1:8000/mcp`；换端口用环境变量 `UE_MCP_PORT` 或 `si.py --port`） |
| Blender（在 5.3 上开发和测试） | 只用无界面模式；找不到时设环境变量 `BLENDER_EXE` |
| Python 3（在 3.14 上开发和测试） | `pip install numpy pillow edge-tts imageio-ffmpeg jsonschema` |
| 网络 | 仅第 4 步（配音）和第 6 步（下载模型）需要 |

所有命令在 **SI 根目录**（含 `pipeline/` 与 `stories/` 的目录）下执行，入口只有一个：`python pipeline/tools/si.py <命令> stories/<id>`。
命令退出码 0 = 该步成功；任何一步都可以重复执行（按内容缓存，只重做改过的部分）。

## 第 1 步要问清的两件事

- **审阅模式**：`auto` 自动审阅（AI 自己做决定，把决定写进 `design.md`，只在最后请用户试玩）；`step` 逐步审阅（第 2、3、5、6、9 步各停一次，把产物给用户看，得到同意再继续）。
- **画质档**：`pc` 适合电脑（高质量建模）；`mobile` 适合手机（一般质量建模）。面数区间见 `pipeline/params/quality.json`。

故事文本里**必须指明玩家扮演谁**；没写就问。

## 十个步骤

| # | skill | 做什么 | 产物 | 验收 |
|---|---|---|---|---|
| 1 | `si-01-intake` | 收故事文本、玩家角色、两个选项，建工作区 | `story.txt` `settings.json` | 工作区存在 |
| 2 | `si-02-story-review` | 审阅故事，写场景与人物设定，必要时提问 | `design.md` | 逐步模式：用户确认 |
| 3 | `si-03-script` | 写台本：站位、构图、运镜、动作、台词、交互、光影 | `story.json` | `si.py check` 输出 `OK` |
| 4 | `si-04-audio` | 给每个角色配音，选取或生成背景音乐 | `build/voice` `build/music` | `si.py audio` 无 WARN |
| 5 | `si-05-scenes` | 场景与可交互物建模（3D 生成模型，或 Blender 脚本建模） | `scenes/<场景>.py` → FBX + 布局 | 预览图 + 机位图过目 |
| 6 | `si-06-characters` | 下载现成人物模型，改造，重绑定到标准骨架，必要时减面 | `characters/<角色>.json` → 骨骼网格 | 预览图过目，面数在区间内 |
| 7 | `si-07-level` | 在模板项目里建关卡：导入场景人物、动态光照、天空 | `/Game/Stories/<Id>/Maps/L_<Id>` | `si.py build` 成功 |
| 8 | `si-08-logic` | 台本 → 对话、运镜、任务指引、交互、触发、谜题 | 节拍表 `DT_<Id>`（+ 少量蓝图） | 关卡可从头玩到尾 |
| 9 | `si-09-qa` | AI 自动试玩并看图自查，再请用户试玩、收反馈 | `qa/` 截图与报告 | `finished=True`，无 WARN |
| 10 | `si-10-package` | 导出独立项目，打包发行版，发行版自测 | `Windows/<项目>.exe` | `si.py selftest` 通过 |

顺序上的自由度：第 4、5、6 步互不依赖，可以并行；第 3 步的台本会在第 5 步建模后回头补机位和站位（先写剧情与交互，建模时定坐标）。

## 一条龙命令（各步产物齐了之后）

```bash
python pipeline/tools/si.py check   stories/<id>     # 台本体检（不需要 Unreal）
python pipeline/tools/si.py build   stories/<id>     # 人物 + 场景 + 声音 + 关卡
python pipeline/tools/si.py qa      stories/<id>     # 编辑器里自动试玩，出截图拼图
python pipeline/tools/si.py export  stories/<id>     # 切出独立项目（模板 + 本故事）
python pipeline/tools/si.py package stories/<id>     # Windows 发行版
python pipeline/tools/si.py selftest stories/<id>    # 发行版自己玩一遍
```

## 贯穿全程的规矩

1. **不是播 PPT**：台词之间必须有走动、拾取、互动、选择或解谜；`si.py check` 会按“每 10 句至少 1 个交互、连续台词不超过 9 句”卡住。
2. **动作只用基本动作**：走、跑、转身、20 个手势、17 种表情、14 种头顶表情符号（清单见 `pipeline/docs/script-format.md`）。台本里不写模板做不出来的动作。
3. **场景里的字一律用 Text 3D**（`S.text3d`），界面复用模板的控件蓝图，逻辑优先用数据（节拍表）和蓝图，不写 C++。
4. **看图说话**：每做完一步都要打开它产出的图片自己检查（建模预览、机位预览、试玩截图），不能只看命令返回成功。
5. **改字体后重启编辑器**再建含 Text 3D 的关卡（UE 5.9 的已知崩溃点）。
6. 遇到做不到的事（没有合适的 3D 生成模型、下载失败、模板缺能力）：先用备选方案（Blender 脚本建模、模板自带 NPC、换说法），并在 `design.md` 的“决定”一节记下。

## 参考文档

- `pipeline/docs/script-format.md` 台本格式与全部词汇
- `pipeline/docs/scene-kit.md` 场景建模工具 `sibl` 的用法
- `pipeline/docs/staging-rules.md` 站位与镜头的经验规则
- `pipeline/docs/template.md` 叙事模板里有什么、怎么扩展
- `pipeline/docs/params.md` 参数表（面数、画质档、声音、字体）
- `pipeline/docs/tools.md` 工具清单
