# 场景建模工具 sibl

`pipeline/tools/blender/sibl.py`：在无界面 Blender 里用脚本搭场景的工具箱。一个场景一个脚本 `stories/<id>/scenes/<场景>.py`，
运行后得到：静态网格（FBX）、布局文件（`<场景>.layout.json`：网格、道具、站位、机位、灯、文字放在哪）、预览图。

```bash
python pipeline/tools/si.py scenes stories/<id> --only <场景> --no-import   # 只建模 + 出预览图（2~5 秒），不碰 Unreal
python pipeline/tools/si.py scenes stories/<id>                             # 建模并导入 Unreal
```

约定：单位米，Z 向上，x 向东、y 向北；角色的“正面”朝 −Y。坐标到 Unreal 的换算由导出函数负责，脚本里不用管。

## 最小脚本

```python
import os
import sibl as S

out = S.args()          # 输出目录（由 si.py 传入）
S.reset()               # 清空 Blender 场景

S.mat("wall", (0.93, 0.88, 0.78), rough=0.9)                 # 平涂材质：颜色、粗糙度、金属度、自发光
S.mat("floor", (0.72, 0.58, 0.42), rough=0.8, noise=0.25)
S.mat("lamp", (1, 0.9, 0.7), emit=(1, 0.8, 0.5), emit_strength=6)

room = S.room("room", (5.0, 4.2, 2.7), (0, 0, 0.03), wall="wall", floor="floor", ceiling="wall",
              openings=[("N", 1.7, 1.6, 0.9, 2.1)])          # 北墙上一扇窗
room.append(S.box("bed", (0.95, 2.0, 0.42), (-1.9, 0.6, 0.03), material="floor", bevel=0.02))
S.export_set("SM_Room", room, out)                           # 不动的布景：合并成一个网格

clock = [S.cyl("clock_body", 0.07, 0.04, (0.9, 1.6, 0.52), rot=(90, 0, 0), material="lamp")]
S.export_prop("alarm", clock, out, prompt="关闹钟")           # 故事里要点名的东西：道具

S.light("ceiling_lamp", (0, 0, 2.5), color=(1.0, 0.9, 0.75), intensity=30, radius=7)
S.text3d("poster", "今日宜准点下班", (0, -2.07, 1.6), size=0.16, face=(0, 0), color=(0.8, 0.1, 0.1))
S.marker("m_bed", (-0.9, 0.4), face=(0, 0), kind="spawn")    # 站位（玩家出生点）
S.marker("cam_room", (2.2, -1.8, 2.2), face=(-0.8, 0.6, 0.6), kind="camera", fov=80)   # 机位

S.save_layout(out, "rental", name="出租屋", mood="golden_hour", bounds=[-2.5, -2.1, 2.5, 2.1], figure=1.1)
S.preview(os.path.join(out, "preview_1.png"), cam=(6, -7, 5), target=(0, 0, 1))
```

## 三条建模路线（策划书第 5 步）

| 路线 | 做法 | 状态 |
|---|---|---|
| 3D 生成模型 | 用提示词（或先生成参考图）让文生 3D / 图生 3D 模型出 `.glb`，放进 `stories/<id>/assets/`，脚本里 `S.load_model(路径, loc=..., height=...)` | 导入路径已测；具体生成服务需用户自备账号 |
| 模型库 | 下载现成的 CC0 模型（如 KayKit、Kenney、Quaternius），同样用 `S.load_model` | 可用 |
| 脚本建模 | 用下面的基本体和构件直接搭 | 两个示例全部用这条路线 |

`load_model(path, name=None, loc=(0,0,0), yaw=0, height=None, colors=8, material=None)`：把文件里的东西并成一个网格，
落地、转向、按高度缩放；贴图归并成 `colors` 种平涂色（与手搭的部分画风一致、不需要贴图），或用 `material=` 整体刷成一种材质。

## 基本体

所有函数返回 Blender 对象；`loc` 默认指**底面中心**（东西是“放在地上”的），`rot` 是欧拉角（度）。

| 函数 | 说明 |
|---|---|
| `box(name, size, loc, rot, material, bevel=0, base=True)` | 长方体；`bevel` 倒角；`base=False` 时 `loc` 是几何中心 |
| `cyl(name, r, h, loc, rot, material, n=16, r2=None)` | 圆柱；`r2` 顶面半径（锥台） |
| `cone(name, r, h, ...)` `sphere(name, r, loc, material, n, scale, rot)` `torus(name, R, r, ...)` `plane(name, size, ...)` | |
| `blob(name, r, loc, material, detail=2, rough=0.25, seed, scale)` | 带噪声的球：石头、树冠、灌木 |
| `lathe(name, profile, ...)` | 旋转体：`[(半径, 高度), ...]` → 花瓶、灯笼、柱础 |
| `extrude(name, outline, h, ...)` | 平面轮廓拉伸：地台、牌匾 |
| `tube(name, path, r, ...)` | 沿折线的圆管：绳、栏杆、树枝 |
| `wall(name, a, b, h, t, material, openings)` | 两点之间的墙，可开门窗 |
| `roof(name, w, d, h, ..., curve, lift)` | 四坡屋顶；`curve`>1 为中式凹曲面，`lift` 为翘角 |
| `stairs(name, w, steps, rise, run, ...)` | 台阶 |

修改器：`bevel` `subdiv` `solidify` `array` `mirror` `cut`（布尔减）`displace`（噪声起伏）`shade`（平滑着色）。
摆放：`move` `copy` `parent` `place(parts, loc, yaw)`（在原点搭好一组东西，再整体转向、搬过去）`scatter(fn, count, area, avoid)`（随机撒）。

## 构件

| 函数 | 说明 |
|---|---|
| `room(name, size, loc, wall, floor, ceiling, openings, trim)` | **室内场景**：地板、四壁、天花板，面只朝内。人在里面看是封闭的房间；镜头在墙外时直接“看穿”墙，所以所有景别在室内都能用。`openings=[(哪面墙 N/S/E/W, 起点, 宽, 窗台高, 顶高)]`，阳光真的会照进来 |
| `shell(parts)` | 把贴墙的柱、梁、窗格也标成“外壳”（镜头可穿过） |
| `one_sided(parts, toward)` | 墙上的海报、牌子、白板：只保留朝向 `toward` 点的面，从墙外看不到它们悬在空中 |
| `hall(...)` | 中式木构建筑（殿、厢房、山门、亭）：台基、柱、梁、墙、翘角屋顶、花格门 |
| `capped_wall(...)` `lattice(...)` `lantern_stone(...)` | 带瓦顶的院墙、花格窗、石灯笼 |
| `tree(name, h, loc, kind)` `bamboo(...)` `rock(...)` `reeds(...)` | 树（`round` 阔叶 / `cypress` 柏 / `pine` 松 / `drop` 垂枝）、竹丛、石、芦苇 |
| `path(name, points, width, material)` `pond(name, loc, r, ...)` | 小路/溪流、池塘（自带防止走进水里的空气墙） |
| `blocker(name, points, h, closed, camera=False)` | **空气墙**：把玩家留在搭好的范围内。`camera=True` 时也挡镜头（用在竹丛、灌木周围） |

## 导出

| 函数 | 说明 |
|---|---|
| `export_set(name, parts, out, collide=True)` | 静态布景，合并成一个网格（碰撞 = 自身三角面）。远景、天空里的东西用 `collide=False` |
| `export_prop(id, parts, out, pivot=None, yaw=0, collide=True, mesh=None, **props)` | 道具：故事用 `id` 点名（交互/显示/隐藏/开门/亮灯）。`pivot` 是道具的原点，默认取占地范围的中心、落在地面上：目标指引的标记、按键提示的距离（`radius`）、自带的灯（`light_z`）都从这个点算起，所以它必须在道具上。`mesh=` 让多个道具共用一个网格。常用 `props`：`prompt="查看"` 交互提示；`interact=False` 不可交互；`hidden=True` 开场隐藏；`open_angle=90` 可开合（配 `pivot` 作门轴）；`light=(r, g, b, 强度, 半径[, 开场是否亮])` 自带一盏灯；`radius=2.0` 交互距离；`sound="Door"` |
| `marker(id, loc, face=(x, y) 或 yaw, kind="marker")` | 站位。`kind="spawn"` 玩家出生点；`kind="camera"` 机位：`face=(x, y, z)` 看向哪里，`fov=` 水平视角 |
| `light(id, loc, color, intensity, radius, kind="point"|"spot", face, cone, shadows, on)` | 灯（动态光）。强度单位坎德拉：蜡烛≈1，灯笼≈8，强灯≈60 |
| `text3d(id, text, loc, size, face, color, font="title"|"body"|"fun"|"display", depth, vertical, glow, back=False)` | **场景里的字**（匾额、招牌、标语）。在 Unreal 里用 Text 3D 生成。只从正面可见；`back=True` 时背面也可见 |
| `save_layout(out, scene_id, name, mood, ground, backdrop, bounds, figure)` | 写布局文件并渲染每个机位的预览图。`bounds=[x0, y0, x1, y1]` 可活动范围（生成寻路网格）；`figure` 预览图里人形替身的身高 |
| `preview(path, cam, target, lens)` | 整体预览图 |

## 预览图：建完必须看

- `preview_*.png`：整体外观。看比例、颜色、有没有漏掉的东西。
- `cam_<机位>.png`：每个机位**实际会拍到的画面**，所有站位上立着人形替身（每个站位都有，包括这个镜头里其实没人站的）。
  上下两条黑边是过场动画的遮幅（各占画面高度的 12%），下方的暗带是对白框的位置：游戏里只看得到黑边之间的部分。
  看：主体在不在黑边之间、有没有被挡、头顶留白、脚有没有被对白框盖住、替身之间的距离（对话双方 ≥ 2 个身高）。

预览图是 Blender 的简易渲染：不显示 Text 3D，光照也只是示意；最终效果以第 9 步的试玩截图为准。

## 画质档

`si.py` 会把 `--tier` 传给脚本：`S.segs(n)` 按档位缩放圆面分段数（`cyl`、`sphere` 等内部已使用）；
导出时超过档位上限的网格会自动减面。面数预算见 `params.md`。

## 常见坑

- 室内地面抬高 3 cm（`loc` 的 z = 0.03）：关卡本身有一层基础地面，同高会闪烁。
- 站位 0.5 m 内不要有带碰撞的家具，否则角色走不到（试玩里会出现 `move timed out`）。
- 低角度的太阳（`golden_hour` / `sunset` / `dusk`）在北偏西方向：朝北的窗进光；窗外的远景楼不要放在太阳方向上，否则屋里一片阴影。
- 自发光材质（`emit_strength`）5 以上会在画面里泛光，适合灯和招牌；大面积物体用 1~3。
- 一个场景的 id（道具、站位、机位、灯、文字）在整个故事里必须唯一。
- **标题画面的机位**：在开场场景里放一个 id 为 `cam_menu` 的机位，标题画面就用它当背景（静止镜头，带它的 `fov` 和对焦）。
  菜单占据画面中间约四分之一宽，所以让主角站在画面左边或右边的三分之一处；不放这个机位时，镜头绕着主角慢慢转，主角会被菜单按钮挡住。
