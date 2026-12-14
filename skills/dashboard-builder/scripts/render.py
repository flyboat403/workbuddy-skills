#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render.py — dashboard-builder 渲染层 v3.0

读 TSV 状态文件，输出单文件 HTML（零外链、可离线）。
设计规则整合自 dashboard-design (MIT, Otabek Abdiraimov)：
  Quiet / Wordless / Honest / Calm，详见 assets/design.css 顶部注释。

用法：
    python scripts/render.py                      # 默认读 ~/.dashboard-builder/dashboard.state
    python scripts/render.py -o 看板.html
    python scripts/render.py --state <file> --css <file> -o <out>

对上游的两处增强（不破坏兼容）：
  1. line / area 支持 "标签:值" 形式，x 轴显示类目名（上游 agg 会把标签剥掉，此处补回）
  2. metric 支持第 5 参数「基线」，显示在数字右侧的小字
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent

# 系列配色（与 design.css 的 --dd-s1..6 对应）
SERIES = ["var(--dd-s1)", "var(--dd-s2)", "var(--dd-s3)",
          "var(--dd-s4)", "var(--dd-s5)", "var(--dd-s6)"]


# ---------------------------------------------------------------- 工具
def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def is_num(s) -> bool:
    try:
        float(str(s).strip())
        return True
    except (TypeError, ValueError):
        return False


def fnum(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _trim(x: float, nd: int) -> str:
    s = f"{x:.{nd}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s or "0"


def exact(v) -> str:
    """精确值（tooltip 用）：千分位 + 最多两位小数。"""
    n = fnum(v)
    if n == int(n):
        return f"{int(n):,}"
    return f"{n:,.2f}".rstrip("0").rstrip(".")


def compact(v, digits: int = 1) -> str:
    """紧凑值（卡片上用）：1,250,000 -> 125万；12,500 -> 1.25万；2,130 -> 2,130。

    中文习惯优先用万/亿，不用 k/M。尾随 0 一律去掉，避免「125.00万」这种啰嗦写法。
    """
    n = fnum(v)
    a = abs(n)
    sign = "-" if n < 0 else ""
    if a >= 1e12:
        return f"{sign}{_trim(a / 1e12, 2)}万亿"
    if a >= 1e8:
        return f"{sign}{_trim(a / 1e8, 2)}亿"
    if a >= 1e4:
        return f"{sign}{_trim(a / 1e4, 2)}万"
    if a >= 1000:
        return f"{sign}{a:,.0f}"
    if a == int(a):
        return f"{sign}{int(a):,}"
    return f"{sign}{_trim(a, digits)}"


def fmt_metric_value(text: str) -> str:
    """KPI 数字：用户已写单位（¥ / % / ms / ×）就原样；纯数字则按量级压缩。"""
    s = str(text).strip()
    if not s:
        return "—"
    # 带任何非数字字符（货币符号、%、单位）→ 原样，尊重用户写法
    stripped = s.replace(",", "").replace(" ", "")
    try:
        float(stripped)
    except ValueError:
        return s
    return compact(float(stripped), 2)


def axis_lbl(v) -> str:
    """坐标轴刻度：圆整、紧凑。"""
    n = fnum(v)
    a = abs(n)
    if a >= 1e8:
        return f"{_trim(n / 1e8, 1)}亿"
    if a >= 1e4:
        return f"{_trim(n / 1e4, 1)}万"
    if a >= 1000:
        return f"{n:,.0f}"
    if a == int(a):
        return str(int(a))
    return f"{a:.1f}" if a < 10 else f"{a:.0f}"


def pct(v) -> str:
    return f"{fnum(v):.1f}%"


# ---------------------------------------------------------------- 状态解析
class Board:
    def __init__(self, state_path: Path):
        self.meta: dict[str, str] = {}
        self.metrics: list[dict] = []
        self.widgets: list[dict] = []
        self._parse(state_path)

    def _parse(self, p: Path):
        if not p.exists():
            return
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            f = line.split("\t")
            f += [""] * (5 - len(f))
            kind, a, b, c, d = f[0], f[1], f[2], f[3], f[4]
            if kind == "meta":
                self.meta[a] = b
            elif kind == "metric":
                self.metrics.append({"name": a, "value": b, "change": c,
                                     "dir": d or "stable", "base": f[5] if len(f) > 5 else ""})
            elif kind == "widget":
                self.widgets.append({"type": a, "title": b, "data": c, "extra": d})

    @property
    def title(self) -> str:
        return self.meta.get("title") or "数据看板"

    @property
    def desc(self) -> str:
        return self.meta.get("desc", "")

    @property
    def theme(self) -> str:
        t = (self.meta.get("theme") or "light").strip()
        return t if t in ("light", "dark", "corporate") else "light"

    @property
    def layout(self) -> str:
        lay = (self.meta.get("layout") or "").strip()
        if lay in LAYOUTS:
            return lay
        # 兼容 "3x20" 旧格式
        m = re.match(r"(\d+)x(\d+)", lay)
        if m:
            return f"cols-{m.group(1)}"
        return "classic-strip"

    @property
    def cols(self) -> int:
        n = LAYOUTS.get(self.layout, {}).get("cols", 3)
        m = re.match(r"cols-(\d+)", self.layout)
        return int(m.group(1)) if m else n

    @property
    def gap(self) -> int:
        lay = (self.meta.get("layout") or "")
        m = re.match(r"\d+x(\d+)", lay)
        return int(m.group(1)) if m else 16


# 8 种命名布局（dashboard-design 的 layouts）
LAYOUTS = {
    "classic-strip":    {"cols": 3, "desc": "KPI 条 + 主图 + 明细，最通用"},
    "control-center":   {"cols": 4, "desc": "密集控制台，一屏看全"},
    "status-board":     {"cols": 2, "desc": "监控：状态优先，事件在前"},
    "monitor-grid":     {"cols": 4, "desc": "等大面板阵列，异常格显眼"},
    "leaderboard":      {"cols": 3, "desc": "排行驱动，榜单为主视图"},
    "wall":             {"cols": 5, "desc": "大屏墙面，卡片小而多"},
    "list-detail":      {"cols": 3, "desc": "清单 + 详情，适合逐行阅读"},
    "map-hero":         {"cols": 3, "desc": "一张主图占满上半，细节在下"},
}
LAYOUT_ALIASES = {
    "classic": "classic-strip", "strip": "classic-strip",
    "control": "control-center", "console": "control-center",
    "status": "status-board", "monitor": "monitor-grid",
    "rank": "leaderboard", "ranking": "leaderboard",
    "detail": "list-detail", "list": "list-detail",
}


# ---------------------------------------------------------------- 数据解析
def parse_pairs(data: str) -> list[tuple[str, float]]:
    """标签:值,标签:值 → [(label, value)]；纯数值时标签为序号。"""
    out = []
    for i, part in enumerate(p for p in data.split(",") if p.strip()):
        part = part.strip()
        if ":" in part:
            lb, _, vl = part.rpartition(":")
            if is_num(vl):
                out.append((lb.strip() or str(i + 1), fnum(vl)))
            continue
        if is_num(part):
            out.append((str(i + 1), fnum(part)))
    return out


def parse_series(data: str) -> list[tuple[str, list[float]]]:
    """类目:值1:值2,… → [(类目, [v1, v2, …])]"""
    out = []
    for part in (p.strip() for p in data.split(",") if p.strip()):
        seg = part.split(":")
        if len(seg) < 2:
            continue
        lb = seg[0].strip()
        vals = [fnum(x) for x in seg[1:] if is_num(x)]
        if vals:
            out.append((lb, vals))
    return out


def parse_heat(data: str) -> tuple[list[str], list[str], dict]:
    """行:列:值,行:列:值 → (rows, cols, {(r,c): v})"""
    rows, cols, cell = [], [], {}
    for part in (p.strip() for p in data.split(",") if p.strip()):
        seg = part.split(":")
        if len(seg) < 3:
            continue
        r, c, v = seg[0].strip(), seg[1].strip(), seg[2].strip()
        if not is_num(v):
            continue
        if r not in rows:
            rows.append(r)
        if c not in cols:
            cols.append(c)
        cell[(r, c)] = fnum(v)
    return rows, cols, cell


def parse_table(data: str):
    """表头:表头|行:行 → (headers, rows, sep)

    列分隔符默认单冒号；**若表头里出现 `::`，整表改用 `::` 分列**——
    这样单元格内可以有 `09:12` 这类自带冒号的内容。
    """
    segs = [s for s in data.split("|") if s.strip()]
    if not segs:
        return [], [], ":"
    sep = "::" if "::" in segs[0] else ":"
    rows = [[c.strip() for c in s.split(sep)] for s in segs]
    return rows[0], rows[1:], sep


# ---------------------------------------------------------------- 组件渲染
def card(title: str, unit: str, body: str, act: str = "", span: str = "") -> str:
    cls = f"card {span}".strip()
    hd = f'<div class="card-hd"><div><div class="card-t">{esc(title)}</div>'
    if unit:
        hd += f'<div class="card-u">{esc(unit)}</div>'
    hd += "</div>"
    if act:
        hd += act
    hd += "</div>"
    return f'<section class="{cls}">{hd}<div class="card-body">{body}</div></section>'


def r_metric(m: dict) -> str:
    d = (m["dir"] or "stable").lower()
    if d not in ("up", "down", "stable"):
        d = "stable"
    arrow = {"up": "↑", "down": "↓"}.get(d, "→")
    change = ""
    if m["change"]:
        base = ""
        if m.get("base"):
            base = '<span class="metric-base">' + esc(m["base"]) + "</span>"
        change = ('<div class="metric-change ' + d + '">' + arrow + " "
                  + esc(m["change"]) + base + "</div>")
    return ('<section class="card metric">'
            '<div class="metric-label">' + esc(m["name"]) + "</div>"
            '<div class="metric-value num">' + esc(fmt_metric_value(m["value"])) + "</div>"
            + change + "</section>")


def r_number(title: str, data: str, extra: str) -> str:
    """大数字卡。data 是数值文本；extra 可为变化说明（上游约定：第 4 参数为变化值）。"""
    sub = ""
    e = (extra or "").strip()
    if e:
        d = e.lower()
        cls = "neutral"
        arrow = ""
        if d in ("up", "down", "stable"):
            cls = d
            arrow = {"up": "↑ ", "down": "↓ ", "stable": ""}[d]
            e = ""
        if e:
            sub = f'<div class="metric-change {cls}">{arrow}{esc(e)}</div>'
    return card(title, "", f'<div class="metric">'
                           f'<div class="metric-value num">{esc(data.strip())}</div>{sub}</div>')


def r_bar(title: str, data: str, extra: str, unit: str = "") -> str:
    pairs = parse_pairs(data)
    if not pairs:
        return card(title, unit, empty_body())
    mx = max((v for _, v in pairs), default=0)
    mx = mx if mx > 0 else 1
    rowspan = ' style="--dd-lbw:104px"' if any(len(lb) > 6 for lb, _ in pairs) else ""
    body = f'<div class="rows"{rowspan}>'
    for i, (lb, v) in enumerate(pairs):
        w = max(1.5, abs(v) / mx * 100)
        tip = f'{lb}：{exact(v)}'
        body += (f'<div class="row-it" data-ord="{i}" data-v="{v}" data-tip="{esc(tip)}">'
                 f'<span class="lb">{esc(lb)}</span>'
                 f'<span class="tr"><span class="fl" style="width:{w:.2f}%"></span></span>'
                 f'<span class="vl num">{compact(v)}</span></div>')
    body += "</div>"
    act = ('<button class="card-act" data-sort="rows" type="button">排序</button>'
           if len(pairs) >= 4 else "")
    return card(title, unit or f"条形 · 长度相对最大值", body, act)


def nice_ticks(lo: float, hi: float, n: int = 4):
    """圆整刻度（dashboard-design 要求：坐标轴用 0 / 1k / 2k 这类值，不出现 2103 这种）。
    返回 (刻度列表, 扩展后的 lo, hi)。"""
    if hi <= lo:
        hi = lo + 1
    span = hi - lo
    raw = span / max(1, n - 1)
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    step = mag
    for m in (1, 2, 2.5, 5, 10):
        if raw <= mag * m:
            step = mag * m
            break
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 1e-6:
        ticks.append(v)
        v += step
    # 保证 hi 被覆盖
    if ticks and ticks[-1] < hi:
        ticks.append(ticks[-1] + step)
    return ticks, ticks[0], ticks[-1]


def svg_line(points: list[tuple[str, float]], area: bool = False,
             w: int = 620, h: int = 176) -> str:
    """折线/面积：带 x 轴类目、圆整 y 轴刻度、网格。"""
    if len(points) < 2:
        return empty_body("至少需要 2 个数据点")
    vals = [v for _, v in points]
    lo, hi = min(vals), max(vals)
    if hi == lo:
        hi, lo = hi + 1, lo - 1
    ticks, lo, hi = nice_ticks(lo, hi, 4)

    pl, pr, pt, pb = 52, 14, 14, 26
    iw, ih = w - pl - pr, h - pt - pb

    def X(i): return pl + (iw * i / (len(points) - 1))
    def Y(v): return pt + ih - (v - lo) / (hi - lo) * ih

    s = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="趋势图">']
    # 网格 + y 刻度（圆整值）
    for v in ticks:
        y = Y(v)
        s.append(f'<line class="grid" x1="{pl}" y1="{y:.1f}" x2="{w - pr}" y2="{y:.1f}"/>')
        s.append(f'<text class="axis-lbl" x="{pl - 8}" y="{y + 3.5:.1f}" text-anchor="end">'
                 f'{axis_lbl(v)}</text>')
    # 面积
    if area:
        d = f"M {X(0):.1f} {Y(points[0][1]):.1f} "
        for i in range(1, len(points)):
            d += f"L {X(i):.1f} {Y(points[i][1]):.1f} "
        d += f"L {X(len(points) - 1):.1f} {Y(lo):.1f} L {X(0):.1f} {Y(lo):.1f} Z"
        s.append(f'<path class="ar" d="{d}"/>')
    # 线
    d = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(points))
    s.append(f'<polyline class="ln" points="{d}"/>')
    # 点 + tooltip
    for i, (lb, v) in enumerate(points):
        s.append(f'<circle class="dot" cx="{X(i):.1f}" cy="{Y(v):.1f}" r="3.6" '
                 f'data-tip="{esc(f"{lb}：{exact(v)}")}"/>')
    # x 轴类目：点多时抽稀
    step = 1 if len(points) <= 8 else math.ceil(len(points) / 8)
    for i, (lb, _) in enumerate(points):
        if i % step and i != len(points) - 1:
            continue
        # 若标签是纯序号则省略，避免噪声
        if lb.isdigit():
            continue
        anchor = "middle"
        if i == 0:
            anchor = "start"
        elif i == len(points) - 1:
            anchor = "end"
        s.append(f'<text class="xlab" x="{X(i):.1f}" y="{h - 8}" text-anchor="{anchor}">'
                 f'{esc(lb[:8])}</text>')
    s.append("</svg>")
    return "".join(s)


def r_line(title: str, data: str, extra: str, area: bool = False) -> str:
    pts = parse_pairs(data)
    if not pts:
        return card(title, "", empty_body())
    body = f'<div class="chart">{svg_line(pts, area=area)}</div>'
    unit = "面积图" if area else "折线图"
    if any(not lb.isdigit() for lb, _ in pts):
        unit += " · 悬停看数值"
    return card(title, unit, body)


def r_pie(title: str, data: str, extra: str) -> str:
    pairs = [(lb, v) for lb, v in parse_pairs(data) if v >= 0]
    total = sum(v for _, v in pairs)
    if not pairs or total <= 0:
        return card(title, "", empty_body("需要非负数值"))
    if len(pairs) == 1:
        return card(title, "单一构成，饼图无信息量", empty_body("只有一个分量时建议用 number 或 progress"))
    acc, stops = 0.0, []
    for i, (_, v) in enumerate(pairs):
        a, b = acc / total * 360, (acc + v) / total * 360
        # 显式停止点写法（兼容性最好）：c 0deg, c a deg, c b deg
        stops.append(f"{SERIES[i % 6]} {a:.2f}deg")
        stops.append(f"{SERIES[i % 6]} {b:.2f}deg")
        acc += v
    lg = ""
    for i, (lb, v) in enumerate(pairs):
        lg += (f'<div class="lg" data-i="{i}">'
               f'<span class="dot2" style="background:{SERIES[i % 6]}"></span>'
               f'<span class="lgl">{esc(lb)}</span>'
               f'<span class="lgv num">{compact(v)}'
               f'<span style="color:var(--dd-faint)"> · {v / total * 100:.0f}%</span></span></div>')
    body = (f'<div class="piewrap">'
            f'<div class="pie" style="background:conic-gradient({", ".join(stops)})">'
            f'<div class="hole"><b class="num">{compact(total)}</b><span>合计</span></div></div>'
            f'<div class="legend">{lg}</div></div>')
    return card(title, "环形图 · 点图例可筛选", body)


def r_progress(title: str, data: str, extra: str) -> str:
    v = max(0.0, min(100.0, fnum(data)))
    # 只有明显落后（<50%）才算"需要人注意"，100% 标达标，其余中性
    cls = "ok" if v >= 100 else ("warn" if v < 50 else "")
    body = (f'<div class="pg-h"><b class="num">{v:.1f}%</b>'
            f'<span style="color:var(--dd-mut);font-size:11px">{extra or "完成度"}</span></div>'
            f'<div class="pg-track"><div class="pg-fill {cls}" style="width:{v:.1f}%"></div></div>')
    return card(title, "", body)


def r_table(title: str, data: str, extra: str) -> str:
    hdrs, rows, sep = parse_table(data)
    if not hdrs:
        return card(title, "", empty_body())
    ncol = len(hdrs)
    ragged = any(len(r) != ncol for r in rows)
    # 某列全为数字则右对齐
    numeric = []
    for ci in range(ncol):
        vals = [r[ci] for r in rows if ci < len(r) and r[ci] != ""]
        numeric.append(bool(vals) and all(is_num(v.replace(",", "").replace("%", "")) for v in vals))
    th = "".join(
        f'<th class="sortable{" n" if numeric[i] else ""}" data-ci="{i}">{esc(h)}</th>'
        for i, h in enumerate(hdrs))
    tb = ""
    for r in rows:
        tds = ""
        for ci in range(ncol):
            v = r[ci] if ci < len(r) else ""
            cls = "n" if numeric[ci] else ""
            tds += f'<td class="{cls}">{esc(v)}</td>'
        tb += f"<tr>{tds}</tr>"
    unit = f"共 {len(rows)} 行"
    if ragged and sep == ":":
        unit += " · ⚠ 列数不齐，单元格里有冒号时请改用 :: 分列"
    body = (f'<div class="tfilter"><input type="search" placeholder="筛选…" '
            f'data-filter="1" aria-label="筛选表格"></div>'
            f'<div class="tbl-wrap"><table><thead><tr>{th}</tr></thead>'
            f'<tbody>{tb}</tbody></table></div>')
    return card(title, unit, body)


def r_scatter(title: str, data: str, extra: str) -> str:
    pts = []
    for part in (p.strip() for p in data.split(",") if p.strip()):
        seg = part.split(":")
        if len(seg) >= 2 and is_num(seg[0]) and is_num(seg[1]):
            pts.append((fnum(seg[0]), fnum(seg[1])))
    if len(pts) < 2:
        return card(title, "", empty_body("至少 2 个点，格式 x:y"))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    w, h, pl, pr, pt, pb = 620, 200, 52, 12, 12, 28
    iw, ih = w - pl - pr, h - pt - pb
    yticks, y0, y1 = nice_ticks(min(ys), max(ys), 4)
    xticks, x0, x1 = nice_ticks(min(xs), max(xs), 4)
    if x1 == x0: x1 = x0 + 1
    if y1 == y0: y1 = y0 + 1
    def X(v): return pl + (v - x0) / (x1 - x0) * iw
    def Y(v): return pt + ih - (v - y0) / (y1 - y0) * ih
    s = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="散点图">']
    for v in yticks:
        s.append(f'<line class="grid" x1="{pl}" y1="{Y(v):.1f}" x2="{w - pr}" y2="{Y(v):.1f}"/>')
        s.append(f'<text class="axis-lbl" x="{pl - 8}" y="{Y(v) + 3.5:.1f}" text-anchor="end">{axis_lbl(v)}</text>')
    for v in xticks:
        s.append(f'<text class="xlab" x="{X(v):.1f}" y="{h - 10}" text-anchor="middle">{axis_lbl(v)}</text>')
    for x, y in pts:
        _tip = "x " + compact(x) + " · y " + compact(y)
        s.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="4.2" fill="var(--dd-accent)" '
                 f'fill-opacity=".55" stroke="var(--dd-accent)" stroke-width="1" '
                 f'data-tip="{esc(_tip)}"/>')
    s.append("</svg>")
    return card(title, f"散点图 · {len(pts)} 点", f'<div class="chart">{"".join(s)}</div>')


def r_grouped(title: str, data: str, extra: str, stacked: bool = False) -> str:
    rows = parse_series(data)
    if not rows:
        return card(title, "", empty_body())
    names = [s.strip() for s in (extra or "").split(",") if s.strip()]
    nser = max(len(v) for _, v in rows)
    while len(names) < nser:
        names.append(f"系列{len(names) + 1}")
    lg = "".join(
        f'<span class="mlg" data-si="{i}"><i style="background:{SERIES[i % 6]}"></i>{esc(names[i])}</span>'
        for i in range(nser))
    mx = max((sum(v) if stacked else max(v)) for _, v in rows) or 1
    body = f'<div class="mlegend">{lg}</div><div class="rows" style="--dd-lbw:88px">'
    for lb, vals in rows:
        tip = " · ".join(f"{names[i]} {exact(v)}" for i, v in enumerate(vals))
        if stacked:
            seg = "".join(
                f'<span class="fl" style="width:{v / mx * 100:.2f}%;background:{SERIES[i % 6]}"></span>'
                for i, v in enumerate(vals))
            bar = f'<span class="tr stk">{seg}</span>'
        else:
            slots = ""
            for i, v in enumerate(vals):
                w = v / mx * 100
                slots += (f'<span class="slot"><span class="fl" '
                          f'style="width:{w:.2f}%;background:{SERIES[i % 6]}"></span></span>')
            bar = f'<span class="tr grp">{slots}</span>'
        body += (f'<div class="row-it" data-tip="{esc(lb + "：" + tip)}">'
                 f'<span class="lb">{esc(lb)}</span>{bar}'
                 f'<span class="vl num">{compact(sum(vals) if stacked else max(vals))}</span></div>')
    body += "</div>"
    return card(title, "堆叠柱状（占比）" if stacked else "分组柱状（系列对比）", body)


def r_histogram(title: str, data: str, extra: str) -> str:
    vals = [fnum(x) for x in data.split(",") if is_num(x)]
    if len(vals) < 2:
        return card(title, "", empty_body("需要至少 2 个原始数值"))
    try:
        nb = max(3, min(20, int(extra))) if extra else 8
    except ValueError:
        nb = 8
    lo, hi = min(vals), max(vals)
    if hi == lo:
        hi = lo + 1
    bins = [0] * nb
    step = (hi - lo) / nb
    for v in vals:
        i = min(nb - 1, int((v - lo) / step))
        bins[i] += 1
    mx = max(bins) or 1
    yticks, _, ymax = nice_ticks(0, mx, 4)
    ymax = max(ymax, 1)
    # 竖柱
    w, h, pl, pr, pt, pb = 620, 186, 52, 12, 12, 26
    bw = (w - pl - pr) / nb
    s = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="直方图">']
    for v in yticks:
        y = pt + (h - pt - pb) * (1 - v / ymax)
        s.append(f'<line class="grid" x1="{pl}" y1="{y:.1f}" x2="{w - pr}" y2="{y:.1f}"/>')
        s.append(f'<text class="axis-lbl" x="{pl - 8}" y="{y + 3.5:.1f}" text-anchor="end">{int(v)}</text>')
    for i, c in enumerate(bins):
        bh = (h - pt - pb) * c / ymax
        x = pl + i * bw + 1.5
        y = pt + (h - pt - pb) - bh
        s.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw - 3:.1f}" height="{bh:.1f}" '
                 f'rx="2" fill="var(--dd-accent)" fill-opacity=".78" '
                 f'data-tip="{esc(f"{lo + i * step:.1f}–{lo + (i + 1) * step:.1f}：{c} 个")}"/>')
    # x 轴：端点 + 中间主刻度（避免只有两个端点读不出量级）
    xticks, _, _ = nice_ticks(lo, hi, 5)
    for v in xticks:
        if v < lo or v > hi:
            continue
        x = pl + (v - lo) / (hi - lo) * (w - pl - pr)
        anchor = "middle"
        if v == lo: anchor = "start"
        elif v >= xticks[-1]: anchor = "end"
        s.append(f'<text class="xlab" x="{x:.1f}" y="{h - 8}" text-anchor="{anchor}">{axis_lbl(v)}</text>')
    s.append("</svg>")
    return card(title, f"直方图 · {nb} 个分箱 · n={len(vals)}", f'<div class="chart">{"".join(s)}</div>')


def r_radar(title: str, data: str, extra: str) -> str:
    rows = parse_series(data)
    if len(rows) < 3:
        return card(title, "", empty_body("雷达图至少需要 3 个维度"))
    names = [s.strip() for s in (extra or "").split(",") if s.strip()]
    nser = max(len(v) for _, v in rows)
    while len(names) < nser:
        names.append(f"系列{len(names) + 1}")
    n = len(rows)
    w = h = 194
    cx, cy, r = w / 2, h / 2 + 3, 63
    mx = max((max(v) for _, v in rows), default=1) or 1
    s = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="雷达图">']
    # 网格环
    for ring in (0.33, 0.66, 1.0):
        pts = []
        for i in range(n):
            a = -math.pi / 2 + 2 * math.pi * i / n
            pts.append(f"{cx + r * ring * math.cos(a):.1f},{cy + r * ring * math.sin(a):.1f}")
        s.append(f'<polygon points="{" ".join(pts)}" fill="none" stroke="var(--dd-brd2)" stroke-width="1"/>')
    # 轴 + 标签
    for i, (lb, _) in enumerate(rows):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        s.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="var(--dd-brd2)" stroke-width="1"/>')
        tx, ty = cx + (r + 16) * math.cos(a), cy + (r + 16) * math.sin(a)
        anchor = "middle"
        if math.cos(a) > .3: anchor = "start"
        elif math.cos(a) < -.3: anchor = "end"
        s.append(f'<text class="xlab" x="{tx:.1f}" y="{ty + 3:.1f}" text-anchor="{anchor}">{esc(lb[:7])}</text>')
    # 数据多边形
    for si in range(nser):
        pts = []
        for i, (_, vals) in enumerate(rows):
            v = vals[si] if si < len(vals) else 0
            a = -math.pi / 2 + 2 * math.pi * i / n
            rr = r * (v / mx)
            pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * math.sin(a):.1f}")
        col = SERIES[si % 6]
        s.append(f'<polygon points="{" ".join(pts)}" fill="{col}" fill-opacity=".14" '
                 f'stroke="{col}" stroke-width="1.8"/>')
        for i, (_, vals) in enumerate(rows):
            v = vals[si] if si < len(vals) else 0
            a = -math.pi / 2 + 2 * math.pi * i / n
            rr = r * (v / mx)
            s.append(f'<circle cx="{cx + rr * math.cos(a):.1f}" cy="{cy + rr * math.sin(a):.1f}" '
                     f'r="2.6" fill="{col}"/>')
    s.append("</svg>")
    lg = "".join(
        f'<span class="mlg"><i style="background:{SERIES[i % 6]}"></i>{esc(names[i])}</span>'
        for i in range(nser))
    body = f'<div class="mlegend" style="justify-content:center">{lg}</div><div class="chart">{"".join(s)}</div>'
    return card(title, f"雷达图 · {n} 个维度", body)


def r_heatmap(title: str, data: str, extra: str) -> str:
    rows, cols, cell = parse_heat(data)
    if not rows or not cols:
        return card(title, "", empty_body("格式：行:列:值"))
    vals = list(cell.values())
    lo, hi = min(vals), max(vals)
    diverge = (extra or "").strip().lower() == "div"
    body = f'<div class="hm" style="grid-template-columns:auto repeat({len(cols)},1fr)">'
    body += '<span></span>' + "".join(f'<span class="hmh">{esc(c[:6])}</span>' for c in cols)
    for r in rows:
        body += f'<span class="hmr">{esc(r)}</span>'
        for c in cols:
            v = cell.get((r, c))
            if v is None:
                body += '<span class="hmc" style="background:var(--dd-track);color:var(--dd-faint)">—</span>'
                continue
            if diverge:
                amax = max(abs(lo), abs(hi)) or 1
                t = abs(v) / amax
                col = "var(--dd-bad)" if v < 0 else "var(--dd-accent)"
                bg = f"color-mix(in srgb, {col} {12 + t * 52:.0f}%, transparent)"
                ink = "var(--dd-ink)"
            else:
                t = (v - lo) / (hi - lo) if hi > lo else 0.5
                bg = f"color-mix(in srgb, var(--dd-accent) {8 + t * 56:.0f}%, transparent)"
                ink = "var(--dd-ink)"
            body += (f'<span class="hmc num" style="background:{bg};color:{ink}" '
                     f'data-tip="{esc(f"{r} · {c}：{exact(v)}")}">{compact(v)}</span>')
    body += "</div>"
    return card(title, "热力图 · 颜色深浅表示数值高低", body)


def r_gauge(title: str, data: str, extra: str) -> str:
    pairs = parse_pairs(data)
    if not pairs:
        return card(title, "", empty_body("格式：标签:0-100"))

    def cls_of(v: float) -> str:
        return "ok" if v >= 100 else ("warn" if v < 60 else "")

    # 数量多时用紧凑横向行（每行 22px），比一排半圆省一半高度
    if len(pairs) > 3:
        body = '<div class="grows">'
        for lb, v in pairs:
            v = max(0.0, min(100.0, v))
            body += (f'<div class="grow" data-tip="{esc(f"{lb}：{v:.1f}%")}">'
                     f'<span class="glb">{esc(lb)}</span>'
                     f'<span class="gtr"><span class="gfl {cls_of(v)}" style="width:{v:.1f}%"></span></span>'
                     f'<span class="gv num">{v:.1f}%</span></div>')
        body += "</div>"
        return card(title, "0–100 达成率 · 多组用横向条", body)

    items = ""
    for lb, v in pairs:
        v = max(0.0, min(100.0, v))
        # 半圆：从 180°（左端）顺时针扫到目标角。最大跨度 180°，所以 large-arc 恒为 0。
        ang = math.pi * (1 - v / 100)
        x2 = 60 + 48 * math.cos(ang)
        y2 = 70 - 48 * math.sin(ang)
        items += (f'<div class="gauge">'
                  f'<svg viewBox="0 0 120 82" width="96" height="66">'
                  f'<path class="g-track" d="M 12 70 A 48 48 0 0 1 108 70" fill="none" '
                  f'stroke-width="9" stroke-linecap="round"/>'
                  f'<path class="g-fill {cls_of(v)}" d="M 12 70 A 48 48 0 0 1 {x2:.1f} {y2:.1f}" '
                  f'fill="none" stroke-width="9" stroke-linecap="round"/>'
                  f'</svg>'
                  f'<div class="gv num">{v:.1f}%</div>'
                  f'<div class="glb">{esc(lb)}</div></div>')
    return card(title, "0–100 达成率", f'<div class="gauges">{items}</div>')


def r_funnel(title: str, data: str, extra: str) -> str:
    pairs = parse_pairs(data)
    if len(pairs) < 2:
        return card(title, "", empty_body("漏斗至少 2 级：阶段:数值"))
    top = pairs[0][1] or 1
    mx = max(v for _, v in pairs) or 1
    # 找最大流失那一段
    drops = []
    for i in range(1, len(pairs)):
        prev, cur = pairs[i - 1][1], pairs[i][1]
        drops.append((prev - cur) / prev if prev else 0)
    worst = drops.index(max(drops)) if drops else -1
    body = '<div class="funnel">'
    for i, (lb, v) in enumerate(pairs):
        w = v / mx * 100
        is_drop = (i - 1) == worst
        rate = v / top * 100
        body += (f'<div class="fstep" data-tip="{esc(f"{lb}：{exact(v)}（占首级 {rate:.1f}%）")}">'
                 f'<span class="flb">{esc(lb)}</span>'
                 f'<span class="ftrk"><span class="ffil{" drop" if is_drop else ""}" '
                 f'style="width:{w:.1f}%"></span></span>'
                 f'<span class="fvl num">{compact(v)}'
                 f'<span style="color:var(--dd-faint)"> {rate:.0f}%</span></span></div>')
    body += "</div>"
    return card(title, "漏斗 · 暖色为最大流失环节", body)


def empty_body(msg: str = "暂无数据") -> str:
    return f'<div class="empty"><span class="eico">◌</span><span>{esc(msg)}</span></div>'


# ---------------------------------------------------------------- 领域通用组件
def r_sparkline(title: str, data: str, extra: str) -> str:
    """迷你趋势线：无轴、无网格，只表达形状。适合电商/运维/财务的快速趋势。"""
    pts = parse_pairs(data)
    if len(pts) < 2:
        return card(title, "", empty_body("至少 2 个数据点"))
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    if hi == lo:
        hi, lo = hi + 1, lo - 1
    pad = (hi - lo) * 0.20
    lo -= pad
    hi += pad
    w, h = 260, 46
    pl, pr, pt, pb = 2, 2, 6, 12

    def X(i): return pl + (w - pl - pr) * i / (len(pts) - 1)
    def Y(v): return pt + (h - pt - pb) * (1 - (v - lo) / (hi - lo))

    poly = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(pts))
    area = (f"M {X(0):.1f} {Y(vals[0]):.1f} "
            + " ".join(f"L {X(i):.1f} {Y(v):.1f}" for i, v in enumerate(vals[1:], 1))
            + f" L {X(len(vals) - 1):.1f} {h - pb} L {X(0):.1f} {h - pb} Z")
    first, last = vals[0], vals[-1]
    rising = last >= first
    col = "var(--dd-money)" if rising else "var(--dd-bad)"
    chg = f"{(last - first) / abs(first) * 100:+.1f}%" if first else "—"
    s = [f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img" aria-label="迷你趋势">',
         f'<path d="{area}" fill="{col}" fill-opacity=".10"/>',
         f'<polyline points="{poly}" fill="none" stroke="{col}" stroke-width="1.8" '
         f'stroke-linejoin="round" stroke-linecap="round"/>',
         f'<circle cx="{X(len(vals) - 1):.1f}" cy="{Y(last):.1f}" r="2.4" fill="{col}"/>',
         "</svg>"]
    body = (f'<div class="spark">{"" .join(s)}</div>'
            f'<div class="spark-ft"><span class="num">{compact(first)}</span>'
            f'<span class="spark-chg num" style="color:{col}">{chg}</span>'
            f'<span class="num">{compact(last)}</span></div>')
    return card(title, extra or "迷你趋势 · 首尾对比", body)


def r_bullet(title: str, data: str, extra: str) -> str:
    """子弹图：实际值 vs 目标值，带定性区间（差/中/好）。销售目标、SLA、KPI 达成常用。"""
    rows = []
    for part in (p.strip() for p in data.split(",") if p.strip()):
        seg = part.split(":")
        if len(seg) >= 3 and is_num(seg[1]) and is_num(seg[2]):
            rows.append((seg[0].strip(), fnum(seg[1]), fnum(seg[2])))
        elif len(seg) == 2 and is_num(seg[1]):
            rows.append((seg[0].strip(), fnum(seg[1]), 0.0))
    if not rows:
        return card(title, "", empty_body("格式：标签:实际:目标，标签:实际:目标"))
    if extra and is_num(extra):
        top = fnum(extra)
    else:
        top = max(max(a, t) for _, a, t in rows) * 1.12 or 1
    body = '<div class="brows">'
    for lb, actual, target in rows:
        aw = max(0.0, min(100.0, actual / top * 100))
        tw = max(0.0, min(100.0, target / top * 100))
        hit = actual >= target > 0
        cls = "ok" if hit else ("warn" if target > 0 and actual < target * 0.85 else "")
        tip = f"{lb}：实际 {exact(actual)} / 目标 {exact(target)}"
        if target > 0:
            tip += f"（达成 {actual / target * 100:.1f}%）"
        body += (f'<div class="brow" data-tip="{esc(tip)}">'
                 f'<span class="blb">{esc(lb)}</span>'
                 f'<span class="btr">'
                 f'<span class="bfill {cls}" style="width:{aw:.1f}%"></span>'
                 + (f'<span class="btick" style="left:{tw:.1f}%"></span>' if target > 0 else "")
                 + '</span>'
                 f'<span class="bvl num">{compact(actual)}'
                 f'<span class="btgt"> / {compact(target)}</span></span></div>')
    body += "</div>"
    return card(title, "实际 vs 目标 · 竖线为目标位", body)


def r_uptime(title: str, data: str, extra: str) -> str:
    """可用性条带：每行一个服务/设备，小方块表示每天（或每小时）状态。运维/设备/巡检常用。

    数据格式：
      服务名:0011010      → 0 正常 / 1 降级 / 2 故障（逐时段）
      服务名:99.95        → 只给百分比，自动铺满可用格
    注意：像 0011000110 这样的串**全是数字**，必须先按「状态序列」判断，
    否则会被误认成百分比 11000110%。
    """
    rows = []
    for part in (p.strip() for p in data.split(";") if p.strip()):
        if ":" not in part:
            continue
        name, _, seq = part.rpartition(":")
        name, seq = name.strip(), seq.strip()
        if not seq:
            continue
        states_only = set(seq) <= set("012")
        # 状态序列：全由 0/1/2 组成，且长度 ≥ 5（避免把 100、12 这类数值当序列）
        if states_only and len(seq) >= 5:
            states = list(seq)
            ok = sum(1 for c in states if c == "0")
            pct = ok / len(states) * 100
            rows.append((name, states, pct))
        elif is_num(seq) and 0 <= fnum(seq) <= 100:
            pct = fnum(seq)
            n = 40
            bad = round(n * (100 - pct) / 100)
            states = ["0"] * (n - bad) + ["2"] * bad
            rows.append((name, states, pct))
        else:
            # 兼容逗号分隔：0011,0011,0022
            states = [c for c in seq if c in "012"]
            if len(states) >= 2:
                ok = sum(1 for c in states if c == "0")
                rows.append((name, states, ok / len(states) * 100))
    if not rows:
        return card(title, "", empty_body("格式：服务名:0011010;服务名2:99.95（0 正常 / 1 降级 / 2 故障）"))
    body = '<div class="urows">'
    for name, states, pct in rows:
        bars = "".join(f'<i class="u-{c}"></i>' for c in states)
        cls = "ok" if pct >= 99.5 else ("warn" if pct >= 98 else "bad")
        tip = f"{name}：可用 {pct:.2f}%（{len(states)} 个时段）"
        body += (f'<div class="urow" data-tip="{esc(tip)}">'
                 f'<span class="ulb">{esc(name)}</span>'
                 f'<span class="ubars">{bars}</span>'
                 f'<span class="uvl num {cls}">{pct:.2f}%</span></div>')
    body += "</div>"
    return card(title, "可用性 · 绿=正常 / 黄=降级 / 红=故障", body)


def r_waterfall(title: str, data: str, extra: str) -> str:
    """瀑布：把总量变化拆成「谁贡献了多少」。

    最后一项标签含 合计/总计/期末/余额 → 当作总计（从 0 起画）；
    否则自动追加一行合计。
    """
    items = parse_pairs(data)
    if len(items) < 2:
        return card(title, "", empty_body("至少 2 项：起点:值,增减:±值,..."))
    TOTAL_WORDS = ("合计", "总计", "期末", "余额", "期末数", "total", "sum")
    last_lb = items[-1][0].strip().lower()
    total_last = any(w in last_lb for w in TOTAL_WORDS) or \
        (extra or "").strip().lower() in ("total", "1", "sum")
    # extra=total 但最后一项不是合计字样 → 视为「自动追加合计」
    if (extra or "").strip().lower() in ("total", "1", "sum") and not any(
            w in last_lb for w in TOTAL_WORDS):
        total_last = False

    runs = []
    cur = 0.0
    for i, (lb, v) in enumerate(items):
        if total_last and i == len(items) - 1:
            runs.append((lb, 0.0, v, v, True))
            continue
        start = cur
        cur += v
        runs.append((lb, start, cur, v, False))
    if not total_last:
        runs.append(("合计", 0.0, cur, cur, True))
    lo = min(min(r[1], r[2]) for r in runs)
    hi = max(max(r[1], r[2]) for r in runs)
    if hi == lo:
        hi = lo + 1
    span = hi - lo
    pad = span * 0.06
    lo -= pad
    hi += pad
    span = hi - lo
    body = '<div class="wrows">'
    for idx, (lb, a, b, v, is_total) in enumerate(runs):
        left = (min(a, b) - lo) / span * 100
        width = abs(b - a) / span * 100
        if is_total:
            cls = "total"
        elif v >= 0:
            cls = "pos"
        else:
            cls = "neg"
        # 第一项是起点：不加正号
        sign = "+" if (v > 0 and not is_total and idx > 0) else ""
        tip = f"{lb}：{sign}{exact(v)}"
        body += (f'<div class="wrow" data-tip="{esc(tip)}">'
                 f'<span class="wlb">{esc(lb)}</span>'
                 f'<span class="wtr">'
                 f'<span class="wbar {cls}" style="left:{left:.2f}%;width:{max(width, 0.6):.2f}%"></span>'
                 f'</span>'
                 f'<span class="wvl num {cls}">{sign}{compact(v)}</span></div>')
    body += "</div>"
    unit = "瀑布分解 · 末项为总计" if total_last else "瀑布分解 · 正为增、暖色为减"
    return card(title, unit, body)


RENDERERS = {
    "bar": lambda w: r_bar(w["title"], w["data"], w["extra"]),
    "line": lambda w: r_line(w["title"], w["data"], w["extra"]),
    "area": lambda w: r_line(w["title"], w["data"], w["extra"], area=True),
    "pie": lambda w: r_pie(w["title"], w["data"], w["extra"]),
    "number": lambda w: r_number(w["title"], w["data"], w["extra"]),
    "progress": lambda w: r_progress(w["title"], w["data"], w["extra"]),
    "table": lambda w: r_table(w["title"], w["data"], w["extra"]),
    "scatter": lambda w: r_scatter(w["title"], w["data"], w["extra"]),
    "grouped": lambda w: r_grouped(w["title"], w["data"], w["extra"]),
    "stacked": lambda w: r_grouped(w["title"], w["data"], w["extra"], stacked=True),
    "histogram": lambda w: r_histogram(w["title"], w["data"], w["extra"]),
    "radar": lambda w: r_radar(w["title"], w["data"], w["extra"]),
    "heatmap": lambda w: r_heatmap(w["title"], w["data"], w["extra"]),
    "gauge": lambda w: r_gauge(w["title"], w["data"], w["extra"]),
    "funnel": lambda w: r_funnel(w["title"], w["data"], w["extra"]),
    # 领域通用组件（电商 / SaaS / 运维 / 财务 / 销售）
    "sparkline": lambda w: r_sparkline(w["title"], w["data"], w["extra"]),
    "bullet": lambda w: r_bullet(w["title"], w["data"], w["extra"]),
    "uptime": lambda w: r_uptime(w["title"], w["data"], w["extra"]),
    "waterfall": lambda w: r_waterfall(w["title"], w["data"], w["extra"]),
}


# ---------------------------------------------------------------- 交互脚本
JS = r"""
(function () {
  var tip = document.createElement('div');
  tip.className = 'tip';
  document.body.appendChild(tip);
  document.documentElement.classList.add('js');

  function show(el, x, y) {
    var t = el.getAttribute('data-tip');
    if (!t) return;
    tip.innerHTML = t.replace(/&/g, '&amp;').replace(/</g, '&lt;');
    tip.style.display = 'block';
    var r = tip.getBoundingClientRect();
    var left = Math.min(x + 12, window.innerWidth - r.width - 8);
    var top = Math.max(8, y - r.height - 14);
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
  }
  function hide() { tip.style.display = 'none'; }

  document.addEventListener('mousemove', function (e) {
    var el = e.target.closest && e.target.closest('[data-tip]');
    if (el) show(el, e.clientX, e.clientY); else hide();
  }, { passive: true });
  document.addEventListener('mouseleave', hide);

  // 表格：筛选
  document.querySelectorAll('input[data-filter]').forEach(function (inp) {
    inp.addEventListener('input', function () {
      var q = inp.value.trim().toLowerCase();
      var tbl = inp.closest('.card').querySelector('tbody');
      if (!tbl) return;
      Array.prototype.forEach.call(tbl.rows, function (tr) {
        tr.style.display = !q || tr.textContent.toLowerCase().indexOf(q) >= 0 ? '' : 'none';
      });
    });
  });

  // 表格：点表头排序
  document.querySelectorAll('th.sortable').forEach(function (th) {
    th.addEventListener('click', function () {
      var tbl = th.closest('table');
      var ci = parseInt(th.getAttribute('data-ci'), 10);
      var asc = th.getAttribute('data-dir') !== 'asc';
      Array.prototype.forEach.call(tbl.querySelectorAll('th'), function (o) { o.removeAttribute('data-dir'); });
      th.setAttribute('data-dir', asc ? 'asc' : 'desc');
      var rows = Array.prototype.slice.call(tbl.tBodies[0].rows);
      rows.sort(function (a, b) {
        var x = (a.cells[ci] || {}).textContent || '';
        var y = (b.cells[ci] || {}).textContent || '';
        var nx = parseFloat(x.replace(/[^0-9.\-]/g, '')), ny = parseFloat(y.replace(/[^0-9.\-]/g, ''));
        var cmp;
        if (!isNaN(nx) && !isNaN(ny) && /\d/.test(x) && /\d/.test(y)) cmp = nx - ny;
        else cmp = x.localeCompare(y, 'zh-Hans-CN');
        return asc ? cmp : -cmp;
      });
      rows.forEach(function (r) { tbl.tBodies[0].appendChild(r); });
    });
  });

  // 条形：排序按钮（降序 → 升序 → 原始顺序）
  document.querySelectorAll('button[data-sort="rows"]').forEach(function (btn) {
    var mode = 0;
    btn.addEventListener('click', function () {
      var box = btn.closest('.card').querySelector('.rows');
      if (!box) return;
      var items = Array.prototype.slice.call(box.children);
      mode = (mode + 1) % 3;
      if (mode === 0) {
        items.sort(function (a, b) { return (+a.dataset.ord) - (+b.dataset.ord); });
        btn.textContent = '排序';
      } else {
        items.sort(function (a, b) {
          var va = parseFloat(a.dataset.v) || 0;
          var vb = parseFloat(b.dataset.v) || 0;
          return mode === 1 ? vb - va : va - vb;
        });
        btn.textContent = mode === 1 ? '降序' : '升序';
      }
      items.forEach(function (it) { box.appendChild(it); });
    });
  });

  // 图例：切换该系列的可见度（淡出，不重算比例以免误导）
  function toggleSeries(cardEl, si, off) {
    cardEl.querySelectorAll('.fl, .mlg i').forEach(function (el) {
      var m = /--dd-s(\d)/.exec(el.getAttribute('style') || '');
      if (m && (parseInt(m[1], 10) - 1) === si) {
        el.style.opacity = off ? '.18' : '';
      }
    });
  }
  document.querySelectorAll('.legend .lg').forEach(function (lg) {
    lg.addEventListener('click', function () {
      lg.classList.toggle('off');
      toggleSeries(lg.closest('.card'), parseInt(lg.getAttribute('data-i'), 10),
                   lg.classList.contains('off'));
    });
  });
  document.querySelectorAll('.mlegend .mlg').forEach(function (lg) {
    lg.addEventListener('click', function () {
      lg.classList.toggle('off');
      toggleSeries(lg.closest('.card'), parseInt(lg.getAttribute('data-si'), 10),
                   lg.classList.contains('off'));
    });
  });

  // 明暗切换（仅本地，不写入文件）
  document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var h = document.documentElement;
      h.setAttribute('data-theme', h.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
    });
  });
})();
"""


# ---------------------------------------------------------------- 组装
def build(board: Board, css: str) -> str:
    lay = board.layout
    cols = board.cols
    gap = board.gap
    kpi_html = ""
    if board.metrics:
        kpi_html = '<div class="kpi">' + "".join(r_metric(m) for m in board.metrics) + "</div>"

    cards = []
    for w in board.widgets:
        fn = RENDERERS.get(w["type"])
        if fn is None:
            cards.append(card(w["title"] or w["type"], "",
                              empty_body(f"未知组件类型：{w['type']}")))
            continue
        try:
            cards.append(fn(w))
        except Exception as e:  # 单个组件出错不影响整页
            cards.append(card(w["title"] or w["type"], "渲染失败",
                              empty_body(f"{type(e).__name__}: {e}")))

    now = ""
    if board.desc:
        now = f'<div class="sub">{esc(board.desc)}</div>'

    counts = f"{len(board.metrics)} 项指标 · {len(board.widgets)} 个组件"

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="{board.theme}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(board.title)}</title>
<style>
{css}
</style>
</head>
<body>
<header class="hdr">
  <div class="hdr-row">
    <div>
      <h1>{esc(board.title)}</h1>
      {now}
    </div>
    <div class="hdr-meta">
      <span class="pill"><span class="dotlive"></span>{esc(counts)}</span>
      <span class="pill" data-theme-toggle="1" role="button" tabindex="0">切换明暗</span>
    </div>
  </div>
</header>
<main class="board" data-layout="{lay}" style="--dd-cols:{cols};--dd-gap:{gap}px">
{kpi_html}
{"".join(cards)}
</main>
<footer class="ftr">
  由 dashboard-builder v3 生成 · 单文件自包含 · 无外部依赖 · 可离线打开
</footer>
<script>
{JS}
</script>
</body>
</html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="dashboard-builder 渲染层 v3")
    ap.add_argument("-o", "--out", default="dashboard.html", help="输出 HTML 路径")
    ap.add_argument("--state", default=None, help="状态文件（默认 ~/.dashboard-builder/dashboard.state）")
    ap.add_argument("--css", default=None, help="设计系统 CSS（默认 assets/design.css）")
    ap.add_argument("--stdout", action="store_true", help="输出到标准输出而非写文件")
    args = ap.parse_args(argv)

    data_dir = Path(os.environ.get("DASHBOARD_BUILDER_DIR") or (Path.home() / ".dashboard-builder"))
    state = Path(args.state) if args.state else data_dir / "dashboard.state"
    css_path = Path(args.css) if args.css else SKILL / "assets" / "design.css"

    if not state.exists():
        print(f"❌ 找不到状态文件：{state}\n   请先执行 create / widget / metric 添加内容。", file=sys.stderr)
        return 2
    if not css_path.exists():
        print(f"❌ 找不到设计系统：{css_path}", file=sys.stderr)
        return 2

    board = Board(state)
    if not board.widgets and not board.metrics:
        print("❌ 看板为空。请先执行 create / widget / metric 再导出。", file=sys.stderr)
        return 2

    out_html = build(board, css_path.read_text(encoding="utf-8"))
    if args.stdout:
        sys.stdout.write(out_html)
        return 0

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(out_html, encoding="utf-8")

    # 与上游 export 保持相似的反馈
    kb = len(out_html.encode("utf-8")) / 1024
    print(f"  [{board.layout}] {board.cols} 列 · 间距 {board.gap}px · 主题 {board.theme}")
    print(f"  {len(board.metrics)} 项 KPI · {len(board.widgets)} 个组件")
    for w in board.widgets:
        print(f"    · {w['type']:<9} {w['title'][:28]}")
    print(f"\n📁 输出文件: {out}  ({kb:.0f} KB)")
    print("✅ 看板已导出 — 可直接在浏览器中打开")
    return 0


if __name__ == "__main__":
    sys.exit(main())
