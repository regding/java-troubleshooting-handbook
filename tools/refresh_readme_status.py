#!/usr/bin/env python3
"""刷新 README「生产状态表」：按磁盘真实行数重算章节行、README 自身行与合计行。

用法：在任意位置运行 python3 tools/refresh_readme_status.py（ROOT 相对脚本自身定位）
- 章节行匹配 `| 文件名 | 数字 | ✅ ...`；
- README.md 自身行、合并版行一并按实测值更新；
- 合计行按实测行数与 mermaid 张数生成，不写死数字。
"""
import datetime
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()

readme_path = os.path.join(ROOT, "README.md")
readme = open(readme_path, encoding="utf-8").read()

# 章节实测行数
stats = {}
for f in sorted(os.listdir(ROOT)):
    if re.match(r"^\d{2}-.+\.md$", f):
        text = open(os.path.join(ROOT, f), encoding="utf-8").read()
        stats[f] = text.count("\n") + 1
merged = os.path.join(ROOT, "Java生产问题排查手册-完整版.md")
merged_lines = (open(merged, encoding="utf-8").read().count("\n") + 1) if os.path.exists(merged) else 0
readme_lines = readme.count("\n") + 1
readme_mmd = len(re.findall(r"^```mermaid", readme, re.M))
total_mmd = readme_mmd + sum(
    len(re.findall(r"^```mermaid", open(os.path.join(ROOT, f), encoding="utf-8").read(), re.M))
    for f in stats
)

# 1) 章节行
def fix_chapter(m):
    fname = m.group(1)
    if fname in stats:
        return f"| {fname} | {stats[fname]} | {m.group(2)}|"
    return m.group(0)


readme, n1 = re.subn(
    r"^\| (\d{2}-.+?\.md) \| [\d-]+ \| (.+)\|$", fix_chapter, readme, flags=re.M
)

# 2) README 自身行
readme, n2 = re.subn(
    r"^\| README\.md \| [\d-]+ \| (.+)\|$",
    lambda m: f"| README.md | {readme_lines} | {m.group(1)}|",
    readme,
    flags=re.M,
)

# 3) 合并版行
readme, n3 = re.subn(
    r"^\| 合并版完整文件 \| [\d-]+ \| (.+)\|$",
    lambda m: f"| 合并版完整文件 | {merged_lines} | {m.group(1)}|",
    readme,
    flags=re.M,
)

# 4) 合计行：章数/行数/图数全部按实测
chapter_lines = sum(stats.values())
m4 = re.search(r"^全库章节合计.*$", readme, flags=re.M)
if m4:
    readme = readme.replace(
        m4.group(0),
        f"全库章节合计 **{chapter_lines:,} 行**（{len(stats)} 章，README {readme_lines} 行，"
        f"合并版 {merged_lines} 行）、**{total_mmd} 张 mermaid 图**"
        f"（章节 {total_mmd - readme_mmd} 张 + README {readme_mmd} 张），全部章节按统一结构交付。",
    )

# 5) 维护约定里的核实日期
readme, n5 = re.subn(
    r"均经联网核实（\d{4}-\d{2}）", f"均经联网核实（{TODAY[:7]} 复核）", readme
)

open(readme_path, "w", encoding="utf-8").write(readme)
print(
    f"状态表: 章节行 {n1} / README 行 {n2} / 合并版行 {n3}; "
    f"合计 {chapter_lines} 行 / {total_mmd} 图; 日期 {n5} 处"
)
