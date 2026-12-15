---
name: si-10-package
description: SI 流程第 10 步——把做好的故事打包成可以直接双击运行的发行版：从创作项目里切出只含“模板 + 本故事”的独立 Unreal 项目，打 Windows Shipping 包，再让发行版自己玩一遍确认没坏。第 9 步通过（用户同意打包）之后使用（si.py export / package / selftest）。
---

# 第 10 步　打包发行版

## 三条命令

```bash
python pipeline/tools/si.py export   stories/<id>     # a. 切出独立项目      几十秒
python pipeline/tools/si.py package  stories/<id>     # b. 烘焙并打包        第一次 20~40 分钟（编译着色器），之后几分钟
python pipeline/tools/si.py selftest stories/<id>     # c. 发行版自己玩一遍  约等于故事时长
```

`export` 需要编辑器开着（要问它资产依赖关系）；`package` 和 `selftest` 不需要编辑器，可以后台跑。
打包时间长，**用后台任务执行并把输出重定向到日志**，不要干等。

**打包需要 Visual Studio 的 C++ 工具链**（“使用 C++ 的游戏开发”工作负载）。故事项目虽然只有蓝图，但它启用了引擎默认不开的
`Text3D` 插件，Unreal 的打包工具因此要为它编译一个游戏可执行文件。只打开模板、搭关卡、试玩都不需要它；
没有工具链时 `package` 会在 `Build` 阶段失败，日志会说找不到 Visual Studio 或编译器——装好后重跑即可，不用改项目。

### a. export — 切出独立项目

创作项目里可能同时有好几个故事和试验品；发行版只应包含这一个故事。`export` 从故事关卡出发，沿资产依赖关系
收集用到的全部资产（模板 `/Game/SI/**` 中被用到的部分 + `/Game/Stories/<Id>/**`），复制到
`.cache/export/SI_<Id>/`，并生成配置：

- `SI_<Id>.uproject`：只启用用到的插件
- `Config/DefaultEngine.ini`：启动关卡、游戏模式、渲染设置（含画质档的设置，见第 7 步）
- `Config/DefaultGame.ini`：项目名与窗口标题、Shipping、Pak + IoStore、只烘焙本故事的关卡、中文字符集
- `Config/DefaultInput.ini`：沿用模板的输入设置

输出一行 JSON：`{"project": …, "copied": 312, "mb": 96.4, "plugins": [...], "missing": []}`。`missing` 必须为空。

导出前它会打开故事关卡，检查导演身上有没有残留的试玩开关（自动驾驶、逐拍截图、起始节拍）；有就关掉并保存，同时打印一条 `WARN`。

### b. package — 打包

调用引擎的 `RunUAT BuildCookRun`（Win64、Shipping、`-pak -iostore -compressed -prereqs`）。
结果在 `.cache/pkg/SI_<Id>/Windows/`：

```
SI_<Id>.exe                  ← 双击这个
SI_<Id>/Content/Paks/…       烘焙后的内容（不含任何源资产和蓝图源码）
Engine/…                     引擎运行库与必备组件安装器
```

完整日志在 `.cache/export/SI_<Id>/Saved/si_package.log`。成功的标志是日志里的 `BUILD SUCCESSFUL`，命令打印 `packaged: <目录>`。

### c. selftest — 发行版自测

发行版会被启动两次：

1. `-simenu`：像玩家那样正常启动——必须出现标题菜单；截一张图（`000_menu.png`）后自己退出，连同启动不到 1 分钟。
   没出现菜单（关卡带着“自动驾驶”开关被打进了包、启动关卡不对）会在这里报 `TITLE MENU: …`。
2. `-siqa`：自动驾驶玩完整个故事、每个节拍截一张图、结局后自己退出。

截图收集到 `stories/<id>/qa/packaged/`（同样有 `_sheetN.png` 总览图）。输出一行 JSON：

```
{"menu": true, "finished": true, "exit": 0, "seconds": 412.3, "screenshots": 118, "warnings": [], "errors": []}
```

`menu` 为真 = 正常启动时出现了标题菜单；`finished` 为真 = 游戏自己走到结局并正常退出。**仍然要打开总览图看一遍**：发行版和编辑器里可能不一样
（着色器、字体、流送）。重点看：中文字是否都显示、材质有没有变成灰色默认材质、天空和光照是否与编辑器一致。

## 交付

把 `.cache/pkg/SI_<Id>/Windows/` 整个文件夹复制出去即可，对方电脑不需要装 Unreal。组装正式发行包时用
`tools/make_dist.py`：它会把这个文件夹做成 `dist/demo-<n>-<id>-win64/`（连同启动用的 `.bat` 和一页 `README.txt`），
和项目包分开打包。
第一次运行若提示缺少运行库（VCRUNTIME 之类），先运行包里的 `Engine/Extras/Redist/en-us/vc_redist.x64.exe`。

操作说明（标题画面底部也有）：`WASD` 移动　鼠标转视角　`E` 交互　空格/左键 继续对话　`Shift` 跑　`Esc` 暂停。
标题画面的“自动演示”会让游戏自己演一遍，适合展台无人时循环播放（`story.json` 里 `"booth": {"attract_delay": 秒}` 可让标题画面闲置后自动进入演示）。

## 常见问题

| 现象 | 处理 |
|---|---|
| `export` 报 `WARN no file for /Game/...` | 该资产只在编辑器内存里、没存盘。在编辑器里全部保存后重跑 |
| 打包在 `Build` 阶段就失败，日志提到找不到编译器 / toolchain | 安装 Visual Studio（C++ 游戏开发工作负载）后重跑；见上文 |
| 打包卡在 `Cook` 很久不动 | 第一次要编译几千个着色器，正常。看日志是否还在增长 |
| 打包失败 `Unknown Cook Failure` | 看日志里第一条 `Error:`。常见：某个蓝图编译错误（回到编辑器修）、磁盘空间不足（需要约 10 GB 余量） |
| 发行版里字变成方块 | 字体没被引用进包。模板字体在 `/Game/SI/UI/Fonts`，检查是否改过字体路径 |
| 发行版里一片黑 / 没有天空 | 启动关卡不对。检查 `Config/DefaultEngine.ini` 的 `GameDefaultMap` |
| `selftest` 超时 | 发行版卡关。先在编辑器里跑第 9 步的自动试玩复现 |

## 验收

- `package` 成功；`selftest` 输出 `"menu": true`、`"finished": true` 且 `errors` 为空；发行版总览图看过（第一张是标题画面）。
- 自己双击 exe：**先确认出现的是标题菜单**（而不是游戏自己演起来），再手动点“开始游戏”走几步，确认键鼠操作正常（自测走的是自动驾驶，不经过真实输入）。
- 向用户汇报：发行版位置、体积、自测结果，以及没有验证的部分（例如没在别的电脑上试过）。
