#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""3DMark Score Explorer 批量统计工具（纯标准库）。

按「一个测试项目 + 多张显卡」查询 3DMark 搜索页 Score Explorer 的
Average score（平均值）、样本量与最高分，并输出 Markdown 报告和自包含 HTML 图表。

用法示例：
    python scorestats.py "Time Spy" "RX 9070 XT" "RTX 5080" "RTX 5070 Ti"
    python scorestats.py "Steel Nomad" "9070" "RTX 4070" --score overall
    python scorestats.py --list-tests
    python scorestats.py --search-gpu "9070"
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

# --------------------------------------------------------------------------
# 常量与测试项目定义（快照自 https://www.3dmark.com/search 的 resultTypeId 下拉框）
# --------------------------------------------------------------------------

BASE = "https://www.3dmark.com/proxycon/ajax/"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
    "Referer": "https://www.3dmark.com/search",
}

# fields 的顺序与页面 scoreType 下拉一致；第一个即为未指定 --score 时的默认指标
TESTS = [
    {"code": "spy P", "name": "3DMark Time Spy", "aliases": ["time spy", "timespy", "ts"], "fields": ["overallScore", "graphicsScore", "physicsScore"]},
    {"code": "spy X", "name": "3DMark Time Spy Extreme", "aliases": ["time spy extreme", "timespy extreme", "tse"], "fields": ["overallScore", "graphicsScore", "physicsScore"]},
    {"code": "sw P", "name": "3DMark Speed Way", "aliases": ["speed way", "speedway", "sw"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "sw DX", "name": "3DMark Steel Nomad DX12", "aliases": ["steel nomad", "steel nomad dx12", "steel nomad directx 12", "sn"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "sw B", "name": "3DMark Steel Nomad Vulkan", "aliases": ["steel nomad vulkan", "steel nomad vk"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "sw DXLT", "name": "3DMark Steel Nomad Light DX12", "aliases": ["steel nomad light", "steel nomad light dx12", "snl"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "sw VKLT", "name": "3DMark Steel Nomad Light Vulkan", "aliases": ["steel nomad light vulkan", "steel nomad light vk"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "pr P", "name": "3DMark Port Royal", "aliases": ["port royal", "portroyal", "pr"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "sb P", "name": "3DMark Solar Bay", "aliases": ["solar bay", "solarbay"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "sb DXX", "name": "3DMark Solar Bay Extreme DX12", "aliases": ["solar bay extreme", "solar bay extreme dx12"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "sb VKX", "name": "3DMark Solar Bay Extreme Vulkan", "aliases": ["solar bay extreme vulkan", "solar bay extreme vk"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "fs P", "name": "3DMark Fire Strike", "aliases": ["fire strike", "firestrike", "fs"], "fields": ["overallScore", "graphicsScore", "physicsScore", "combinedScore"]},
    {"code": "fs X", "name": "3DMark Fire Strike Extreme", "aliases": ["fire strike extreme", "firestrike extreme", "fs extreme", "fse"], "fields": ["overallScore", "graphicsScore", "physicsScore", "combinedScore"]},
    {"code": "fs R", "name": "3DMark Fire Strike Ultra", "aliases": ["fire strike ultra", "firestrike ultra", "fs ultra", "fsu"], "fields": ["overallScore", "graphicsScore", "physicsScore", "combinedScore"]},
    {"code": "wl P", "name": "3DMark Wild Life", "aliases": ["wild life", "wildlife", "wl"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "wl X", "name": "3DMark Wild Life Extreme", "aliases": ["wild life extreme", "wildlife extreme", "wl extreme", "wle"], "fields": ["overallScore", "graphicsScore"]},
    {"code": "nr P", "name": "3DMark Night Raid", "aliases": ["night raid", "nightraid", "nr"], "fields": ["overallScore", "graphicsScore", "physicsScore"]},
    {"code": "crc P", "name": "3DMark CPU Profile", "aliases": ["cpu profile", "cpuprofile", "cp"], "fields": ["allCoresScore", "sixteenCoresScore", "eightCoresScore", "fourCoresScore", "twoCoresScore", "singleCoreScore"]},
    {"code": "strg", "name": "3DMark Storage Benchmark", "aliases": ["storage benchmark", "storage", "storage bench"], "fields": ["overallScore", "bandwidth"]},
    {"code": "pcm10b D", "name": "PCMark 10 Benchmark", "aliases": ["pcmark 10", "pcmark10", "pcmark 10 benchmark", "pcmark10 benchmark", "pcmark"], "fields": ["overallScore"]},
    {"code": "pcm10b D v2", "name": "PCMark 10 Benchmark v2.0", "aliases": ["pcmark 10 v2", "pcmark 10 benchmark v2", "pcmark 10 benchmark v2.0", "pcmark10 v2"], "fields": ["overallScore"]},
    {"code": "pcm10eb D", "name": "PCMark 10 Express Benchmark", "aliases": ["pcmark 10 express", "pcmark 10 express benchmark", "pcmark10 express"], "fields": ["overallScore"]},
    {"code": "pcm10eb D v2", "name": "PCMark 10 Express Benchmark v2.0", "aliases": ["pcmark 10 express v2", "pcmark 10 express benchmark v2", "pcmark 10 express benchmark v2.0"], "fields": ["overallScore"]},
    {"code": "pcm10exb D", "name": "PCMark 10 Extended Benchmark", "aliases": ["pcmark 10 extended", "pcmark 10 extended benchmark", "pcmark10 extended"], "fields": ["overallScore"]},
    {"code": "pcm10exb D v2", "name": "PCMark 10 Extended Benchmark v2.0", "aliases": ["pcmark 10 extended v2", "pcmark 10 extended benchmark v2", "pcmark 10 extended benchmark v2.0"], "fields": ["overallScore"]},
    {"code": "vrpor DE", "name": "VRMark Orange Room", "aliases": ["vrmark orange room", "orange room", "vr orange room", "orange"], "fields": ["overallScore"]},
    {"code": "vrpcr DE", "name": "VRMark Cyan Room", "aliases": ["vrmark cyan room", "cyan room", "vr cyan room", "cyan"], "fields": ["overallScore"]},
    {"code": "vrpbr DE", "name": "VRMark Blue Room", "aliases": ["vrmark blue room", "blue room", "vr blue room", "blue"], "fields": ["overallScore"]},
]
TEST_BY_CODE = {t["code"]: t for t in TESTS}

FIELD_LABELS = {
    "overallScore": "总分",
    "graphicsScore": "显卡分",
    "physicsScore": "CPU 分",
    "combinedScore": "综合分",
    "allCoresScore": "全核分",
    "sixteenCoresScore": "16 线程分",
    "eightCoresScore": "8 线程分",
    "fourCoresScore": "4 线程分",
    "twoCoresScore": "2 线程分",
    "singleCoreScore": "单线程分",
    "bandwidth": "带宽",
}
SCORE_ALIASES = {
    "graphics": "graphicsScore", "gpu": "graphicsScore", "显卡": "graphicsScore",
    "显卡分": "graphicsScore", "graphicsscore": "graphicsScore",
    "overall": "overallScore", "total": "overallScore", "总分": "overallScore",
    "总成绩": "overallScore", "overallscore": "overallScore",
    "physics": "physicsScore", "cpu": "physicsScore", "cpu分": "physicsScore",
    "物理分": "physicsScore", "physicsscore": "physicsScore",
    "combined": "combinedScore", "综合": "combinedScore", "综合分": "combinedScore",
    "combinedscore": "combinedScore",
}

VENDOR_WORDS = {
    "amd", "nvidia", "intel", "radeon", "geforce", "rtx", "gtx", "rx", "arc",
    "gpu", "graphics", "card", "videocard", "显卡",
}
STRIP_PREFIXES = ["amd", "nvidia", "intel", "radeon", "geforce", "rtx", "gtx", "rx", "arc"]
MOBILE_MARKERS = ("notebook", "laptop", "max-q", "移动版", "移动端")


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------

def eprint(*a, **kw):
    print(*a, file=sys.stderr, flush=True, **kw)


def norm_words(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def compact(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def add_spaces(s: str) -> str:
    """在数字与字母的边界补空格：9070XT -> 9070 XT，RTX5070Ti -> RTX 5070 Ti。"""
    s = re.sub(r"(?<=[0-9])(?=[A-Za-z])", " ", s)
    s = re.sub(r"(?<=[A-Za-z])(?=[0-9])", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def field_label(field: str) -> str:
    return FIELD_LABELS.get(field, field)


def vendor_of(label: str) -> str:
    l = label.lower()
    if "amd" in l or "radeon" in l or l.startswith("ati "):
        return "AMD"
    if "nvidia" in l or "geforce" in l or "rtx" in l or "gtx" in l:
        return "NVIDIA"
    if "intel" in l or " arc " in f" {l} ":
        return "Intel"
    return "其他"


def fmt_int(n) -> str:
    if n is None:
        return "—"
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "—"


def tz_text(dt: datetime) -> str:
    off = dt.strftime("%z")
    if len(off) == 5:
        return f"UTC{off[:3]}:{off[3:]}"
    return off or "本地时间"


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

def http_json(endpoint: str, params: dict, timeout: int = 30, attempts: int = 4, pause: float = 0.0):
    url = BASE + endpoint + "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    last = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
            return json.loads(body)
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}"
            if exc.code in (400, 403, 404, 406):
                break
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        if i < attempts - 1:
            time.sleep(1.2 * (i + 1) + pause)
    raise RuntimeError(f"请求 {endpoint} 失败：{last}")


def autocomplete_gpu(term: str):
    data = http_json("search/gpuname", {"term": term})
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict) and x.get("id") and x.get("label")]
    return []


def search_terms(query: str):
    seen = []
    for t in (query, add_spaces(query)):
        t = t.strip()
        if t and t.lower() not in [x.lower() for x in seen]:
            seen.append(t)
    # 去掉厂商前缀再试一次
    core = " ".join(w for w in re.split(r"\s+", add_spaces(query), flags=re.I) if compact(w) not in VENDOR_WORDS)
    core = core.strip()
    if core and core.lower() not in [x.lower() for x in seen]:
        seen.append(core)
    return seen


# --------------------------------------------------------------------------
# 测试项目 / 分数类型解析
# --------------------------------------------------------------------------

def resolve_test(query: str) -> dict:
    q = (query or "").strip()
    if not q:
        raise ValueError("请提供测试项目名称，例如 \"Time Spy\"、\"Steel Nomad\"。可用 --list-tests 查看全部项目。")
    for t in TESTS:
        if q.lower() == t["code"].lower():
            return t
    qn, qc = norm_words(q), compact(q)
    if not qc:
        raise ValueError(f"无法识别的测试项目：{query!r}")
    scored = []
    for t in TESTS:
        names = [t["name"]] + t["aliases"]
        best = 0
        for n in names:
            nn, nc = norm_words(n), compact(n)
            if not nc:
                continue
            if qn == nn or qc == nc:
                best = max(best, 100)
            elif len(qc) >= 3 and (qc in nc or nc in qc):
                # 重叠越多分越高
                best = max(best, 40 + 20 * min(len(qc), len(nc)) / max(len(qc), len(nc)))
        if best:
            scored.append((best, len(compact(t["name"])), t))
    if not scored:
        raise ValueError(f"无法识别测试项目：{query!r}。可用 --list-tests 查看全部项目。")
    scored.sort(key=lambda x: (-x[0], x[1]))
    top = scored[0][0]
    ties = [x[2] for x in scored if abs(x[0] - top) < 1e-9]
    if len(ties) > 1:
        opts = "；".join(f"{t['name']}（{t['code']}）" for t in ties)
        raise ValueError(f"测试项目 {query!r} 有多个匹配，请写得更具体：{opts}")
    return scored[0][2]


def resolve_score(test: dict, requested: str | None) -> str:
    fields = test["fields"]
    if not requested:
        for f in ("graphicsScore", "overallScore"):
            if f in fields:
                return f
        return fields[0]
    req = requested.strip()
    field = SCORE_ALIASES.get(req.lower(), req)
    # 也接受中文标签
    for k, v in FIELD_LABELS.items():
        if req == v:
            field = k
    if field not in fields:
        avail = "、".join(f"{f}（{field_label(f)}）" for f in fields)
        raise ValueError(f"项目 {test['name']} 不支持分数类型 {requested!r}，可选：{avail}")
    return field


# --------------------------------------------------------------------------
# 显卡名称解析
# --------------------------------------------------------------------------

def model_key(label: str) -> str:
    k = compact(label)
    changed = True
    while changed and k:
        changed = False
        for p in STRIP_PREFIXES:
            if k.startswith(p) and len(k) > len(p):
                k = k[len(p):]
                changed = True
                break
    return k


def query_model_key(query: str) -> str:
    words = [w for w in re.split(r"[^a-z0-9]+", query.lower()) if w]
    kept = [w for w in words if w not in VENDOR_WORDS]
    return "".join(kept) or compact(query)


def gpu_label_by_id(gid: str) -> str:
    data = http_json("search/gpuid", {"id": gid})
    if isinstance(data, dict) and data.get("gpuName"):
        return str(data["gpuName"])
    return f"GPU ID {gid}"


def resolve_gpu(query: str, expand: bool = False):
    """把一个显卡关键词解析为一个或多个 (id, label)，只做联网查询。

    默认策略：若存在型号完全一致的条目，只保留它和「仅多出显存容量」的同款变体
    （如 RX 9060 XT 与 RX 9060 XT 16 GB）；没有精确匹配时才放宽为包含该型号键的所有条目。
    expand=True 时始终放宽，列出同数字的全部变体（9070 XT / 9070 / 9070 GRE …）。
    """
    q = (query or "").strip()
    if not q:
        raise ValueError("显卡名称为空")

    if q.lower().startswith("id:"):
        gid = q[3:].strip()
        if not gid.isdigit():
            raise ValueError(f"无效的显卡 ID：{query!r}（格式应为 id:1702）")
        return [{"id": gid, "label": gpu_label_by_id(gid)}], [gid]

    key = query_model_key(q)
    if not key:
        raise ValueError(f"无法从 {query!r} 中提取型号，请写得更具体，例如 \"RTX 5080\"、\"RX 9070 XT\"。")

    want_mobile = any(w in q.lower() for w in MOBILE_MARKERS)
    want_lp = re.search(r"\blp\b", q.lower()) is not None

    candidates = []
    used_term = None
    for term in search_terms(q):
        raw = autocomplete_gpu(term)
        if raw:
            candidates = raw
            used_term = term
            break
    if not candidates:
        raise ValueError(
            f"3DMark 联想接口没有返回 {query!r} 的结果。请尝试写完整型号（如 \"RX 9070 XT\"、\"RTX 5070 Ti\"），"
            f"或先用 --search-gpu 关键词 查看候选。"
        )

    matched = []
    for c in candidates:
        gid, label = str(c["id"]), str(c["label"])
        lk, mk, low = compact(label), model_key(label), label.lower()
        if key not in mk:
            continue
        if not want_mobile and any(x in low for x in ("notebook", "laptop", "max-q")):
            continue
        if not want_lp and re.search(r"\blp\b", low):
            continue
        matched.append({"id": gid, "label": label, "_mk": mk})

    if not matched:
        sugg = "；".join(f"{c['label']}（{c['id']}）" for c in candidates[:8])
        raise ValueError(
            f"没有找到与 {query!r} 匹配的显卡。联想接口返回的候选：{sugg}。"
            f"请写得更具体，或用 --search-gpu 关键词 查看 ID 后用 id:<数字> 指定。"
        )

    # 去重并按「精确匹配 > 前缀匹配 > 型号长度 > 名称」排序
    uniq = {}
    for m in matched:
        if m["id"] not in uniq:
            uniq[m["id"]] = m
    matched = sorted(
        uniq.values(),
        key=lambda m: (m["_mk"] != key, not m["_mk"].startswith(key), len(m["_mk"]), m["label"]),
    )

    # 默认收窄：有精确匹配时，只额外保留仅多出显存容量后缀的同款（如 9060 XT 16 GB）
    if not expand:
        exact = [m for m in matched if m["_mk"] == key]
        if exact:
            keep = []
            for m in matched:
                rest = m["_mk"][len(key):] if m["_mk"].startswith(key) else None
                if m["_mk"] == key or (rest and re.fullmatch(r"\d+gb", rest)):
                    keep.append(m)
            matched = keep

    for m in matched:
        m.pop("_mk", None)
    return matched, used_term


# --------------------------------------------------------------------------
# 数据抓取
# --------------------------------------------------------------------------

def score_params(test_code: str, gpu_id: str, score_type: str) -> dict:
    # 注意：country 必须为空字符串；传 "ALL" 时 medianscore / newsearch 会返回 0 条
    return {
        "test": test_code,
        "cpuId": "",
        "gpuId": gpu_id,
        "gpuCount": "0",
        "gpuType": "ALL",
        "deviceType": "ALL",
        "storageModel": "ALL",
        "modelId": "",
        "showRamDisks": "false",
        "memoryChannels": "0",
        "country": "",
        "scoreType": score_type,
        "hofMode": "false",
        "showInvalidResults": "false",
        "freeParams": "",
        "minGpuCoreClock": "",
        "maxGpuCoreClock": "",
        "minGpuMemClock": "",
        "maxGpuMemClock": "",
        "minCpuClock": "",
        "maxCpuClock": "",
    }


def parse_median(data: dict):
    raw = data.get("median") if isinstance(data, dict) else None
    if raw is None:
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if math.isnan(val) or math.isinf(val):
        return None
    return val


def fetch_gpu_stats(test_code: str, gpu_id: str, primary: str, reference: str | None, pause: float):
    out = {"metrics": {}, "count": None, "max": None}
    fields = [primary] + ([reference] if reference and reference != primary else [])
    medians = {}
    for f in fields:
        d = http_json("medianscore", score_params(test_code, gpu_id, f))
        medians[f] = parse_median(d)
        time.sleep(pause)
    ns = http_json("newsearch", score_params(test_code, gpu_id, primary))
    out["count"] = ns.get("resultCount") if isinstance(ns, dict) else None
    out["max"] = ns.get("maxValue") if isinstance(ns, dict) else None
    if not out["count"]:
        out["error"] = "该筛选条件下没有成绩（0 条）"
        return out
    missing = [f for f, v in medians.items() if v is None]
    if missing:
        out["error"] = "接口未返回平均值：" + "、".join(missing)
        return out
    for f, raw in medians.items():
        m = {"avg_raw": round(raw, 2), "avg": int(raw)}
        if f == primary:
            m["max"] = out["max"]
        out["metrics"][f] = m
    return out


# --------------------------------------------------------------------------
# Markdown 生成
# --------------------------------------------------------------------------

def build_markdown(ctx: dict) -> str:
    test = ctx["test"]
    rows = ctx["rows"]
    pl, rl = ctx["primary"], ctx["ref"]
    p_label = field_label(pl)
    lines = []
    lines.append(f"# {test['name']} 平均分对比")
    lines.append("")
    lines.append(f"- 采集时间：{ctx['stamp']}（{ctx['tz']}）")
    lines.append(f"- 测试项目：{test['name']}（代码 `{test['code']}`，平台 Windows）")
    lines.append(f"- 主指标：**{p_label}**（`{pl}`），数值为页面 `Average score` 的取整显示")
    if rl:
        lines.append(f"- 参考指标：{field_label(rl)}（`{rl}`）")
    lines.append("- 数据来源：3DMark Score Explorer（https://www.3dmark.com/search）")
    lines.append("- 筛选条件：不限 CPU / 国家 / 频率，隐藏无效成绩，全量用户成绩")
    lines.append("")
    if rl:
        lines.append(f"| 排名 | 显卡 | 平均{p_label} | 平均{field_label(rl)}（参考） | 样本数 | 最高{p_label} |")
        lines.append("|---:|:--|--:|--:|--:|--:|")
    else:
        lines.append(f"| 排名 | 显卡 | 平均{p_label} | 样本数 | 最高{p_label} |")
        lines.append("|---:|:--|--:|--:|--:|")
    for i, r in enumerate(rows, 1):
        pm = r["metrics"][pl]
        if rl:
            rm = r["metrics"].get(rl) or {}
            lines.append(
                f"| {i} | {r['label']} | **{fmt_int(pm['avg'])}** | {fmt_int(rm.get('avg'))} | "
                f"{fmt_int(r['count'])} | {fmt_int(pm.get('max'))} |"
            )
        else:
            lines.append(
                f"| {i} | {r['label']} | **{fmt_int(pm['avg'])}** | {fmt_int(r['count'])} | {fmt_int(pm.get('max'))} |"
            )
    lines.append("")
    lines.append("## 匹配说明")
    lines.append("")
    shown_ids = set()
    for q, items in ctx["match_log"]:
        labels = "、".join(f"{x['label']}（`{x['id']}`）" for x in items)
        ids = [x["id"] for x in items]
        suffix = "，同一关键词匹配到多个 3DMark 条目，已分别列出" if len(items) > 1 else ""
        if all(i in shown_ids for i in ids):
            suffix += "；均已在前面统计，不重复计入"
        elif any(i in shown_ids for i in ids):
            suffix += "；已出现过的条目不重复计入"
        lines.append(f"- `{q}` → {labels}{suffix}")
        shown_ids.update(ids)
    lines.append("- 如需只保留其中某一款，先用 `--search-gpu \"关键词\"` 查 ID，再用 `id:<数字>` 精确指定；如需展开同数字全部变体，加 `--expand`。")
    lines.append("")
    if ctx["failures"]:
        lines.append("## 未获取到数据")
        lines.append("")
        for f in ctx["failures"]:
            lines.append(f"- {f['label']}（`{f['id']}`）：{f['error']}")
        lines.append("")
    lines.append("## 说明")
    lines.append("")
    lines.append(f"1. 页面上的 `Average score` 由 3DMark 的 `medianscore` 接口返回（字段名为 `median`，展示时取整），属于 3DMark 自己的统计口径；本表保留其页面显示值，未自行重算。")
    lines.append("2. 平均值与样本量是实时统计，随新成绩提交会轻微浮动，不同时间采集可能相差几分。")
    lines.append("3. 3DMark 会把同名显卡按显存（如 9060 XT / 9060 XT 16 GB）、桌面/笔记本、D/LP 等拆成不同条目；本工具默认排除笔记本条目与 LP 条目，其余变体分别列出。")
    lines.append("4. 最高分通常来自极限超频，不代表日常性能。")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# HTML 生成（自包含，无外部资源）
# --------------------------------------------------------------------------

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{
  --bg:#f3f5f9; --card:#ffffff; --text:#111827; --muted:#6b7280; --line:#e5e7eb;
  --track:#eef1f6; --hover:#f9fafb; --ink:#111827;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font-family:"Segoe UI","PingFang SC","Microsoft YaHei",system-ui,-apple-system,sans-serif;line-height:1.5}
.wrap{max-width:1120px;margin:0 auto;padding:36px 24px 56px}
.eyebrow{display:inline-flex;align-items:center;gap:8px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#4b5563;font-weight:700;margin-bottom:10px}
.eyebrow::before{content:"";width:18px;height:3px;border-radius:2px;background:var(--ink)}
h1{margin:0 0 8px;font-size:clamp(24px,3.2vw,36px);letter-spacing:-.02em;line-height:1.18}
.sub{color:var(--muted);font-size:14px;margin:0}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:26px 0 18px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;box-shadow:0 1px 2px rgba(16,24,40,.04);min-width:0}
.kpi .k{font-size:12px;color:var(--muted);margin-bottom:6px}
.kpi .v{font-size:26px;font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1.2}
.kpi .s{font-size:12px;color:var(--muted);margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;box-shadow:0 1px 2px rgba(16,24,40,.04);padding:22px 24px;margin-top:18px}
.card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:6px;flex-wrap:wrap}
.card-head h2{margin:0;font-size:17px;letter-spacing:-.01em}
.card-head p{margin:4px 0 0;color:var(--muted);font-size:12.5px}
.seg{display:inline-flex;background:#f3f4f6;border:1px solid var(--line);border-radius:10px;padding:3px;gap:2px}
.seg button{appearance:none;border:0;background:transparent;padding:7px 14px;border-radius:8px;font:inherit;font-size:13px;font-weight:600;color:#4b5563;cursor:pointer;transition:all .15s ease;white-space:nowrap}
.seg button:hover{color:var(--ink)}
.seg button.active{background:var(--ink);color:#fff;box-shadow:0 1px 2px rgba(0,0,0,.18)}
.chart{margin-top:16px;display:flex;flex-direction:column;gap:8px}
.bar-row{display:grid;grid-template-columns:minmax(190px,260px) minmax(80px,1fr) 160px;align-items:center;gap:14px;padding:10px 4px;border-radius:10px;transition:background .15s}
.bar-row:hover{background:var(--hover)}
.bar-label{display:flex;align-items:center;gap:10px;min-width:0}
.rank{flex:0 0 24px;height:24px;border-radius:50%;background:#f3f4f6;color:#6b7280;font-size:12px;font-weight:700;display:grid;place-items:center;font-variant-numeric:tabular-nums}
.bar-row:first-child .rank{background:var(--ink);color:#fff}
.gpu-name{font-size:13.5px;font-weight:650;line-height:1.3;overflow-wrap:anywhere}
.vendor{display:inline-block;margin-top:2px;font-size:10.5px;font-weight:700;letter-spacing:.06em;color:var(--vc)}
.bar-track{height:22px;background:var(--track);border-radius:7px;overflow:hidden;position:relative}
.bar-fill{height:100%;width:0;border-radius:7px;background:var(--vc);background:linear-gradient(90deg,color-mix(in srgb,var(--vc) 72%,#fff),var(--vc));transition:width .6s cubic-bezier(.22,.8,.24,1);position:relative}
.bar-fill::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(255,255,255,.24),rgba(255,255,255,0) 62%)}
.bar-value{text-align:right;font-variant-numeric:tabular-nums;min-width:0}
.bar-value strong{display:block;font-size:18px;letter-spacing:-.01em;line-height:1.2}
.bar-value span{display:block;font-size:11px;color:var(--muted);margin-top:2px;white-space:nowrap}
.table-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13.5px}
th,td{padding:11px 10px;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
th{font-size:12px;color:var(--muted);font-weight:600}
th:nth-child(2),td:nth-child(2){text-align:left}
tbody tr:hover{background:var(--hover)}
td.name{font-weight:600;white-space:normal;min-width:220px}
.tag{display:inline-block;margin-left:6px;font-size:10px;font-weight:700;color:var(--vc);vertical-align:1px}
.primary{font-weight:800}
.foot{margin-top:22px;color:var(--muted);font-size:12px;line-height:1.85}
.foot strong{color:#374151}
.foot p{margin:6px 0}
@media (max-width:820px){
  .wrap{padding:24px 14px 40px}
  .kpis{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
  .kpi{padding:14px}
  .kpi .v{font-size:22px}
  .bar-row{grid-template-columns:1fr;gap:6px;padding:10px 2px}
  .bar-value{display:flex;align-items:baseline;gap:8px;text-align:left}
  .bar-value strong{font-size:16px}
  .bar-value span{margin-top:0}
  .card{padding:18px 14px}
}
@media print{body{background:#fff}.card,.kpi{box-shadow:none}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="eyebrow">3DMark · Score Explorer</div>
    <h1>__H1__</h1>
    <p class="sub">__SUB__</p>
  </header>

  <section class="kpis" id="kpis" aria-label="关键指标"></section>

  <section class="card">
    <div class="card-head">
      <div>
        <h2>平均分对比</h2>
        <p id="chart-note">条形长度按当前指标最高平均值归一化</p>
      </div>
      <div class="seg" id="metric-seg" role="tablist" aria-label="指标切换"></div>
    </div>
    <div class="chart" id="chart"></div>
  </section>

  <section class="card">
    <div class="card-head">
      <div>
        <h2>完整数据</h2>
        <p>按主指标从高到低排序 · 样本量与最高分来自同一筛选条件下的全量结果</p>
      </div>
    </div>
    <div class="table-wrap"><table id="table"></table></div>
  </section>

  <div class="foot" id="foot"></div>
</div>

<script>
const DATA = __DATA__;
const COLORS = {AMD:"#c62828", NVIDIA:"#4d8a00", Intel:"#1565c0", "其他":"#6b7280"};
const color = v => COLORS[v] || COLORS["其他"];
const fmt = n => (n === null || n === undefined) ? "—" : Number(n).toLocaleString("en-US");
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const labelOf = k => (DATA.metricLabels && DATA.metricLabels[k]) || k;

const rowsByPrimary = () => [...DATA.rows].sort((a, b) => b.metrics[DATA.primaryField].avg - a.metrics[DATA.primaryField].avg);

function renderKpis() {
  const sorted = rowsByPrimary();
  const top = sorted[0], low = sorted[sorted.length - 1];
  const total = DATA.rows.reduce((s, r) => s + (r.count || 0), 0);
  const card = (k, v, s, extra) => `<div class="kpi"><div class="k">${k}</div><div class="v" ${extra || ""}>${v}</div><div class="s" title="${esc(s)}">${esc(s)}</div></div>`;
  document.getElementById("kpis").innerHTML = [
    card("对比显卡条目", DATA.rows.length, "来自 " + DATA.matchSummary),
    card("最高平均" + labelOf(DATA.primaryField), fmt(top.metrics[DATA.primaryField].avg), top.label, `style="color:${color(top.vendor)}"`),
    card("最低平均" + labelOf(DATA.primaryField), fmt(low.metrics[DATA.primaryField].avg), low.label),
    card("总样本数", fmt(total), "筛选后全部有效成绩"),
  ].join("");
}

function renderSeg() {
  const seg = document.getElementById("metric-seg");
  const keys = DATA.metricOrder.filter(k => DATA.rows.some(r => r.metrics[k] && r.metrics[k].avg != null));
  if (keys.length < 2) { seg.style.display = "none"; return; }
  seg.innerHTML = keys.map(k => `<button type="button" role="tab" data-k="${esc(k)}" class="${k === activeMetric ? "active" : ""}" aria-selected="${k === activeMetric}">${esc(labelOf(k))}</button>`).join("");
  seg.querySelectorAll("button").forEach(b => b.addEventListener("click", () => {
    activeMetric = b.dataset.k;
    seg.querySelectorAll("button").forEach(x => { x.classList.toggle("active", x === b); x.setAttribute("aria-selected", x === b); });
    renderChart();
  }));
}

function renderChart() {
  const key = activeMetric;
  const items = DATA.rows.filter(r => r.metrics[key] && r.metrics[key].avg != null)
    .sort((a, b) => b.metrics[key].avg - a.metrics[key].avg);
  const max = Math.max(...items.map(r => r.metrics[key].avg), 1);
  const chart = document.getElementById("chart");
  document.getElementById("chart-note").textContent = `当前指标：${labelOf(key)} · 条形长度按最高平均值归一化`;
  chart.innerHTML = items.map((r, i) => {
    const m = r.metrics[key], vc = color(r.vendor);
    const pct = Math.max(7, Math.min(100, m.avg / max * 100));
    const title = `${r.label} ｜ 平均${labelOf(key)} ${fmt(m.avg)} ｜ 样本 ${fmt(r.count)}` + (m.max != null ? ` ｜ 最高 ${fmt(m.max)}` : "");
    const maxTxt = m.max != null ? ` · 最高 ${fmt(m.max)}` : "";
    return `<div class="bar-row" title="${esc(title)}">
      <div class="bar-label">
        <div class="rank">${i + 1}</div>
        <div style="min-width:0">
          <div class="gpu-name">${esc(r.label)}</div>
          <span class="vendor" style="--vc:${vc}">${esc(r.vendor)}</span>
        </div>
      </div>
      <div class="bar-track"><div class="bar-fill" data-w="${pct.toFixed(2)}" style="--vc:${vc}"></div></div>
      <div class="bar-value"><strong>${fmt(m.avg)}</strong><span>样本 ${fmt(r.count)}${maxTxt}</span></div>
    </div>`;
  }).join("");
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      chart.querySelectorAll(".bar-fill").forEach(el => { el.style.width = el.dataset.w + "%"; });
    });
  });
}

function renderTable() {
  const sorted = rowsByPrimary();
  const pf = DATA.primaryField, rf = DATA.refField;
  const pLabel = labelOf(pf), rLabel = rf ? labelOf(rf) : null;
  const head = `<thead><tr><th>#</th><th>显卡</th><th>平均${esc(pLabel)}</th>` +
    (rf ? `<th>平均${esc(rLabel)}（参考）</th>` : "") +
    `<th>样本数</th><th>最高${esc(pLabel)}</th></tr></thead>`;
  const body = sorted.map((r, i) => {
    const pm = r.metrics[pf], rm = rf ? (r.metrics[rf] || {}) : null, vc = color(r.vendor);
    return `<tr>
      <td>${i + 1}</td>
      <td class="name">${esc(r.label)}<span class="tag" style="--vc:${vc}">${esc(r.vendor)}</span></td>
      <td class="primary">${fmt(pm.avg)}</td>
      ${rf ? `<td>${fmt(rm.avg)}</td>` : ""}
      <td>${fmt(r.count)}</td>
      <td>${fmt(pm.max)}</td>
    </tr>`;
  }).join("");
  document.getElementById("table").innerHTML = head + `<tbody>${body}</tbody>`;
}

function renderFoot() {
  document.getElementById("foot").innerHTML = "<strong>说明</strong>" + DATA.notes.map(n => `<p>${esc(n)}</p>`).join("");
}

let activeMetric = DATA.primaryField;
renderKpis();
renderSeg();
renderChart();
renderTable();
renderFoot();
</script>
</body>
</html>
"""


def build_html(ctx: dict) -> str:
    test = ctx["test"]
    pl, rl = ctx["primary"], ctx["ref"]
    payload_rows = []
    for r in ctx["rows"]:
        payload_rows.append({
            "id": r["id"],
            "label": r["label"],
            "vendor": r["vendor"],
            "count": r["count"],
            "metrics": r["metrics"],
        })
    metric_order = [pl] + ([rl] if rl else [])
    metric_labels = {f: field_label(f) for f in metric_order}
    notes = [
        "页面上的 Average score 由 3DMark 的 medianscore 接口返回（字段名为 median，展示时取整），属于 3DMark 自己的统计口径，本页保留其页面显示值。",
        "平均值与样本量是实时统计，随新成绩提交会轻微浮动，不同时间采集可能相差几分。",
        "3DMark 会把同名显卡按显存（如 9060 XT / 9060 XT 16 GB）、桌面/笔记本、D/LP 等拆成不同条目；本工具默认排除笔记本条目与 LP 条目，其余变体分别列出。",
        "最高分通常来自极限超频，不代表日常性能。",
        "筛选条件：Windows 平台、不限 CPU / 国家 / 频率、隐藏无效成绩、全量用户成绩。",
    ]
    payload = {
        "rows": payload_rows,
        "primaryField": pl,
        "refField": rl,
        "metricOrder": metric_order,
        "metricLabels": metric_labels,
        "matchSummary": f"{len(ctx['match_log'])} 个关键词查询",
        "notes": notes,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    title = f"{test['name']} 平均分对比 | 3DMark Score Explorer"
    h1 = f"{test['name']} 平均分对比"
    sub = (
        f"采集于 {ctx['stamp']}（{ctx['tz']}） · Windows 平台 · 主指标 {field_label(pl)} 口径 · "
        f"隐藏无效成绩 · {len(ctx['rows'])} 个显卡条目"
    )
    out = HTML_TEMPLATE
    out = out.replace("__TITLE__", html.escape(title))
    out = out.replace("__H1__", html.escape(h1))
    out = out.replace("__SUB__", html.escape(sub))
    out = out.replace("__DATA__", data_json)
    return out


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------

def cmd_list_tests():
    print("可用测试项目（代码 => 页面名称 | 支持的分数类型）：")
    for t in TESTS:
        fields = "、".join(field_label(f) for f in t["fields"])
        print(f"  {t['code']:<14} => {t['name']}  |  {fields}")


def cmd_search_gpu(term: str):
    cands = []
    for t in search_terms(term):
        cands = autocomplete_gpu(t)
        if cands:
            break
    if not cands:
        print(f"没有找到与 {term!r} 相关的显卡。")
        return 1
    seen = set()
    print(f"与 {term!r} 相关的候选（id:label）：")
    shown = 0
    for c in cands:
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        print(f"  {c['id']:>5} : {c['label']}")
        shown += 1
        if shown >= 25:
            break
    print("\n精确查询时可直接把显卡参数写成 id:<数字>，例如 id:1723")
    return 0


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    p = argparse.ArgumentParser(
        description="按「一个 3DMark 测试项目 + 多张显卡」批量获取 Score Explorer 平均分，生成 Markdown 与 HTML 图表。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  python scorestats.py \"Time Spy\" \"RX 9070 XT\" \"RTX 5080\" \"RTX 5070 Ti\"\n"
            "  python scorestats.py \"Steel Nomad\" \"9070\" \"RTX 4070\" --score overall\n"
            "  python scorestats.py --list-tests\n"
            "  python scorestats.py --search-gpu \"9070\"\n"
        ),
    )
    p.add_argument("test", nargs="?", help="测试项目名称、别名或代码，如 \"Time Spy\"、\"Steel Nomad\"、\"spy P\"")
    p.add_argument("gpus", nargs="*", help="显卡关键词列表（每个用引号包起来），或 id:<数字>")
    p.add_argument("--score", "-s", default=None, help="主指标：graphics（默认，若有）/ overall / cpu / physics / combined，或直接写字段名")
    p.add_argument("--out-dir", "-o", default=".", help="输出目录（默认当前目录）")
    p.add_argument("--name", default=None, help="输出文件名前缀（默认 3dmark_<项目>_avg_<时间>）")
    p.add_argument("--no-html", action="store_true", help="只生成 Markdown，不生成 HTML")
    p.add_argument("--expand", action="store_true", help="放宽匹配：把同型号数字的所有变体都列出（如 9070 → 9070 XT / 9070 / 9070 GRE）")
    p.add_argument("--pause", type=float, default=0.35, help="请求间隔秒数（默认 0.35，建议不要低于 0.2）")
    p.add_argument("--list-tests", action="store_true", help="列出全部测试项目及代码")
    p.add_argument("--search-gpu", metavar="TERM", help="查询显卡关键词的候选 ID 列表")
    args = p.parse_args(argv)

    if args.list_tests:
        cmd_list_tests()
        return 0
    if args.search_gpu:
        return cmd_search_gpu(args.search_gpu)
    if not args.test:
        p.error("需要提供测试项目，例如: python scorestats.py \"Time Spy\" \"RX 9070 XT\" \"RTX 5080\"")
    if not args.gpus:
        p.error("需要至少一个显卡关键词，例如: python scorestats.py \"Time Spy\" \"RX 9070 XT\"")

    try:
        test = resolve_test(args.test)
        primary = resolve_score(test, args.score)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    # 自动挑选参考指标：显卡分 ↔ 总分互相对照；CPU 分 / 综合分用显卡分对照
    fields = test["fields"]
    ref = None
    if primary in ("graphicsScore", "overallScore"):
        other = "overallScore" if primary == "graphicsScore" else "graphicsScore"
        if other in fields:
            ref = other
    elif primary in ("physicsScore", "combinedScore"):
        if "graphicsScore" in fields:
            ref = "graphicsScore"
        elif "overallScore" in fields:
            ref = "overallScore"
    if ref == primary:
        ref = None

    # 1) 解析显卡关键词
    resolved, match_log, failures = [], [], []
    seen_ids = set()
    print(f"测试项目：{test['name']}（{test['code']}）｜主指标：{field_label(primary)}（{primary}）"
          + (f"｜参考指标：{field_label(ref)}" if ref else ""), file=sys.stderr)
    for q in args.gpus:
        try:
            matches, _ = resolve_gpu(q, expand=args.expand)
        except ValueError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        items = []
        for m in matches:
            items.append(m)
            if m["id"] in seen_ids:
                continue
            seen_ids.add(m["id"])
            resolved.append(m)
        if items:
            match_log.append((q, items))
        print(f"  {q!r} → " + "；".join(f"{m['label']}（{m['id']}）" for m in matches), file=sys.stderr)

    if not resolved:
        print("错误：没有解析到任何显卡条目。", file=sys.stderr)
        return 2

    # 2) 逐个显卡抓取统计
    rows = []
    total = len(resolved)
    for idx, g in enumerate(resolved, 1):
        print(f"[{idx}/{total}] 获取 {g['label']} ...", file=sys.stderr)
        try:
            stats = fetch_gpu_stats(test["code"], g["id"], primary, ref, args.pause)
        except Exception as exc:  # noqa: BLE001
            failures.append({"id": g["id"], "label": g["label"], "error": f"请求异常：{exc}"})
            continue
        if stats.get("error"):
            failures.append({"id": g["id"], "label": g["label"], "error": stats["error"]})
            continue
        rows.append({
            "id": g["id"],
            "label": g["label"],
            "vendor": vendor_of(g["label"]),
            "count": stats["count"],
            "metrics": stats["metrics"],
        })

    if not rows:
        print("错误：所有显卡都没有获取到数据。", file=sys.stderr)
        for f in failures:
            print(f"  - {f['label']}（{f['id']}）：{f['error']}", file=sys.stderr)
        return 1

    rows.sort(key=lambda r: r["metrics"][primary]["avg"], reverse=True)

    now = datetime.now().astimezone()
    stamp = now.strftime("%Y-%m-%d %H:%M")
    ctx = {
        "test": test, "rows": rows, "primary": primary, "ref": ref,
        "failures": failures, "match_log": match_log, "stamp": stamp, "tz": tz_text(now),
    }

    md = build_markdown(ctx)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", test["name"].lower().replace("3dmark", "").strip()).strip("-") or compact(test["code"])
    base = args.name or f"3dmark_{slug}_avg_{now.strftime('%Y%m%d-%H%M')}"
    base = os.path.splitext(base)[0]
    md_path = os.path.join(out_dir, base + ".md")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(md)

    html_path = None
    if not args.no_html:
        html_path = os.path.join(out_dir, base + ".html")
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(build_html(ctx))

    print(md)
    print()
    print(f"Markdown: {md_path}")
    if html_path:
        print(f"HTML:     {html_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())