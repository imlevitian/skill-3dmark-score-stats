# skill-3dmark-score-stats

一个用于查询 **3DMark 跑分数据库** 中多张显卡在指定测试项目下平均分（Score Explorer 的 Average score）、样本量与最高分的技能（skill），并输出 Markdown 报告和可离线打开的 HTML 条形图。

## 功能

- 支持多个测试项目：Time Spy / Time Spy Extreme / Steel Nomad / Speed Way / Port Royal / Fire Strike / Solar Bay / Wild Life / Night Raid 等 28 个项目。
- 支持 NVIDIA、AMD、Intel 显卡混合查询；自动处理型号补全、笔记本/LP 条目过滤、显存变体拆分等。
- 输出 Markdown 对比表 + 自包含 HTML 可视化（无外部依赖，双击即可打开）。

## 目录结构

```
.
├── SKILL.md              # 技能定义与使用说明
├── references/
│   └── api-notes.md      # 3DMark 接口地址、参数、坑点与测试项目代码表
└── scripts/
    └── scorestats.py     # 核心查询与报告生成脚本（纯 Python 标准库）
```

## 使用方法

在本仓库目录下运行：

```bash
python scripts/scorestats.py "Time Spy" "RX 9070 XT" "RTX 5080" "RTX 5070 Ti" "RX 9060 XT"
```

常用参数见 `SKILL.md`。

## 许可

MIT