# 叙事模板（storytelling 模板）

模板是一个 **Unreal Engine 5.9 项目**（`template/SI_Template/`，只有蓝图和数据，没有 C++；打开、编辑、试玩都不需要编译工具链，只有打包发行版时需要，见 `tools.md`）。
流水线第 7 步从它新建故事项目；第 8 步只往里**填数据**（节拍表、场景、人物），绝大多数故事不需要新写蓝图。

模板的全部内容在 `/Game/SI/` 下；`/Game/Characters/Mannequins/` 是 Unreal 自带的小白人（标准骨架和行走动画的来源）；
故事自己的东西放在 `/Game/Stories/<Id>/`。

## 1. 模板里有什么

| 需求 | 模板里的对应物 | 路径（`/Game/SI/` 之下） |
|---|---|---|
| 基础 UI（控件蓝图） | 标题/暂停/结束菜单、对话框、旁白条、选项、任务指引、目标标记、互动提示、标题卡、提示条、头顶表情、两个解谜界面 | `UI/WBP_SI_Menu` `WBP_SI_HUD` `WBP_SI_ChoiceButton` `WBP_SI_Emote` `WBP_SI_PuzzleCode` `WBP_SI_PuzzleOrder` `WBP_SI_CodeSlot` |
| 字体 | 正文、毛笔楷书标题、现代标题、趣味标题四套（界面字体 + Text 3D 字体） | `UI/Fonts/F_SI_Body` `F_SI_Title` `F_SI_Display` `F_SI_Fun`（`FF_…` 是字体文件） |
| 基础天空盒 | 程序化天空：太阳、月亮、星空、体积云、雾，全部随“气氛”变化 | `World/BP_SI_Sky` `World/Materials/M_SI_Sky` |
| 基础光照（动态） | 全动态：方向光（日/月）+ 天光 + Lumen；9 种气氛预设，可在剧情中渐变 | `World/BP_SI_Sky` `Data/DT_SI_Moods` |
| 基础地板 | 无边地面，两种颜色按世界坐标噪声混合，可按故事换色 | `World/Materials/M_SI_Ground` |
| 基础远景 | 一圈“远山”（参考空白开放世界关卡），可按故事关闭 | `World/Meshes/SM_SI_Mountains` `World/Materials/M_SI_Mountains` |
| 人物标准骨架 | Unreal 小白人骨架 `SK_Mannequin`；所有人物都绑到它上面，共用一套动画 | `/Game/Characters/Mannequins/Meshes/SK_Mannequin` |
| 人物基本动作 | 站立、走、跑（动画蓝图）；20 个手势；17 种表情（脸部变形目标 `exp_*`，模型没有对应变形时自动改用头顶表情符号）；说话时嘴动（`exp_talk`）；转头看人；14 种头顶表情符号 | `Characters/ABP_SI_Character` `Characters/Anims/A_SI_*` `Data/DT_SI_Gestures` `UI/Emotes` |
| 基础 NPC | 从网上下载的 CC0 模型（KayKit “Mage”），已重绑定到标准骨架；台本里写 `"model": "npc_basic"` | `Characters/NPC/SK_SI_NPC` |
| 基础摄像机动作 | 17 种景别/机位 × 12 种运镜，全部是数据；自动避让、对焦、双人入画 | `Core/BP_SI_CameraRig` `Data/DT_SI_Shots` |
| 解谜模板 | 4 种：密码轮、排序、按序互动、开关组合 | `World/BP_SI_Puzzle_Code` `_Order` `_Sequence` `_Toggle`（基类 `BP_SI_Puzzle_Base`） |
| 剧情执行 | “导演”：逐条执行节拍表（对话、运镜、走位、任务、触发、分支、谜题） | `Core/BP_SI_Director` `Data/S_SI_Beat` |
| 交互 | 可交互道具（高亮、提示、开合/亮灭/升降等事件）、交互组件、统一事件接口 | `World/BP_SI_Prop` `Core/BP_SI_InteractComp` `Core/BPI_SI_Actor` |
| 多场景 | 一张关卡放多个场景，按场景显示/隐藏 | `World/BP_SI_Scene` |
| 输入 | 互动、继续、跑、暂停（键鼠 + 手柄），数字键 1–4 选对话选项；移动和视角沿用小白人模板（`/Game/Input/`） | `Input/IMC_SI` `IA_SI_*` |
| 声音库 | 31 个音效、8 段环境声、4 首配乐（全部是算出来的，没有版权问题） | `Audio/SFX` `Audio/Amb` `Audio/BGM` |
| 材质 | 模型通用材质（单色 + 程序化细节；双面、玻璃两个变体）、人物材质、Text 3D 材质、高亮描边 | `World/Materials/M_SI_Prop*` `M_SI_Character` `M_SI_Text` `M_SI_Highlight` |
| 展示关卡 | 一张可玩的小关卡，把上面每一样都演示一遍 | `Maps/L_SI_Template`（素材在 `Showcase/`） |

## 2. 一个故事怎样用它

```
story.json ──si.py level──▶ 节拍表 DT_<Id>（一行一个节拍，行结构 S_SI_Beat）
scenes/*.py ─si.py scenes─▶ 静态网格 + 布局（站位、机位、道具、灯、Text 3D）
                              │
                              ▼
关卡 L_<Id>：BP_SI_Sky、地面、远山、BP_SI_Scene×N、BP_SI_Prop×N、Text 3D、人物（BP_SI_Player / BP_SI_NPC）、
            谜题、导航网格、BP_SI_Director（指向 DT_<Id>）
```

运行时只有一个大脑：`BP_SI_Director`。它读节拍表，一条一条执行，并且只通过固定的几个入口指挥别人：

- 人物 `BP_SI_Character`：`SI_MoveTo`（走导航网格，卡住会瞬移并记一条 `SI_WARN`）、`SI_Teleport`、`SI_FaceLocation` / `SI_FaceYaw`、
  `SI_LookAt`、`SI_SetExpression`、`SI_Emote`、手势（`DT_SI_Gestures`）、`SI_SetTalking`、`SI_SetHidden`；玩家另有 `SI_SetControl`。
- 摄像机 `BP_SI_CameraRig`：`SI_Shot`（景别/机位）、`SI_Adjust`（方位、俯仰、距离、视场微调）、`SI_Focus`、`SI_Move`（运镜）、`SI_Follow`、`SI_Release`（交还玩家）。
- 天空 `BP_SI_Sky`：`SI_SetMood`（气氛名 + 渐变秒数）。
- 其余所有东西（道具、谜题、场景、灯）：接口 `BPI_SI_Actor` 的一个函数 `SI_Event(事件名, 参数)`。

界面只有一个 `WBP_SI_HUD`，由导演调用；菜单是 `WBP_SI_Menu`（标题、暂停、结束三种状态共用）。

## 3. 词汇（台本能用的，就是模板实现了的）

- 节拍 34 种：`Say` `Narrate` `Choice` `Branch` `Goto` `Label` `SetFlag`、`Move` `Teleport` `Face` `LookAt` `Gesture` `Expression` `Emote` `Show` `Hide` `Give`、
  `Shot` `CameraRelease` `Fade` `Title` `Toast` `Mood`、`BGM` `SFX`、`Objective` `Control` `Wait` `WaitAdvance` `WaitInteract` `WaitReach` `WaitPuzzle`、`Event` `End`。
  另有 4 个写法上的宏（`Scene` `Interact` `Reach` `Puzzle`），编译时展开成上面的节拍。
- 景别/机位 17 种：`CU MCU MS FS WS EST LOW HIGH TOP BACK SIDE OTS TWO POV CAM FREE PLAYER`。
- 运镜 12 种：`PushIn PullOut OrbitL OrbitR CraneUp CraneDown PanL PanR TiltUp TiltDown TruckL TruckR`。
- 气氛 9 种：`day_clear golden_hour sunset dusk night_moon night_dark overcast indoor_warm dream`。
- 道具事件：`show hide on off toggle open close rotate raise slide destroy emote stop`；谜题事件：`activate solve reset`。

字段的写法见 `script-format.md`，数值见 `params.md`。

## 4. 展位与测试开关

| 开关 | 作用 |
|---|---|
| 开场场景里的机位 `cam_menu` | 标题画面的背景镜头（带机位的视角和对焦）；没有时镜头绕主角慢转 |
| 标题画面闲置（默认 45 秒，台本 `booth.attract_delay`） | 自动演示：游戏自己走完整个故事，然后回到开头循环；`Esc` / `P` 回标题 |
| 命令行 `-siauto` | 跳过标题，直接自动演示 |
| 命令行 `-siqa` | 发行版自测：自动演示 + 每个节拍截一张图 + 演完自动退出（`si.py selftest` 用它） |
| 命令行 `-simenu` | 发行版自测的另一半：正常启动，出现标题菜单后截一张图并退出；没有菜单则立刻退出且不截图 |
| 关卡参数 `?start=1` / `?attract=1` | 跳过标题 / 以循环演示方式开始 |

每个谜题都响应 `solve`，自动演示不会卡关；界面类谜题答错几次后给出答案，观众也不会卡关。

## 5. 怎样扩展

先想能不能用数据解决，再考虑蓝图：

| 想加的东西 | 做法 |
|---|---|
| 一种景别或机位 | 在 `DT_SI_Shots` 加一行（模式、方位、俯仰、距离、瞄准的骨骼、视场），并把名字加进 `pipeline/tools/silib/script.py` 的 `SHOTS` |
| 一种气氛 | 在 `DT_SI_Moods` 加一行（太阳/月亮方向与强度、天光、雾、曝光、色调），名字加进 `MOODS` |
| 一个手势 | 做一段绑在 `SK_Mannequin` 上的动画，在 `DT_SI_Gestures` 加一行（是否只动上半身、时长），并登记到 `pipeline/params/gestures.json` |
| 一个音效/环境声/曲子 | 把声音资产放进 `Audio/SFX|Amb|BGM`（命名 `S_SI_` / `A_SI_` / `M_SI_`），登记到 `pipeline/params/audio.json`；故事私有的曲子放 `/Game/Stories/<Id>/Audio` 即可 |
| 道具的新反应 | 在 `BP_SI_Prop` 的 `SI_Event` 里加一个分支，名字加进 `PROP_EVENTS` |
| 一种新谜题 | 新建 `BP_SI_Puzzle_Base` 的子蓝图：在 `SI_Event` 里响应 `activate`（开始）、`solve`（直接解开，给自动演示用）、`reset`；解开时调用基类的 `MarkSolved`，答错调用 `Miss`，要给玩家一句话就调用 `ShowHint`。再把“`kind` 名 → 蓝图路径”登记到 `pipeline/tools/ue/si_level.py` 的 `PUZZLES` |
| 完全定制的一段演出 | 写一个实现 `BPI_SI_Actor` 的蓝图放进关卡，用 `Event` 节拍触发它（“简单逻辑优先用蓝图”） |
| 界面风格 | 改 `WBP_SI_HUD` / `WBP_SI_Menu` 的画刷和颜色；标题字体用台本的 `title_font` 换，不必改控件 |

改完模板后，用展示关卡自测一遍：打开 `L_SI_Template`，或在流水线根目录执行自动试玩。

## 6. 约定

- 场景里的字一律是 **Text 3D** 角色（材质 `M_SI_Text`，只在正面可见），不用贴图字、不用界面叠字。
- 单位：建模脚本用米，Unreal 里是厘米；`+X` 朝东，站位的 `face` 是世界方位角或一个朝向点。
- 多个场景放在同一张关卡里，彼此相隔 400 米；每个场景自己的东西带标签 `scene_<id>`。
- 人物身高不限（Q 版 1.3 米也行）：摄像机按人物比例自动换算景别，脚步、互动距离不用改。
- 模板不烘焙光照；`mobile` 画质档会关掉 Lumen、体积云并降低阴影质量（见 `params/quality.json`）。
- 已知的坑：在 UE 5.9 里**导入字体之后不重启就创建 Text 3D 会崩溃**；换字体后先重启编辑器。
