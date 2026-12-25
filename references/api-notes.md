# 3DMark Score Explorer 接口与口径笔记

> 数据为 2026-12-23 对 https://www.3dmark.com/search 页面、`search2.js` 与接口实测所得。接口是 3DMark 页面自用的内部接口，无公开文档，随时可能变更。

## 1. 数据获取流程

入口页面：`https://www.3dmark.com/search`（纯前端页面，HTML 不含成绩数据）。页面脚本 `https://www.3dmark.com/proxycon/js/search2.js` 把查询参数拼在 `https://www.3dmark.com/proxycon/ajax/` 后面。

| 用途 | 方法与路径 | 关键参数 |
|---|---|---|
| 显卡名称联想 | `GET /proxycon/ajax/search/gpuname?term=<关键词>` | 返回 `[{id, label, value}]`；必须带空格（`9070XT` 返回空，`9070 XT` 正常），且结果含大量模糊候选，需要按型号数字再过滤 |
| 按 ID 查名称 | `GET /proxycon/ajax/search/gpuid?id=<id>` | 返回 `{"gpuName": "..."}` |
| **平均值（页面 Average score）** | `GET /proxycon/ajax/medianscore?<参数>` | 返回 `{"resultCount":0,"median":29467.57}` |
| 样本量与最高分 | `GET /proxycon/ajax/newsearch?<参数>` | 返回 `resultCount`（样本数）、`maxValue`（当前 scoreType 的最高分）、`results`（前 1000 条） |
| 分数分布直方图 | `GET /proxycon/ajax/histogram?<参数>` | 返回 `buckets:[{key, doc_count}]`，`resultCount` 恒为 0，样本量需累加 `doc_count` |

请求头务必包含：

```
User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ...
Accept: application/json, text/javascript, */*; q=0.01
Referer: https://www.3dmark.com/search
```

缺 `Accept` / `Referer` 或带不合适的 `X-Requested-With` 时，Apache 会返回 `406 Not Acceptable`。

### 公共查询参数

```
test=spy%20P&cpuId=&gpuId=1702&gpuCount=0&gpuType=ALL&deviceType=ALL&storageModel=ALL
&modelId=&showRamDisks=false&memoryChannels=0&country=&scoreType=graphicsScore
&hofMode=false&showInvalidResults=false&freeParams=
&minGpuCoreClock=&maxGpuCoreClock=&minGpuMemClock=&maxGpuMemClock=&minCpuClock=&maxCpuClock=
```

实测坑：

- **`country` 必须为空字符串**。传 `ALL` 时 `medianscore` / `newsearch` 都返回 0 条（`median: NaN`），但接口仍返回 HTTP 200，很容易误判为“没有成绩”。
- `medianscore` 的 `resultCount` 恒为 0，不要用它判断样本量；用 `newsearch`（或累加 `histogram`）。
- `hofMode=false` 是 Score Explorer 模式；`hofMode=true` 是 Leaderboard 模式（每用户只取最高）。本技能只用 Score Explorer。
- `showInvalidResults=false` 与页面默认一致（隐藏无效成绩）。
- `scoreType` 必须是该测试项目的合法字段（见下表），否则 `median` 为 `NaN`。
- `test` 值需要 URL 编码（`spy P` → `spy%20P`）。
- 单条成绩详情页 `https://www.3dmark.com/spy/<resultId>` 对脚本请求可能返回 HTTP 202 空内容，本技能不依赖详情页。
- 这些接口有限流/防护，只适合个人低频查询；每张显卡串行请求并保持 0.3s 以上间隔，不要并发抓取或批量爬取。

## 2. 关于 “Average score”

页面的 “Average score: 29466” 来自 `medianscore` 返回的 `median` 字段，前端 `parseInt` 后显示（见 `showMedianScore()`）：

```js
var median = parseInt(data.median) ? parseInt(data.median) : 0;
document.getElementById("medianScore").innerHTML = median;
```

- 语义上是 3DMark 的统计口径（字段名叫 `median`），**不是**算术平均值。
- 同一份数据（RX 9070 XT / Time Spy / Graphics score）实测：`median = 29467.47`，页面显示 `29467`；按 `histogram` 各桶中点加权估算的算术平均约为 `29172`，低于页面值。
- 因此技能直接记录并展示页面口径的取整值，不自行重算；文档和回答中要注明这一点。
- 数值实时滚动：截图 29466 与稍后采集的 29467 差异属正常。

## 3. 测试项目代码（`test` 参数，2026-12-23 快照）

| 代码 | 页面名称 | 可用分数字段（scoreType） |
|---|---|---|
| `spy P` | 3DMark Time Spy | overallScore, graphicsScore, physicsScore |
| `spy X` | 3DMark Time Spy Extreme | overallScore, graphicsScore, physicsScore |
| `sw P` | 3DMark Speed Way | overallScore, graphicsScore |
| `sw DX` | 3DMark Steel Nomad DX12 | overallScore, graphicsScore |
| `sw B` | 3DMark Steel Nomad Vulkan | overallScore, graphicsScore |
| `sw DXLT` | 3DMark Steel Nomad Light DX12 | overallScore, graphicsScore |
| `sw VKLT` | 3DMark Steel Nomad Light Vulkan | overallScore, graphicsScore |
| `pr P` | 3DMark Port Royal | overallScore, graphicsScore |
| `sb P` | 3DMark Solar Bay | overallScore, graphicsScore |
| `sb DXX` | 3DMark Solar Bay Extreme DX12 | overallScore, graphicsScore |
| `sb VKX` | 3DMark Solar Bay Extreme Vulkan | overallScore, graphicsScore |
| `fs P` | 3DMark Fire Strike | overallScore, graphicsScore, physicsScore, combinedScore |
| `fs X` | 3DMark Fire Strike Extreme | overallScore, graphicsScore, physicsScore, combinedScore |
| `fs R` | 3DMark Fire Strike Ultra | overallScore, graphicsScore, physicsScore, combinedScore |
| `wl P` | 3DMark Wild Life | overallScore, graphicsScore |
| `wl X` | 3DMark Wild Life Extreme | overallScore, graphicsScore |
| `nr P` | 3DMark Night Raid | overallScore, graphicsScore, physicsScore |
| `crc P` | 3DMark CPU Profile | allCoresScore, sixteenCoresScore, eightCoresScore, fourCoresScore, twoCoresScore, singleCoreScore |
| `strg` | 3DMark Storage Benchmark | overallScore, bandwidth |
| `pcm10b D` / `pcm10b D v2` | PCMark 10 Benchmark / v2.0 | overallScore（另有 essentials / productivity / dcc 子项） |
| `pcm10eb D` / `pcm10eb D v2` | PCMark 10 Express Benchmark / v2.0 | overallScore |
| `pcm10exb D` / `pcm10exb D v2` | PCMark 10 Extended Benchmark / v2.0 | overallScore |
| `vrpor DE` | VRMark Orange Room | overallScore |
| `vrpcr DE` | VRMark Cyan Room | overallScore |
| `vrpbr DE` | VRMark Blue Room | overallScore |

说明：`sw P`（Speed Way）的 overallScore 与 graphicsScore 返回同一个值；Steel Nomad 同（总分=显卡分）。CPU Profile 以 CPU 为统计对象，本技能按 GPU 过滤查到的只是“搭配该显卡的 CPU 成绩”，不建议用于 CPU Profile。

实测样例（2026-12-23，`gpuCount=0`、`country=`）：

| 项目 | GPU | scoreType | median | 样本数 | 最高分 |
|---|---|---|---:|---:|---:|
| spy P | RX 9070 XT (1702) | graphicsScore | 29467.47 | 516,792 | 38,472 |
| spy P | RTX 5080 (1688) | graphicsScore | 33063 | 622,665 | 43,567 |
| sw DX | RX 9070 XT (1702) | graphicsScore | 7299.87 | 1,307,661 | 9,771 |
| fs P | RX 9070 XT (1702) | graphicsScore | 66215.62 | 33,756 | 83,007 |
| pr P | RX 9070 XT (1702) | graphicsScore | 18324.52 | 43,676 | 24,170 |

## 4. 显卡 ID 与名称匹配

常用 ID（2026-12-23 实测）：

| ID | 名称 |
|---:|---|
| 1702 | AMD Radeon RX 9070 XT |
| 1701 | AMD Radeon RX 9070 |
| 1724 | AMD Radeon RX 9070 GRE |
| 1723 | AMD Radeon RX 9060 XT 16 GB |
| 1722 | AMD Radeon RX 9060 XT（未标注显存，8 GB 版） |
| 1774 | AMD Radeon RX 9060 XT LP |
| 1688 | NVIDIA GeForce RTX 5080 |
| 1706 | NVIDIA GeForce RTX 5080 (notebook) |
| 1696 | NVIDIA GeForce RTX 5070 Ti |
| 1686 | NVIDIA GeForce RTX 5090 |
| 1687 | NVIDIA GeForce RTX 5090 D |
| 1733 | NVIDIA RTX 5090 D v2 |
| 1676 | Intel Arc B580 |

`scripts/scorestats.py` 的解析规则：

1. 去掉用户输入里的厂商/系列词（amd、nvidia、intel、radeon、geforce、rtx、gtx、rx、arc、gpu 等）得到型号键，如 `RX 9070 XT` → `9070xt`，`RTX 5070 Ti` → `5070ti`，`9060 XT 16GB` → `9060xt16gb`。
2. 先拿原词请求联想接口；为空时自动在数字/字母边界补空格（`9070XT` → `9070 XT`、`RTX5070Ti` → `RTX 5070 Ti`）再试，最后去掉厂商词再试。
3. 候选显卡去掉厂商前缀后得到 `model_key`，先保留 `model_key` 包含型号键的条目（`9070` 会命中 9070 / 9070 XT / 9070 GRE，`9060 XT` 会命中 8GB 与 16GB 两版）。
4. 默认收窄：若其中存在 `model_key == 型号键` 的精确条目，则只保留它和 `model_key` 仅多出 `<数字>gb` 后缀的同款（如 `9060xt` 保留 `9060xt` 与 `9060xt16gb`；`9070` 只保留 9070，不带上 XT / GRE；`4070` 只保留 4070，不带上 Ti / SUPER）。没有精确匹配时才保留所有包含型号键的条目。传 `--expand` 可跳过本步收窄。
5. 默认排除名称含 `notebook` / `laptop` / `max-q` 与独立词 `LP` 的条目，除非用户输入里明确带有这些词。
6. 排序：精确匹配 → 前缀匹配 → 型号键更短 → 名称字典序；按 id 去重。
7. 支持 `id:<数字>` 精确指定；`--search-gpu` 用于人工查候选。

## 5. HTML 输出

- 单文件、内联 CSS/JS、无外部字体或 CDN，离线可用。
- 图表为横向条形图：按当前指标的平均值降序；条长相对当前指标的最大平均值归一化；厂商配色 AMD `#c62828`、NVIDIA `#4d8a00`、Intel `#1565c0`、其他 `#6b7280`。
- 右上角按钮可在主指标与参考指标间切换（如显卡分 ↔ 总分），仅当两个指标都有数据时显示。
- KPI：条目数、最高/最低平均分、总样本数。
- 数据表按主指标排序，列出平均主指标、平均参考指标、样本数、最高分。