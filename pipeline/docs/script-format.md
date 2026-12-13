# 台本格式（story.json）

台本是数据：模板里的“导演”蓝图 `BP_SI_Director` 逐条执行。本文是全部字段和词汇的参考；写法和经验见 skill `si-03-script` 与 `staging-rules.md`。
体检命令：`python pipeline/tools/si.py check stories/<id>`。

## 1. 顶层

```json
{
 "id": "naiwa",                       // 故事 id（小写英文），决定资产路径 /Game/Stories/Naiwa
 "title": "奶蛙下班记",                // 标题画面的大字
 "subtitle": "一只实习蛙的打工日",
 "title_font": "fun",                 // 可选：标题画面和标题卡的字体。"title" 毛笔楷书（默认，古风）、"display" 得意黑（现代）、"fun" 快乐体（轻松搞笑）
 "intro": "标题画面上的两行引子（\n 换行）",
 "credits": "片尾字幕（\n 换行）",
 "player": "naiwa",                   // 必填：观众扮演的角色 id
 "narrator": {"voice": "zh-CN-XiaoxiaoNeural", "rate": "+2%", "pitch": "+0Hz"},
 "menu_bgm": "playful",               // 标题画面的音乐（声音库里的曲名，或本故事的曲子）
 "ground": {"color": [r, g, b], "color2": [r, g, b]},   // 可选：基础地面的两种颜色
 "backdrop": "mountains",             // 可选："mountains" 远山（默认）或 "none"
 "clouds": true,                      // 可选：体积云（mobile 档强制关闭）
 "booth": {"attract_delay": 45},      // 可选：标题画面闲置多少秒后自动进入“自动演示”
 "characters": [...], "scenes": [...], "puzzles": [...], "beats": [...]
}
```

## 2. 角色 `characters[]`

| 字段 | 说明 |
|---|---|
| `id` | 全故事唯一 |
| `name` | 对话框里显示的名字 |
| `voice` | 配音音色（见 `params/voices.json`）；不写则该角色没有语音 |
| `rate` `pitch` | 语速（`"-6%"`）、音高（`"-4Hz"`），用来区分角色 |
| `model` | 人物模型：`characters/<model>.json` 的规格名；或内置的 `npc_basic`（模板基础 NPC）、`mannequin_manny`、`mannequin_quinn` |
| `at` | 开场所在的站位（marker id） |
| `hidden` | `true` = 开场不在场，之后用 `Scene.place` / `Show` 让他出场 |

## 3. 场景 `scenes[]`

`{"id": "office", "name": "大饼科技", "mood": "day_clear"}`。`id` 对应 `scenes/<id>.py`（建模脚本）。
第一个场景是开场场景。一张关卡里放下全部场景，彼此相隔 400 m，用 `Scene` 节拍切换。

## 4. 谜题 `puzzles[]`

`{"id": "pz_gate", "kind": "Code", "at": "<站位>", "props": {...}}`，用 `Puzzle` 节拍启动。

| kind | 玩法 | props（就是谜题蓝图上的可编辑变量，小写下划线写法） |
|---|---|---|
| `Code` | 密码轮 | `answer` 答案；`charset` 每一位可选的字符（默认 `0123456789`，也可以是汉字）；`title`；`hint` 线索；`wrong_text` 答错提示；`reveal_after` 错几次后揭晓（默认 3，0 = 不揭晓） |
| `Order` | 把打乱的片段排回正确顺序 | `items` 正确顺序的片段数组；`joiner` 连接符；`title`；`hint`；`wrong_text`；`reveal_after` |
| `Sequence` | 与场景里的几个道具互动：按顺序（敲钟、依次点灯），或不讲顺序（收集、全部熄灭） | `steps` 道具 id 数组；`ordered`（默认 true）；`step_event` 道具被接受时收到的事件（默认 `on`）；`reset_event` 出错后所有道具收到的事件（默认 `off`）；`prompt`；`hint`；`wrong_text` |
| `Toggle` | 把一组开关拨到目标状态 | `items` 道具 id 数组；`start_pattern` / `target_pattern`（如 `"010"`，每位一个道具，1 = 开）；`linked` 拨一个同时翻转左右邻居；`on_event` / `off_event`；`prompt`；`hint` |

每个谜题都能被“自动试玩/自动演示”直接解开，答错几次后会给出答案，所以不会卡关。

## 5. 节拍 `beats[]`

通用字段：`type`；`id`（给 `Goto`/`Choice`/`Branch` 跳转用的标签）；`actor`；`target`（别名 `to`、`at`）；`text`；`sound`；
`wait`（默认 `true`：等这条演完再执行下一条；`false`：立刻继续）；`duration`；`note`（给人看的备注，不执行）。

### 5.1 说话

| 类型 | 必填 | 参数 | 说明 |
|---|---|---|---|
| `Say` | `actor` `text` | `to` 对谁说（双方会互相看、转身）；`name` 临时改名牌；`expr` 表情；`gesture` 手势；`noface` 不转身；镜头参数 | 一句台词 ≤ 60 字。自动配音、口型 |
| `Narrate` | `text` | `actor`（镜头对着谁）；镜头参数 | 旁白 |
| `Choice` | `options` | `text` 问题；`flag` 记录选择的变量名；`auto` 自动试玩选第几项（从 1 起） | `options` 2~4 项：`{"text": "...", "goto": "<节拍 id>"}`；不写 `goto` 则继续往下。选择记为 `flag = 1/2/3/4` |

### 5.2 镜头参数（可写在 `Say` / `Narrate` / `Shot` 上）

| 参数 | 说明 |
|---|---|
| `shot` | 景别，见下表 |
| `cam` | `shot: "CAM"` 时的机位 id |
| `fixed` | `true` = 机位用自己的朝向（构图好的画面）；`false`（默认）= 机位转向说话人 |
| `move` | 运镜：`PushIn` `PullOut` `OrbitL` `OrbitR` `CraneUp` `CraneDown` `PanL` `PanR` `TiltUp` `TiltDown` `TruckL` `TruckR` |
| `time` `amount` | 运镜时长（秒，默认 4）和幅度（默认 1） |
| `az` `el` `dist` `fov` | 在景别基础上微调：水平角（度）、俯仰（度）、距离倍率、视角 |
| `flip` | 换到轴线另一侧 |
| `blend` | 从上一个镜头过渡的秒数（0 = 硬切，默认） |
| `follow` | 镜头跟随走动的人 |

| `shot` | 画面 | | `shot` | 画面 |
|---|---|---|---|---|
| `CU` | 特写（头） | | `LOW` | 仰拍 |
| `MCU` | 近景（胸以上） | | `HIGH` | 俯拍 |
| `MS` | 中景（腰以上） | | `TOP` | 顶视 |
| `FS` | 全身 | | `BACK` | 背后 |
| `WS` | 远景 | | `SIDE` | 侧面 |
| `EST` | 大远景（交代环境） | | `OTS` | 越肩（需要 `to`） |
| `TWO` | 双人（需要 `to`） | | `POV` | 主观视角 |
| `CAM` | 场景机位（配 `cam`） | | `FREE` / `PLAYER` | 把镜头还给玩家 |

所有景别按角色身高自动缩放（Q 版小个子不会只拍到头顶），并自动避开遮挡。

### 5.3 表演

| 类型 | 字段 | 说明 |
|---|---|---|
| `Move` | `actor` `target`；`run`；`radius`（到多近算到，cm）；`noface`（到了不转向站位朝向） | 走/跑到站位、道具或角色旁。`wait:false` = 边走边继续 |
| `Face` | `actor` `target` | 转身面向 |
| `LookAt` | `actor` [`target`] | 只转头看；不写 `target` = 不再看 |
| `Gesture` | `actor` `gesture` | 手势（清单见 `params/gestures.json`）：`angry bow cheer clap cup_hands give hands_hips laugh no nod pickup point scratch shake shrug sigh surprise talk think wave`；`"stop"` 中止 |
| `Expression` | `actor` `expr` | 表情：`neutral happy laugh angry sad cry surprised confused think shy awkward tired proud idea shock love speechless` |
| `Emote` | `actor` `emote` | 头顶表情符号：`exclaim question dots heart anger sweat music idea sleep star cry laugh gloom shock` |
| `Teleport` | `actor` `target` | 瞬移到站位（配合黑场） |
| `Show` / `Hide` | `actor` | 角色、道具、场景的显示/隐藏 |

没有表情变形目标（morph target）的模型，表情会自动改用头顶表情符号表现。

### 5.4 交互（宏，一条展开成几条）

| 宏 | 字段 | 展开为 |
|---|---|---|
| `Interact` | `target` 道具；`prompt` 按键提示；`objective` 任务指引；`keep`；`waypoint` | 显示任务 → 等玩家走近并按 E → 清除任务 |
| `Reach` | `target` 站位；`objective`；`radius`（cm） | 显示任务 → 等玩家走到 → 清除任务 |
| `Puzzle` | `target` 谜题 id；`objective` | 打开谜题 → 等解开 |

等价的基础节拍：`WaitInteract`、`WaitReach`、`WaitPuzzle`、`Objective`（`text` 为空 = 清除）。

### 5.5 场面

| 类型 | 字段 | 说明 |
|---|---|---|
| `Scene`（宏） | `scene`；`place` `{角色: 站位}`；`hide` / `show` 数组；`mood`；`bgm`；`amb`；`shot`；`title` `sub`；`fade` | 换场：黑场 → 切场景 → 摆人 → 定光 → 起音乐 → 开场镜头 → 亮起 → 标题卡 |
| `Mood` | `mood`；`time`（过渡秒数，0 = 立刻） | 氛围：`day_clear` `golden_hour` `sunset` `dusk` `night_moon` `night_dark` `overcast` `indoor_warm` `dream` |
| `BGM` | `sound`（曲名；不写 = 停）；`fade`；`volume`；`layer: "amb"` = 环境声层 | 音乐和环境声各一层，互不打断 |
| `SFX` | `sound`；`actor`（从谁那里发出）；`volume` | 音效，清单见 `params/audio.json` |
| `Fade` | `to`（1 黑 / 0 亮）；`duration` | 黑场 |
| `Title` | `text`（≤ 9 字）；`sub`；`duration` | 标题卡 |
| `Toast` | `text`；`duration` | 屏幕上方的提示条 |
| `Give` | `text` 物品名；`item` 变量名 | “获得 · xxx”，并把 `item` 记为 1 |
| `Event` | `actor` 道具；`event`；`param` | 让道具做事：`show hide on off toggle open close rotate raise slide destroy emote stop`，谜题：`activate solve reset` |

### 5.6 流程

| 类型 | 字段 | 说明 |
|---|---|---|
| `Goto` | `target` 节拍 id | 跳转 |
| `Branch` | `target`；`flag`；`equals`（默认 1）或 `min`；`not` | 条件成立则跳转 |
| `SetFlag` | `flag`；`value` 或 `add` | 设置/累加变量 |
| `Wait` | `duration` | 等几秒 |
| `WaitAdvance` | | 等玩家按继续 |
| `Control` | `on` | 手动开/关玩家操控（一般不需要：对话时自动关，交互时自动开） |
| `CameraRelease` | `blend` | 把镜头还给玩家 |
| `Label` | `id` | 空节拍，只作跳转目标 |
| `End` | | 结局：片尾字幕 → 回到标题画面 |

## 6. `si.py check` 检查什么

**ERROR（必须改）**：未知的节拍类型/景别/运镜/氛围/表情/手势/表情符号；引用了不存在的 id；跳转目标不存在；重复的 id；
`player` 不是角色；交互密度不足（每 10 句台词至少 1 个交互节拍，最少 3 个）；连续台词超过 9 句；文字里有模板字体画不出的字。

**WARN（改掉或说明理由）**：一句超过 64 字；标题超过 9 字；连续台词超过 6 句；没有谜题；景别少于 4 种；运镜少于 2 次；
带表演的台词不足四分之一；没有任何 `Move`；没有 `Mood`/`BGM`；NPC 和玩家被派到同一个站位；两个角色起始站位相同；声音还没生成。

统计输出：节拍数、台词句数、字数、交互数、预计时长（分钟）。
