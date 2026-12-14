#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prep.py — 统计扩展层（dashboard-builder v3）

上游 bash 版 agg 只支持 单文件 CSV × 5 种聚合 × 2 维交叉。
本脚本用 pandas 把统计能力补齐：多源合并、多表关联、xlsx 直读、
复合指标、Top-N、占比、透视、描述统计。

所有子命令都能用 `--as widget` 直接输出可执行的 dashboard.sh 命令，
也能用 `--as data` 只拿「标签:值」数据串自己拼。

用法示例：
    # 多文件合并（5 个班的成绩 → 一张总表）
    python scripts/prep.py merge --inputs 班1.xlsx 班2.xlsx 班3.xlsx --out 合并.csv

    # 两表关联（成绩表 + 班级信息表）
    python scripts/prep.py join --left 成绩.csv --right 班级.csv --on 班级 --out 全.csv

    # 分组聚合（多级）
    python scripts/prep.py agg --input 学情.csv --by 专业,班级 --metric 总分 --how mean --as widget

    # 条件占比（及格率）
    python scripts/prep.py rate --input 学情.csv --by 班级 --col 数学 --op ">=" --val 60 --as widget

    # Top-N 与集中度
    python scripts/prep.py topn --input 学情.csv --by 班级 --metric 总分 --n 3

    # 透视（三维）
    python scripts/prep.py pivot --input 学情.csv --index 专业 --columns 年级 --values 人数 --how sum

    # 同比 / 环比
    python scripts/prep.py trend --input 收入.csv --date 月份 --metric 金额 --freq M
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

try:
    import pandas as pd
except ImportError:  # pragma: no cover
    pd = None


# ---------------------------------------------------------------- 输入
def need_pandas():
    if pd is None:
        sys.exit("❌ 需要 pandas：\n   pip install pandas openpyxl\n"
                 "   （若已有其它 Python，可设 DASHBOARD_PYTHON 指向它）")


def read_any(path: str):
    """按扩展名读 CSV / XLSX / JSON，自动处理 BOM 与分隔符。"""
    p = Path(path)
    if not p.exists():
        sys.exit(f"❌ 找不到文件：{path}")
    ext = p.suffix.lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        return pd.read_excel(p, engine="openpyxl" if ext != ".xls" else None)
    if ext == ".json":
        return pd.read_json(p)
    # CSV：先试 utf-8-sig（吃掉 Excel 的 BOM），失败再试 gbk
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return pd.read_csv(p, encoding=enc)
        except UnicodeDecodeError:
            continue
        except Exception as e:
            sys.exit(f"❌ 读取 CSV 失败：{e}")
    sys.exit(f"❌ 无法确定 {path} 的编码（试过 utf-8-sig / utf-8 / gbk）")


def fmt_num(v) -> str:
    """数值转成数据串里好看的写法：整数不带小数点，大数用紧凑式。"""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "0"
    a = abs(float(v))
    if a >= 1e8:
        return f"{v / 1e8:.2f}亿"
    if a >= 1e4:
        return f"{v / 1e4:.2f}万"
    if a == int(a):
        return str(int(a))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def as_data(pairs: list[tuple[str, float]]) -> str:
    return ",".join(f"{k}:{fmt_num(v)}" for k, v in pairs)


WIDGET_HINT = {
    "bar": ("widget", "bar"), "line": ("widget", "line"), "pie": ("widget", "pie"),
    "area": ("widget", "area"), "funnel": ("widget", "funnel"), "gauge": ("widget", "gauge"),
    "radar": ("widget", "radar"), "heatmap": ("widget", "heatmap"),
}


def emit(pairs, widget: str, title: str, mode: str, extra: str = ""):
    """按 --as 输出：data 只打印数据串；widget 打印可直接执行的命令。"""
    data = as_data(pairs)
    if mode == "data":
        print(data)
        return
    kind, wtype = WIDGET_HINT.get(widget, ("widget", widget))
    extra_part = f' "{extra}"' if extra else ""
    print('$S ' + f'{kind} {wtype} "{title}" "{data}"{extra_part}')


# ---------------------------------------------------------------- 子命令
def cmd_info(args):
    """看文件结构：列名、类型、缺失、唯一值数。"""
    need_pandas()
    df = read_any(args.input)
    print(f"📁 {args.input}")
    print(f"📏 {len(df)} 行 × {len(df.columns)} 列\n")
    rows = []
    for c in df.columns:
        s = df[c]
        nun = s.nunique(dropna=True)
        miss = int(s.isna().sum())
        kind = "数值" if pd.api.types.is_numeric_dtype(s) else "文本"
        sample = " / ".join(str(x) for x in s.dropna().unique()[:3])
        rows.append((c, kind, nun, miss, sample))
    w = max(len(str(r[0])) for r in rows) + 2
    print(f"{'列名':<{w}}{'类型':<6}{'唯一值':>7}{'缺失':>7}   示例")
    for c, kind, nun, miss, sample in rows:
        print(f"{str(c):<{w}}{kind:<6}{nun:>7}{miss:>7}   {sample[:40]}")
    print()
    dims = [r[0] for r in rows if r[1] == "文本" and 1 < r[2] <= 30]
    meas = [r[0] for r in rows if r[1] == "数值"]
    if dims:
        print("🎯 可用维度列：", "、".join(map(str, dims)))
    if meas:
        print("📊 可用度量列：", "、".join(map(str, meas)))
    return 0


def cmd_merge(args):
    """多文件纵向合并（列名取并集，自动补空）。"""
    need_pandas()
    frames = []
    for f in args.inputs:
        df = read_any(f)
        df["__source__"] = Path(f).stem
        frames.append(df)
        print(f"  + {Path(f).name}: {len(df)} 行")
    out = pd.concat(frames, ignore_index=True, sort=False)
    if args.drop_source:
        out = out.drop(columns=["__source__"])
    if args.out:
        out.to_csv(args.out, index=False, encoding="utf-8-sig")
        print(f"\n✅ 合并完成：{len(out)} 行 × {len(out.columns)} 列 → {args.out}")
    else:
        print(out.head(20).to_string())
        print(f"\n（共 {len(out)} 行；加 --out 文件名 可保存）")
    return 0


def cmd_join(args):
    """两张表按键关联（left / inner / outer）。"""
    need_pandas()
    left = read_any(args.left)
    right = read_any(args.right)
    for df, name, key in ((left, "左", args.on), (right, "右", args.on)):
        if key not in df.columns:
            sys.exit(f"❌ {name}表没有列「{key}」。可用列：{'、'.join(map(str, df.columns))}")
    how = {"left": "left", "inner": "inner", "outer": "outer"}.get(args.how, "left")
    out = left.merge(right, on=args.on, how=how, suffixes=("", "_右"))
    print(f"✅ 关联完成：左 {len(left)} 行 × 右 {len(right)} 行 → {len(out)} 行（{how} join on {args.on}）")
    if len(out) > len(left) * 1.5:
        print("⚠ 行数明显增加：右表在键上有重复值，检查是否一对多")
    if args.out:
        out.to_csv(args.out, index=False, encoding="utf-8-sig")
        print(f"   已保存 → {args.out}")
    else:
        print(out.head(15).to_string())
    return 0


def _group_series(df, by: list[str], metric: str | None, how: str):
    """按维度聚合，返回 Series（index = 维度组合）。"""
    if how == "count":
        g = df.groupby(by, dropna=False).size()
    else:
        if not metric or metric not in df.columns:
            sys.exit(f"❌ 找不到度量列「{metric}」。可用：{'、'.join(map(str, df.columns))}")
        col = pd.to_numeric(df[metric], errors="coerce")
        fn = {"sum": "sum", "mean": "mean", "max": "max", "min": "min",
              "median": "median", "std": "std", "count": "count"}.get(how)
        if fn is None:
            sys.exit(f"❌ 不支持的聚合：{how}（可用 sum/mean/max/min/median/std/count）")
        g = col.groupby([df[b] for b in by], dropna=False).agg(fn)
    return g


def cmd_agg(args):
    """分组聚合：支持多级维度、更多聚合方式。"""
    need_pandas()
    df = read_any(args.input)
    by = [b.strip() for b in args.by.split(",") if b.strip()]
    for b in by:
        if b not in df.columns:
            sys.exit(f"❌ 找不到维度列「{b}」。可用：{'、'.join(map(str, df.columns))}")
    g = _group_series(df, by, args.metric, args.how)

    # 多级维度：标签用「A / B」拼接
    if len(by) > 1:
        labels = [" / ".join(str(x) for x in (idx if isinstance(idx, tuple) else (idx,)))
                  for idx in g.index]
    else:
        labels = [str(x) for x in g.index]

    pairs = list(zip(labels, [float(v) for v in g.values]))
    if args.sort:
        pairs.sort(key=lambda p: p[1], reverse=(args.sort == "desc"))
    if args.limit:
        pairs = pairs[: args.limit]
    title = args.title or f"{'×'.join(by)} 的 {args.metric or '计数'}（{args.how}）"
    emit(pairs, args.widget, title, args.as_, args.extra)
    return 0


def cmd_rate(args):
    """条件占比：满足条件的行占有效行的百分比（0-100），可直接喂 gauge。"""
    need_pandas()
    df = read_any(args.input)
    col = args.col
    if col not in df.columns:
        sys.exit(f"❌ 找不到列「{col}」。可用：{'、'.join(map(str, df.columns))}")
    s = df[col]
    ops = {
        ">=": lambda a, b: a >= b, ">": lambda a, b: a > b,
        "<=": lambda a, b: a <= b, "<": lambda a, b: a < b,
        "==": lambda a, b: a == b, "!=": lambda a, b: a != b,
    }
    if args.op not in ops:
        sys.exit(f"❌ 运算符要写 >= > <= < == != 之一，收到「{args.op}」")
    op = ops[args.op]

    if args.op in (">=", ">", "<=", "<"):
        num = pd.to_numeric(s, errors="coerce")
        try:
            thr = float(args.val)
        except ValueError:
            sys.exit(f"❌ {args.op} 需要数值阈值，收到「{args.val}」")
        valid = num.notna()
        hit = op(num, thr) & valid
    else:
        txt = s.astype(str)
        valid = s.notna()
        hit = op(txt, str(args.val)) & valid

    def agg_rate(sub_hit, sub_valid):
        n = int(sub_valid.sum())
        return (int(sub_hit.sum()) / n * 100) if n else 0.0

    if args.by:
        by = [b.strip() for b in args.by.split(",") if b.strip()]
        for b in by:
            if b not in df.columns:
                sys.exit(f"❌ 找不到维度列「{b}」")
        keys = df[by].astype(str).agg(" / ".join, axis=1) if len(by) > 1 else df[by[0]].astype(str)
        rows = []
        for k in sorted(keys.unique()):
            m = keys == k
            rows.append((k, agg_rate(hit[m], valid[m])))
        pairs = rows
        title = args.title or f"各{'×'.join(by)}{col} {args.op}{args.val} 占比（%）"
    else:
        pairs = [(f"{col}{args.op}{args.val}", agg_rate(hit, valid))]
        title = args.title or f"{col} {args.op} {args.val} 占比（%）"

    skipped = int((~valid).sum())
    if skipped:
        print(f"# 已跳过 {skipped} 行（空值或无法比较）", file=sys.stderr)
    emit(pairs, args.widget, title, args.as_, args.extra)
    return 0


def cmd_topn(args):
    """Top-N 排名 + 集中度（前 N 占总量多少）。"""
    need_pandas()
    df = read_any(args.input)
    if args.by not in df.columns:
        sys.exit(f"❌ 找不到列「{args.by}」")
    g = _group_series(df, [args.by], args.metric, args.how).sort_values(ascending=False)
    total = float(g.sum()) if args.how in ("sum", "count") else None
    top = g.head(args.n)
    pairs = [(str(k), float(v)) for k, v in top.items()]
    if total and total > 0:
        share = float(top.sum()) / total * 100
        print(f"# 前 {args.n} 项占总体 {share:.1f}%", file=sys.stderr)
    title = args.title or f"{args.by} {args.metric or ''} Top{args.n}".replace("  ", " ")
    emit(pairs, args.widget, title, args.as_, args.extra)
    return 0


def cmd_pivot(args):
    """透视：index × columns 交叉聚合（可喂 heatmap 或 grouped）。"""
    need_pandas()
    df = read_any(args.input)
    for c in (args.index, args.columns):
        if c not in df.columns:
            sys.exit(f"❌ 找不到列「{c}」")
    val = args.values
    if args.how != "count":
        if not val or val not in df.columns:
            sys.exit(f"❌ 找不到度量列「{val}」")
        df[val] = pd.to_numeric(df[val], errors="coerce")
        pt = df.pivot_table(index=args.index, columns=args.columns, values=val,
                            aggfunc={"sum": "sum", "mean": "mean", "max": "max",
                                     "min": "min", "count": "count"}.get(args.how, "sum"),
                            fill_value=0)
    else:
        pt = df.pivot_table(index=args.index, columns=args.columns,
                            values=val if val in df.columns else df.columns[0],
                            aggfunc="count", fill_value=0)
    if args.as_ == "data":
        if args.widget == "heatmap":
            cells = [f"{r}:{c}:{fmt_num(pt.loc[r, c])}"
                     for r in pt.index for c in pt.columns]
            print(",".join(cells))
        else:
            rows = []
            for r in pt.index:
                vals = ":".join(fmt_num(pt.loc[r, c]) for c in pt.columns)
                rows.append(f"{r}:{vals}")
            print(",".join(rows))
        return 0

    if args.widget == "heatmap":
        cells = [f"{r}:{c}:{fmt_num(pt.loc[r, c])}" for r in pt.index for c in pt.columns]
        print(f'$S widget heatmap "{args.title or args.index + " × " + args.columns}" '
              f'"{",".join(cells)}"')
    else:
        series = ",".join(str(c) for c in pt.columns)
        rows = [f"{r}:" + ":".join(fmt_num(pt.loc[r, c]) for c in pt.columns) for r in pt.index]
        print(f'$S widget grouped "{args.title or args.index + " 分组对比"}" '
              f'"{",".join(rows)}" "{series}"')
    return 0


def cmd_trend(args):
    """时间序列的同比 / 环比 / 累计。"""
    need_pandas()
    df = read_any(args.input)
    if args.date not in df.columns:
        sys.exit(f"❌ 找不到日期列「{args.date}」")
    if args.metric not in df.columns:
        sys.exit(f"❌ 找不到度量列「{args.metric}」")
    d = pd.to_datetime(df[args.date], errors="coerce")
    if d.isna().all():
        sys.exit(f"❌ 列「{args.date}」无法解析成日期（示例值：{df[args.date].head(3).tolist()}）")
    val = pd.to_numeric(df[args.metric], errors="coerce")
    freq = {"M": "M", "Q": "Q", "Y": "Y", "W": "W", "D": "D"}.get(args.freq.upper(), "M")
    t = val.groupby(d.dt.to_period(freq)).sum().sort_index()

    if args.as_ != "data":
        print(f"{'期别':<16}{'数值':>12}{'环比':>11}{'同比':>11}")
        print("-" * 50)
    rows = []
    for i, (per, v) in enumerate(t.items()):
        mom = (v / t.iloc[i - 1] - 1) * 100 if i >= 1 and t.iloc[i - 1] else None
        yoy = None
        prev_year = per - (4 if freq == "Q" else 12 if freq == "M" else 1)
        if prev_year in t.index and t[prev_year]:
            yoy = (v / t[prev_year] - 1) * 100
        rows.append((str(per), v, mom, yoy))
        if args.as_ != "data":
            print(f"{str(per):<16}{fmt_num(v):>12}"
                  f"{(f'{mom:+.1f}%' if mom is not None else '—'):>11}"
                  f"{(f'{yoy:+.1f}%' if yoy is not None else '—'):>11}")

    if args.as_ == "data":
        pairs = [(r[0], r[1]) for r in rows]
        emit(pairs, args.widget, args.title or f"{args.metric} 走势", "data")
    else:
        print(f"\n提示：把上面「数值」列喂给图表 →")
        print(f'  $S widget line "{args.title or args.metric + " 走势"}" "'
              + ",".join(f"{r[0]}:{fmt_num(r[1])}" for r in rows) + '"')
    return 0


def cmd_stat(args):
    """描述统计：均值 / 中位数 / 标准差 / 四分位 / 偏度 / 集中度。"""
    need_pandas()
    df = read_any(args.input)
    cols = [c.strip() for c in args.cols.split(",")] if args.cols else \
        [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if not cols:
        sys.exit("❌ 没有可统计的数值列，用 --cols 指定")
    for c in cols:
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        if s.empty:
            continue
        q1, q2, q3 = s.quantile([.25, .5, .75])
        p95, p99 = s.quantile(.95), s.quantile(.99)
        neg = int((s < 0).sum())
        print(f"【{c}】 n={len(s)}")
        print(f"  均值 {fmt_num(s.mean())}   中位 {fmt_num(q2)}   标准差 {fmt_num(s.std())}")
        print(f"  最小 {fmt_num(s.min())}   下四分位 {fmt_num(q1)}   上四分位 {fmt_num(q3)}   最大 {fmt_num(s.max())}")
        # P95/P99 是运维与服务质量的通用口径（延迟、响应时长）
        print(f"  P95 {fmt_num(p95)}   P99 {fmt_num(p99)}")
        top10 = s.nlargest(max(1, len(s) // 10)).sum()
        if s.sum() > 0:
            print(f"  前 10% 占总量 {top10 / s.sum() * 100:.1f}%   偏度 {s.skew():.2f}")
        if neg:
            print(f"  ⚠ 有 {neg} 个负值——若这是耗时/金额类指标，说明数据有脏值，先核实")
        print()
    return 0


# ---------------------------------------------------------------- 入口
def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="prep.py",
        description="dashboard-builder 统计扩展层（pandas）：多源 / 复合指标 / 透视 / 同比环比",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="用 --as widget 直接输出可执行的 dashboard.sh 命令。")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("info", help="看文件结构（列名/类型/可用维度与度量）")
    p.add_argument("--input", required=True)
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("merge", help="多文件纵向合并（列名取并集）")
    p.add_argument("--inputs", nargs="+", required=True)
    p.add_argument("--out")
    p.add_argument("--drop-source", action="store_true", help="不保留来源列")
    p.set_defaults(func=cmd_merge)

    p = sub.add_parser("join", help="两表按键关联")
    p.add_argument("--left", required=True)
    p.add_argument("--right", required=True)
    p.add_argument("--on", required=True)
    p.add_argument("--how", default="left", choices=["left", "inner", "outer"])
    p.add_argument("--out")
    p.set_defaults(func=cmd_join)

    p = sub.add_parser("agg", help="分组聚合（多级维度）")
    p.add_argument("--input", required=True)
    p.add_argument("--by", required=True, help="维度列，多个用逗号")
    p.add_argument("--metric", default="")
    p.add_argument("--how", default="mean",
                   choices=["sum", "mean", "max", "min", "median", "std", "count"])
    p.add_argument("--sort", choices=["asc", "desc"])
    p.add_argument("--limit", type=int)
    p.add_argument("--as", dest="as_", default="data", choices=["data", "widget"])
    p.add_argument("--widget", default="bar")
    p.add_argument("--title", default="")
    p.add_argument("--extra", default="")
    p.set_defaults(func=cmd_agg)

    p = sub.add_parser("rate", help="条件占比 0-100（可直接喂 gauge）")
    p.add_argument("--input", required=True)
    p.add_argument("--col", required=True)
    p.add_argument("--op", required=True)
    p.add_argument("--val", required=True)
    p.add_argument("--by", default="")
    p.add_argument("--as", dest="as_", default="data", choices=["data", "widget"])
    p.add_argument("--widget", default="bar")
    p.add_argument("--title", default="")
    p.add_argument("--extra", default="")
    p.set_defaults(func=cmd_rate)

    p = sub.add_parser("topn", help="Top-N 排名 + 集中度")
    p.add_argument("--input", required=True)
    p.add_argument("--by", required=True)
    p.add_argument("--metric", default="")
    p.add_argument("--how", default="sum",
                   choices=["sum", "mean", "max", "min", "median", "count"])
    p.add_argument("--n", type=int, default=10)
    p.add_argument("--as", dest="as_", default="data", choices=["data", "widget"])
    p.add_argument("--widget", default="bar")
    p.add_argument("--title", default="")
    p.add_argument("--extra", default="")
    p.set_defaults(func=cmd_topn)

    p = sub.add_parser("pivot", help="透视：index × columns 交叉聚合")
    p.add_argument("--input", required=True)
    p.add_argument("--index", required=True)
    p.add_argument("--columns", required=True)
    p.add_argument("--values", default="")
    p.add_argument("--how", default="sum", choices=["sum", "mean", "max", "min", "count"])
    p.add_argument("--widget", default="heatmap", choices=["heatmap", "grouped"])
    p.add_argument("--as", dest="as_", default="data", choices=["data", "widget"])
    p.add_argument("--title", default="")
    p.set_defaults(func=cmd_pivot)

    p = sub.add_parser("trend", help="时间序列：同比 / 环比 / 累计")
    p.add_argument("--input", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--metric", required=True)
    p.add_argument("--freq", default="M", help="M 月 / Q 季 / Y 年 / W 周 / D 日")
    p.add_argument("--as", dest="as_", default="table", choices=["table", "data"])
    p.add_argument("--widget", default="line")
    p.add_argument("--title", default="")
    p.set_defaults(func=cmd_trend)

    p = sub.add_parser("stat", help="描述统计（均值/中位/分位/偏度/集中度）")
    p.add_argument("--input", required=True)
    p.add_argument("--cols", default="")
    p.set_defaults(func=cmd_stat)

    args = ap.parse_args(argv)
    if not getattr(args, "func", None):
        ap.print_help()
        return 0
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
