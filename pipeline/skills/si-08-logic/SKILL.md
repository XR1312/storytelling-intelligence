---
name: si-08-logic
description: SI 流程第 8 步——把台本变成游戏里真正运行的东西：UI、对话、运镜、任务指引、交互逻辑、触发、谜题。绝大多数情况只需要数据（节拍表）；模板不够用时才用蓝图扩展。台本和关卡都有了之后、或需要新玩法时使用。
---

# 第 8 步　UI、对话、运镜、任务、交互、触发、谜题

## 原则：数据驱动，蓝图兜底，不写 C++

模板里的“导演” `BP_SI_Director` 逐条执行节拍表 `DT_<Id>`（由 `story.json` 编译而来）。所以**台本写对了，这一步就已经完成了**：

| 台本里写的 | 游戏里发生的（模板负责） |
|---|---|
| `Say` / `Narrate` | 对话框（打字机效果、说话人名牌、配音、口型、自动/手动推进）|
| `shot` / `move` 等镜头参数 | 摄像机导演 `BP_SI_CameraRig`：按景别对人物自动取景、避开遮挡、平滑运镜；`CAM` 用场景里的机位 |
| `Interact` | 靠近道具出现按键提示，按下后继续；屏幕上方显示任务指引，场景里有引导标记 |
| `Reach` | 走到指定地点触发 |
| `Choice` | 选项面板，可记录选择（`flag`）并跳转；之后可用 `Branch` 按选择分支 |
| `Puzzle` | 打开谜题界面：`Order` 排序、`Code` 密码轮、`Sequence` 按顺序触发场景里的机关、`Toggle` 开关组合 |
| `Event` | 让道具做事：`open` `close` `on` `off` `show` `hide` `rotate` `raise` `slide` …… |
| `Mood` / `BGM` / `SFX` / `Fade` / `Title` / `Toast` / `Give` | 光影切换、音乐、音效、黑场、标题卡、提示条、获得物品 |

改台本后执行 `python pipeline/tools/si.py level stories/<id>` 即生效。

## 界面

全部复用模板的控件蓝图（Widget Blueprint）：标题菜单 `WBP_SI_Menu`（开始游戏 / 自动演示 / 退出游戏，兼作暂停菜单和片尾）、游戏内 HUD `WBP_SI_HUD`（对话框、任务指引、交互提示、标题卡、提示条）、选项按钮 `WBP_SI_ChoiceButton`、谜题界面（密码轮、排序）、头顶表情符号。
故事只提供文字：标题、副标题、引子（`intro`）、片尾（`credits`）。不为单个故事另做界面。

## 场景里的字

只用 Text 3D（建模脚本里的 `S.text3d`）。不要把字做成贴图或网格。

## 模板不够用时怎么扩展（按优先级）

1. **换个写法**：多数“新玩法”能用现有节拍组合出来——
   找东西 = 几个 `Interact`（顺序不限时用 `SetFlag` 计数 + `Branch`）；跟随 = `Move` + `wait:false`；限时 = `Wait` + `Branch`；
   “假选择”“回环选择” = `Choice` + `Goto`；机关 = `Sequence` / `Toggle` 谜题 + 道具 `Event`。
2. **道具自定义事件**：给道具发模板没有的事件名（`{"type": "Event", "actor": "x", "event": "myevent"}`），在一个继承 `BP_SI_Prop` 的子蓝图里实现接口 `BPI_SI_Actor` 的 `SI_Event(Event, Param)` 来响应。简单逻辑用蓝图。
3. **新谜题**：继承 `BP_SI_Puzzle_Base`。约定：收到事件 `activate` 开始，解开后广播 `OnSolved`（导演在等它）；必须响应事件 `solve`（自动试玩和“自动演示”靠它通关，不会卡死）和 `reset`；答错广播 `OnWrong`，给线索广播 `OnHint`。带界面的谜题照 `BP_SI_Puzzle_Code` 的做法配一个控件蓝图。
4. 只有性能敏感或蓝图表达不了的逻辑才考虑 C++；本流程至今没有用到。

模板蓝图由 `template-src/` 里的脚本用编辑器的蓝图 DSL 生成（开发者资料，不在发行包里）；在发行包里直接在编辑器中打开蓝图修改即可。

## 验收

- `si.py level` 的输出里没有 `script: ERROR` / `script: WARN`。
- 进入第 9 步自动试玩，能从第一条节拍走到 `End`。
- 每个交互点都有任务指引（`objective`）；每个谜题都有线索（`hint`）且线索在此前的剧情里出现过。
