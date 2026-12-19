#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""《三张清单》检索与专业匹配：重点紧缺 / 改造升级 / 限制撤销专业名单。

《三张清单.xlsx》是 7 省职业教育专业清单的规范化汇总（1403 条，另有安徽「未设置」
参考 578 条，不入总表）：江苏、湖北、吉林、山东、四川（2027 年三类清单）＋
贵州（2026—2027 年重点紧缺，仅一类）＋山西（2026 年鼓励 / 控制名单，原文口径）。
它是清单型依据，不是政策全文：点的是专业名，没有文号与成文日期，引用时写"待核"
并回原件补全；每行的规范来源名称见 N 列，文号/地址/原文件名见工作簿「数据来源」表。

为什么需要它：阶段一要把在办专业与拟设专业逐条对上省级清单，手工检索容易漏；
省 × 层次边界又极容易踩坑——**四川清单只有高职专科，中职 0 条**（中职仅湖北
27 条，属外省），一旦把四川高职清单用到中职专业上，整条依据链都是错的。脚本
按数据说话：要哪省哪层就只返回哪省哪层，查不到时明确提示"数据边界"而不是
"无清单记录"。

用法：
  python scripts/query_policy_lists.py --stats
  python scripts/query_policy_lists.py --province 四川 --type 重点紧缺 --keyword 智能
  python scripts/query_policy_lists.py --match 专业清单.txt --province 四川 --level 高职专科
  python scripts/query_policy_lists.py --match 专业清单.txt --out 匹配结果.json --format json
  python scripts/query_policy_lists.py --xlsx other.xlsx --stats

依赖：openpyxl
"""
import argparse
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_XLSX = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "三张清单.xlsx"
)

SHEET_MAIN = "专业调整总表"
SHEET_REF = "安徽未设置专业参考"

# 转向类型 → 对照表怎么填（与 references/stage-policy-map.md、references/policy-lists.md 一致）
TYPE_RULES = {
    "重点紧缺": {
        "nature": "支持",
        "strength": "强",
        "usage": "可作保留、新增、转设、组群的政策依据（清单点名到专业名）",
        "avoid": "不能外推到未列名的相近方向；不能跨省、跨层次套用",
    },
    "改造升级": {
        "nature": "支持",
        "strength": "强",
        "usage": "支撑“保留改造 / 升级”，用于课程、实训、师资改造论证",
        "avoid": "指向已有专业的升级，不能拿来支持“新设”该专业",
    },
    "限制撤销": {
        "nature": "限制",
        "strength": "—",
        "usage": "进“约束”栏：撤销 / 停招该专业需充分论证并与在校生过渡一并写",
        "avoid": "不是“支持保留”，不能加分；也不是“禁止撤销”，不得写成“不得撤销”",
    },
    "鼓励": {
        "nature": "支持",
        "strength": "强",
        "usage": "山西口径：原文《鼓励名单（2026版）》，鼓励增设；作支持增设 / 保留的省级依据",
        "avoid": "原文不叫“重点紧缺”，引用须写原文名单名；不得与“重点紧缺”混称",
    },
    "控制": {
        "nature": "限制",
        "strength": "—",
        "usage": "山西口径：原文《控制名单（2026版）》，按开设院校数控制布点（布点>15只减不增、>10严控增量）；进约束 / 风险栏",
        "avoid": "不是“支持保留”，不是“限制撤销”，也不是“禁止撤销”；不得引作撤销依据",
    },
    "未设置（参考）": {
        "nature": "不入表",
        "strength": "—",
        "usage": "仅作布局参考（同类地区未布点）",
        "avoid": "不是政策依据；安徽不是四川，不得写进对照表依据栏",
    },
}

TYPE_ORDER = ["重点紧缺", "改造升级", "限制撤销", "鼓励", "控制"]

# 表头别名 → 规范字段（容忍后续换版时列顺序或写法微调）
COLS = {
    "省份": "province",
    "职业教育层次": "level",
    "转向类型": "type",
    "专业大类代码": "cat_code",
    "专业大类": "cat",
    "专业类别代码": "cls_code",
    "专业类别（专业类）": "cls",
    "专业类": "cls",
    "专业代码": "code",
    "专业名称": "name",
    "专业方向": "direction",
    "服务产业/领域": "industry",
    "备注": "note",
    "数据来源文件": "source_file",   # 旧表头（v1.4 之前）
    "数据来源": "source_file",       # 现行表头（规范清单名称，不指向本机文件）
}


def s(v):
    return "" if v is None else str(v).strip()


def load_rows(path):
    """读取总表与参考表，返回 (main_rows, ref_rows)。字段统一为英文键。"""
    if not os.path.isfile(path):
        raise SystemExit("找不到《三张清单》工作簿：%s" % path)
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise SystemExit("缺少 openpyxl：pip install openpyxl")
    wb = load_workbook(path, read_only=True, data_only=True)
    if SHEET_MAIN not in wb.sheetnames:
        raise SystemExit("工作簿里没有 %s 工作表（现有：%s）" % (SHEET_MAIN, "、".join(wb.sheetnames)))

    def read_sheet(name):
        if name not in wb.sheetnames:
            return []
        ws = wb[name]
        it = ws.iter_rows(values_only=True)
        try:
            header = next(it)
        except StopIteration:
            return []
        idx = {}
        for i, h in enumerate(header):
            key = COLS.get(s(h))
            if key and key not in idx:
                idx[key] = i
        missing = [k for k in ("province", "level", "type", "code", "name") if k not in idx]
        if missing:
            raise SystemExit("%s 表头缺列：%s" % (name, "、".join(missing)))
        out = []
        for row in it:
            if not any(v not in (None, "") for v in row):
                continue
            rec = {}
            for k, i in idx.items():
                rec[k] = s(row[i]) if i < len(row) else ""
            rec["code"] = rec["code"].upper()
            rec["_sheet"] = name
            rec["_row"] = len(out) + 2  # 对应 Excel 行号（表头占第 1 行）
            out.append(rec)
        return out

    main = read_sheet(SHEET_MAIN)
    ref = read_sheet(SHEET_REF)
    wb.close()
    return main, ref


def level_match(rec_level, want):
    """层次过滤：'高职专科、职业本科' 这类合并层次，任一命中即算。"""
    if not want:
        return True
    parts = [p.strip() for p in rec_level.replace("/", "、").split("、") if p.strip()]
    return want in rec_level or want in parts


def coverage(rows):
    """省 → 层次 → 类型 计数。"""
    cov = {}
    for r in rows:
        p = r["province"] or "（空）"
        lv = r["level"] or "（未标注）"
        tp = r["type"] or "（空）"
        cov.setdefault(p, {}).setdefault(lv, {})
        cov[p][lv][tp] = cov[p][lv].get(tp, 0) + 1
    return cov


def boundary_notes(rows, provinces=None, level=None):
    """把数据里真实的省 × 层次边界写成提示（不写死结论，按数据生成）。"""
    notes = []
    provs = provinces or sorted({r["province"] for r in rows if r["province"]})

    def has(p, lv):
        return any(r["province"] == p and level_match(r["level"], lv) for r in rows)

    no_zz = [p for p in provs if not has(p, "中职")]
    no_bk = [p for p in provs if not has(p, "职业本科")]
    if "四川" in provs:
        notes.append(
            "⚠ 四川清单只覆盖高职专科（250 条，无中职、无职业本科）——广元中职不得引用四川清单作依据，"
            "中职走政策库（01/02 号规则条款 + 市级产业文件），三张清单只能作外省趋势参照。"
        )
        no_zz = [p for p in no_zz if p != "四川"]
        no_bk = [p for p in no_bk if p != "四川"]
    if no_zz:
        notes.append("⚠ %s 清单不含中职层次，中职专业不得套用（中职层次全国仅湖北 27 条，且属外省，只能作参照）。"
                     % "、".join(no_zz))
    if no_bk:
        notes.append("· %s 清单未覆盖职业本科（只有高职专科）。" % "、".join(no_bk))
    if any(r["type"] in ("鼓励", "控制") for r in rows if (not provinces or r["province"] in provs)):
        notes.append(
            "⚠ 山西 2026 为“控制名单 / 鼓励名单”口径（非规范三类清单）：鼓励→支持类（可作增设依据）；"
            "控制→约束类（控制布点，不等于限制撤销，不得作撤销依据）；引用须写原文名单名。"
        )
    if any(r["province"] == "贵州" for r in rows) and ("贵州" in provs if provinces else True):
        notes.append(
            "· 贵州只有《高等职业院校重点紧缺专业清单（2026—2027年）》一张（高职专科 70 + 职业本科 21，"
            "按 9 个重点产业领域分组），无改造升级 / 限制撤销清单。"
        )
    if level == "中职" and all(not has(p, "中职") for p in provs):
        if not (provs == ["湖北"]):
            notes.append("⚠ 所选范围（%s）在数据中没有中职记录：这是省 × 层次的数据边界，不是“无清单记录”。"
                         % "、".join(provs))
    return notes


def coverage_table(rows, ref_rows):
    """省 × 层次 计数矩阵（Markdown 表）。层次按原值分列，合计必须等于总行数。"""
    cols = ["中职", "高职专科", "高职专科、职业本科", "职业本科", "未标注"]
    lines = ["| 省份 | " + " | ".join(cols) + " | 合计 |",
             "|---|" + "---:|" * (len(cols) + 1)]
    for p in sorted({r["province"] for r in rows if r["province"]}):
        cnt = {c: 0 for c in cols}
        for r in rows:
            if r["province"] != p:
                continue
            lv = r["level"] or "未标注"
            cnt[lv if lv in cnt else "未标注"] += 1
        lines.append("| %s | %s | %d |" % (p, " | ".join(str(cnt[c]) for c in cols), sum(cnt.values())))
    tot = {c: 0 for c in cols}
    for r in rows:
        lv = r["level"] or "未标注"
        tot[lv if lv in tot else "未标注"] += 1
    lines.append("| **合计** | %s | %d |" % (" | ".join(str(tot[c]) for c in cols), sum(tot.values())))
    if ref_rows:
        rz = sum(1 for r in ref_rows if r["level"] == "中职")
        rg = sum(1 for r in ref_rows if r["level"] == "高职专科")
        lines.append("| 安徽（未设置参考，不入总表） | %d | %d | 0 | 0 | 0 | %d |" % (rz, rg, len(ref_rows)))
    return "\n".join(lines)


def filter_rows(rows, province=None, level=None, typ=None, keyword=None):
    out = []
    for r in rows:
        if province and r["province"] not in province:
            continue
        if level and not level_match(r["level"], level):
            continue
        if typ and r["type"] != typ:
            continue
        if keyword:
            hay = " ".join([r.get("name", ""), r.get("code", ""), r.get("direction", ""),
                            r.get("industry", ""), r.get("cat", ""), r.get("cls", "")])
            if keyword not in hay:
                continue
        out.append(r)
    return out


def md_table(rows, with_rule=False):
    """把记录打成 Markdown 表。"""
    if not rows:
        return "（无记录）"
    if with_rule:
        head = "| 省 | 层次 | 类型 | 代码 | 专业名称 | 对应性质 | 强度 | 用法 / 不能怎么用 |"
        sep = "|---|---|---|---|---|---|---|---|"
        lines = [head, sep]
        for r in rows:
            rule = TYPE_RULES.get(r["type"], {})
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s ／ %s |" % (
                r["province"], r["level"] or "—", r["type"], r["code"], r["name"],
                rule.get("nature", "—"), rule.get("strength", "—"),
                rule.get("usage", "—"), rule.get("avoid", "—"),
            ))
        return "\n".join(lines)
    head = "| 省 | 层次 | 类型 | 代码 | 专业名称 | 专业大类 | 专业类 | 方向 / 服务产业 | 备注 |"
    sep = "|---|---|---|---|---|---|---|---|---|"
    lines = [head, sep]
    for r in rows:
        extra = " / ".join(x for x in (r.get("direction", ""), r.get("industry", "")) if x)
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["province"], r["level"] or "—", r["type"], r["code"], r["name"],
            r.get("cat", ""), r.get("cls", ""), extra, (r.get("note", "") or "")[:36],
        ))
    return "\n".join(lines)


def do_stats(rows, ref_rows, as_json):
    cov = coverage(rows)
    src = {}
    for r in rows:
        key = (r["source_file"] or "（未记）")
        src[key] = src.get(key, 0) + 1
    if as_json:
        print(json.dumps({
            "total": len(rows),
            "by_province": {p: sum(n for d in lv.values() for n in d.values()) for p, lv in cov.items()},
            "by_type": {t: sum(1 for r in rows if r["type"] == t) for t in TYPE_ORDER},
            "coverage": cov,
            "reference_rows": len(ref_rows),
            "sources": src,
            "boundary_notes": boundary_notes(rows),
        }, ensure_ascii=False, indent=2))
        return
    print("《三张清单》概览：总表 %d 条，未设置参考 %d 条\n" % (len(rows), len(ref_rows)))
    print(coverage_table(rows, ref_rows))
    print("\n按转向类型：" + "、".join("%s %d" % (t, sum(1 for r in rows if r["type"] == t)) for t in TYPE_ORDER))
    print("\n数据来源（规范清单名称，%d 个）：" % len(src))
    for k, v in sorted(src.items(), key=lambda x: -x[1]):
        print("  %4d  %s" % (v, k))
    notes = boundary_notes(rows)
    if notes:
        print("\n使用边界：")
        for n in notes:
            print("  " + n)


def match_items(items, rows, province=None, level=None, typ=None):
    """逐条专业名/代码匹配。返回 (matched_list, unmatched)。"""
    out, unmatched = [], []
    for raw in items:
        q = raw.strip()
        if not q:
            continue
        q_code = q.upper()
        if q_code.replace("K", "").isdigit() and len(q_code) >= 6:
            hits = [r for r in rows if r["code"] == q_code]
        else:
            hits = [r for r in rows if r["name"] == q]
            if not hits:
                # 容错：去掉括号里的方向后缀再试一次（如 “现代通信技术（DICT方向）”）
                base = q.split("（")[0].split("(")[0].strip()
                if base and base != q:
                    hits = [r for r in rows if r["name"] == base]
        hits = filter_rows(hits, province=province, level=level, typ=typ)
        if hits:
            for r in hits:
                out.append({"query": q, "match": r, "rule": TYPE_RULES.get(r["type"], {})})
        else:
            unmatched.append(q)
    return out, unmatched


def do_match(items, rows, ref_rows, province, level, typ, fmt, out_path):
    matched, unmatched = match_items(items, rows, province, level, typ)
    notes = boundary_notes(rows, provinces=province, level=level)
    # 参考表也单独比对（只提示，不算政策依据）
    ref_hits = []
    for raw in items:
        q = raw.strip()
        if not q:
            continue
        for r in ref_rows:
            if r["name"] == q or r["code"] == q.upper():
                ref_hits.append({"query": q, "match": r, "rule": TYPE_RULES.get(r["type"], {})})

    summary = {
        "source": "assets/三张清单.xlsx",
        "filters": {"province": province or "全部", "level": level or "全部", "type": typ or "全部"},
        "matched": len(matched),
        "unmatched": unmatched,
        "boundary_notes": notes,
        "items": [
            {
                "query": m["query"],
                "province": m["match"]["province"],
                "level": m["match"]["level"],
                "type": m["match"]["type"],
                "code": m["match"]["code"],
                "name": m["match"]["name"],
                "category": m["match"].get("cat", ""),
                "class": m["match"].get("cls", ""),
                "direction": m["match"].get("direction", ""),
                "industry": m["match"].get("industry", ""),
                "note": m["match"].get("note", ""),
                "source_file": m["match"].get("source_file", ""),
                "sheet_row": m["match"].get("_row"),
                "map_to_matrix": m["rule"],
            }
            for m in matched
        ],
        "reference_only_hits_anhui": [
            {"query": x["query"], "level": x["match"]["level"], "code": x["match"]["code"],
             "name": x["match"]["name"], "type": x["match"]["type"]}
            for x in ref_hits
        ],
    }

    if fmt == "json":
        text = json.dumps(summary, ensure_ascii=False, indent=2)
    else:
        lines = ["# 专业 × 三张清单 匹配结果", ""]
        lines.append("- 过滤条件：省=%s，层次=%s，类型=%s" % (
            summary["filters"]["province"] or "全部",
            summary["filters"]["level"], summary["filters"]["type"]))
        lines.append("- 命中 %d 条，未命中 %d 条" % (len(matched), len(unmatched)))
        for n in notes:
            lines.append("- " + n)
        lines.append("")
        if matched:
            lines.append("## 命中（按专业）")
            cur = None
            for m in matched:
                r = m["match"]
                if m["query"] != cur:
                    cur = m["query"]
                    lines.append("\n**%s**" % cur)
                rule = m["rule"]
                lines.append("- %s｜%s｜%s｜%s｜%s（总表第 %s 行）｜性质=%s 强度=%s — %s（%s）" % (
                    r["province"], r["level"] or "—", r["type"], r["code"], r["name"], r.get("_row", "?"),
                    rule.get("nature", "—"), rule.get("strength", "—"),
                    rule.get("usage", "—"), rule.get("avoid", "—")))
        else:
            lines.append("## 命中\n（无）")
        if unmatched:
            lines.append("\n## 未命中")
            lines.append("、".join(unmatched))
            lines.append("\n未命中 ≠ 无需求：只表示未出现在所选省/层次/类型的清单里。")
        if ref_hits:
            lines.append("\n## 另见安徽「未设置」参考（仅参考，不入对照表依据栏）")
            for x in ref_hits:
                r = x["match"]
                lines.append("- %s｜%s｜%s｜%s" % (r["level"], r["type"], r["code"], r["name"]))
        text = "\n".join(lines)

    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("已写入 %s（命中 %d / 未命中 %d）" % (out_path, len(matched), len(unmatched)))
    else:
        print(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description="《三张清单》检索与专业匹配（省 × 层次 × 转向类型）")
    ap.add_argument("--xlsx", default=DEFAULT_XLSX, help="三张清单.xlsx 路径（默认技能 assets 内）")
    ap.add_argument("--stats", action="store_true", help="打印概览（省×层次×类型计数、来源文件、边界提示）")
    ap.add_argument("--province", help="省份，逗号分隔：四川 或 四川,湖北")
    ap.add_argument("--level", help="层次：中职 / 高职专科 / 职业本科")
    ap.add_argument("--type", dest="typ", choices=TYPE_ORDER, help="转向类型")
    ap.add_argument("--keyword", help="关键词（专业名/代码/方向/产业/大类）")
    ap.add_argument("--match", metavar="FILE", help="专业清单文件（每行一个专业名或代码）；- 表示标准输入")
    ap.add_argument("--format", choices=("md", "json"), default=None, help="输出格式（默认 md，--out .json 自动 json）")
    ap.add_argument("--out", help="输出文件路径（不给则打印到终端）")
    a = ap.parse_args(argv)

    paths = []
    if a.province:
        paths = [p.strip() for p in a.province.replace("，", ",").split(",") if p.strip()]
    rows, ref_rows = load_rows(a.xlsx)

    if not (a.stats or a.match or a.province or a.level or a.typ or a.keyword):
        # 默认打印概览，避免空跑
        do_stats(rows, ref_rows, as_json=False)
        return 0

    if a.stats:
        fmt = a.format or ("json" if (a.out or "").lower().endswith(".json") else "md")
        if fmt == "json" or a.out:
            cov = coverage(rows)
            src = {}
            for r in rows:
                key = r["source_file"] or "（未记）"
                src[key] = src.get(key, 0) + 1
            payload = {
                "total": len(rows),
                "by_province": {p: sum(n for d in lv.values() for n in d.values()) for p, lv in cov.items()},
                "by_type": {t: sum(1 for r in rows if r["type"] == t) for t in TYPE_ORDER},
                "coverage": cov,
                "reference_rows": len(ref_rows),
                "sources": src,
                "boundary_notes": boundary_notes(rows),
            }
            text = json.dumps(payload, ensure_ascii=False, indent=2) if fmt == "json" else (
                coverage_table(rows, ref_rows) + "\n\n" + "\n".join(boundary_notes(rows)))
            if a.out:
                open(a.out, "w", encoding="utf-8").write(text + "\n")
                print("已写入 %s" % a.out)
            else:
                print(text)
        else:
            do_stats(rows, ref_rows, as_json=False)
        if not a.match and not (a.keyword or a.province or a.level or a.typ):
            return 0

    if a.match:
        if a.match == "-":
            items = [l.strip() for l in sys.stdin if l.strip() and not l.strip().startswith("#")]
        else:
            if not os.path.isfile(a.match):
                raise SystemExit("找不到专业清单文件：%s" % a.match)
            with open(a.match, encoding="utf-8-sig") as f:
                items = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
        fmt = a.format or ("json" if (a.out or "").lower().endswith(".json") else "md")
        do_match(items, rows, ref_rows, paths, a.level, a.typ, fmt, a.out)
        return 0

    hits = filter_rows(rows, province=paths, level=a.level, typ=a.typ, keyword=a.keyword)
    fmt = a.format or ("json" if (a.out or "").lower().endswith(".json") else "md")
    if fmt == "json":
        items = []
        for r in hits:
            d = {k: r.get(k, "") for k in ("province", "level", "type", "cat_code", "cat", "cls_code",
                                           "cls", "code", "name", "direction", "industry", "note", "source_file")}
            d["map_to_matrix"] = TYPE_RULES.get(r["type"], {})
            items.append(d)
        text = json.dumps(items, ensure_ascii=False, indent=2)
    else:
        notes = boundary_notes(rows, provinces=paths, level=a.level) if paths else []
        text = "\n".join(["# 命中 %d 条" % len(hits), ""] + (["- " + n for n in notes] + [""] if notes else [])
                         + [md_table(hits, with_rule=False)])
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text + "\n")
        print("已写入 %s（%d 条）" % (a.out, len(hits)))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
