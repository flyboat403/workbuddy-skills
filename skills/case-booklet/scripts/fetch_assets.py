#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fetch_assets.py —— case-booklet 的「素材获取」环节。

案例册里有两类图：
  · 设计元素（光束/星/低模人形/图标/胶囊/色块）→ 由 HTML/CSS/SVG 直接画，不需要素材
  · 内容图（photo 场景照片 / portrait 团队人像 / logo）→ 必须来自内容，不是占位图

本脚本负责内容图：按 cases.json 里的字段，从三种来源取图并回填路径。

用法：
    # 看哪些条目需要取图（不下载）
    python scripts/fetch_assets.py cases.json --plan

    # 用 agnes-ai 文生图（免费，需 AGNES_API_KEY）
    python scripts/fetch_assets.py cases.json --provider agnes --out-dir assets

    # 用 Pexels 搜真实照片（需 PEXELS_API_KEY）
    python scripts/fetch_assets.py cases.json --provider pexels --out-dir assets

    # 输出「待生图清单」交给 agent 调 ImageGen（脚本不直接花钱）
    python scripts/fetch_assets.py cases.json --provider imagegen --out-dir assets

    # 把已取到的图写回 cases.json（生成 cases.filled.json）
    python scripts/fetch_assets.py cases.json --update cases.filled.json

字段约定（每个 case 内）：
    photo            已有图片路径（优先，不覆盖）
    photo_prompt     文生图提示词（agnes / ImageGen 用）
    photo_query      Pexels 搜索词（英文更准，2-3 个词）
    portrait         人像图（透明底 PNG）
    portrait_prompt  人像文生图提示词（可选）
    logo             企业 logo 图

依赖：标准库即可（urllib）；Pexels/agnes 都不需要额外 pip 包。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import subprocess
import urllib.parse
import urllib.request
import urllib.error

PROVIDERS = ("pexels", "zimage", "agnes", "imagegen")

# 文生图的「案例摄影」通用后缀：真实感、纪实感、浅景深、无文字
ZIMAGE_STYLE = "，高清，细节清晰，无文字，无水印"
PHOTO_STYLE = (
    ", candid documentary photography, realistic, natural light, shallow depth of field, "
    "35mm lens, high resolution, no text, no watermark"
)
PORTRAIT_STYLE = (
    ", studio half-body portrait of a small team, clean neutral background, "
    "cut-out friendly, realistic, high resolution"
)


def get_secret(name: str) -> str | None:
    r"""先看环境变量；Windows 上若未继承到，再读注册表 HKCU\Environment。

    沙箱/已打开终端的进程快照里可能没有后设的用户变量（本机 PEXELS_API_KEY 就属于这种），
    读注册表可以拿到最新值。
    """
    v = os.environ.get(name)
    if v:
        return v
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                val, _ = winreg.QueryValueEx(k, name)
                if val:
                    return str(val)
        except OSError:
            pass
    return None


def slug(s: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", str(s)).strip("-")
    return (s or "case")[:40]


def http_json(url: str, payload: dict | None = None, headers: dict | None = None, timeout: int = 120):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    h = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def download(url: str, dest: str, timeout: int = 120) -> bool:
    try:
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
            f.write(r.read())
        return os.path.getsize(dest) > 2000
    except Exception as e:
        print(f"    下载失败: {type(e).__name__}: {str(e)[:100]}")
        return False


# ------------------------------------------------------------------ providers
def find_zimage_cli() -> str | None:
    """定位 zimage-cli 技能里的 zimage_cli.py（本地 ModelScope 文生图）。"""
    cands = [os.environ.get("ZIMAGE_CLI") or ""]
    home = os.path.expanduser("~")
    for sub in (".workbuddy", ".claude", ".agents"):
        cands.append(os.path.join(home, sub, "skills", "zimage-cli", "scripts", "zimage_cli.py"))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def gen_zimage(prompt: str, dest: str, ratio: str = "3:4") -> bool:
    """调用 zimage-cli 技能（ModelScope Qwen-Image，免费额度）生成一张图。"""
    cli = find_zimage_cli()
    if not cli:
        print("    [zimage] 未找到 zimage-cli（需要 zimage_cli.py；可设 ZIMAGE_CLI 指定路径）")
        return False
    key = get_secret("MODELSCOPE_API_KEY")
    if not key:
        print("    [zimage] 未设置 MODELSCOPE_API_KEY")
        return False
    env = dict(os.environ)
    env["MODELSCOPE_API_KEY"] = key
    size = {"3:4": "1024x1024", "4:3": "1024x768"}.get(ratio, "1024x1024")
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    try:
        r = subprocess.run(
            [sys.executable, cli, prompt, "-o", dest, "--size", size, "--quiet"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=env, timeout=600,
        )
    except Exception as e:
        print(f"    [zimage] 调用失败: {type(e).__name__}: {str(e)[:120]}")
        return False
    if r.returncode != 0 or not os.path.isfile(dest) or os.path.getsize(dest) < 2000:
        print(f"    [zimage] 生成失败: {(r.stderr or r.stdout or '')[-200:]}")
        return False
    return True


def gen_agnes(prompt: str, dest: str, ratio: str = "3:4") -> bool:
    # 国内站优先（2026-12 起 agnes-ai 已迁到 api.agnes-ai.cn：AGNES_CN_API_KEY + agnes-image-2.5-flash）
    cn_key = get_secret("AGNES_CN_API_KEY")
    key = cn_key or get_secret("AGNES_API_KEY")
    if not key:
        print("    [agnes] 未设置 AGNES_CN_API_KEY / AGNES_API_KEY")
        return False
    if cn_key:
        base, model = "https://api.agnes-ai.cn", "agnes-image-2.5-flash"
    else:
        base, model = "https://apihub.agnes-ai.com", "agnes-image-2.1-flash"
    body = {
        "model": model,
        "prompt": prompt,
        "size": "2K",
        "ratio": ratio,
        "extra_body": {"response_format": "url"},
    }
    try:
        d = http_json(base + "/v1/images/generations", body,
                      {"Authorization": "Bearer " + key}, timeout=180)
    except Exception as e:
        print(f"    [agnes] 请求失败: {type(e).__name__}: {str(e)[:120]}")
        return False
    item = (d.get("data") or [{}])[0]
    url = item.get("url")
    if not url and item.get("b64_json"):
        import base64
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with open(dest, "wb") as f:
            f.write(base64.b64decode(item["b64_json"]))
        return os.path.getsize(dest) > 2000
    if not url:
        print("    [agnes] 返回无 url")
        return False
    return download(url, dest)


def gen_pexels_info(query: str, dest: str) -> tuple[bool, dict]:
    """Pexels 搜索并下载；返回 (成功?, 署名信息)。"""
    key = get_secret("PEXELS_API_KEY")
    if not key:
        print("    [pexels] 未设置 PEXELS_API_KEY（到 https://www.pexels.com/api/ 免费申请）")
        return False, {}
    url = ("https://api.pexels.com/v1/search?query=" +
           urllib.parse.quote(query) + "&orientation=portrait&per_page=1")
    try:
        d = http_json(url, None, {"Authorization": key})
    except Exception as e:
        print(f"    [pexels] 请求失败: {type(e).__name__}: {str(e)[:120]}")
        return False, {}
    photos = d.get("photos") or []
    if not photos:
        print(f"    [pexels] 无结果: {query}")
        return False, {}
    ph = photos[0]
    src = ph["src"]
    link = src.get("original") or src.get("large2x") or src.get("large")
    ok = download(link, dest)
    info = {
        "query": query,
        "photo_id": ph.get("id"),
        "photographer": ph.get("photographer"),
        "photographer_url": ph.get("photographer_url"),
        "page": ph.get("url"),
    }
    return ok, info


def gen_pexels(query: str, dest: str) -> bool:
    return gen_pexels_info(query, dest)[0]


# ------------------------------------------------------------------ 图片后处理
def normalize_image(dest: str, ratio=(3, 4), max_w: int = 1400) -> bool:
    """裁成目标比例并压到 max_w 宽（Pexels 原图常有 4000px+，进册子不需要那么大）。"""
    try:
        from PIL import Image
    except Exception:
        return False
    try:
        im = Image.open(dest).convert("RGB")
        w, h = im.size
        tw, th = ratio
        # 中心裁剪到目标比例
        if w / h > tw / th:
            nw = int(h * tw / th)
            x = (w - nw) // 2
            im = im.crop((x, 0, x + nw, h))
        else:
            nh = int(w * th / tw)
            y = (h - nh) // 2
            im = im.crop((0, y, w, y + nh))
        if im.width > max_w:
            im = im.resize((max_w, int(max_w * th / tw)), Image.LANCZOS)
        im.save(dest, quality=88, optimize=True)
        return True
    except Exception:
        return False


def make_white_transparent(src: str) -> bool:
    """把「白底插画」转成透明底 PNG（白→alpha=0），便于叠在浅色块上不露白框。"""
    try:
        from PIL import Image
        im = Image.open(src).convert("RGBA")
        px = im.load()
        w, h = im.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                mn = min(r, g, b)
                if mn >= 244:
                    px[x, y] = (r, g, b, 0)
                elif mn >= 228:
                    px[x, y] = (r, g, b, int(255 * (244 - mn) / 16))
        base = src.rsplit(".", 1)[0]
        im.save(base + ".png")
        return True
    except Exception:
        return False


def _record_credit(out_dir: str, company: str, kind: str, provider: str, info: dict):
    path = os.path.join(out_dir, "credits.json")
    data = []
    if os.path.isfile(path):
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception:
            data = []
    data.append({"company": company, "kind": kind, "provider": provider, **info})
    try:
        os.makedirs(out_dir, exist_ok=True)
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass


# ------------------------------------------------------------------ plan
def build_plan(cases: list[dict], base_dir: str, book: dict | None = None) -> list[dict]:
    """逐条列出「缺什么图」。返回 [{idx, company, what, key, prompt, query, name, rel}]

    book 给了就顺带检查封面图：cover.image 缺失且写了 cover.image_prompt → 列为待取图（idx=-1）。
    """
    plan = []

    def _exists(p):
        if not p:
            return False
        if str(p).startswith(("http://", "https://", "data:")):
            return True
        return os.path.isfile(p if os.path.isabs(p) else os.path.join(base_dir, p))

    if book is not None:
        cv = book.get("cover") or {}
        if not _exists(cv.get("image")) and (cv.get("image_prompt") or "").strip():
            plan.append({"idx": -1, "company": "封面", "what": "cover", "key": "image",
                         "prompt": cv["image_prompt"].strip(),
                         "query": (cv.get("image_query") or "").strip(),
                         "name": "cover-art.jpg", "rel": "assets/cover-art.jpg"})

    for i, c in enumerate(cases):
        comp = c.get("company") or f"case{i+1}"

        def has(p):
            if not p:
                return False
            if str(p).startswith(("http://", "https://", "data:")):
                return True
            return os.path.isfile(p if os.path.isabs(p) else os.path.join(base_dir, p))

        if not has(c.get("photo")):
            nm = f"{slug(comp)}-photo.jpg"
            plan.append({"idx": i, "company": comp, "what": "photo", "key": "photo",
                         "prompt": (c.get("photo_prompt") or "").strip(),
                         "query": (c.get("photo_query") or comp).strip(),
                         "name": nm, "rel": f"assets/{nm}"})
        if not has(c.get("portrait")) and (c.get("portrait_prompt") or c.get("portrait_query")):
            nm = f"{slug(comp)}-team.png"
            plan.append({"idx": i, "company": comp, "what": "portrait", "key": "portrait",
                         "prompt": (c.get("portrait_prompt") or "").strip(),
                         "query": (c.get("portrait_query") or "").strip(),
                         "name": nm, "rel": f"assets/{nm}"})
        # 标题旁配图（分析页右上角；报告类文体用，图幅 57×41mm ≈ 1.39:1）
        if not has(c.get("figure")) and (c.get("figure_prompt") or c.get("figure_query")):
            nm = f"{slug(comp)}-figure.png"
            plan.append({"idx": i, "company": comp, "what": "figure", "key": "figure",
                         "prompt": (c.get("figure_prompt") or "").strip(),
                         "query": (c.get("figure_query") or "").strip(),
                         "name": nm, "rel": f"assets/{nm}"})
    return plan


def cmd_plan(cases, base_dir, out_dir, book=None):
    plan = build_plan(cases, base_dir, book)
    if not plan:
        print("[plan] 所有素材齐备，无需取图。")
        return 0
    print(f"[plan] 需要取图 {len(plan)} 项：")
    for p in plan:
        have = []
        if p["prompt"]:
            have.append("prompt")
        if p["query"]:
            have.append(f"query={p['query']}")
        tag = "C " if p["idx"] < 0 else f"{p['idx']+1:02d}"
        print(f"  {tag} {p['company']} · {p['what']} → {p['rel']}  ({' / '.join(have) or '缺 prompt/query'})")
    print("\n下一步：--provider pexels | agnes | imagegen")
    return 0


def cmd_fetch(cases, base_dir, out_dir, provider, force=False, book=None):
    plan = build_plan(cases, base_dir, book)
    if not plan:
        print("[fetch] 无需取图。")
        return 0
    if provider == "imagegen":
        # 脚本不生图，只输出清单让 agent 调内置 ImageGen 工具
        dump = []
        for p in plan:
            style = PHOTO_STYLE if p["what"] == "photo" else PORTRAIT_STYLE
            dump.append({
                "company": p["company"],
                "kind": p["what"],
                "prompt": (p["prompt"] or p["query"]) + style,
                "dest": os.path.abspath(os.path.join(out_dir, p["name"])),
                "aspect_ratio": "3:4",
            })
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "imagegen-plan.json")
        json.dump(dump, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"[imagegen] 已输出待生图清单 → {path}")
        print("            逐条调用 ImageGen（aspect_ratio=3:4，生成到 dest 路径），")
        print("            然后跑 --update 回填 cases.json。")
        return 0

    ok = fail = 0
    for p in plan:
        dest = os.path.join(out_dir, p["name"])
        if os.path.isfile(dest) and not force:
            print(f"  {p['company']} {p['what']}: 已存在（--force 覆盖）")
            continue
        if not p["prompt"] and not p["query"]:
            print(f"  {p['company']} {p['what']}: 缺 photo_prompt / photo_query，跳过")
            fail += 1
            continue
        print(f"  {p['company']} {p['what']} ← {provider} …")
        info = {}
        if provider == "zimage":
            good = gen_zimage((p["prompt"] or p["query"]) + ZIMAGE_STYLE, dest,
                              "4:3" if p["what"] in ("portrait", "figure") else "3:4")
            info = {"prompt": (p["prompt"] or p["query"])}
        elif provider == "agnes":
            good = gen_agnes((p["prompt"] or p["query"]) + PHOTO_STYLE, dest)
            info = {"prompt": (p["prompt"] or p["query"])}
        elif provider == "pexels":
            good, meta = gen_pexels_info(p["query"] or p["prompt"], dest)
            info = meta
        else:
            good = False
        if good:
            normalize_image(dest, {"photo": (126, 131), "cover": (126, 180), "figure": (51, 41)}.get(p["what"], (4, 3)), 1400)
            if p["what"] == "figure" and dest.lower().endswith(".png"):
                make_white_transparent(dest)
            _record_credit(out_dir, p["company"], p["what"], provider, info)
        print(f"    {'✓ ' + p['rel'] if good else '✗ 失败'}")
        ok += 1 if good else 0
        fail += 0 if good else 1
    print(f"[fetch] 成功 {ok} / 失败 {fail}")
    return 0 if fail == 0 else 1


def cmd_update(cases, base_dir, out_layer, full_doc, out_dir):
    """把已取到的图路径写回 case（photo / portrait）与 book.cover.image。"""
    book = full_doc.get("book")
    plan = build_plan(cases, base_dir, book)
    filled = 0
    for p in plan:
        dest = os.path.join(out_dir, p["name"])
        if os.path.isfile(dest):
            try:
                rel = os.path.relpath(dest, base_dir).replace("\\", "/")
            except ValueError:
                rel = dest
            if p["idx"] < 0:
                if not isinstance(book, dict):
                    book = {}
                    full_doc["book"] = book
                cv = book.setdefault("cover", {})
                cv["image"] = rel
            else:
                cases[p["idx"]][p["key"]] = rel
            filled += 1
    out = dict(full_doc)
    out["cases"] = cases
    json.dump(out, open(out_layer, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"[update] 回填 {filled} 项 → {out_layer}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="case-booklet 素材获取（photo / portrait）")
    ap.add_argument("input", help="cases.json")
    ap.add_argument("--provider", choices=PROVIDERS, default=None, help="图片来源")
    ap.add_argument("--out-dir", default="assets", help="图片输出目录（默认 assets）")
    ap.add_argument("--plan", action="store_true", help="只列清单，不下载")
    ap.add_argument("--force", action="store_true", help="覆盖已有文件")
    ap.add_argument("--update", metavar="OUT", default=None, help="把已取到的图回填到新 cases.json")
    a = ap.parse_args(argv)

    src = os.path.abspath(a.input)
    if not os.path.isfile(src):
        print(f"找不到 {src}")
        return 2
    d = json.load(open(src, encoding="utf-8"))
    cases = d.get("cases") or []
    base_dir = os.path.dirname(src)
    out_dir = a.out_dir if os.path.isabs(a.out_dir) else os.path.join(base_dir, a.out_dir)

    if a.update:
        return cmd_update(cases, base_dir, os.path.abspath(a.update), d, out_dir)
    if a.plan or not a.provider:
        return cmd_plan(cases, base_dir, out_dir, d.get("book"))
    return cmd_fetch(cases, base_dir, out_dir, a.provider, a.force, d.get("book"))


if __name__ == "__main__":
    sys.exit(main())
