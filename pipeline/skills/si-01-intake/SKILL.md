---
name: si-01-intake
description: SI 流程第 1 步——接收用户的故事文本，确认玩家角色、审阅模式（自动/逐步）和画质档（电脑/手机），建立故事工作区。开始一个新故事时使用。
---

# 第 1 步　收故事，建工作区

## 输入

用户给的故事文本：一篇古文、一段小说、一个梗、几句话的大纲都可以。

## 要确认的三件事

缺哪件问哪件，一次问完；用户已经说了的不要再问。

1. **玩家角色**：观众在游戏里扮演谁。必须是故事里的一个具体人物。文本里常写作“玩家角色：××”。
2. **审阅模式**
   - 自动审阅模式 `auto`：之后每一步由 AI 自己决定并记录，最后请用户试玩。
   - 逐步审阅模式 `step`：设定、台本、场景、人物、试玩五个节点停下来等用户确认。
3. **画质档**
   - 适合电脑（高质量建模）`pc`
   - 适合手机（一般质量建模）`mobile`

## 做法

1. 给故事起一个英文小写 id（拼音或英文单词，如 `chengtian`、`naiwa`）：它会成为工作区目录名、Unreal 里的内容目录 `/Game/Stories/<Id>` 和项目名 `SI_<Id>`。
2. 把故事文本原样存成一个临时文件（UTF-8），然后：

```bash
python pipeline/tools/si.py new stories/<id> --id <id> --title "<标题>" --text <故事文本文件> --tier pc|mobile --mode auto|step
```

3. 在 `stories/<id>/story.txt` 末尾确认有一行“玩家角色：××”。

## 产物

```
stories/<id>/
  story.txt        用户的原文（不要改写）
  settings.json    {"mode": "auto|step", "tier": "pc|mobile", "project": "SI_<Id>"}
  story.json       空台本骨架（第 3 步填）
  scenes/  characters/
```

## 验收

- `python pipeline/tools/si.py status stories/<id>` 能打印出 id、画质档和项目名。
- 故事太长（预计超过 10 分钟的可玩内容）时，在这里就和用户商量取哪一段：展台或课堂演示以 3~6 分钟为宜。
- 故事涉及真实的在世人物、现成的动画/游戏角色时，提醒用户改用原创形象（第 2 步会给出替代设定）。
