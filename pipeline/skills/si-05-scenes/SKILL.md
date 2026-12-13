---
name: si-05-scenes
description: SI 流程第 5 步——为每个场景和其中的可交互物建模：优先用 3D 生成模型（大模型写提示词），不行就用参考图生成，再不行用 Blender 脚本建模；同时定下站位、机位、灯光和场景文字，导出到 Unreal。写或修改 stories/<id>/scenes/*.py 时使用。
---

# 第 5 步　场景与可交互物建模

每个场景一个**建模脚本** `stories/<id>/scenes/<场景id>.py`，在无界面的 Blender 里运行，用工具库 `sibl`（`import sibl as S`）。
脚本同时产出：模型（FBX）、布局文件（`<场景>.layout.json`：网格、道具、站位、机位、灯、文字）、预览图。
API 说明见 `pipeline/docs/scene-kit.md`；范例见 `stories/chengtian/scenes/`（古建、庭院、月夜）和 `stories/naiwa/scenes/`（室内、办公室、城市街道）。

## 模型从哪来：三条路，按顺序尝试

1. **3D 生成模型**（首选）：为每件物品/建筑写提示词，交给文生 3D 服务，得到 `.glb`。
   提示词写法：`一件物品 + 材质 + 风格 + “单个物体、居中、无底座、低多边形/风格化”`，例如
   “宋代石灯笼，青灰色花岗岩，四角攒尖顶，低多边形风格化，单个物体，白底”。
2. **参考图 → 模型**：文生 3D 的结果不好时，先用文生图画一张干净的三视图/45° 参考图，再交给图生 3D 服务。
3. **Blender 脚本建模**（保底，本发行包的两个示例全部用这条路）：用 `sibl` 的基本体和现成构件直接搭。
   适合建筑、室内、家具、地形、植物这类“规则的东西”，可控、可复现、面数低。

第 1、2 条路需要你自己有可用的 3D 生成服务（本包不内置任何服务密钥；可用的有 Hunyuan3D、TRELLIS、Tripo、Meshy 等，任选）。
拿到的模型文件放进 `stories/<id>/assets/`，在建模脚本里一行接入：

```python
HERE = os.path.dirname(os.path.abspath(__file__))
lantern = S.load_model(os.path.join(HERE, "..", "assets", "lantern.glb"), name="lantern", loc=(2.9, -4.6, 0), yaw=30, height=1.45, colors=8)
S.export_prop("lantern_w", lantern, out, interact=False, light=(1.0, 0.62, 0.30, 7.0, 7.0, True), light_z=1.05)
```

`load_model` 会把模型合并成一个网格、落地、缩放到指定高度，并把贴图**归并成几种平涂颜色**（`colors=8`）——这样生成的模型和脚本搭的布景是同一种画风，也不需要往 Unreal 里带贴图。
生成的模型常见毛病：底下带一块地台、比例失真、面数几十万。前两个要重新生成或换路；面数由导出时的 `max_tris` 自动减面。
（说明：本包验证过的是“导入”这一环——用模型库里的 glb 文件测试通过；各家生成服务本身没有随包测试。）

## 建模脚本的骨架

```python
import os
import sibl as S

out = S.args()
S.reset()
S.mat("wall", (0.86, 0.80, 0.68), rough=0.95)            # 先定义材质（平涂颜色）
room = S.room("room", (5.0, 4.2, 2.7), (0, 0, 0.03), wall="wall", floor="floor", ceiling="ceiling",
              openings=[("N", 1.6, 1.8, 0.85, 1.95)])     # 现成构件：室内 room()、殿堂 hall()、树、竹、石、水塘、路 ...
room.append(S.box("table", (1.3, 0.6, 0.04), (0.5, -1.7, 0.57), material="wood"))
S.export_set("SM_Room", room, out)                        # 静态布景：合并成一个网格

door = [S.box("door_leaf", (0.05, 0.93, 1.92), (2.5, 1.12, 0.03), material="wood")]
S.export_prop("door", door, out, pivot=(2.5, 1.59, 0.03), prompt="推门", open_angle=-100, sound="Door", radius=1.9)   # 可交互道具

S.text3d("plaque", "承天寺", (0, 5.0, 3.2), size=0.46, face=(0, 0), font="title")       # 场景里的字：一律 Text 3D
S.light("lamp", (0, 0, 2.4), color=(1.0, 0.9, 0.74), intensity=9, radius=7)            # 动态灯
S.marker("m_bed", (-1.0, -0.2), face=(-2.1, 0.5), kind="spawn")                         # 站位（台本里的 m_xxx）
S.marker("cam_room", (2.3, -1.9, 2.35), face=(-1.2, 0.5, 0.55), kind="camera", fov=80)  # 机位（台本里的 cam_xxx）
S.save_layout(out, "room", name="卧房", mood="indoor_warm", bounds=[-2.6, -2.2, 2.6, 2.2], figure=1.4)
S.preview(os.path.join(out, "preview_1.png"), cam=(6, -6, 5), target=(0, 0, 1))
```

坐标：米，Z 向上，x 向东，y 向北。地面留 3~7 cm 的抬高（关卡有一张公共地平面）。

## 这一步同时在给台本“搭舞台”

对照 `story.json` 把台本用到的每个名字都做出来：

- **道具**（`Interact` 的目标、`Event` 的对象）：`S.export_prop(id, ...)`，带 `prompt`（按键提示）、`radius`（多近可以互动）。门窗机关用 `open_angle` / `sound`，灯用 `light=`。
- **站位** `m_xxx`：角色站哪、面朝哪。对话双方相距 ≥ 2 个身高；站位前方要留出放摄像机的空地。
  站位之间要**走得通**：人物按寻路网格绕开家具走，站位不要放在家具里或贴着家具（留 0.5 m 以上），第 7 步会逐个检查并报出走不到的站位。
- **机位** `cam_xxx`：位置 + 看向的点 + `fov`。`save_layout` 会为每个机位渲染一张 `cam_xxx.png`（站位上立着红色替身），**必须逐张看构图**。
  预览图上下的黑边就是游戏里的遮幅，下方那条暗带是对话框的位置：重要的东西不能落在这两处。
  机位的**对焦距离** = 机位到“看向的点”的距离，所以这个点要落在被拍的东西上（拍闹钟就指着闹钟，不要随手指向远处的墙）。
- **标题画面机位** `cam_menu`（放在开场场景里，可选但建议放）：标题画面的背景。主角放在画面左或右三分之一处，中间留给菜单。
  主角出场站位（`kind="spawn"`）的**朝向**决定标题画面上看到的是脸还是后脑勺：让它朝着房间、斜对机位；剧情需要它背过身时，在台本里加一拍 `Face`。
- **空气墙** `S.blocker(...)`：围住可活动范围，防止玩家走出布景；灌木丛、竹林这类会“吞摄像机”的地方用 `camera=True`。
- 室内用 `S.room()` / `S.shell()`：墙体只有朝里的一面，摄像机可以站在墙外往里拍。

## 执行

```bash
python pipeline/tools/si.py scenes stories/<id> --no-import        # 只在 Blender 里跑：出 FBX、布局、预览图（不需要 Unreal）
python pipeline/tools/si.py scenes stories/<id>                    # 再导入 Unreal
python pipeline/tools/si.py check  stories/<id>                    # 场景齐了以后，台本里的名字会被逐个核对
```

产物在 `stories/<id>/build/scenes/<场景>/`。

## 验收

- 打开 `preview_*.png` 和每一张 `cam_*.png` 看：比例对不对、道具在不在、机位有没有被墙挡住、替身有没有被裁掉。
- 命令输出的三角面数在画质档预算内（`pipeline/params/quality.json`；超了会有 WARN，单个网格超限会自动减面）。
- `si.py check` 不再有 “does not exist” 的报错。
- 逐步审阅模式：把预览图拼成一张给用户看，确认后继续。
