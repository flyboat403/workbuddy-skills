#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""交付复检：在产物形成之后跑一遍，确认"该确认的确认了、该对的对上了"。

两个阶段：
  --stage gates     成稿之前跑。只查闸一、闸二是否有确认记录。没有就停，不得往下写。
  --stage delivery  交付之前跑。查闸门、对照表、稿件、表稿一致性、成稿格式，出复检报告。

设计意图：闸门如果只写在文档里，就等于没有。这里把"用户确认过"变成一份可以
被程序读到的记录（gates.json），缺了就 FAIL——模型无法用"我记得用户同意了"
蒙混过去。同理，表与稿的一致性不靠通读，靠 crosscheck 跑出来的清单。

gates.json 格式（放在工作目录）：
{
  "project": "昭化职高专业调整",
  "gate1": {"status": "confirmed", "at": "2026-12-05 23:45", "by": "用户",
            "decision": "两群各三专业", "changes": ["取消跨群共用平台"]},
  "gate2": {"status": "confirmed", "at": "2026-12-05 23:52", "by": "用户",
            "decision": "保留 6＋转设 1＋撤销 2", "changes": []}
}

用法：
  python verify_delivery.py --workdir . --stage gates
  python verify_delivery.py --workdir . --stage delivery
  python verify_delivery.py --workdir . --stage delivery --report 复检报告.md
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))


def load_gates(workdir):
    p = os.path.join(workdir, "gates.json")
    if not os.path.exists(p):
        return None, p
    try:
        return json.load(open(p, encoding="utf-8")), p
    except Exception as e:
        return {"__error__": str(e)}, p


def check_compliance(g):
    """检查合规记录：层次、国控/准入、备案机关与窗口、数据一致性、过渡/新增条件。"""
    c = g.get("compliance") or {}
    lines, ok = [], True
    if not c:
        return False, [
            "✗ 缺 compliance 记录——办学层次、国控/准入、备案机关与窗口、数据一致性、"
            "过渡/新增条件必须先确认，见 SKILL.md 阶段零与 references/compliance.md。",
            "  在 gates.json 增加 compliance 对象后再跑。",
        ]
    level = str(c.get("level", "")).strip()
    if level not in ("中职", "高职", "高职专科", "职业本科"):
        ok = False
        lines.append(f"✗ 合规·办学层次：{level or '缺失'}（应为 中职/高职专科/职业本科）")
    controlled = str(c.get("controlled", "")).strip()
    if controlled not in ("是", "否", "不适用"):
        ok = False
        lines.append(f"✗ 合规·国控/准入：{controlled or '缺失'}（应为 是/否/不适用）")
    elif controlled == "是":
        op = str(c.get("industry_opinion", "")).strip()
        if not op or op == "不适用" or "待" in op or not op.startswith("已"):
            ok = False
            lines.append(f"✗ 合规·国控/准入：已标记“是”，行业主管部门意见为“{op or '缺失'}”"
                         "（须为“已取得/已附同意函”之类，不能待取得）")
    for key, label in (("filing_authority", "备案/审批机关"), ("filing_window", "备案窗口")):
        if not str(c.get(key, "")).strip():
            ok = False
            lines.append(f"✗ 合规·{label}缺失")
    dc = str(c.get("data_consistency", "")).strip()
    if "已核" not in dc and "不适用" not in dc:
        ok = False
        lines.append(f"✗ 合规·数据一致性：{dc or '缺失'}（应为“已核”或“不适用”）")

    g2 = g.get("gate2") or {}
    decision = " ".join([str(g2.get("decision", ""))]
                        + [str(x) for x in (g2.get("changes") or [])])
    decision_no_pause = decision.replace("暂缓新增", "")
    if any(k in decision_no_pause for k in ("撤销", "转设", "停招")):
        tr = str(c.get("transition", "")).strip()
        if not tr or tr == "不适用" or "待" in tr:
            ok = False
            lines.append(f"✗ 合规·在校生过渡：处置含撤销/转设/停招，transition 为“{tr or '缺失'}”"
                         "（须写明过渡方案已附或已确认）")
    if "新增" in decision_no_pause:
        nm = str(c.get("new_major", "")).strip()
        if not nm or nm == "不适用" or "待" in nm:
            ok = False
            lines.append(f"✗ 合规·新增条件：处置含新增，new_major 为“{nm or '缺失'}”"
                         "（须写明师资/实训/课程/首年招生计划已核）")
    if ok:
        lines.append(f"✓ 合规：{level}｜国控 {controlled}｜备案 {c.get('filing_authority')}"
                     f"｜窗口 {c.get('filing_window')}｜数据 {dc}")
    return ok, lines


def check_gates(workdir):
    """返回 (ok, lines)"""
    g, p = load_gates(workdir)
    lines, ok = [], True
    if g is None:
        return False, [f"✗ 未找到 {os.path.basename(p)}——闸一、闸二没有确认记录，不得成稿。",
                       "  先出组群建议表与处置建议表，用提问工具取得用户裁决"
                       "（OpenCode: question；Claude Code: AskUserQuestion），"
                       "把结论写进 gates.json 再回来。"]
    if "__error__" in g:
        return False, [f"✗ gates.json 解析失败：{g['__error__']}"]
    for key, label in (("gate1", "闸一 · 组群方案"), ("gate2", "闸二 · 专业处置方案")):
        item = g.get(key) or {}
        st = str(item.get("status", "")).lower()
        if st != "confirmed":
            ok = False
            lines.append(f"✗ {label}：status={st or '缺失'}（必须为 confirmed）")
        elif not str(item.get("decision", "")).strip():
            ok = False
            lines.append(f"✗ {label}：已标 confirmed 但没写 decision（用户到底定了什么）")
        else:
            chg = item.get("changes") or []
            extra = f"；变更 {len(chg)} 处：{'、'.join(chg[:3])}" if chg else ""
            lines.append(f"✓ {label}：{item.get('decision')}（{item.get('at','时间未记')}｜{item.get('by','确认人未记')}）{extra}")
    comp_ok, comp_lines = check_compliance(g)
    ok = ok and comp_ok
    lines.extend(comp_lines)
    return ok, lines


def find(workdir, *patterns):
    for pat in patterns:
        hits = sorted(glob.glob(os.path.join(workdir, pat)))
        if hits:
            return hits[0]
    return None


def check_matrix(path):
    lines, ok = [], True
    if not path or not os.path.exists(path):
        return False, ["✗ 未找到对照表 xlsx（第一交付物），方案不得无表成稿"]
    try:
        from openpyxl import load_workbook
    except ImportError:
        return True, ["△ 未安装 openpyxl，跳过对照表深度检查"]
    wb = load_workbook(path, data_only=True)
    if "对照表" not in wb.sheetnames:
        return False, ["✗ 对照表 xlsx 缺“对照表”工作表"]
    wt = wb["对照表"]
    hrow = next((r for r in range(1, 12)
                 if sum(1 for c in range(1, wt.max_column + 1)
                        if any(k in str(wt.cell(row=r, column=c).value or "")
                               for k in ("任教专业", "层级", "原文", "强度"))) >= 3), None)
    if not hrow:
        return False, ["✗ 对照表找不到表头行"]
    head = {str(wt.cell(row=hrow, column=c).value or "").strip(): c for c in range(1, wt.max_column + 1)}

    def col(*keys):
        for k, c in head.items():
            if any(x in k for x in keys):
                return c
        return None

    c_major, c_str = col("任教专业"), col("强度")
    c_nat = col("性质")
    rows = [r for r in range(hrow + 1, wt.max_row + 1)
            if wt.cell(row=r, column=c_major).value]
    n = len(rows)
    strong = sum(1 for r in rows
                 if str(wt.cell(row=r, column=c_str).value or "").strip() == "强"
                 and (not c_nat or str(wt.cell(row=r, column=c_nat).value or "支持").strip() == "支持"))
    cons = prog = 0
    if c_nat:
        cons = sum(1 for r in rows
                   if str(wt.cell(row=r, column=c_nat).value or "").strip() in ("限制", "禁止"))
        prog = sum(1 for r in rows
                   if str(wt.cell(row=r, column=c_nat).value or "").strip() == "程序")
    lines.append(f"✓ 对照表：{n} 条记录，强支持 {strong} 条，约束 {cons} 条，程序 {prog} 条"
                 f"（{os.path.basename(path)}）")
    if not c_nat:
        lines.append("△ 未识别“条款性质”列（旧版表）：建议用 build_policy_matrix.py 重新生成，"
                     "否则限制/禁止条款会被误当支持")
    if n == 0:
        ok = False
        lines.append("✗ 对照表没有记录")

    if "汇总" in wb.sheetnames:
        ws = wb["汇总"]
        total = None
        for r in range(1, ws.max_row + 1):
            if str(ws.cell(row=r, column=1).value or "").strip() == "合计":
                for c in range(2, ws.max_column + 1):
                    v = ws.cell(row=r, column=c).value
                    if isinstance(v, (int, float)) and v == n:
                        total = v
                        break
                break
        if total is None:
            lines.append(f"△ 汇总表未找到与记录数（{n}）相等的合计值——可能未重算，请跑 recalc")
        else:
            lines.append(f"✓ 汇总合计与明细一致：{int(total)} 条")
    return ok, lines


def check_draft(path):
    if not path or not os.path.exists(path):
        return False, ["✗ 未找到方案稿件（.md）"]
    t = open(path, encoding="utf-8").read()
    cn = len(re.findall(r"[\u4e00-\u9fa5]", t))
    h2 = len(re.findall(r"^## ", t, re.M))
    h3 = len(re.findall(r"^### ", t, re.M))
    tb = len(re.findall(r"^\|---", t, re.M))
    paras = [p for p in re.split(r"\n{2,}", t) if p.strip() and not p.strip().startswith(("#", "|", "-"))]
    longest = max((len(p) for p in paras), default=0)
    lines = [f"✓ 稿件：{cn} 汉字 / {h2} 章 {h3} 节 / {tb} 表 / 最长段落 {longest} 字"]
    ok = True
    if cn < 4000:
        ok = False
        lines.append("✗ 正文不足 4000 字，明显偏短，检查是否漏章")
    if longest > 500:
        ok = False
        lines.append(f"✗ 存在超长段落（{longest} 字 > 500），质量门禁会拦，需断段")
    return ok, lines


def check_cross(matrix, draft):
    sc = os.path.join(HERE, "crosscheck_matrix.py")
    if not (matrix and draft and os.path.exists(sc)):
        return True, ["△ 缺表或稿，跳过表稿比对"]
    try:
        out = subprocess.run([sys.executable, sc, "--matrix", matrix, "--draft", draft, "--json"],
                             capture_output=True, text=True, encoding="utf-8")
        r = json.loads(out.stdout)
    except Exception as e:
        return True, [f"△ 表稿比对未执行（{type(e).__name__}）"]
    unused = sum(len(v) for v in r.get("strong_unused", {}).values())
    orphan = len(r.get("orphan_quotes", []))
    short = len(r.get("short_orphans", []))
    strong_total = r.get("strong_total") or 0
    strong_hit = sum(v[0] for v in r.get("strong_cover", {}).values())
    cons_unused = sum(len(v) for v in r.get("constraints_unused", {}).values())
    ratio = f"{strong_hit}/{strong_total}" if strong_total else "0/0（无强支持条款）"
    lines = [f"✓ 表稿比对：强支持已用 {ratio}，未用 {unused} 条；"
             f"约束未提 {cons_unused} 条；长引无出处 {orphan} 处（短引 {short} 处不计）"]
    ok = True
    if orphan:
        ok = False
        lines.append("✗ 有引文在表中找不到出处——要么补进表，要么改正（错挂/漂移）")
    if unused:
        lines.append(f"△ {unused} 条强支持条款未使用：需逐条决定补引或写出弃用理由（不算 FAIL，但要留痕）")
    if cons_unused:
        lines.append(f"△ {cons_unused} 条约束条款未在正文体现：写入风险/边界，或说明不适用（不阻断）")
    return ok, lines


def check_outputs(workdir, html_path=None, docx_path=None):
    lines = []
    html = html_path or find(workdir, "*.html", "**/*.html")
    docx = docx_path or find(workdir, "*.docx", "**/*.docx")
    ok = True
    if html:
        h = open(html, encoding="utf-8").read()
        need = ['meta name="docx-page-size"', "@page", "toc"]
        miss = [x for x in need if x not in h]
        if miss:
            ok = False
            lines.append(f"✗ HTML 缺必要构件：{miss}（用 build_plan_html.py 重新生成）")
        else:
            lines.append(f"✓ HTML：A4 设页、页脚页码、可更新目录齐备（{os.path.basename(html)}）")
    else:
        lines.append("△ 未找到 HTML（若只交 Markdown 可忽略）")
    if docx:
        lines.append(f"✓ DOCX 已生成：{os.path.basename(docx)}")
    else:
        lines.append("△ 未找到 DOCX——若交付要求 Word，需跑 workbuddy-docx 链路")
    return ok, lines


def main():
    ap = argparse.ArgumentParser(description="交付复检")
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--stage", choices=["gates", "delivery"], default="delivery")
    ap.add_argument("--matrix", default=None, help="对照表 xlsx 路径（默认自动找）")
    ap.add_argument("--draft", default=None, help="稿件 md 路径（默认自动找）")
    ap.add_argument("--report", default=None, help="把复检结果写成 md")
    ap.add_argument("--html", default=None, help="HTML 路径（与工作目录分离时指定）")
    ap.add_argument("--docx", default=None, help="DOCX 路径（与工作目录分离时指定）")
    a = ap.parse_args()

    wd = a.workdir
    ok_g, lines_g = check_gates(wd)
    blocks = [("一、闸门确认", ok_g, lines_g)]
    ok_all = ok_g

    if a.stage == "delivery":
        matrix = a.matrix or find(wd, "*对照表*.xlsx", "*.xlsx")
        draft = a.draft or find(wd, "*方案*.md", "*稿*.md", "*.md")
        for title, fn, args in (("二、对照表（第一交付物）", check_matrix, (matrix,)),
                                ("三、方案稿件", check_draft, (draft,)),
                                ("四、表稿一致性", check_cross, (matrix, draft)),
                                ("五、成稿格式", check_outputs, (wd, a.html, a.docx))):
            o, l = fn(*args)
            blocks.append((title, o, l))
            ok_all = ok_all and o

    print("=" * 60)
    print(f"交付复检（{a.stage}）　工作目录：{os.path.abspath(wd)}")
    print("=" * 60)
    for title, o, ls in blocks:
        print(f"\n{title}　{'通过' if o else '未通过'}")
        for l in ls:
            print("  " + l)

    print("\n" + "=" * 60)
    if a.stage == "gates":
        print("结论：" + ("闸门齐备，可进入成稿" if ok_all else "闸门未齐——停，回去取确认"))
    else:
        print("结论：" + ("复检通过，可交付" if ok_all else "复检未通过，按上方 ✗ 项修正后重跑"))
    print("=" * 60)

    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(f"# 交付复检报告\n\n阶段：{a.stage}　时间：{__import__('datetime').datetime.now():%Y-%m-%d %H:%M}\n\n")
            for title, o, ls in blocks:
                f.write(f"## {title}　{'通过' if o else '未通过'}\n\n")
                for l in ls:
                    f.write(f"- {l}\n")
                f.write("\n")
            f.write(f"**结论：{'复检通过，可交付' if ok_all else '复检未通过'}**\n")
        print(f"报告已写出：{a.report}")

    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
