#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成《专业课与政策条款对照表》xlsx（三表：汇总 / 对照表 / 说明）。

为什么要有它：这份表是整份调整方案的地基，也是交付物之一。手工搓一遍要
两三个小时，而且每加一份政策文件就得重排一次公式与条件格式。脚本化之后，
换学校、加文件、改层级，都是改一份 JSON 再跑一遍的事。

三张表的职责：
  对照表——证据本体。一条记录＝一个"条款×专业"接口，十列，原文逐字引用。
  汇总  ——按专业统计各层级条款数与强中弱分布，全部用 COUNTIFS 跨表引用，
           改明细自动更新，不会出现"合计与行数对不上"。
  说明  ——文件出处、强度判定口径、口径提示、数据缺口。评审时先看这一页。

用法：
  python build_policy_matrix.py --data 对照表.json --out 对照表.xlsx
  python build_policy_matrix.py --data 对照表.json --out 对照表.xlsx --check-only
  python build_policy_matrix.py --template 对照表模板.json    # 生成空白骨架

依赖：openpyxl
"""
import argparse
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.worksheet.datavalidation import DataValidation
except ImportError:
    raise SystemExit("需要 openpyxl：pip install openpyxl")

# ---------- 视觉规范（与既有交付物一致，改这里即可全表生效） ----------
HDR_FILL = PatternFill("solid", fgColor="4472C4")
HDR_FONT = Font(bold=True, size=10, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=15, color="1A1A1A")
NOTE_FONT = Font(size=9.5, color="595959")
BODY_FONT = Font(size=9.5, color="1A1A1A")
BOLD_FONT = Font(size=9.5, bold=True, color="1A1A1A")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

STRENGTH_STYLE = {
    "强": ("C6EFCE", "006100"),
    "中": ("FFEB9C", "9C6500"),
    "弱": ("F2F2F2", "595959"),
}

# 条款性质：支持＝可作专业设置/保留/升级的依据；限制/禁止＝约束动作，不能当支持；
# 程序＝备案窗口、平台、材料等程序性规定，不证明需求。
NATURE_STYLE = {
    "支持": ("E2EFDA", "375623"),
    "限制": ("FFEB9C", "9C6500"),
    "禁止": ("FFC7CE", "9C0006"),
    "程序": ("DDEBF7", "1F4E79"),
}
NATURES = tuple(NATURE_STYLE)

COL_W = {"A": 6, "B": 18, "C": 13, "D": 26, "E": 30,
         "F": 58, "G": 34, "H": 9, "I": 11, "J": 34, "K": 36}
SUM_W = {"A": 19, "B": 10, "C": 8, "D": 8, "E": 9, "F": 9,
         "G": 8, "H": 7, "I": 7, "J": 9, "K": 7, "L": 8, "M": 58}
NOTE_W = {"A": 18, "B": 96}

REC_KEYS = ["major", "level", "doc", "clause", "quote",
            "interface", "strength", "nature", "suggestion", "risk"]
REC_HEAD = ["序号", "任教专业", "层级", "发文文件", "条款号与章节",
            "原文表述（逐字引用）", "与专业的接口说明", "对应强度",
            "条款性质", "申报可用表述建议", "口径与风险提示"]


def validate(d):
    """检查必需字段与取值域，尽量在生成前拦下错误。"""
    errs, warns = [], []
    levels = [x["value"] for x in d.get("levels", [])]
    if not d.get("levels"):
        errs.append("缺少 levels（层级列定义）")
    if len(d.get("levels", [])) > 9:
        warns.append(f"层级 {len(levels)} 个，超出单字母列位范围；请合并相近层级")
    if not d.get("majors"):
        errs.append("缺少 majors（专业清单）")
    if not d.get("records"):
        errs.append("缺少 records（条款明细）")
    major_names = {m["name"] for m in d.get("majors", [])}
    for i, r in enumerate(d.get("records", []), 1):
        miss = [k for k in REC_KEYS if not str(r.get(k, "")).strip()]
        hard_miss = [k for k in miss if k not in ("risk", "suggestion")]
        if hard_miss:
            errs.append(f"第 {i} 条缺字段：{hard_miss}")
        if r.get("strength") not in STRENGTH_STYLE:
            errs.append(f"第 {i} 条强度值非法：{r.get('strength')!r}（应为 强/中/弱）")
        nat = r.get("nature")
        if nat and nat not in NATURE_STYLE:
            errs.append(f"第 {i} 条条款性质非法：{nat!r}（应为 支持/限制/禁止/程序）")
        if nat in ("限制", "禁止") and not str(r.get("risk", "")).strip():
            warns.append(f"第 {i} 条为{nat}条款，建议在“口径与风险提示”写明约束对象")
        if r.get("level") not in levels:
            errs.append(f"第 {i} 条层级 {r.get('level')!r} 不在 levels 中")
        if r.get("major") not in major_names and not r.get("major", "").startswith("（"):
            warns.append(f"第 {i} 条专业 {r.get('major')!r} 不在 majors 中")
    # 交叉校验：素材里出现的专业，是否都有记录
    for m in d.get("majors", []):
        n = sum(1 for r in d.get("records", []) if r.get("major") == m["name"])
        if n == 0:
            warns.append(f"专业 {m['name']} 一条记录都没有——它可能就是零支撑专业，但请确认")
        sup = sum(1 for r in d.get("records", [])
                  if r.get("major") == m["name"] and r.get("nature") == "支持")
        if n and not sup:
            warns.append(f"专业 {m['name']} 无“支持”类条款（只有约束/程序条款）——这本身就是结论，请确认")
    return errs, warns


def build(data, out_path):
    d = data
    wb = Workbook()

    # ================= 汇总 =================
    ws = wb.active
    ws.title = "汇总"
    nlev = len(d["levels"])
    nc = 2 + nlev + 8      # 层级 + 合计/强度/约束/程序/结论（列数 = 2 + 层级数 + 8）
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=nc)
    ws["A1"] = d.get("summary_title", "专业课 × 政策条款对照汇总")
    ws["A1"].font = Font(bold=True, size=15, color="1A1A1A")
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 30

    for row, key in ((2, "summary_note2"), (3, "summary_note3")):
        if d.get(key):
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=nc)
            ws[f"A{row}"] = d[key]
            ws[f"A{row}"].font = NOTE_FONT
            ws[f"A{row}"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            ws.row_dimensions[row].height = 30 if row == 2 else 18

    heads = [d.get("major_header", "任教专业"), d.get("teacher_header", "教师数")]
    heads += [lv["label"] for lv in d["levels"]]
    heads += ["条款\n合计", "强", "中", "弱", "约束\n(限制/禁止)", "程序",
              "最高\n强度", "结论与使用建议"]
    for j, h in enumerate(heads, 1):
        c = ws.cell(row=4, column=j, value=h)
        c.fill, c.font, c.border = HDR_FILL, HDR_FONT, BORDER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[4].height = 34

    r0 = 5
    for i, m in enumerate(d["majors"]):
        r = r0 + i
        ws.cell(row=r, column=1, value=m["name"])
        ws.cell(row=r, column=2, value=m.get("teachers", ""))
        for k, lv in enumerate(d["levels"]):
            ws.cell(row=r, column=3 + k,
                    value=f'=COUNTIFS(对照表!$B:$B,$A{r},对照表!$C:$C,"{lv["value"]}")')
        base = 3 + nlev            # 合计列
        ws.cell(row=r, column=base, value=f"=SUM(C{r}:{chr(64 + base - 1)}{r})")
        for k, s in enumerate(("强", "中", "弱")):
            ws.cell(row=r, column=base + 1 + k,
                    value=f'=COUNTIFS(对照表!$B:$B,$A{r},对照表!$H:$H,"{s}")')
        ws.cell(row=r, column=base + 4,
                value=f'=COUNTIFS(对照表!$B:$B,$A{r},对照表!$I:$I,"限制")'
                      f'+COUNTIFS(对照表!$B:$B,$A{r},对照表!$I:$I,"禁止")')
        ws.cell(row=r, column=base + 5,
                value=f'=COUNTIFS(对照表!$B:$B,$A{r},对照表!$I:$I,"程序")')
        top = base + 6
        ws.cell(row=r, column=top,
                value=f'=IF({chr(64 + base + 1)}{r}>0,"强",'
                      f'IF({chr(64 + base + 2)}{r}>0,"中",'
                      f'IF({chr(64 + base + 3)}{r}>0,"弱","")))')
        ws.cell(row=r, column=top + 1, value=m.get("conclusion", ""))
        for j in range(1, top + 2):
            c = ws.cell(row=r, column=j)
            c.font = BOLD_FONT if j == 1 else BODY_FONT
            c.border = BORDER
            c.alignment = Alignment(
                horizontal="center" if j <= top else "left",
                vertical="center" if j <= top else "top",
                wrap_text=True)
        ws.row_dimensions[r].height = 42

    last = r0 + len(d["majors"]) - 1
    if d.get("total", True):
        r = last + 1
        ws.cell(row=r, column=1, value="合计")
        for j in range(2, base + 6):
            col = chr(64 + j)
            ws.cell(row=r, column=j, value=f"=SUM({col}{r0}:{col}{last})")
        for j in range(1, base + 6):
            c = ws.cell(row=r, column=j)
            c.font = BOLD_FONT
            c.border = BORDER
            c.alignment = Alignment(horizontal="center", vertical="center")
        last = r

    # 总体判断（合并行）
    if d.get("overall"):
        r = last + 2
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=nc)
        ws[f"A{r}"] = "总体判断与使用建议"
        ws[f"A{r}"].font = Font(bold=True, size=11)
        items = [x for x in d["overall"] if x.strip() and x.strip() != "总体判断与使用建议"]
        for item in items:
            r += 1
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=nc)
            ws[f"A{r}"] = item
            ws[f"A{r}"].font = BODY_FONT
            ws[f"A{r}"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            ws.row_dimensions[r].height = 30

    for k, v in SUM_W.items():
        ws.column_dimensions[k].width = v
    ws.freeze_panes = "A5"

    # ================= 对照表 =================
    wt = wb.create_sheet("对照表")
    for i, txt in enumerate((d.get("title", ""), d.get("subtitle2", ""), d.get("subtitle3", "")), 1):
        if not txt:
            continue
        wt.merge_cells(start_row=i, start_column=1, end_row=i, end_column=11)
        wt[f"A{i}"] = txt
        wt[f"A{i}"].font = TITLE_FONT if i == 1 else NOTE_FONT
        wt[f"A{i}"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=(i > 1))
        wt.row_dimensions[i].height = 30 if i < 3 else 22

    for j, h in enumerate(REC_HEAD, 1):
        c = wt.cell(row=4, column=j, value=h)
        c.fill, c.font, c.border = HDR_FILL, HDR_FONT, BORDER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wt.row_dimensions[4].height = 32

    for i, rec in enumerate(d["records"], 1):
        r = 4 + i
        row = [i, rec["major"], rec["level"], rec["doc"], rec["clause"], rec["quote"],
               rec["interface"], rec["strength"], rec["nature"],
               rec.get("suggestion", ""), rec.get("risk", "")]
        for j, v in enumerate(row, 1):
            c = wt.cell(row=r, column=j, value=v)
            c.font = BOLD_FONT if j in (8, 9) else BODY_FONT
            c.border = BORDER
            c.alignment = Alignment(
                horizontal="center" if j in (1, 8, 9) else "left",
                vertical="center" if j in (1, 8, 9) else "top",
                wrap_text=True)
        est = max(len(rec["quote"]) / 30, len(rec.get("interface", "")) / 17,
                  len(rec.get("risk", "")) / 18, 1)
        wt.row_dimensions[r].height = min(max(30, est * 14), 120)

    n = 4 + len(d["records"])
    wt.auto_filter.ref = f"A4:K{n}"
    wt.freeze_panes = "C5"

    dv = DataValidation(type="list", formula1='"强,中,弱"', allow_blank=False,
                        showErrorMessage=True, errorTitle="取值受限",
                        error="只能填 强 / 中 / 弱")
    wt.add_data_validation(dv)
    dv.add(f"H5:H{n}")

    dvn = DataValidation(type="list", formula1='"支持,限制,禁止,程序"', allow_blank=False,
                         showErrorMessage=True, errorTitle="取值受限",
                         error="只能填 支持 / 限制 / 禁止 / 程序")
    wt.add_data_validation(dvn)
    dvn.add(f"I5:I{n}")

    for s, (bg, fg) in STRENGTH_STYLE.items():
        wt.conditional_formatting.add(
            f"H5:H{n}",
            CellIsRule(operator="equal", formula=[f'"{s}"'],
                       fill=PatternFill("solid", bgColor=bg),
                       font=Font(bold=True, color=fg)))

    for s, (bg, fg) in NATURE_STYLE.items():
        wt.conditional_formatting.add(
            f"I5:I{n}",
            CellIsRule(operator="equal", formula=[f'"{s}"'],
                       fill=PatternFill("solid", bgColor=bg),
                       font=Font(bold=True, color=fg)))

    for k, v in COL_W.items():
        wt.column_dimensions[k].width = v

    # ================= 说明 =================
    ws3 = wb.create_sheet("说明")
    ws3.merge_cells("A1:B1")
    ws3["A1"] = d.get("notes_title", "编制说明与数据来源")
    ws3["A1"].font = Font(bold=True, size=14)
    ws3.row_dimensions[1].height = 26
    r = 3
    for item in d.get("notes", []):
        ws3.cell(row=r, column=1, value=item.get("k", "")).font = Font(bold=True, size=10)
        ws3.cell(row=r, column=1).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        c = ws3.cell(row=r, column=2, value=item.get("v", ""))
        c.font = BODY_FONT
        c.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        ws3.row_dimensions[r].height = min(max(20, len(item.get("v", "")) / 60 * 15), 90)
        r += 1
    for k, v in NOTE_W.items():
        ws3.column_dimensions[k].width = v

    wb.save(out_path)
    return out_path, len(d["records"]), len(d["majors"]), nlev


def make_template(path):
    tpl = {
        "title": "【学校】N 个任教专业 × M 份政策文件条款对照表",
        "subtitle2": "引用口径：原文逐字引用，未改写；条款号＝“第X章第Y节”或“第（X）Y 条”。",
        "subtitle3": "数据来源：逐份文件回溯，见“说明”页。",
        "org": "【学校】",
        "summary_title": "【学校】专业课 × 政策条款对照汇总（M 份文件）",
        "summary_note2": "按发布时间排列：……",
        "summary_note3": "本表为第 1 版。",
        "major_header": "任教专业",
        "teacher_header": "教师数",
        "levels": [
            {"value": "省级·职教专项", "label": "省级\n职教专项"},
            {"value": "市级·五年规划", "label": "市级\n规划"},
            {"value": "市级·产业专项", "label": "市级\n产业专项"}
        ],
        "majors": [
            {"name": "【专业A】", "teachers": 0, "conclusion": "【结论与使用建议】"},
            {"name": "（全专业适用）", "teachers": "", "conclusion": "【通用条款的使用建议】"}
        ],
        "total": True,
        "overall": [
            "总体判断与使用建议",
            "1. 【第一条判断，必须是由表里的数字推出来的】",
            "2. 【第二条判断】"
        ],
        "records": [
            {"major": "【专业A】", "level": "省级·职教专项", "doc": "【文号+全称+日期】",
             "clause": "【第（X）Y 条 条名】", "quote": "【原文逐字，加引号】",
             "interface": "【这条为什么能支撑这个专业】", "strength": "强",
             "nature": "支持",
             "suggestion": "【申报材料里可以怎么写】", "risk": "【口径/时点/适用范围的风险】"},
            {"major": "（全专业适用）", "level": "市级·五年规划", "doc": "【文号+全称+日期】",
             "clause": "【第X章第Y节 标题】", "quote": "【原文逐字】",
             "interface": "【通用接口说明】", "strength": "中",
             "nature": "程序",
             "suggestion": "【可用表述】", "risk": ""}
        ],
        "notes": [
            {"k": "用途", "v": "用于专业建设、项目申报、专业动态调整时的政策依据索引；每条均可回溯到原文与条款号。"},
            {"k": "材料一·……", "v": "【文号、全称、成文日期、正文条数、能否作为依据；有效期待核】"},
            {"k": "强度判定", "v": "强＝条款直接指向该专业对应岗位或服务场景，可直接引用；中＝需经上位概念转换；弱＝仅擦边表述或主管部门口径不符。强度只衡量“支持”类条款的对应程度。"},
            {"k": "条款性质", "v": "支持＝可作设置/保留/升级依据；限制＝对撤销、增设、规模等设条件（如“限制撤销”“限制增设”），不能当支持；禁止＝明确不得设置/招生/目录外命名；程序＝备案窗口、平台、材料等程序规定，不证明需求。"},
            {"k": "口径提示", "v": "【省/市/区级指标不可混用；OCR 件需回原件核；某词只出现在哪份文件；文件有效期至何时】"},
            {"k": "生成日期", "v": "【日期（第 X 版）】"}
        ]
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(tpl, f, ensure_ascii=False, indent=2)
    return path


def main():
    ap = argparse.ArgumentParser(description="生成政策条款对照表 xlsx")
    ap.add_argument("--data", help="数据 JSON")
    ap.add_argument("--out", help="输出 xlsx")
    ap.add_argument("--template", help="生成空白 JSON 骨架后退出")
    ap.add_argument("--check-only", action="store_true", help="只校验不生成")
    a = ap.parse_args()

    if a.template:
        p = make_template(a.template)
        print(f"模板已写出：{p}")
        return
    if not a.data or not (a.out or a.check_only):
        raise SystemExit("用法：--data 对照表.json --out 对照表.xlsx（或用 --template 生成骨架）")

    data = json.load(open(a.data, encoding="utf-8"))
    errs, warns = validate(data)
    for w in warns:
        print(f"  [提示] {w}")
    if errs:
        print("\n校验未通过：")
        for e in errs:
            print("  ✗", e)
        raise SystemExit(1)
    if a.check_only:
        print(f"\n校验通过：{len(data['records'])} 条记录 / {len(data['majors'])} 个专业维度 / {len(data['levels'])} 个层级")
        return

    out, nrec, nmaj, nlev = build(data, a.out)
    print(f"已生成：{out}")
    print(f"  对照表 {nrec} 条；汇总 {nmaj} 个维度 × {nlev} 个层级；说明 {len(data.get('notes', []))} 条")
    print("  汇总表全为 COUNTIFS 跨表引用，改明细后需重算（Excel 打开即算，或用 recalc 脚本）")


if __name__ == "__main__":
    main()
