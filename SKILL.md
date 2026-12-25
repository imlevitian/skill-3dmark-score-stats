---
name: 3dmark-score-stats
description: 查询并对比 3DMark 跑分数据库中多张显卡在指定测试项目下的平均分（Score Explorer 的 Average score）、样本量与最高分，输出 Markdown 报告和可离线打开的 HTML 条形图。当用户提到 3DMark、Time Spy、Time Spy Extreme、Steel Nomad、Speed Way、Port Royal、Fire Strike、Solar Bay、Wild Life、Night Raid 等测试，并想查询一张或多张显卡（NVIDIA / AMD / Intel，如 9070 XT、RTX 5080）的平均分、平均跑分、成绩统计、横向对比、跑分排行时使用；也适用于“一个项目对比多张 N 卡和 A 卡”“查一下某测试下这些显卡的平均数并做成图表”等请求。
agent_created: true
---

# 3DMark Score Stats

## 概述

按「一个测试项目 + 多张显卡」批量读取 3DMark 搜索页 Score Explorer 的 **Average score**（平均值）、样本量和最高分，直接生成 Markdown 对比报告和自包含 HTML 可视化图表（支持在显卡分 / 总分之间切换）。底层调用 3DMark 页面自身使用的内部 JSON 接口，无需 API Key、无需浏览器。

## 工作流程

### 1. 解析用户意图

从用户的话中提取两类信息：

- **测试项目**：如 `Time Spy`、`Time Spy Extreme`、`Steel Nomad`（默认 DX12）、`Steel Nomad Light`、`Speed Way`、`Port Royal`、`Fire Strike` / `Extreme` / `Ultra`、`Solar Bay` / `Extreme`、`Wild Life` / `Extreme`、`Night Raid`，也可直接写代码（`spy P`、`sw DX`、`fs R` 等）。不确定名称时先运行 `--list-tests` 查看全部 28 个项目。
- **显卡列表**：可以是多张 N 卡、A 卡、I 卡混排，如 `RX 9070 XT`、`RTX 5080`、`RTX 5070 Ti`、`Arc B580`。用户说“9070XT”“5070Ti”这类无空格写法可以直接传入，脚本会自动补空格再查。

用户没有指定指标时，默认统计**显卡分（Graphics score）**——即 Score Explorer 页面选择「Graphics score」时显示的 Average score；同时自动附带“平均总分”作为参考列。用户明确说“总分 / overall / 综合分”时加 `--score overall`；其他可选 `--score cpu`、`--score combined` 或直接写字段名。

显卡匹配默认采用**精确型号**：`RX 9070` 只统计 RX 9070（不会混入 9070 XT / 9070 GRE），`RTX 4070` 只统计 RTX 4070（不会混入 Ti / SUPER）；唯一自动附带的是“仅多出显存容量后缀”的同款，例如 `RX 9060 XT` 会同时列出 8GB 未标注版与 16 GB 版（两个独立条目）。没有精确匹配时才放宽为包含该型号数字的所有条目。用户明确想看同一数字的全部变体（如“9070 系列三款都查”）时加 `--expand`，或直接把型号逐个写出来。若用户明确只要其中一款（例如只要 9060 XT 16 GB），按第 3 步用 `id:<数字>` 精确指定。

### 2. 运行统计脚本

脚本位置：本技能目录下 `scripts/scorestats.py`（纯 Python 标准库，Windows / macOS / Linux 通用）。在用户当前工作目录运行，输出文件默认写到当前目录：

```bash
python "<skill_dir>/scripts/scorestats.py" "Time Spy" "RX 9070 XT" "RTX 5080" "RTX 5070 Ti" "RX 9060 XT"
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--score overall` | 主指标改为总分；不加时默认显卡分，并自动附带另一项作参考 |
| `--out-dir <目录>` | 指定输出目录（默认 `.`） |
| `--name <前缀>` | 指定输出文件名前缀（默认 `3dmark_<项目>_avg_<年月日-时分>`） |
| `--no-html` | 只输出 Markdown |
| `--expand` | 放宽匹配，把同型号数字的所有变体都列出（`9070` → 9070 / 9070 XT / 9070 GRE） |
| `--pause 0.35` | 请求间隔秒数，不要低于 0.2 |
| `--list-tests` | 列出全部测试项目、代码、可用分数类型 |
| `--search-gpu "关键词"` | 查询显卡候选的 `id:label` 列表 |

批量耗时约 **每张显卡 6–7 秒**（每张显卡发 3 个请求：主指标、参考指标、样本量）。显卡较多（≥8 张）时把命令超时设为 300000 ms 或放到后台运行，不要缩短 `--pause`。

### 3. 处理歧义与精确指定

- 自动联想接口的候选很多，脚本只保留型号数字匹配的条目，并默认**排除笔记本条目**（`(notebook)` / `(laptop)` / `Max-Q`）和 **LP 条目**；用户明确写了 `notebook` / `laptop` / `LP` 时才保留。
- 如果某关键词匹配到多个条目（例如 `RX 9060 XT` → 8GB 未标注版 + 16 GB 版），工具会在报告“匹配说明”里写清楚，全部按独立行统计。这是期望结果，回答用户时要说明。
- 用户只想要某个具体条目、或匹配结果不符合预期时：先用 `--search-gpu "9060 XT"` 找到 ID，再把该显卡参数写成 `id:1723`（可与其他名称混用）。
- 脚本报“无法识别测试项目”或“没有找到匹配显卡”时，先运行 `--list-tests` / `--search-gpu` 排查，再向用户确认型号写法，不要编造数据。

### 4. 交付结果

脚本会打印 Markdown 全文和两个输出文件路径（`.md` 与 `.html`）。用 `present_files` 把 **HTML 放在第一位、Markdown 第二位**，并在最终回答里：

1. 用表格列出每张显卡的**平均分（页面显示值，取整）**，可附平均总分、样本量、最高分。
2. 强调口径与时效：
   - 数值是 Score Explorer 页面 `Average score` 的显示值；接口字段名虽叫 `median`，但页面就是这样标注的，不要自行改算成算术平均。
   - 实时统计，会随新成绩提交浮动，和用户截图相差 1–2 分属正常。
   - 最高分多为极限超频，不代表日常性能。
3. 说明拆分的变体（如 9060 XT 8GB / 16GB）以及 `--score` 口径；用户要总分时切换。
4. 用户未指定输出文件名时不要覆盖同名旧报告，直接让脚本用默认时间戳命名。

## 输出文件说明

- **Markdown**：标题、采集时间、项目与指标口径、按主指标降序的对比表（排名 / 显卡 / 平均主指标 / 平均参考指标 / 样本数 / 最高分）、关键词匹配说明、未获取到数据的条目、统计口径备注。
- **HTML**：单文件、无外部依赖，双击即可离线打开。含 4 个 KPI 卡片（条目数、最高/最低平均分、总样本数）、按厂商着色的横向条形图（右上角可切换「显卡分 / 总分」，条形长度按当前指标最高值归一化）、完整数据表；窄屏自适应，支持打印。

## 资源

- `scripts/scorestats.py`：全部逻辑（项目解析、显卡匹配、接口请求、Markdown 与 HTML 生成）。
- `references/api-notes.md`：接口地址、必需参数、实测坑（406、`country` 必须为空、`medianscore` 的 `resultCount` 恒为 0 等）、测试代码表与统计口径说明。接口失效或需要扩展功能时先读这个文件。