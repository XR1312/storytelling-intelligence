---
name: si-04-audio
description: SI 流程第 4 步——为台本里每个角色的每句台词生成 AI 配音，并选取或生成背景音乐、环境声和音效，导入 Unreal。台本定稿后或台词改动后使用。
---

# 第 4 步　配音与背景音乐

## 输入

`story.json`（角色的 `voice` / `rate` / `pitch`，旁白 `narrator`，以及 `BGM` / `SFX` 节拍和 `Scene` 上的 `bgm` / `amb`）。

## 配音

- 音色表：`pipeline/params/voices.json`（Edge TTS 的中文神经语音，含普通话男女声、童声、东北话、陕西话、台湾腔、粤语）。
- 选音色的原则：**角色之间一耳朵能分开**。旁白与主角不同性别或不同年龄感；老人放慢（`rate: "-10%"`）压低（`pitch: "-10Hz"`）；孩子和吉祥物用童声。
- 同一音色 + 同一句话只合成一次（按内容缓存在 `build/voice/`），改一句只重做一句。
- 台词写法影响朗读：用逗号控制停顿；省略号、破折号会被读成停顿；不要写拟声的生僻字。

## 背景音乐与声音

模板自带一个声音库（`pipeline/params/audio.json`）：

- **音效 sfx** 31 个：界面、拾取、解谜、门、钟、纸、水、闹钟、键盘、消息提示，以及搞笑用的 `Boing` `SadTrombone` `Rimshot` 等。
- **环境声 amb** 8 个：`Night` `Wind` `Birds` `Stream` `Rain` `City` `Office` `Fire`。
- **音乐 bgm** 12 种风格：`ancient_calm` `moonlit` `ancient_joy` `sorrow` `tense` `warm` `playful` `meme` `office` `mystery` `sad_piano` `hopeful`。
  其中 `ancient_calm` `moonlit` `playful` `warm` 随模板发行；其余在台本里用到时，由内置的合成器按该风格**现场作曲**（纯 numpy 合成，无版权问题）。

想要一段库里没有的音乐：在 `story.json` 里加 `"music": {"<名字>": {"preset": "<某个风格>", "seed": 7, "bars": 16}}`（换 `seed` 得到同风格的另一首），或给一份自己的乐谱（`"score": "music/xxx.json"`，简谱记法，格式见 `pipeline/tools/silib/synth.py` 文件头；`python pipeline/tools/silib/synth.py score <风格> out.json` 可以先导出一份现成的来改）。

用法上：每个场景一首主曲 + 一层环境声；剧情转折处换曲（`{"type": "BGM", "sound": "warm", "fade": 3}`）；笑点和动作配音效。

## 执行

```bash
python pipeline/tools/si.py audio stories/<id>          # 需要编辑器在线（导入声音）；配音需要联网
```

## 验收

- 输出里没有 `WARN ... lines have no voice`（有就是网络问题，重跑即可，已完成的不会重做）。
- 没有 `WARN music '...': no preset or score of that name`。
- 抽听 `stories/<id>/build/voice/` 里的几句：多音字、专有名词是否读对；读错就改台词的写法（换同义词，或用同音字）后重跑。

## 备选方案

没有网络时：台词照常显示为字幕，游戏可以无配音运行；之后联网重跑本步即可补上。
