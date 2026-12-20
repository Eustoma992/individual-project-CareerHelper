# -*- coding: utf-8 -*-
"""计算专业面抽检命中率：读取标注表E列，统计画像考点覆盖率。"""
import json, os, math
from collections import Counter
from openpyxl import load_workbook

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
seed = json.load(open(os.path.join(ROOT, "data/seed_data.json"), encoding="utf-8"))["positions"]
profile = [t["考点"] for t in seed["会计（财务岗）"]["written"]["考点分布"]]

path = os.path.join(ROOT, "抽检标注表-财务专业面.xlsx")
wb = load_workbook(path)
ws = wb["考点标注"]

hits = []
filled = 0
for ri in range(2, ws.max_row + 1):
    if ws.cell(ri, 1).value is None:
        continue
    v = (ws.cell(ri, 5).value or "").strip()
    if not v:
        continue
    filled += 1
    kps = set(x.strip() for x in v.replace("；", ";").split(";") if x.strip())
    hits.append(kps)

print(f"已标注 {filled}/{ws.max_row-1} 题")
if filled == 0:
    print("尚未填写考点，请先填 E 列。")
    raise SystemExit(0)

covered = [p for p in profile if any(p in kps for kps in hits)]
n = len(profile)
k = len(covered)


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


a, b = wilson(k, n)
print("\n=== 专业面抽检结果 ===")
print(f"画像考点覆盖: {k}/{n} = {k/n:.1%}")
print(f"95% Wilson区间: {a:.1%} – {b:.1%}")
print(f"覆盖的考点:")
for p in covered:
    print(f"  ✓ {p}")
print(f"未覆盖:")
for p in profile:
    if p not in covered:
        print(f"  ✗ {p}")
print(f"目标≥80%: {'达标' if k/n >= 0.8 else '未达标'}")

info = wb["说明"]
row = info.max_row + 2
lines = [
    f"【抽检结果】已标注 {filled} 题",
    f"画像考点覆盖 {k}/{n} = {k/n:.1%}，95% Wilson区间 {a:.1%}–{b:.1%}",
    f"覆盖考点: {'；'.join(covered)}",
    f"目标≥80%: {'达标' if k/n >= 0.8 else '未达标'}",
]
for i, line in enumerate(lines):
    info.cell(row + i, 1, line)
wb.save(path)
print("\n结果已写回 Excel 说明页")
