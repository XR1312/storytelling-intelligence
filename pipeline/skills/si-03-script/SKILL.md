---
name: si-03-script
description: SI 流程第 3 步——根据设定稿写台本（story.json）：站位、构图、运镜、动作、台词、交互、光影、音乐，并用 si.py check 体检。写或修改任何故事的台本时使用。
---

# 第 3 步　写台本

台本是整条流程的中心文件：`stories/<id>/story.json`。它是数据，不是代码——模板里的“导演”蓝图逐条执行它。
完整格式和词汇表见 `pipeline/docs/script-format.md`；范例见 `stories/chengtian/story.json`、`stories/naiwa/story.json`。

## 结构

```json
{
 "id": "...", "title": "...", "subtitle": "...", "intro": "主菜单上的两行引子", "credits": "片尾字幕",
 "player": "<玩家角色 id>",
 "narrator": {"voice": "zh-CN-XiaoxiaoNeural", "rate": "+0%"},
 "menu_bgm": "playful",
 "characters": [{"id": "...", "name": "显示名", "voice": "...", "rate": "-4%", "pitch": "-6Hz", "model": "<characters/ 下的规格名>", "at": "<起始站位>", "hidden": true}],
 "scenes":     [{"id": "...", "name": "...", "mood": "night_moon"}],
 "puzzles":    [{"id": "pz_x", "kind": "Order|Code|Sequence|Toggle", "at": "<站位>", "props": {...}}],
 "beats":      [ ...一条一条的节拍... ]
}
```

## 节拍（beat）一览

| 类别 | 类型 |
|---|---|
| 说 | `Say`（角色台词）`Narrate`（旁白）`Choice`（2~4 个选项，可跳转）|
| 镜头 | `Shot` `CameraRelease`；`Say`/`Narrate` 上也可以直接带镜头参数 |
| 表演 | `Move` `Face` `LookAt` `Gesture` `Expression` `Emote` `Teleport` `Show` `Hide` |
| 交互（宏） | `Interact`（走过去按键互动）`Reach`（走到某处）`Puzzle`（解谜）|
| 场面 | `Scene`（宏：换场、摆人、定光、起音乐、出标题）`Mood` `BGM` `SFX` `Fade` `Title` `Toast` `Give` `Event` |
| 流程 | `Goto` `Branch` `SetFlag` `Wait` `WaitAdvance` `Control` `Objective` `Label` `End` |

镜头词汇：景别 `CU MCU MS FS WS EST`，角度 `LOW HIGH TOP BACK SIDE`，关系 `OTS TWO POV`，机位 `CAM`（场景里的摄像机标记，配 `"fixed": true` 用它自己的朝向），以及 `FREE PLAYER`。
运镜：`PushIn PullOut OrbitL OrbitR CraneUp CraneDown PanL PanR TiltUp TiltDown TruckL TruckR`（配 `time` 秒数）。

## 写法顺序

1. **先写交互骨架**：把设定稿里的交互点排成一串 `Interact` / `Reach` / `Choice` / `Puzzle`，每个都带 `objective`（屏幕上的任务指引，一句人话）。
2. **再往骨架之间填台词**：每段 2~6 句。一句不超过 60 字，口语化，读出来顺。
3. **给每句台词配镜头和表演**：`shot` + `expr`（表情）+ `gesture`（手势）。对话用 `MCU`/`OTS`，情绪用 `CU`，交代环境用 `CAM` 机位或 `WS`，重要的话配运镜。
4. **加光影和声音**：`Scene` 上定 `mood`/`bgm`/`amb`；剧情转折处用 `Mood`（换光）和 `BGM`（换曲）；动作配 `SFX`。
5. 这一步可以先用还不存在的站位/机位/道具名（`m_xxx`、`cam_xxx`），第 5 步建模时按台本把它们做出来；`si.py check` 在场景建好之前只做词汇和节奏检查。

## 必须遵守的硬规则（`si.py check` 会报 ERROR）

- 每 10 句台词至少 1 个交互节拍；连续台词最多 9 句（超过 6 句给 WARN）。
- 所有 id（角色、道具、站位、机位、谜题、场景）全故事唯一，引用必须存在。
- 镜头、运镜、氛围、表情、手势、表情符号只能用词汇表里的词。
- 屏幕文字不能有模板字体画不出的字符（会显示成方框）；检查会指出是哪个字。

## 经验规则（不守会难看，详见 `pipeline/docs/staging-rules.md`）

- 两个对话的角色，站位相距至少 **2 个身高**（Q 版角色约 2.8 m），否则单人镜头里会挤进对方的后脑勺。
- `Reach`（玩家走到）之后，给玩家和同行的 NPC 各补一条等待的 `Move` 到各自的站位，再开始对话——否则镜头开始时人还在路上。
- `Move` 带 `"wait": false` 是“边走边继续”，用于让同伴先动身。
- 机位镜头写 `"shot": "CAM", "cam": "cam_xxx", "fixed": true`；镜头视角（fov）在建模脚本里随机位一起定。
- 标题（`Scene.title` / `Title`）不超过 9 个字，细节放副标题 `sub`。
- 选择题可以是“假选择”（几个选项殊途同归）来做喜剧效果，但至少有一个选择要真的影响后面的台词。
- 谜题的线索必须在前面的剧情里出现过（`hint` 写明去哪里找）。三次答错后模板会自动给出答案，不会卡关。

## 验收

```bash
python pipeline/tools/si.py check stories/<id>
```

输出最后一行是 `OK`，并且没有 `WARN`（有 WARN 要么改掉，要么在 design.md 里写明为什么保留）。同时看它打印的统计：台词句数、交互数、预计时长。

逐步审阅模式：把台本按场景转述给用户（每场：发生什么、玩家做什么、几句关键台词），确认后再往下。
