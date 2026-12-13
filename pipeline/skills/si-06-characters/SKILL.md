---
name: si-06-characters
description: SI 流程第 6 步——从网上模型库下载现成的人物模型，用 Blender 改造（换色、去掉不要的部件、加服饰配件），重新绑定到模板的标准骨架，必要时减面，导入 Unreal。写或修改 stories/<id>/characters/*.json 时使用。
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
- `parts` 现有配件（跟着骨骼动）：`hat_dongpo` 东坡巾　`hat_futou` 幞头　`hair_bun` 发髻　`hair` 头发　`beard` 胡须　`sash` 腰带　`cap` 大檐帽　`glasses` 眼镜　`tie` 领带　`badge` 工牌　`bib` 围兜　`bottle` 奶瓶　`frog_eyes` 青蛙眼　`blush` 腮红。每个配件的参数见 `rebind.py` 里对应的 `@part` 函数。需要新配件时照着写一个（十几行 Blender 脚本）。

## 模型从哪来

1. **模型库**（首选）：`pipeline/params/character_library.json`。当前登记了 KayKit Adventurers（CC0，Q 版低模：Mage、Knight、Barbarian、Rogue、Rogue_Hooded）。
   `python pipeline/tools/si.py fetch kaykit/Mage` 下载到 `.cache/dl/`；规格里写 `"source": "lib:kaykit/Mage"` 会自动下载。
2. **其它来源**：Quaternius（CC0）、Mixamo、Poly Pizza 等手动下载的带骨架模型，`source` 写文件路径。骨骼名能对上常见命名（Mixamo `mixamorig:*`、UE、KayKit）的会自动匹配；对不上的在规格里加 `"bones": {"标准骨骼名": "源骨骼名"}`。
3. **备选**：实在找不到合适的现成模型，用 AI 生成人物模型（T 姿势、单个网格），同样走本工具重绑定；或直接用模板自带的 NPC（`"model": "npc_basic"`）。

只用许可清晰的模型（CC0 / CC-BY 并署名）。**不要**下载现成动画、游戏里的角色模型来用。

## 执行

```bash
python pipeline/tools/si.py chars stories/<id> --no-import      # 只在 Blender 里做：出 FBX 和预览图（不需要 Unreal）
python pipeline/tools/si.py chars stories/<id>                  # 再导入 Unreal，登记到 build/models.json
python pipeline/tools/si.py chars stories/<id> --only sushi --force
```

产物在 `stories/<id>/build/chars/<model>/`：重绑定后的 FBX、改色后的贴图、四张预览图 `<名字>_front.png` `_side.png` `_back.png` `_pose_q.png`（摆了姿势的）。

## 工具替你做了什么

1. 读入源模型，按 `drop` 删部件，把剩余部件合成一个网格；
2. 按名字把源骨骼对到标准骨骼上；**按比例拟合**：生成一副骨骼名、层级、朝向都与标准骨架相同、但关节落在这个角色身体里的骨架（短腿、大头、窄肩都保留），把角色从 T 姿势摆到标准的 A 姿势，再把**蒙皮权重**转到标准骨骼名上；同时量出头顶、下巴、身高、步幅等数据，供镜头取景和行走速度用；
3. 改贴图颜色，装配件；
4. 超过画质档上限时自动减面（`pc` 档角色 3000~40000 三角面，`mobile` 档 1500~8000）；
5. 导入 Unreal：骨骼网格绑定到模板骨架，自动设置胶囊体大小、步幅和行走速度（腿短的角色步子小、频率快）。

## 验收

- 看四张预览图：脸、手没有被拉扯；配件位置对；`_pose_q.png` 里肘、膝弯折自然。
- 命令输出 `re-bound SK_xxx: N tris, height H cm`，面数在区间内。
- 同一场戏里的角色站在一起比一比身高（规格里的 `height`）：主角别比配角矮得没了存在感，除非那正是设定。
- 逐步审阅模式：把各角色的预览图拼成一张给用户看。
