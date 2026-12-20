# -*- coding: utf-8 -*-
"""把小红书收集的财务专业面题库并入项目主CSV records_full.csv。

字段映射：题库字段 -> 主CSV字段（保持主CSV 13 列结构不变）
来源统一标注为「小红书·用户面经截图整理」，非牛客网。
截图无原始链接，url 留空（如实声明）。
执行前校验重复，避免重复并入。
"""
import csv, os, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "data/面经数据/records_full.csv")
QB = os.path.join(ROOT, "data/面经数据/财务专业面题库-截图整理.csv")
SRC = "小红书·用户面经截图整理"

MAIN_FIELDS = ["source", "industry", "job_family", "stage", "title", "company",
               "author", "publish_date", "time_text", "url", "leetcode_url", "extra", "summary"]


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


main = read(MAIN)
qb = read(QB)

# 1) 更新题库来源标注为小红书（原地写回，保持题库字段结构）
changed = 0
for r in qb:
    if r["source"] != SRC:
        r["source"] = SRC
        changed += 1
with open(QB, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(qb[0]))
    w.writeheader()
    w.writerows(qb)
print(f"题库来源标注更新为「{SRC}」: {changed} 条")

# 2) 去重校验：主CSV已有的题目文本（去空白）
existing = set()
for r in main:
    for key in ("title", "summary"):
        v = (r.get(key) or "").strip()
        if v:
            existing.add(v)

new_rows = []
dup = 0
for r in qb:
    q = r["question"].strip()
    if not q:
        continue
    if q in existing:
        dup += 1
        continue
    existing.add(q)
    new_rows.append({
        "source": SRC,
        "industry": "会计与金融",
        "job_family": "财务",
        "stage": "面经",
        "title": q[:80] + ("…" if len(q) > 80 else ""),
        "company": r["company"],
        "author": "",
        "publish_date": "",
        "time_text": r["round"],
        "url": "",
        "leetcode_url": "",
        "extra": f"来源：{SRC}；题型：{r['qtype']}；轮次：{r['round']}；题号：{r['qno']}",
        "summary": q,
    })

print(f"待并入: {len(new_rows)} 条 | 重复跳过: {dup} 条")
if not new_rows:
    print("无新增记录，退出")
    sys.exit(0)

# 3) 备份原CSV（.bak，加入 .gitignore 前先确认）
bak = MAIN + ".bak"
if not os.path.exists(bak):
    with open(MAIN, "rb") as fsrc, open(bak, "wb") as fdst:
        fdst.write(fsrc.read())
    print("已备份:", bak)

# 4) 追加写入
with open(MAIN, "a", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=MAIN_FIELDS)
    w.writerows(new_rows)

# 5) 校验
after = read(MAIN)
print(f"合并前: {len(main)} 条 -> 合并后: {len(after)} 条（+{len(after)-len(main)}）")
print("新增来源分布:", Counter(r["source"] for r in after[SRC if False else len(main):]).most_common())
print("公司分布:", Counter(r["company"] for r in after[len(main):]).most_common())
print("字段一致性:", all(list(r.keys()) == MAIN_FIELDS for r in after))
