---
name: si-07-level
description: SI 流程第 7 步——在 Unreal 里从叙事模板建立故事项目/关卡：导入场景和人物，套用基本动作，布置动态光照和天空。场景、人物、声音都准备好之后使用（si.py build / level）。
---

# 第 7 步　在 Unreal 里搭起关卡

## 前提

- Unreal 编辑器开着一个**包含叙事模板的项目**，MCP 服务在线（默认端口 8000）。
- 第 4、5、6 步的产物已经在 `stories/<id>/build/` 里（没有也行，`build` 会顺带把它们做了）。

两种开工方式，结果相同：

**A. 在已打开的模板项目里直接建**（默认；两个示例都是这样做的）
故事的全部资产放在 `/Game/Stories/<Id>/` 下，与模板 `/Game/SI/` 互不干扰；到第 10 步再把“模板 + 这个故事”切成一个独立项目。

**B. 先从模板新建一个项目，再在新项目里建**

```bash
python pipeline/tools/silib/project.py new template/SI_Template <目标目录> SI_<Id> --title "<标题>"
python pipeline/tools/silib/project.py editor <目标目录>/SI_<Id>.uproject --port 8001
python pipeline/tools/si.py --port 8001 build stories/<id>
```

## 执行

```bash
python pipeline/tools/si.py build stories/<id>      # 人物 → 场景 → 声音 → 关卡，一步到位（都有缓存）
python pipeline/tools/si.py level stories/<id>      # 只重建关卡和节拍表（改了台本、站位之后用这个，几十秒）
```

## 这一步自动完成的事

| 策划书要求 | 做法 |
|---|---|
| 导入场景 | 每个场景的 FBX → 静态网格，材质用模板的 `M_SI_Prop` 系列生成实例（平涂色 + 细微噪声 / 玻璃 / 自发光）；一个故事的多个场景放在同一张关卡里，彼此相隔 400 m，换场时显示/隐藏 |
| 导入人物 | 骨骼网格挂到模板角色蓝图 `BP_SI_Player` / `BP_SI_NPC` 上，按身高设置胶囊体、步幅、速度 |
| 基本动作 | 全部来自模板：走、跑、转身、手势、表情、口型、头顶表情符号；因为人物都在标准骨架上，无需逐个调 |
| 光照（动态） | 模板的 `BP_SI_Sky`：一盏方向光（日/月）+ 天光 + 指数雾 + 后期，全动态；由“氛围表”驱动，9 种氛围可在剧情中平滑切换。场景里的灯是可开关的动态点光/聚光 |
| 天空盒 | 模板的动态天空：昼夜、星空、月亮、云；远景用模板的远山 |
| 地面 | 模板的基础地面（颜色可在 `story.json` 的 `ground` 里指定） |
| 场景里的字 | 布局里的每个 `text3d` 生成一个 Text 3D 角色，使用模板打包的中文字体 |
| 站位/机位 | 生成目标点；机位带视角；可活动范围生成寻路网格和空气墙 |
| 谜题 | `story.json` 的 `puzzles` → 模板的谜题蓝图实例（排序 / 密码 / 顺序触发 / 开关） |

## 不该手工做的事

不要在编辑器里手动摆放或修改 `/Game/Stories/<Id>/` 下的东西：关卡每次由数据重建，手改会被覆盖。
要改就改源头——建模脚本（位置、灯、机位）、人物规格、`story.json`——然后重跑 `si.py level`。

## 画质档的影响

档位写在 `pipeline/params/quality.json`，分三处生效：

| 生效处 | `pc` 适合电脑 | `mobile` 适合手机 |
|---|---|---|
| 建模（第 5、6 步）：面数预算、圆面分段数 | 人物 ≤ 40000 三角面，场景合计 ≤ 40 万 | 人物 ≤ 8000，场景合计 ≤ 10 万，分段数 ×0.6 |
| 建关卡（本步）：体积云；每个场景的动态灯数量超限时 `WARN` | 有云，≤ 12 盏 | 无云，≤ 4 盏 |
| 导出项目（第 10 步）：写入项目渲染设置 | Lumen 全局光照与反射，虚拟阴影贴图 | 关闭 Lumen（只留天光与灯），屏幕空间反射，级联阴影，渲染分辨率 75% |

说明：`mobile` 档管的是“模型和画面做得多轻”；发行包目前只打 Windows。要出 Android / iOS 包需另装对应 SDK 并在导出的项目里添加平台，本流程没有覆盖。

## 验收

- 命令最后形如 `level /Game/Stories/<Id>/Maps/L_<Id>: N beats, M actors, scenes [...]`，前面没有 `WARN level:` 和 `script: ERROR`。
- 紧跟着的一行 `nav mesh: N marks checked, 0 cannot be walked to` 必须是 0：有走不到的站位时会逐个列出（`scene X: mark Y cannot be walked to`），回建模脚本挪站位或挪家具。如果提示 `the nav mesh was not built`，重跑一次 `si.py level`。
- 在编辑器里打开这张关卡看一眼（或直接进入第 9 步自动试玩）：人物站在出生点，场景完整，没有紫黑格子材质。

## 已知坑

- **改过字体资产后必须重启编辑器**再建含 Text 3D 的关卡（UE 5.9 会在 Text3D 里崩溃）。
- 网格组件的“逐通道碰撞设置”要先把预设切到 Custom 才能随关卡保存（工具已处理；自己写蓝图/脚本时留意）。
