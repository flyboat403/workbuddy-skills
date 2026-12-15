#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""case-booklet 构建器：输入一份文档（JSON 或 Markdown），输出 126×180mm 案例画册 HTML（可选 PDF）。

用法：
    python scripts/build.py cases.json -o out/book.html
    python scripts/build.py cases.json -o out/book.html --pdf
    python scripts/build.py book.md    -o out/book.html --pdf out/book.pdf
    python scripts/build.py cases.json -o out/book.html --embed      # 图片内嵌 base64（可单文件带走）
    python scripts/build.py cases.json --check                       # 只检查字段与字数，不出图

外部依赖：Python 3.9+、可选 segno（生成二维码）、可选 scipy（封面低多边形人形）、
          Chromium/Edge/Chrome（仅 --pdf 时需要）。
"""
from __future__ import annotations

import argparse
import base64
import glob
import html
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
CSS_FILE = os.path.join(SKILL_DIR, "assets", "casebook.css")

# ------------------------------------------------------------------ 版式常量
PAGE_W, PAGE_H = 126.0, 180.0          # mm
TINTS = {  # 原书实测的 4 套色系（分析页 a→b 横向渐变；视觉页 va→vb 同向渐变）
    "peach": {"a": "#FEF5EC", "b": "#FDE8D3", "va": "#FFFEFC", "vb": "#FFF3E7"},
    "green": {"a": "#F3FAF2", "b": "#E0F3DD", "va": "#FEFEFC", "vb": "#F1FFEE"},
    "blue":  {"a": "#EDF8FE", "b": "#D2EEFC", "va": "#F9FDFF", "vb": "#E7F5FE"},
    "sky":   {"a": "#ECEFFE", "b": "#D2DBFC", "va": "#FDFEFF", "vb": "#E8EBFE"},
}
# 兼容旧写法：purple/cream 映射到 sky/peach
TINT_ALIAS = {"purple": "sky", "cream": "peach"}
TINT_ORDER = ["peach", "green", "blue", "sky"]
GOLD_DEFAULT = "#A0906B"

# 单个字段的建议上限（超出后自动切 .dense 小字；--check 会给警告）
LIMITS = {"seen": 300, "solved": 300, "why": 300}


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# 自动收缩档位：正文/为什么的 CSS class（对应 casebook.css 的 .dense / .tight 逻辑）
# 这里改为「通过 <html data-fit=...> 控制」更稳：见 CSS 末尾的 data-fit 规则
FIT_LEVELS = ["", "dense", "tight", "micro"]
UP_LEVELS = ["", "loose", "loose2"]
UP_GAP_PX = 30.24   # 8mm @96dpi：留白超过这个就放大一档


def split_lines(s) -> list[str]:
    """按 ｜ / | / 换行 拆成多行标题。"""
    if isinstance(s, list):
        return [str(x).strip() for x in s if str(x).strip()]
    parts = re.split(r"\s*[｜|]\s*|\n", str(s))
    return [p.strip() for p in parts if p.strip()]


def as_list(x) -> list[str]:
    if x is None:
        return []
    if isinstance(x, list):
        return [str(v).strip() for v in x if str(v).strip()]
    return [p.strip() for p in re.split(r"[,，、;；]\s*", str(x)) if p.strip()]


# ------------------------------------------------------------------ 图片/资源
class Ctx:
    def __init__(self, base_dir: str, out_dir: str, embed: bool):
        self.base_dir = os.path.abspath(base_dir) if base_dir else os.getcwd()
        self.out_dir = os.path.abspath(out_dir) if out_dir else os.getcwd()
        self.embed = embed

    def src(self, p) -> str | None:
        """把相对图片路径解析为 HTML 可用的 src（相对 HTML / data URI / 原 URL）。"""
        if not p:
            return None
        p = str(p).strip()
        if p.startswith(("http://", "https://", "data:")):
            return p
        full = p if os.path.isabs(p) else os.path.join(self.base_dir, p)
        full = os.path.normpath(full)
        if not os.path.isfile(full):
            return None
        if self.embed:
            mime = mimetypes.guess_type(full)[0] or "image/png"
            with open(full, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            return f"data:{mime};base64,{b64}"
        try:
            rel = os.path.relpath(full, self.out_dir).replace("\\", "/")
        except ValueError:
            # 跨盘符（如素材在 C:、输出在 E:）无法算相对路径 → 自动内嵌，保证 HTML 可用
            mime = mimetypes.guess_type(full)[0] or "image/png"
            with open(full, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            return f"data:{mime};base64,{b64}"
        return rel


# ------------------------------------------------------------------ 书级信息
def default_book() -> dict:
    return {
        "cover": {
            "em": "AI", "rest": "先锋",
            "line2": "未来人才大赛", "subtitle": "先进案例实录",
            "year": "2026", "english": "AI for Future Talent",
            "tagline": ["真场景", "真 Offer", "真落地"],
        },
        "brands": ["飞书", "豆包工作"],
        "qr_caption": ["扫描二维码", "了解更多"],
        "lang": "zh-CN",
    }


def merge_book(raw: dict | None) -> dict:
    book = default_book()
    if not raw:
        return book
    if isinstance(raw.get("cover"), dict):
        book["cover"].update(raw["cover"])
    for k in ("brands", "qr_caption", "lang", "title", "kicker", "qr", "labels"):
        if k in raw and raw[k] not in (None, ""):
            book[k] = raw[k]
    if "qr_enabled" in raw:
        book["qr_enabled"] = bool(raw["qr_enabled"])
    return book


# ------------------------------------------------------------------ 案例归一化
def norm_case(raw: dict, i: int) -> dict:
    team = raw.get("team") if isinstance(raw.get("team"), dict) else {}
    c = {
        "company": (raw.get("company") or "示例企业").strip(),
        "industry": (raw.get("industry") or "").strip(),
        "tags": as_list(raw.get("tags")),
        "title": split_lines(raw.get("title") or ""),
        "photo": raw.get("photo") or "",
        "logo": raw.get("logo") or "",
        "logo_color": raw.get("logo_color") or "",
        "tint": (raw.get("tint") or "").strip(),
        "badge": (raw.get("badge") or team.get("badge") or "").strip(),
        "team_name": (raw.get("team_name") or team.get("name") or "").strip(),
        "platforms": as_list(raw.get("platforms") or team.get("platforms")),
        "members": as_list(raw.get("members") or team.get("members")),
        "portrait": raw.get("portrait") or team.get("portrait") or "",
        "seen": (raw.get("seen") or "").strip(),
        "solved": (raw.get("solved") or "").strip(),
        "why": (raw.get("why") or "").strip(),
        "why_heading": (raw.get("why_heading") or "").strip(),
        "qr": (raw.get("qr") or "").strip(),
        "qr_caption": raw.get("qr_caption"),
        # 报告类文体：自定义三块栏目标题 / 视觉页栏眉 / 无肖像时的角标徽记
        "labels": raw.get("labels") if isinstance(raw.get("labels"), dict) else {},
        "kicker": (raw.get("kicker") or "").strip(),
        "emblem": (raw.get("emblem") or "").strip(),
        # 标题旁配图（报告类文体：分析页右上角的章节插图；无则退回 portrait / emblem）
        "figure": raw.get("figure") or "",
        "figure_prompt": (raw.get("figure_prompt") or "").strip(),
        "figure_query": (raw.get("figure_query") or "").strip(),
        # 取图字段（fetch_assets.py 用：缺图时靠它生图/搜图）
        "photo_prompt": (raw.get("photo_prompt") or "").strip(),
        "photo_query": (raw.get("photo_query") or "").strip(),
        "portrait_prompt": (raw.get("portrait_prompt") or "").strip(),
    }
    c["tint"] = TINT_ALIAS.get(c["tint"], c["tint"])
    if not c["tint"] or c["tint"] not in TINTS:
        c["tint"] = TINT_ORDER[i % len(TINT_ORDER)]
    if not c["why_heading"]:
        c["why_heading"] = f"{c['company']}为什么选他们"
    return c


# ------------------------------------------------------------------ Markdown 输入
def parse_md(text: str) -> dict:
    """极简约定格式：
    ---
    title: ...
    ---
    # 案例
    ## 企业名
    - 行业：消费零售
    ...
    ### 他们看到了什么
    ……正文……
    """
    lines = text.replace("\r\n", "\n").split("\n")
    book_raw = {}
    if lines and lines[0].strip() == "---":
        j = 1
        while j < len(lines) and lines[j].strip() != "---":
            ln = lines[j]
            if ":" in ln:
                k, v = ln.split(":", 1)
                book_raw[k.strip()] = v.strip()
            j += 1
        lines = lines[j + 1:]

    cases = []
    cur = None
    sec = None

    def push_text(txt):
        if cur is None:
            return
        if sec == "seen":
            cur["seen"] = (cur.get("seen", "") + "\n" + txt).strip()
        elif sec == "solved":
            cur["solved"] = (cur.get("solved", "") + "\n" + txt).strip()
        elif sec == "why":
            cur["why"] = (cur.get("why", "") + "\n" + txt).strip()

    for ln in lines:
        s = ln.strip()
        if s.startswith("## ") and not s.startswith("### "):
            name = s[3:].strip()
            name = re.sub(r"^(案例\s*\d+\s*[｜|:：、.\-—]*\s*)+", "", name).strip() or name
            cur = {"company": name}
            cases.append(cur)
            sec = None
            continue
        if cur is None:
            continue
        if s.startswith("### "):
            h = s[4:].strip()
            if "看到" in h:
                sec = "seen"
            elif "解决" in h:
                sec = "solved"
            elif "为什么" in h:
                sec = "why"
            else:
                sec = "other"
            continue
        if s.startswith("- ") and sec in (None,):
            m = re.match(r"-\s*([^：:]+)[：:]\s*(.+)$", s)
            if m:
                k, v = m.group(1).strip(), m.group(2).strip()
                mp = {
                    "行业": "industry", "标签": "tags", "标题": "title",
                    "照片": "photo", "LOGO": "logo", "logo": "logo", "色调": "tint",
                    "徽章": "badge", "团队": "team_name", "团队名": "team_name",
                    "平台": "platforms", "成员": "members", "人像": "portrait",
                    "二维码": "qr", "为什么选他们": "why_heading",
                }
                if k in mp:
                    cur[mp[k]] = v
                    continue
            # 未识别的 "- 文本" 行 → 当作正文续行
        if s.startswith("!["):
            # 图片语法：![照片](path)
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", s)
            if m:
                key = "portrait" if "人像" in m.group(1) or "团队" in m.group(1) else "photo"
                cur[key] = m.group(2).strip()
            continue
        if s == "" :
            push_text("")
            continue
        if s.startswith("### "):
            continue
        # 正文
        if sec in ("seen", "solved", "why"):
            push_text(ln)

    # 清理空行
    for c in cases:
        for k in ("seen", "solved", "why"):
            if k in c:
                c[k] = re.sub(r"\n{2,}", "\n", c[k]).strip()

    book = {}
    tags = str(book_raw.get("tagline", "")).split("+") if "tagline" in book_raw else ["真场景", "真 Offer", "真落地"]
    cover = {}
    for k in ("em", "rest", "line2", "subtitle", "year", "english"):
        if k in book_raw:
            cover[k] = book_raw[k]
    cover["tagline"] = [t.strip() for t in tags if t.strip()]
    book["cover"] = cover
    if "brands" in book_raw:
        book["brands"] = [b.strip() for b in re.split(r"[|｜]", book_raw["brands"]) if b.strip()]
    return {"book": book, "cases": cases}


# ------------------------------------------------------------------ 读取
def load_input(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.lower().endswith(".json") or text.lstrip().startswith("{"):
        data = json.loads(text)
    else:
        data = parse_md(text)
    book = merge_book(data.get("book"))
    cases = [norm_case(c, i) for i, c in enumerate(data.get("cases") or [])]
    return {"book": book, "cases": cases}


# ------------------------------------------------------------------ SVG 小件
def gold_icon() -> str:
    """金色小人形图标（“为什么选他们”前）。"""
    return (
        '<svg class="ic" viewBox="0 0 34 52" aria-hidden="true">'
        '<defs><linearGradient id="gi" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#D8B679"/><stop offset="1" stop-color="#9A7B44"/></linearGradient></defs>'
        '<circle cx="17" cy="9" r="6.2" fill="url(#gi)"/>'
        '<path d="M17 15 C7 20 4.5 30 5.5 50 L28.5 50 C29.5 30 27 20 17 15 Z" fill="url(#gi)"/>'
        '</svg>'
    )


def _point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def lowpoly_figure(palette_shift: float = 0.0) -> str:
    """封面右下低多边形（low-poly）3D 人形——三块轮廓（头 / 抬起的手臂 / 躯干）分别三角化。"""
    try:
        import numpy as np
        from scipy.spatial import Delaunay
    except Exception:
        return ""

    head_c = (73.0, 100.5)
    head_r = 8.2
    head = [(round(head_c[0] + head_r * math.cos(math.radians(a)), 1),
             round(head_c[1] + head_r * math.sin(math.radians(a)), 1)) for a in range(0, 360, 40)]
    arm = [(52, 118), (53, 106), (56, 94), (59, 84), (62, 77), (64, 74.5),
           (67, 77), (66, 86), (65, 95), (67, 105), (70, 112), (60, 113)]
    torso = [(60, 112), (72, 110), (85, 112), (90, 120), (92, 132), (94, 146), (97, 180),
             (49, 180), (51, 150), (53, 131), (56, 119)]
    inner = [
        (60, 125), (70, 124), (80, 125), (88, 130), (58, 140), (70, 138), (82, 140), (90, 146),
        (55, 155), (68, 156), (80, 158), (92, 162), (52, 170), (64, 172), (78, 173), (90, 174),
        (72, 150), (62, 164), (60, 100), (63, 90), (61, 80), (58, 110), (73, 100.5),
        (69, 96), (76, 104), (72, 108), (70, 93), (76, 97),
    ]
    polys_sets = [torso, arm, head]
    pts = np.array(torso + arm + head + inner, dtype=float)
    try:
        tri = Delaunay(pts)
    except Exception:
        return ""
    import random
    rnd = random.Random(23)
    out = ['<g class="lowpoly" opacity=".97">']
    for idx in tri.simplices:
        a, b, c = pts[idx[0]], pts[idx[1]], pts[idx[2]]
        cx, cy = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0
        if not any(_point_in_poly(cx, cy, p) for p in polys_sets):
            continue
        t = max(0.0, min(1.0, (cx - 48.0) / 50.0))
        stops = [(0.0, 270), (0.30, 305), (0.55, 342), (0.75, 28), (1.0, 48)]
        h = stops[-1][1] if t > 0.75 else stops[0][1]
        for (a0, h0), (a1, h1) in zip(stops, stops[1:]):
            if a0 <= t <= a1:
                dd = (h1 - h0) % 360
                if dd > 180:
                    dd -= 360
                h = h0 + dd * (t - a0) / (a1 - a0)
                break
        h = (h + palette_shift) % 360
        light = 0.33 + rnd.random() * 0.30
        f = f"hsl({h:.0f},82%,{light*100:.0f}%)"
        p = f"{a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f} {c[0]:.1f},{c[1]:.1f}"
        out.append(f'<polygon points="{p}" fill="{f}" stroke="rgba(255,255,255,.18)" stroke-width=".06"/>')
    out.append('</g>')
    return "".join(out)


def _shade(hex6: str, f: float) -> str:
    """颜色明度缩放：f<1 变暗，f>1 变亮（sRGB 近似）。"""
    h = hex6.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if f <= 1:
        r, g, b = [int(v * f) for v in (r, g, b)]
    else:
        r, g, b = [int(v + (255 - v) * (f - 1)) for v in (r, g, b)]
    return "#%02X%02X%02X" % (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


COVER_SLANT = 0.185   # 与内页斜线同角（≈10.5°），封面沿用同一母题


def cover_bands(tints: list[str], tone: float = 1.0) -> str:
    """内容驱动的封面：用本书的配色 + 内页的斜线母题（同角 10.5°）画一组斜带。

    不是固定图：换一本书（换配色）封面就跟着变。
    tints: 4 个色值（默认取 TINTS 的 b 端；也可 cover.palette 指定）。
    """
    W = 126.0
    lift = W * COVER_SLANT          # 左右端高度差（= 23.3mm，与内页斜线同角）
    out = []
    # 5 条主斜带：右边界从 y=66 起向下排，宽 13mm，间距 5mm
    y_r = 66.0
    h = 13.0
    gap = 5.0
    for i, col in enumerate(tints[:4] + [tints[0]]):
        top = y_r + i * (h + gap)
        op = 0.96 - i * 0.12
        out.append(
            f'<polygon points="0,{top - lift:.1f} {W},{top:.1f} {W},{top + h:.1f} 0,{top + h - lift:.1f}" '
            f'fill="{_shade(col, tone)}" opacity="{op:.2f}"/>'
        )
    # 左下角一道细斜线（呼应内页页边的斜切线）
    y0 = 166.0
    out.append(
        f'<polygon points="0,{y0 - lift:.1f} {W},{y0:.1f} {W},{y0 + 1.6:.1f} 0,{y0 + 1.6 - lift:.1f}" '
        f'fill="{_shade(tints[0], tone)}" opacity=".55"/>'
    )
    # 左侧白色渐隐，保证标题可读
    return (
        '<svg class="art bands" viewBox="0 0 126 180" preserveAspectRatio="none" aria-hidden="true">'
        '<defs><linearGradient id="cveil" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#fff" stop-opacity=".98"/>'
        '<stop offset=".30" stop-color="#fff" stop-opacity=".93"/>'
        '<stop offset=".52" stop-color="#fff" stop-opacity=".62"/>'
        '<stop offset=".72" stop-color="#fff" stop-opacity=".16"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/>'
        '</linearGradient></defs>'
        + "".join(out) +
        '<rect x="0" y="0" width="126" height="180" fill="url(#cveil)"/>'
        '</svg>'
    )


def cover_art() -> str:
    """封面主视觉（126×180 mm 坐标）：棱镜彩虹光束 + 四芒星 + 低多边形人形。"""
    apex = (75.0, 64.0)
    ys = [0, 12, 26, 42, 58, 74, 90, 108, 128, 152, 180]
    pal = ["#9DEBF0", "#FFE98F", "#FFB877", "#FF9DBE", "#C79BFF", "#8FB4FF", "#8FE8D0", "#FFD27A", "#FF9DBE", "#B58CFF"]
    beams = []
    for i in range(len(ys) - 1):
        y1, y2 = ys[i], ys[i + 1]
        c = pal[i % len(pal)]
        beams.append(f'<polygon points="{apex[0]},{apex[1]} 126,{y1} 126,{y2}" fill="{c}" opacity=".9"/>')

    star_cx, star_cy, R = apex[0], apex[1], 11.8
    r1 = R * 0.14
    d = (f"M {star_cx},{star_cy - R} "
         f"Q {star_cx + r1},{star_cy - r1} {star_cx + R},{star_cy} "
         f"Q {star_cx + r1},{star_cy + r1} {star_cx},{star_cy + R} "
         f"Q {star_cx - r1},{star_cy + r1} {star_cx - R},{star_cy} "
         f"Q {star_cx - r1},{star_cy - r1} {star_cx},{star_cy - R} Z")
    inner_R = R * 0.42
    r2 = inner_R * 0.16
    d2 = (f"M {star_cx},{star_cy - inner_R} "
          f"Q {star_cx + r2},{star_cy - r2} {star_cx + inner_R},{star_cy} "
          f"Q {star_cx + r2},{star_cy + r2} {star_cx},{star_cy + inner_R} "
          f"Q {star_cx - r2},{star_cy + r2} {star_cx - inner_R},{star_cy} "
          f"Q {star_cx - r2},{star_cy - r2} {star_cx},{star_cy - inner_R} Z")

    return (
        '<svg class="art" viewBox="0 0 126 180" preserveAspectRatio="none" aria-hidden="true">'
        '<defs>'
        '<radialGradient id="fade" cx="0.571" cy="0.356" r="0.62">'
        '<stop offset="0" stop-color="#fff" stop-opacity=".97"/>'
        '<stop offset=".28" stop-color="#fff" stop-opacity=".62"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/>'
        '</radialGradient>'
        '<linearGradient id="lw" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#fff" stop-opacity="1"/>'
        '<stop offset=".30" stop-color="#fff" stop-opacity=".97"/>'
        '<stop offset=".55" stop-color="#fff" stop-opacity=".3"/>'
        '<stop offset=".75" stop-color="#fff" stop-opacity="0"/>'
        '</linearGradient>'
        '<linearGradient id="starg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#FFEFB2"/><stop offset=".5" stop-color="#FFC24D"/>'
        '<stop offset="1" stop-color="#EF8A26"/></linearGradient>'
        '<radialGradient id="glow" cx="0.5" cy="0.5" r="0.5">'
        '<stop offset="0" stop-color="#fff" stop-opacity=".8"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        '<filter id="soft" x="-5%" y="-5%" width="110%" height="110%">'
        '<feGaussianBlur stdDeviation="0.8"/></filter>'
        '</defs>'
        f'<g class="beams" filter="url(#soft)">{"".join(beams)}</g>'
        '<rect x="0" y="0" width="126" height="180" fill="url(#fade)"/>'
        '<rect x="0" y="0" width="126" height="180" fill="url(#lw)"/>'
        + lowpoly_figure() +
        f'<circle cx="{star_cx}" cy="{star_cy}" r="26" fill="url(#glow)"/>'
        f'<path d="{d}" fill="url(#starg)"/>'
        f'<path d="{d2}" fill="#FFF6D8" opacity=".6"/>'
        '</svg>'
    )


def qr_block(qr_text: str, caption: list[str]) -> str:
    """二维码块：URL → segno SVG；图片路径由调用方处理；空 → 占位。"""
    cap = "<br>".join(esc(x) for x in caption)
    return f'<div class="qr"><div class="code">{qr_text}</div><div class="cap">{cap}</div></div>'


def make_qr_svg(url: str) -> str | None:
    try:
        import segno
        q = segno.make(url, error="m")
        s = q.svg_inline(scale=2, border=0, dark="#111111")
        return s
    except Exception:
        return None


# ------------------------------------------------------------------ 页面渲染
def brands_html(brands, ctx: Ctx) -> str:
    out = []
    for i, b in enumerate(brands or []):
        if isinstance(b, str):
            b = {"name": b}
        name = str(b.get("name", "")).strip()
        img = b.get("img")
        src = ctx.src(img) if img else None
        if src:
            item = f'<span class="brand-item"><img src="{src}" alt="">{esc(name)}</span>'
        else:
            mark = str(b.get("mark") or (name[:1] if name else "·"))
            item = f'<span class="brand-item"><span class="brand-mark">{esc(mark)}</span>{esc(name)}</span>'
        if i:
            out.append('<span class="sep"></span>')
        out.append(item)
    return "".join(out)


def cover_page(book: dict, ctx: Ctx) -> str:
    cv = book["cover"]
    brands = brands_html(book.get("brands"), ctx)
    tag = "".join(
        f'<span>{esc(t)}</span>' + ('<span class="st">✦</span>' if i < len(cv.get("tagline", [])) - 1 else '')
        for i, t in enumerate(cv.get("tagline", []))
    )
    em = esc(cv.get("em", "AI"))
    rest = esc(cv.get("rest", ""))
    # 封面主视觉三级取法：
    #   1) cover.image —— 按本书内容生成/用户给的图（推荐）
    #   2) 默认 —— 用本书配色 + 内页斜线母题自动画「斜带」（换书即换封面，不是固定图）
    #   3) cover.style = "beacon" —— 保留原书那套固定矢量（仅当要复刻原封面时显式指定）
    img = ctx.src(cv.get("image")) if cv.get("image") else None
    if img:
        art = (f'<div class="cover-art"><img src="{img}" alt=""></div>'
               '<div class="veil"></div>')
        cls = "page cover has-art"
    elif (cv.get("style") or "").lower() == "beacon":
        art = cover_art()
        cls = "page cover"
    else:
        # 封面配色：默认用饱和一些的 4 色（与内页同色系，但封面需要更强的视觉锚点）
        pal = cv.get("palette") or ["#F7C58A", "#A8D8A0", "#8CC7EC", "#A8B4F0"]
        art = cover_bands(pal)
        cls = "page cover is-bands"
    return f'''
<section class="{cls}">
  {art}
  <div class="brands">{brands}</div>
  <div class="head">
    <div class="c-l1"><span class="ai">{em}</span><span class="xian">{rest}</span>
      <span class="c-year"><span class="yr-pill">{esc(cv.get("year", ""))}</span>
      <span class="yr-en">{esc(cv.get("english", ""))}</span></span>
    </div>
    <div class="c-l2">{esc(cv.get("line2", ""))}</div>
    <div class="c-l3">{esc(cv.get("subtitle", ""))}</div>
    <div class="c-tag">{tag}</div>
  </div>
</section>'''


def pills_html(items: list[str], max_n: int | None = None) -> str:
    """胶囊标签。max_n：超出就只取前 N 个（分析页顶部一行放不下 3+ 个）。"""
    out = []
    if max_n:
        items = items[:max_n]
    for it in items:
        if isinstance(it, dict):
            label = it.get("name", "")
            soft = " soft" if it.get("soft") else ""
            dot = '<span class="dot"></span>' if it.get("dot", True) else ""
            out.append(f'<span class="pill{soft}">{dot}{esc(label)}</span>')
        else:
            out.append(f'<span class="pill soft">{esc(it)}</span>')
    return "".join(out)


def visual_page(c: dict, ctx: Ctx) -> str:
    title = "<br>".join(esc(t) for t in c["title"]) or esc(c["company"])
    logo = ""
    if c["logo"]:
        src = ctx.src(c["logo"])
        if src:
            logo = f'<div class="v-logo"><img src="{src}" alt="{esc(c["company"])}"></div>'
    if not logo:
        color = f' style="--logo-color:{esc(c["logo_color"])}"' if c["logo_color"] else ""
        logo = f'<div class="v-logo"><span class="txt"{color}>{esc(c["company"])}</span></div>'

    photo = ""
    srcp = ctx.src(c["photo"]) if c["photo"] else None
    if srcp:
        photo = f'<div class="v-photo"><img src="{srcp}" alt=""></div>'
    else:
        photo = '<div class="v-photo"><div class="ph">场景照片（photo）</div></div>'

    pills = pills_html(c["tags"])
    ind = f'<div class="industry">{esc(c["industry"])}</div>' if c["industry"] else ""
    kick = c.get("kicker") or ""
    if not kick:
        kick = "真场景 + 真 Offer + 真落地"
    va, vb = TINTS[c["tint"]]["va"], TINTS[c["tint"]]["vb"]
    return f'''
<section class="page visual" style="--va:{va};--vb:{vb}">
  <div class="v-tint"></div>
  <div class="kicker">{esc(kick)}</div>
  {ind}
  {logo}
  <div class="v-title">{title}</div>
  <div class="v-pills">{pills}</div>
  {photo}
  <div class="sidebar r"></div>
</section>'''


def analysis_page(c: dict, book: dict, ctx: Ctx, fit: str = "") -> str:
    """fit: '' | 'dense' | 'tight' —— 自动收缩档位。"""
    tint = TINTS[c["tint"]]
    va, vb = tint["va"], tint["vb"]
    ta, tb = tint["a"], tint["b"]
    labels = {"seen": "他们看到了什么", "solved": "他们解决了什么"}
    if isinstance(book.get("labels"), dict):
        labels.update(book["labels"])
    if isinstance(c.get("labels"), dict):
        labels.update(c["labels"])

    badge = f'<div class="an-badge">{esc(c["badge"])}</div>' if c["badge"] else ""
    tname = c["team_name"] or c["company"]
    tname_html = "<br>".join(esc(x) for x in split_lines(tname))
    title_html = tname_html if tname else esc(c["company"])

    pills = pills_html([{"name": p} for p in c["platforms"]], max_n=2)
    members = f'<div class="an-members">{esc(" ｜ ".join(c["members"]))}</div>' if c["members"] else ""

    portrait = ""
    if c.get("figure"):
        srcf = ctx.src(c["figure"])
        if srcf:
            # 标题旁配图（报告类文体：章节插图；跟着色块斜线裁切）
            portrait = (f'<div class="an-figure"><img src="{srcf}" alt=""></div>')
    if not portrait and c["portrait"]:
        src = ctx.src(c["portrait"])
        if src:
            portrait = f'<div class="an-portrait"><img src="{src}" alt=""></div>'
    if not portrait and c.get("emblem"):
        # 没有配图与团队抠图时的兜底：右上角放章节号/徽记（大号浅色数字）
        portrait = f'<div class="an-emblem">{esc(c["emblem"])}</div>'

    seen_dense = f" {fit}" if fit else ""
    solved_dense = f" {fit}" if fit else ""
    body_fit = f" {fit}" if fit else ""
    seen = "".join(f"<p>{esc(p)}</p>" for p in c["seen"].split("\n") if p.strip()) or "<p></p>"
    solved = "".join(f"<p>{esc(p)}</p>" for p in c["solved"].split("\n") if p.strip()) or "<p></p>"
    why = "".join(f"<p>{esc(p)}</p>" for p in c["why"].split("\n") if p.strip()) or "<p></p>"

    # QR
    qr_html = ""
    q = c["qr"] or book.get("qr") or ""
    if q:
        if q.startswith(("http://", "https://")):
            svg = make_qr_svg(q)
            if svg:
                qr_html = svg
        elif os.path.isfile(os.path.join(ctx.base_dir, q) if not os.path.isabs(q) else q):
            s = ctx.src(q)
            qr_html = f'<img src="{s}" alt="QR">'
    no_qr = False
    if not qr_html:
        if book.get("qr_enabled", True):
            qr_html = '<div style="width:100%;height:100%;background:repeating-linear-gradient(45deg,#eee,#eee 1mm,#fff 1mm,#fff 2mm)"></div>'
        else:
            no_qr = True  # 报告类文体：不要二维码，右下角留空

    caption = c.get("qr_caption") or book.get("qr_caption") or ["扫描二维码", "了解更多"]
    if isinstance(caption, str):
        caption = [caption]

    qr_part = "" if no_qr else qr_block(qr_html, caption)
    page_cls = "page analysis" + (" no-qr" if no_qr else "")
    return f'''
<section class="{page_cls}" data-fit="{fit or 'none'}" style="--ta:{ta};--tb:{tb}">
  <div class="an-tint"></div>
  {badge}
  <div class="an-title">{title_html}</div>
  <div class="an-pills">{pills}</div>
  {members}
  {portrait}
  <div class="an-body{body_fit}">
    <div class="an-cols">
      <div class="col{seen_dense}"><h3>{esc(labels["seen"])}</h3>{seen}</div>
      <div class="col{solved_dense}"><h3>{esc(labels["solved"])}</h3>{solved}</div>
    </div>
    <div class="why{seen_dense}">
      <div class="why-head">{gold_icon()}<span>{esc(c["why_heading"])}</span></div>
      <div class="why-body">{why}</div>
    </div>
  </div>
  {qr_part}
  <div class="sidebar l"></div>
</section>'''


def back_page(book: dict, ctx: Ctx) -> str:
    return f'''
<section class="page back last">
  <div class="brands">{brands_html(book.get("brands"), ctx)}</div>
</section>'''


# ------------------------------------------------------------------ 组装
def build_html(doc: dict, ctx: Ctx, fits: list[str] | None = None) -> str:
    book, cases = doc["book"], doc["cases"]
    css = open(CSS_FILE, encoding="utf-8").read() if os.path.isfile(CSS_FILE) else ""
    fits = fits or [""] * len(cases)
    parts = ['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             f'<title>{esc(book.get("title") or ("案例画册"))}</title>',
             f'<style>{css}</style></head><body>']
    parts.append(cover_page(book, ctx))
    for c, fit in zip(cases, fits):
        parts.append(visual_page(c, ctx))
        parts.append(analysis_page(c, book, ctx, fit=fit))
    parts.append(back_page(book, ctx))
    parts.append('</body></html>')
    return "\n".join(parts)


# ------------------------------------------------------------------ 溢出探测
def _dump_dom_html(browser: str, html_path: str) -> str | None:
    """用无头 Chromium 的 --dump-dom 取「渲染后的 DOM」（含 JS 算出的 data-* 属性）。"""
    url = "file:///" + os.path.abspath(html_path).replace("\\", "/")
    probe = ("<!--FITPROBE-->" if True else "")
    tmp = html_path
    try:
        r = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=4000", "--dump-dom", url],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return r.stdout or ""
    except Exception:
        return None


FIT_PROBE_JS = """
<script>
(function(){
  function rect(el){ return el.getBoundingClientRect(); }
  document.querySelectorAll('.page.analysis').forEach(function(pg){
    var page = rect(pg);
    var body = pg.querySelector('.an-body');
    var why  = pg.querySelector('.why');
    var qr   = pg.querySelector('.qr');
    if(!body || !why){ return; }
    var over = false;
    // ① why 区底边越过页面底部（8mm 安全区）
    var whyR = rect(why);
    if(whyR.bottom > page.bottom - 30.24 + 1.5){ over = true; }   // 8mm ≈ 30.24px @96dpi
    // ② 两栏正文的溢出：col 的 scrollHeight 判据 + 其底部越过 why 顶
    var cols = pg.querySelector('.an-cols');
    if(cols){
      var maxBottom = 0;
      cols.querySelectorAll('.col').forEach(function(col){
        if(col.scrollHeight > col.clientHeight + 1){ over = true; }
        maxBottom = Math.max(maxBottom, rect(col).bottom);
      });
      if(maxBottom > whyR.top + 1){ over = true; }
    }
    // ③ why 与 QR 水平重叠
    if(qr){
      var qR = rect(qr);
      if(whyR.right > qR.left - 1 && whyR.bottom > qR.top + 1){ over = true; }
    }
    pg.setAttribute('data-overflow', over ? '1' : '0');
    // ④ 留白过多：两栏底部与 why 顶之间的空隙 > 阈值（默认 8mm → 放大一档）
    var gap = 0;
    if(cols){
      var colBottom = 0;
      cols.querySelectorAll('.col').forEach(function(col){ colBottom = Math.max(colBottom, rect(col).bottom); });
      gap = whyR.top - colBottom;
    }
    pg.setAttribute('data-gap', Math.round(gap));
  });
})();
</script>
"""


def probe_overflows(browser: str, doc: dict, ctx: Ctx, fits: list[str]) -> list[str] | None:
    """对当前 fits 方案做一次探测：返回需要升级档位的案例下标（'' → dense → tight）。"""
    import tempfile
    html_text = build_html(doc, ctx, fits)
    # 把探测脚本注入 </body> 前
    html_text = html_text.replace("</body>", FIT_PROBE_JS + "</body>")
    fd, tp = tempfile.mkstemp(suffix=".html", dir=ctx.out_dir)
    os.close(fd)
    try:
        with open(tp, "w", encoding="utf-8") as f:
            f.write(html_text)
        dom = _dump_dom_html(browser, tp)
    finally:
        try:
            os.remove(tp)
        except OSError:
            pass
    if not dom:
        return None
    # getelements: 按出现顺序解析 data-overflow
    flags = re.findall(r'data-overflow="([01])"', dom)
    if len(flags) != len(doc["cases"]):
        # 兜底：用 an-body 的 data-fit 顺序对不上时返回 None（不做自动收缩）
        return None
    need = [i for i, f in enumerate(flags) if f == "1"]
    return need


def probe_gaps(browser: str, doc: dict, ctx: Ctx, fits: list[str]) -> list[int] | None:
    """探测每个分析页「两栏底 ↔ why 顶」的留白（px @96dpi）。"""
    import tempfile
    html_text = build_html(doc, ctx, fits).replace("</body>", FIT_PROBE_JS + "</body>")
    fd, tp = tempfile.mkstemp(suffix=".html", dir=ctx.out_dir)
    os.close(fd)
    try:
        with open(tp, "w", encoding="utf-8") as f:
            f.write(html_text)
        dom = _dump_dom_html(browser, tp)
    finally:
        try:
            os.remove(tp)
        except OSError:
            pass
    if not dom:
        return None
    vals = re.findall(r'data-gap="(-?\d+)"', dom)
    if len(vals) != len(doc["cases"]):
        return None
    return [int(v) for v in vals]


def auto_fit(doc: dict, ctx: Ctx, browser: str | None):
    """自动升级收缩档位：'' → dense → tight → micro。返回 (fits, residual)。

    residual：在最高档位（micro）下仍然溢出的案例下标 —— 说明文字超出整页容量，
    必须删减而不是继续缩字。
    """
    n = len(doc["cases"])
    fits = [""] * n
    if not browser:
        return fits, []
    for _ in range(len(FIT_LEVELS) - 1):
        need = probe_overflows(browser, doc, ctx, fits)
        if need is None:
            break  # 探测不可用 → 放弃自动收缩（后面还有「留白放大」环节）
        if not need:
            break
        changed = False
        for i in need:
            cur = fits[i]
            idx = FIT_LEVELS.index(cur) if cur in FIT_LEVELS else 0
            if idx < len(FIT_LEVELS) - 1:
                fits[i] = FIT_LEVELS[idx + 1]
                changed = True
        if not changed:
            break
    # 最后再探测一次，拿到"缩到最小仍溢出"的名单
    last = probe_overflows(browser, doc, ctx, fits)
    residual = last if last else []

    # ---- 反向：留白过多（两栏底 ↔ why 顶 间隙 > 8mm）→ 自动放大字号 ----
    # UP_LEVELS 只作用于「没有缩过」的页（'' 起跳），并逐步验证不会溢出。
    for _ in range(len(UP_LEVELS) - 1):
        gaps = probe_gaps(browser, doc, ctx, fits)
        if gaps is None:
            break
        grow = [i for i, g in enumerate(gaps) if g > UP_GAP_PX and fits[i] in UP_LEVELS]
        if not grow:
            break
        changed = False
        trial = list(fits)
        for i in grow:
            idx = UP_LEVELS.index(trial[i])
            if idx < len(UP_LEVELS) - 1:
                trial[i] = UP_LEVELS[idx + 1]
                changed = True
        if not changed:
            break
        # 试放大后若个别页溢出 → 只回退那几页（其余保留放大），再复查
        over = probe_overflows(browser, doc, ctx, trial)
        if over is None:
            break
        for i in over:
            trial[i] = fits[i]
        if trial == fits:
            break
        fits = trial
        if not probe_overflows(browser, doc, ctx, fits):
            break
    return fits, residual


# ------------------------------------------------------------------ PDF
def find_browser() -> str | None:
    cands = []
    for env in ("CASEBOOK_BROWSER", "CHROME_PATH"):
        v = os.environ.get(env)
        if v and os.path.isfile(v):
            cands.append(v)
    cands += [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    cands += sorted(glob.glob(os.path.expandvars(
        r"%LOCALAPPDATA%\ms-playwright\chromium-*\chrome-win64\chrome.exe")))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        w = shutil.which(name)
        if w:
            return w
    return None


def html_to_pdf(html_path: str, pdf_path: str) -> bool:
    browser = find_browser()
    if not browser:
        print("[pdf] 未找到 Chromium/Chrome/Edge；可用 CASEBOOK_BROWSER 指定可执行文件。")
        return False
    url = "file:///" + os.path.abspath(html_path).replace("\\", "/")
    attempts = [
        ["--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
         "--no-pdf-header-footer", "--print-to-pdf=" + os.path.abspath(pdf_path),
         "--virtual-time-budget=8000", url],
        ["--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
         "--print-to-pdf=" + os.path.abspath(pdf_path), url],
    ]
    for args in attempts:
        try:
            r = subprocess.run([browser] + args, capture_output=True, text=True, timeout=240)
            if os.path.isfile(pdf_path) and os.path.getsize(pdf_path) > 1000:
                print(f"[pdf] {os.path.basename(browser)} → {pdf_path} ({os.path.getsize(pdf_path)/1024:.0f} KB)")
                return True
        except Exception as e:
            last = e
    print("[pdf] 失败：", last if 'last' in dir() else '未知错误')
    return False


# ------------------------------------------------------------------ 自检
def check_doc(doc: dict, base_dir: str | None = None) -> int:
    n = len(doc["cases"])
    warn = 0
    print(f"[check] 案例数: {n}  →  页数 = 1 封面 + {n}×2 案例页 + 1 封底 = {2*n+2} 页")
    if n == 0:
        print("  ⚠ 没有案例"); warn += 1
    for i, c in enumerate(doc["cases"], 1):
        msgs = []
        if not c["title"]:
            msgs.append("缺标题")
        if len(c["seen"]) > LIMITS["seen"]:
            msgs.append(f"seen {len(c['seen'])}>{LIMITS['seen']}")
        if len(c["solved"]) > LIMITS["solved"]:
            msgs.append(f"solved {len(c['solved'])}>{LIMITS['solved']}")
        if len(c["why"]) > LIMITS["why"]:
            msgs.append(f"why {len(c['why'])}>{LIMITS['why']}")
        if sum(len(t) for t in c["title"]) > 30:
            msgs.append("标题偏长(>30字)")
        # 内容图是否齐（有 base_dir 才能查文件）
        if base_dir is not None:
            def _has(p):
                if not p:
                    return False
                if str(p).startswith(("http://", "https://", "data:")):
                    return True
                return os.path.isfile(p if os.path.isabs(p) else os.path.join(base_dir, p))
            if not _has(c["photo"]):
                hint = "（有 photo_prompt/photo_query → 跑 fetch_assets.py）" if (
                    c.get("photo_prompt") or c.get("photo_query")) else "（先给图或写 photo_prompt）"
                msgs.append(f"缺 photo{hint}")
            if not _has(c["portrait"]):
                msgs.append("缺 portrait（可留空）")
            if not _has(c["logo"]):
                msgs.append("缺 logo（用文字标）")
        flag = "  ⚠ " + "；".join(msgs) if msgs else ""
        if msgs:
            warn += 1
        print(f"  {i:02d} {c['company']} · {c['industry'] or '-'} · tint={c['tint']} · "
              f"seen={len(c['seen'])} solved={len(c['solved'])} why={len(c['why'])}"
              f"{flag}")
    return warn


def main(argv=None):
    ap = argparse.ArgumentParser(description="case-booklet: 文档 → 126×180mm 案例画册 HTML/PDF")
    ap.add_argument("input", help="输入 .json 或 .md")
    ap.add_argument("-o", "--out", default=None, help="输出 HTML 路径（默认 <input>.html）")
    ap.add_argument("--pdf", nargs="?", const="auto", default=None,
                    help="同时输出 PDF；不带值则用 <out>.pdf 命名")
    ap.add_argument("--embed", action="store_true", help="图片内嵌 base64（单文件 HTML）")
    ap.add_argument("--base-dir", default=None, help="图片相对路径的基准目录（默认输入文件所在目录）")
    ap.add_argument("--check", action="store_true", help="只做字段/字数自检，不渲染")
    a = ap.parse_args(argv)

    src = os.path.abspath(a.input)
    if not os.path.isfile(src):
        print(f"找不到输入文件: {src}")
        return 2
    doc = load_input(src)

    if a.check:
        check_doc(doc, base_dir=a.base_dir or os.path.dirname(src))
        return 0

    out_html = os.path.abspath(a.out) if a.out else (os.path.splitext(src)[0] + ".html")
    out_dir = os.path.dirname(out_html) or os.getcwd()
    os.makedirs(out_dir, exist_ok=True)
    base_dir = a.base_dir or os.path.dirname(src)
    ctx = Ctx(base_dir, out_dir, a.embed)

    browser = find_browser()
    fits, residual = auto_fit(doc, ctx, browser)   # 自动探测：超长自动收缩（dense / tight / micro）
    html_text = build_html(doc, ctx, fits)
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html_text)
    n = len(doc["cases"])
    print(f"[html] {out_html}  ({len(html_text)/1024:.0f} KB, {2*n+2} 页)")
    shrunk = [f"{i+1}:{f}" for i, f in enumerate(fits) if f in ("dense", "tight", "micro")]
    if shrunk:
        print(f"[fit]  自动收缩（文本偏长）: {', '.join(shrunk)}")
    grown = [f"{i+1}:{f}" for i, f in enumerate(fits) if f in ("loose", "loose2")]
    if grown:
        print(f"[fit]  自动放大（留白偏多）: {', '.join(grown)}")
    if residual:
        for i in residual:
            c = doc["cases"][i]
            print(f"[fit]  ⚠ 案例 {i+1}（{c['company']}）缩到最小档仍超版心，请删减："
                  f"seen {len(c['seen'])} 字 / solved {len(c['solved'])} 字 / why {len(c['why'])} 字"
                  f"（建议各 ≤ {LIMITS['seen']} / {LIMITS['why']}）")

    warn = check_doc(doc, base_dir=base_dir)
    if a.pdf is not None:
        pdf_path = os.path.join(out_dir, os.path.splitext(os.path.basename(out_html))[0] + ".pdf") \
            if a.pdf == "auto" else os.path.abspath(a.pdf)
        ok = html_to_pdf(out_html, pdf_path)
        if ok:
            try:
                import fitz
                d = fitz.open(pdf_path)
                pg = d[0].rect
                print(f"[pdf] 页数={len(d)}, 页面={pg.width:.1f}×{pg.height:.1f} pt "
                      f"({pg.width/72*25.4:.1f}×{pg.height/72*25.4:.1f} mm)")
            except Exception:
                pass
    return 1 if warn and n == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
