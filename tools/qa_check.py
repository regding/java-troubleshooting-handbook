#!/usr/bin/env python3
"""本库质检：内链/锚点、合并版同步、版本抽查词。

用法：python3 tools/qa_check.py（ROOT 相对脚本自身定位）
退出码 0 = 全部通过；1 = 有失败项（逐条打印）。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MERGED = "Java生产问题排查手册-完整版.md"
failures = []


def chapters():
    return sorted(n for n in os.listdir(ROOT) if re.match(r"^\d{2}-.+\.md$", n))


def slug(heading):
    s = heading.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s, flags=re.U)
    return s.replace(" ", "-")


def anchors(text):
    out = set()
    for line in text.splitlines():
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m:
            out.add(slug(m.group(1)))
    return out


def check_links():
    files = chapters() + ["README.md", "CHANGELOG.md"]
    texts = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in files}
    anch = {f: anchors(t) for f, t in texts.items()}
    n = 0
    for f, text in texts.items():
        # 去掉代码块，避免示例里的链接误报
        body = re.sub(r"```.*?```", "", text, flags=re.S)
        for target in re.findall(r"\]\(([^)\s]+)\)", body):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            n += 1
            path, _, frag = target.partition("#")
            dest = path or f
            if not os.path.exists(os.path.join(ROOT, dest)):
                failures.append(f"断链 {f}: {target}")
            elif frag and dest in anch and frag not in anch[dest]:
                failures.append(f"坏锚点 {f}: {target}")
    print(f"内链检查: {n} 条")


def check_merged_sync():
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import merge

    parts = [merge.readme_head()]
    for name in merge.chapter_files():
        parts.append(f"\n---\n\n{merge.chapter_body(name)}")
    expected = "".join(parts).rstrip() + "\n"
    actual = open(os.path.join(ROOT, MERGED), encoding="utf-8").read()
    if expected != actual:
        failures.append("合并版与章节不同步：请运行 python3 tools/merge.py")
    print("合并版同步检查: " + ("OK" if expected == actual else "FAIL"))


def check_version_words():
    for f in chapters():
        text = open(os.path.join(ROOT, f), encoding="utf-8").read()
        if "主讲版本" not in text or "核实日期" not in text:
            failures.append(f"{f}: 章首缺主讲版本/核实日期")
        if "## 本章出处" not in text:
            failures.append(f"{f}: 缺「本章出处」小节")
    appendix = open(os.path.join(ROOT, "13-appendix-references.md"), encoding="utf-8").read()
    if "未核实" not in appendix:
        failures.append("13 章附录: 「未核实」标注丢失")
    gitignore = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
    if "合并版-全部章节.md" in gitignore:
        failures.append(".gitignore: 仍含抄错的合并版文件名")
    print("版本抽查词检查完成")


def main():
    check_links()
    check_merged_sync()
    check_version_words()
    if failures:
        print("\n失败 %d 项:" % len(failures))
        for x in failures:
            print(" -", x)
        return 1
    print("\nqa_check 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
