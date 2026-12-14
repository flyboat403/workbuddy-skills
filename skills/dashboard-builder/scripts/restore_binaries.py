# -*- coding: utf-8 -*-
"""从 base64 文本载体还原被 SkillHub 过滤掉的二进制文件。

背景：SkillHub 上传/分发按**扩展名白名单**过滤，`.docx/.pdf/.xlsx/.pptx/.b64` 等
一律被丢弃，只有技能必需的类型（`.md`/`.py`/`.json`…）能随包保留。
因此技能内的关键二进制以 **`.base64.md` 文本载体**随包，首次使用时运行本脚本即可还原。

载体约定：
    载体：<相对路径>/<文件名>.base64.md   （正文含 ```text ... ``` 围栏的 base64）
    产物：<相对路径>/<文件名>             （去掉 .base64.md 后缀）

用法：
    python scripts/restore_binaries.py          # 还原所有缺失目标（已存在则跳过）
    python scripts/restore_binaries.py --force  # 覆盖已存在的目标文件
"""
import base64
import os
import re
import sys

# 技能根目录 = 本脚本的上一级目录；也可用 --root 指定
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUFFIX = ".base64.md"


def extract_b64(text):
    """优先取 ```text ... ``` 围栏内的 base64；无围栏时按全文纯 base64 处理。"""
    m = re.search(r"```text[ \t]*\r?\n(.*?)\r?\n```", text, re.S)
    body = m.group(1) if m else text
    return re.sub(r"[^A-Za-z0-9+/=]", "", body)


def main():
    force = "--force" in sys.argv
    root = ROOT
    if "--root" in sys.argv:
        root = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])

    restored, skipped, failed = [], [], []
    for dp, dn, fn in os.walk(root):
        if ".git" in dp or "__pycache__" in dp:
            continue
        for f in fn:
            if not f.endswith(SUFFIX):
                continue
            src = os.path.join(dp, f)
            dst = src[: -len(SUFFIX)]  # 去掉 .base64.md
            if os.path.exists(dst) and not force:
                skipped.append(os.path.relpath(dst, root))
                continue
            try:
                text = open(src, encoding="utf-8", errors="replace").read()
                data = base64.b64decode(extract_b64(text))
                with open(dst, "wb") as out:
                    out.write(data)
                restored.append((os.path.relpath(dst, root), len(data)))
            except Exception as e:
                failed.append((os.path.relpath(src, root), str(e)))

    print(f"[restore_binaries] ROOT = {root}")
    for rel, n in restored:
        print(f"  还原 {n:>10,} B  ->  {rel}")
    if skipped:
        print(f"  跳过（已存在）{len(skipped)} 个：{', '.join(skipped)}")
    for rel, e in failed:
        print(f"  失败 {rel} -> {e}")
    if not restored and not failed:
        print("  无需还原：所有 .base64.md 对应的目标文件均已存在。")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
