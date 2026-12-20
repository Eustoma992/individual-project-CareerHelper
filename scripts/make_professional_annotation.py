# -*- coding: utf-8 -*-
"""从财务专业面题库生成人工抽检标注表（Excel）。
抽样：以华为为主(约2/3)，小米补充，全部专业题，固定种子。
"""
import csv, os, random, json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = 42
N_HUAWEI, N_XIAOMI = 17, 8  # 华为为主，共25题

seed = json.load(open(os.path.join(ROOT, "data/seed_data.json"), encoding="utf-8"))["positions"]
profile = [t["考点"] for t in seed["会计（财务岗）"]["written"]["考点分布"]]

with open(os.path.join(ROOT, "data/面经数据/财务专业面题库-截图整理.csv"), encoding="utf-8-sig", newline="") as f:
    all_rows = list(csv.DictReader(f))

prof = [r for r in all_rows if r["qtype"] == "专业"]
hw = [r for r in prof if r["company"] == "华为"]
xm = [r for r in prof if r["company"] == "小米"]
random.seed(SEED)
sample = random.sample(hw, min(N_HUAWEI, len(hw))) + random.sample(xm, min(N_XIAOMI, len(xm)))
random.shuffle(sample)
print(f"抽样: 华为{min(N_HUAWEI,len(hw))} + 小米{min(N_XIAOMI,len(xm))} = {len(sample)}题 | 种子{SEED}")

wb = Workbook()
ws = wb.active
ws.title = "考点标注"
head_fill = PatternFill("solid", fgColor="D9E1F2")
head_font = Font(bold=True, size=11)
thin = Side(style="thin", color="BFBFBF")
border = Border(left=thin, right=thin, top=thin, bottom=thin)
wrap = Alignment(wrap_text=True, vertical="top")

headers = ["序号", "公司", "轮次", "题目（真实专业题）", "命中画像考点（填画像考点原名，分号分隔）", "备注"]
widths = [6, 10, 12, 78, 40, 18]
for ci, (h, w) in enumerate(zip(headers, widths), 1):
    c = ws.cell(1, ci, h)
    c.fill = head_fill; c.font = head_font
    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    c.border = border
    ws.column_dimensions[chr(64 + ci)].width = w
ws.row_dimensions[1].height = 30

for ri, r in enumerate(sample, 2):
    ws.cell(ri, 1, ri - 1)
    ws.cell(ri, 2, r["company"])
    ws.cell(ri, 3, r["round"])
    ws.cell(ri, 4, r["question"])
    ws.cell(ri, 5, "")
    ws.cell(ri, 6, r["source"])
    for ci in range(1, 7):
        ws.cell(ri, ci).alignment = wrap
        ws.cell(ri, ci).border = border
    ws.row_dimensions[ri].height = 66

info = wb.create_sheet("说明")
lines = [
    f"专业面人工抽检 — 华为为主（{N_HUAWEI}题）+ 小米（{N_XIAOMI}题），共{len(sample)}题",
    f"来源：公开社交平台用户面经截图整理（非牛客网）；固定随机种子 {SEED}",
    f"画像考点（对照用，共{len(profile)}项）：",
] + [f"  {i}. {p}" for i, p in enumerate(profile, 1)] + [
    "",
    "填写方法：",
    "1. 逐题读D列题目，判断它考的是哪个画像考点，把考点原名填进E列。",
    "2. 一题可能命中多个考点，用中文分号「；」分隔；不属于任何画像考点的留空。",
    "3. 填完保存，运行 python scripts/calc_professional_hit.py 自动算命中率与95% Wilson区间。",
    "",
    "口径：命中率 = 画像考点中至少被1道真实题覆盖的个数 / 画像考点总数；",
    "同时报告每题命中的考点分布，作为Top10覆盖的证据。",
]
for i, line in enumerate(lines, 1):
    info.cell(i, 1, line)
info.column_dimensions["A"].width = 110
for i in range(1, len(lines) + 1):
    info.cell(i, 1).alignment = Alignment(wrap_text=True, vertical="top")
    if i == 1:
        info.cell(i, 1).font = Font(bold=True, size=12)

out = os.path.join(ROOT, "抽检标注表-财务专业面.xlsx")
wb.save(out)
print("已生成:", out)
