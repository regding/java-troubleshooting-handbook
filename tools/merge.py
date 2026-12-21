#!/usr/bin/env python3
"""重新生成「Java生产问题排查手册-完整版.md」。

用法：在任意位置运行 python3 tools/merge.py（ROOT 相对脚本自身定位）
- 头部 = README.md（去掉徽章行与「贡献指南」一节；保留勘误/更新日志/许可证节，合并版须含 CC BY 4.0 署名与许可链接）；
- 正文 = 00~12、14、15 章按阅读顺序拼接，13 附录置于最后，去掉章首/章尾导航行，章间插入分隔线；
- 幂等：重复运行输出一致。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "Java生产问题排查手册-完整版.md")
NAV = re.compile(r"^\[.*?\]\([^)]*\.md\)(\s*·\s*\[.*?\]\([^)]*\.md\))+\s*$")


def chapter_files():
    files = [n for n in os.listdir(ROOT) if re.match(r"^\d{2}-.+\.md$", n)]
    # 阅读顺序:00-12 正文 -> 14/15 追加章 -> 13 附录最后(编号不重排)
    return sorted(files, key=lambda n: (n.startswith("13-"), n))


def readme_head():
    lines = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read().splitlines()
    out = []
    for line in lines:
        if line.startswith(("[![License", "[![JDK", "[![Platform")):
            continue
        out.append(line)
    # 仅贡献指南一节不并入合并版；许可证节必须保留(CC BY 4.0 署名要求)
    text = "\n".join(out)
    m = re.search(r"^## 贡献指南\s*$.*?(?=^## )", text, re.M | re.S)
    if m:
        text = text[: m.start()] + text[m.end():]
    return text.strip() + "\n"


def chapter_body(name):
    lines = open(os.path.join(ROOT, name), encoding="utf-8").read().splitlines()
    lines = [l for l in lines if not NAV.match(l.strip())]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n"


def main():
    parts = [readme_head()]
    for name in chapter_files():
        parts.append(f"\n---\n\n{chapter_body(name)}")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("".join(parts).rstrip() + "\n")
    total = sum(1 for _ in open(OUT, encoding="utf-8"))
    print(f"OK {os.path.basename(OUT)}: {len(chapter_files())} 章, {total} 行")


if __name__ == "__main__":
    sys.exit(main())
