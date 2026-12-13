---
name: si-06-characters
description: SI 流程第 6 步——从网上模型库下载现成的人物模型（或用用户给的、AI 生成的无骨骼模型），用 Blender 改造（换色、去掉不要的部件、加服饰配件）、减面，重新绑定到模板的标准骨架，导入 Unreal。写或修改 stories/<id>/characters/*.json 时使用。
---

# 第 6 步　人物：下载、改造、重绑定到标准骨架

每个角色一份**规格** `stories/<id>/characters/<名字>.json`；工具 `pipeline/tools/blender/rebind.py` 按规格在无界面 Blender 里完成全部工作。
重绑定之后，所有角色共用模板的一套骨架（`SK_Mannequin`）和动画蓝图：行走、奔跑、转身、20 个手势、表情、口型，全部不用再做。

## 规格

```json
{
 "model": "sushi",                     // 台本里 characters[].model 引用的名字
 "name": "SK_SuShi",                   // Unreal 里的资产名
 "source": "lib:kaykit/Mage",          // 模型来源：lib:<库>/<模型>，或相对本文件的 glb / fbx 路径
 "height": 1.38,                       // 身高（米），整体缩放
 "drop": ["1H_*", "2H_*", "Mage_Hat", "Mage_Cape"],            // 去掉不要的部件（武器、帽子、披风……支持通配符）
 "recolor": [{"hue": [225, 275], "sat": [0.2, 1.0], "to": [205, 0.42, 1.75]}],   // 按颜色改贴图：选中色相范围 → 新色相、饱和度倍数、明度倍数
 "parts": [{"kind": "hat_dongpo"}, {"kind": "beard", "length": 0.26}, {"kind": "sash", "color": [0.2, 0.25, 0.42]}]   // 加配件
}
```

- `recolor` 规则：`"hue": [a, b]`（度，可跨 360）`"sat"` `"val"` 选像素；`"to": [色相, 饱和度×, 明度×]` 或 `"set": [r, g, b]` 平涂。先用 `python pipeline/tools/silib/chars.py inspect <模型文件> <输出目录>` 看模型里有哪些部件、骨骼和贴图主色，再决定 `drop` 去掉什么、`recolor` 改哪一段色相。
- 可选：`"max_tris"` 三角面上限、`"max_texture"` 贴图边长上限（不写就用画质档的值）。
- **没有骨骼的模型**（见下文“模型从哪来”第 3 条）另有几个可选项：`"front": "+y"`（模型现在面朝哪个轴，自动判断错了才写）、`"joints": {"upperarm_l": [x, y, z], …}`（自动找错的关节，手工指定）、`"remesh": false`（不重建表面，只做塌陷式减面——有披风、发片这类单层薄片的模型用）、`"bake": false`（保留原来的 UV 和贴图，不重新烘焙）。
- `parts` 现有配件（跟着骨骼动）：`hat_dongpo` 东坡巾　`hat_futou` 幞头　`hair_bun` 发髻　`hair` 头发　`beard` 胡须　`sash` 腰带　`cap` 大檐帽　`glasses` 眼镜　`tie` 领带　`badge` 工牌　`bib` 围兜　`bottle` 奶瓶　`frog_eyes` 青蛙眼　`blush` 腮红。每个配件的参数见 `rebind.py` 里对应的 `@part` 函数。需要新配件时照着写一个（十几行 Blender 脚本）。

## 模型从哪来

1. **模型库**（首选）：`pipeline/params/character_library.json`。当前登记了 KayKit Adventurers（CC0，Q 版低模：Mage、Knight、Barbarian、Rogue、Rogue_Hooded）。
   `python pipeline/tools/si.py fetch kaykit/Mage` 下载到 `.cache/dl/`；规格里写 `"source": "lib:kaykit/Mage"` 会自动下载。
2. **其它来源**：Quaternius（CC0）、Mixamo、Poly Pizza 等手动下载的带骨架模型，`source` 写文件路径。骨骼名能对上常见命名（Mixamo `mixamorig:*`、UE、KayKit）的会自动匹配；对不上的在规格里加 `"bones": {"标准骨骼名": "源骨骼名"}`。
3. **没有骨骼的模型**：用户自己给的模型，或者找不到合适的现成模型时用 AI 生成的人物模型（图生 3D 等）。这类模型通常是**一个上百万面的网格、没有骨骼**。
   放到 `stories/<id>/assets/`，`source` 写相对路径（如 `"../assets/naiwa.fbx"`），工具会先**减面**、再**自动绑定**（`pipeline/tools/blender/autorig.py`），然后照常重绑定到标准骨架。
   要求：单个角色、直立、**T 姿势或 A 姿势**（两臂离开身体，两腿分开）。手贴着身体的模型找不到手臂，工具会报错并提示改用 `joints`。
   示例二的主角“奶蛙”就是这么来的：约 200 万面、无骨骼 → 约 3.5 万面、绑定到标准骨架（Blender 里全程不到半分钟）。
4. 实在没有模型：直接用模板自带的 NPC（`"model": "npc_basic"`）。

下载的模型只用许可清晰的（CC0 / CC-BY 并署名）。**不要**自己去下载现成动画、游戏里的角色模型来用。用户提供的模型，来源和授权由用户负责：在设定稿的人物表里照实写“用户提供”，不要写成原创。

## 执行

```bash
python pipeline/tools/si.py chars stories/<id> --no-import      # 只在 Blender 里做：出 FBX 和预览图（不需要 Unreal）
python pipeline/tools/si.py chars stories/<id>                  # 再导入 Unreal，登记到 build/models.json
python pipeline/tools/si.py chars stories/<id> --only sushi --force
```

产物在 `stories/<id>/build/chars/<model>/`：重绑定后的 FBX、改色后的贴图、四张预览图 `<名字>_front.png` `_side.png` `_back.png` `_pose_q.png`（摆了姿势的）。
自动绑定的模型多两张 `<名字>_rig_front.png` `_rig_side.png`：半透明的身体里用红色画出找到的关节和骨骼；量到的数据和关节坐标在 `<名字>.rebind.json` 的 `autorig` 里。

## 工具替你做了什么

0. （只对没有骨骼的模型）合并网格、转到面朝前，然后：
   - **减面**：远超上限的扫描级模型不是简单“抽稀”，而是**重建表面**——先做一层很细的体素网格（身高的 1/400，手指不会粘在一起），让它在平坦处自动合并到上限的 2.5 倍，再塌陷减到上限的 85%。直接把一条光滑的手臂抽稀五十倍，会留下顺着手臂的细长三角形，关节一弯就变成一道道棱（看上去像长了毛）；重建出来的三角形大小均匀，而且是封闭的，自动蒙皮也需要这一点。
   - **贴图**：给减面后的网格重新展 UV，把原模型的颜色**烘焙**到新贴图上（头部的贴图密度是别处的 1.6 倍，因为镜头会怼脸）。生成模型原来的 UV 是成千上万个小碎片，减面后会糊（瞳孔边缘变成锯齿）。
   - **找关节**：用身体的横截面——两腿之间的缝在哪个高度合上就是裆，从指尖往里走到手臂截面并入躯干的地方就是腋下，肩膀以上最窄处是脖子。肚子大的角色，肩关节会外移一点，让手臂垂下时贴在身体外侧而不是插进肚子里。
   - **蒙皮**：建一副普通骨骼，用 Blender 的自动权重；网格有破洞算不出来时，在一个封闭的体素副本上算好再传回来。之后把权重抹平，躯干按“相邻两节骨骼”混合，圆肚子弯腰时才不会起折痕。
   - **关节处加密**：用剩下的面数预算，把“又长、又跨过权重变化”的边劈开（最严重的先劈），关节弯起来更圆。
1. 读入源模型，按 `drop` 删部件，把剩余部件合成一个网格；
2. 按名字把源骨骼对到标准骨骼上；**按比例拟合**：生成一副骨骼名、层级、朝向都与标准骨架相同、但关节落在这个角色身体里的骨架（短腿、大头、窄肩都保留），把角色从 T 姿势摆到标准的 A 姿势，再把**蒙皮权重**转到标准骨骼名上；同时量出头顶、下巴、身高、步幅等数据，供镜头取景和行走速度用；
3. 改贴图颜色，装配件；
4. 超过画质档上限时自动减面（`pc` 档角色 3000~40000 三角面，`mobile` 档 1500~8000）；
5. 导入 Unreal：骨骼网格绑定到模板骨架，自动设置胶囊体大小、步幅和行走速度（腿短的角色步子小、频率快）。

## 验收

- 看四张预览图：脸、手没有被拉扯；配件位置对；`_pose_q.png` 里肘、膝弯折自然。
- 命令输出 `re-bound SK_xxx: N tris, height H cm`，面数在区间内。
- 自动绑定的模型：先看 `_rig_front.png`、`_rig_side.png`，肩、肘、腕、髋、膝、踝的红点要落在身体里对应的位置；哪个不对，把 `<名字>.rebind.json` → `autorig.joints` 里那一项抄到规格的 `joints` 里改掉重跑（只写 `_l` 会自动镜像到 `_r`）。再看 `_pose_q.png`：抬手、迈腿时肚子、胸口和肩膀表面应当是平滑的，没有折痕或一道道的棱；手指没有粘在一起（粘了就是指缝比体素还窄，规格里加 `"remesh": false`）。
- 同一场戏里的角色站在一起比一比身高（规格里的 `height`）：主角别比配角矮得没了存在感，除非那正是设定。
- 逐步审阅模式：把各角色的预览图拼成一张给用户看。
