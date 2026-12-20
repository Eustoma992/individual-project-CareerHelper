# -*- coding: utf-8 -*-
"""用语义关键词规则自动填充专业面抽检标注表E列（辅助标注，非人工逐题判断）。

规则来自画像考点的专业内涵，逐题按题目文本关键词匹配，可复现、可审计。
目的：在没有人工逐题标注前，给出一版数据层证据；报告须注明为规则匹配结果。
"""
import json, os
from openpyxl import load_workbook

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
seed = json.load(open(os.path.join(ROOT, "data/seed_data.json"), encoding="utf-8"))["positions"]
profile = [t["考点"] for t in seed["会计（财务岗）"]["written"]["考点分布"]]

# 关键词规则：键为画像考点前缀（用于匹配全称），值为题目文本关键词
RULES = {
    "财务会计基础": [
        "收入确认", "收入准则", "五步法", "可变对价", "金融资产", "减值",
        "租赁准则", "租赁", "固定资产", "存货", "折旧", "无形资产",
        "会计恒等式", "所有者权益", "长期股权投资", "账务", "会计分录",
        "资本化", "费用化", "权责发生制", "交易价格",
    ],
    "财务报表与财务分析": [
        "财务报表", "财务分析", "偿债能力", "流动比率", "速动比率", "财务指标",
        "现金流", "净利润", "营业收入", "利润上升", "报表", "勾稽", "杜邦",
        "ROE", "毛利率", "净利率", "周转率", "应收账款", "先看什么指标",
    ],
    "税法": [
        "增值税", "企业所得税", "所得税", "递延所得税", "会税差异", "税法",
        "税务", "消费税", "个税", "纳税", "抵扣", "汇算清缴",
    ],
    "成本与管理会计": [
        "成本", "管理会计", "业财融合", "预算", "归集", "分配", "降本增效",
        "成本控制", "决策支持",
    ],
    "财务管理": [
        "投资", "融资", "债务工具", "权益工具", "汇率", "货币政策", "GDP",
        "资本预算", "货币时间价值", "资金管理", "财务建模", "金融工具",
        "国债", "风险", "多余资金",
    ],
    "审计与内部控制基础": [
        "审计", "函证", "内部控制", "内控", "控制测试", "实质性程序",
        "舞弊", "独立性", "审计证据", "合规",
    ],
    "Excel 与财务数据处理": [
        "Excel", "VLOOKUP", "SUMIFS", "Power BI", "Tableau", "数据处理",
        "ERP", "财务系统", "财务软件", "数据分析工具",
    ],
}


def match(question):
    """返回该题命中的画像考点全称列表。"""
    hits = []
    for p in profile:
        prefix = next((k for k in RULES if p.startswith(k)), None)
        if prefix and any(kw.lower() in question.lower() for kw in RULES[prefix]):
            hits.append(p)
    return hits


path = os.path.join(ROOT, "抽检标注表-财务专业面.xlsx")
wb = load_workbook(path)
ws = wb["考点标注"]
n = 0
for ri in range(2, ws.max_row + 1):
    if ws.cell(ri, 1).value is None:
        continue
    q = str(ws.cell(ri, 4).value or "")
    hits = match(q)
    ws.cell(ri, 5, "；".join(hits))
    n += 1
    print(f"[{ri-1:2d}] {q[:28]:30s} -> {'；'.join(hits) if hits else '(无匹配)'}")

info = wb["说明"]
note_row = info.max_row + 2
info.cell(note_row, 1, "【标注方式说明】E列由 scripts/auto_annotate_professional.py 按画像考点关键词规则自动匹配生成，")
info.cell(note_row + 1, 1, "属于可复现的数据层辅助标注，非人工逐题判断；正式报告须注明此口径，人工复核后可覆盖。")
wb.save(path)
print(f"\n已自动标注 {n} 题，结果写回 {path}")
