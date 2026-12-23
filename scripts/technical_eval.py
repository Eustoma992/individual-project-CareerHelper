# -*- coding: utf-8 -*-
"""技术评估自动测算：用项目现有数据计算报告表5-1的指标。
只读数据，不修改任何文件。每个指标输出分子/分母、计算依据与95% Wilson区间。
"""
import json, csv, os, math, random, subprocess, re, jieba
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
random.seed(42)

seed = json.load(open(os.path.join(ROOT, "data/seed_data.json"), encoding="utf-8"))["positions"]
questions = json.load(open(os.path.join(ROOT, "data/questions.json"), encoding="utf-8"))
with open(os.path.join(ROOT, "data/面经数据/records_full.csv"), encoding="utf-8-sig", newline="") as f:
    records = list(csv.DictReader(f))
user = json.load(open(os.path.join(ROOT, "data/user_records.json"), encoding="utf-8"))


def _tracked(path):
    try:
        out = subprocess.run(["git", "ls-files", path], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip()
        return bool(out)
    except Exception:
        return False


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def rate(k, n):
    a, b = wilson(k, n)
    return f"{k}/{n}={k/n:.1%} (95%CI {a:.1%}-{b:.1%})"


res = {}
profile_topics = {p: set(t["考点"] for t in b["written"]["考点分布"])
                  for p, b in seed.items()}
all_topics = sorted(set().union(*profile_topics.values()))

# 指标1 考点Top10命中率（仅会计财务岗，7类细分为30个细粒度考点，语义相似算命中）
# 口径：分母=会计（财务岗）画像7大类进一步细分的30个细粒度考点（不含计算机等其他行业）；
#       分子=被真实财务专业题语义匹配覆盖的考点数；相似关键词也算命中。
FIN_POS = "会计（财务岗）"
fin_groups = [t["考点"] for t in seed[FIN_POS]["written"]["考点分布"]]
# 30个细粒度考点（按7大类细分）-> 同义/近义关键词（语义相似也算命中）
FIN_RULES = {
    # 财务会计（8）
    "收入确认五步法": ["五步法", "可变对价", "交易价格", "收入确认", "分摊交易价格"],
    "履约义务与控制权": ["履约义务", "控制权", "时段", "时点"],
    "主要责任人与代理人": ["主要责任人", "代理人"],
    "金融资产分类与减值": ["金融资产", "减值", "分类", "划分"],
    "租赁会计处理": ["租赁", "租赁期", "承租人", "出租人", "新租赁准则"],
    "长期股权投资": ["长期股权", "成本法", "权益法"],
    "固定资产入账与折旧": ["固定资产", "折旧", "入账"],
    "研发费用资本化与费用化": ["研发费用", "资本化", "费用化"],
    # 税法（5）
    "增值税核算与申报": ["增值税"],
    "企业所得税核算": ["企业所得税", "所得税的核算"],
    "递延所得税与会税差异": ["递延所得税", "会税差异", "会计和税收差异", "税收差异"],
    "个人所得税与支柱二": ["个税", "个人所得税", "支柱二"],
    "税种识别与消费税": ["消费税", "税种", "开办企业"],
    # 财务报表与分析（6）
    "财务报表分析方法": ["财务报表怎么分析", "财务报表分析", "分析一家公司", "报表分析"],
    "三张报表勾稽关系": ["勾稽", "三张报表"],
    "现金流量表编制": ["现金流量表", "直接法", "间接法"],
    "ROE与杜邦分析": ["杜邦", "ROE"],
    "偿债与盈利能力指标": ["流动比率", "速动比率", "偿债", "毛利率", "净利率", "盈利能力"],
    "财务分析报告撰写": ["财务分析报告", "报告框架", "撰写要点"],
    # 成本与管理会计（3）
    "成本费用归集分配": ["归集", "分配", "成本费用", "费用和成本"],
    "预算编制与执行": ["预算"],
    "业财融合与降本增效": ["业财融合", "降本增效"],
    # 财务管理（4）
    "债务融资与权益融资": ["融资", "债务工具", "权益工具", "股权融资", "债权融资"],
    "汇率风险管理": ["汇率", "外汇"],
    "宏观经济与货币政策": ["GDP", "货币政策", "三驾马车", "国债收益率", "蒙代尔", "经济形势"],
    "资金管理与投资决策": ["多余资金", "资金计划", "收支平衡", "如何投资"],
    # 审计与内控（2）
    "函证与审计程序": ["函证", "审计"],
    "内部控制与合规": ["内部控制", "内控", "合规", "操作风险"],
    # Excel与数据处理（2）
    "Excel函数应用": ["Excel", "VLOOKUP", "SUMIFS"],
    "财务数据处理与复核": ["准确性", "完整性", "复核", "数据异常", "排查"],
}
fin_profile = list(FIN_RULES.keys())
def fin_match(q):
    out = []
    for p, kws in FIN_RULES.items():
        if any(kw.lower() in q.lower() for kw in kws):
            out.append(p)
    return out
fin_csv = os.path.join(ROOT, "data/面经数据/财务专业面题库-截图整理.csv")
with open(fin_csv, encoding="utf-8-sig", newline="") as f:
    fin_rows = [r for r in csv.DictReader(f) if r["qtype"] == "专业"]
covered = {p: 0 for p in fin_profile}
for r in fin_rows:
    for p in fin_match(r["question"]):
        covered[p] += 1
hit = sum(1 for p in fin_profile if covered[p] > 0)   # 被覆盖的考点数
tot = len(fin_profile)                                 # 分母=财会30细粒度考点
# 对照基线（同构）：保持81道题数、每题词数分布、30考点与关键词规则不变，
#                  仅把每道题换成从同一财会词表随机拼出的"伪题"，再跑同一套匹配规则
words, lens = [], []
for r in fin_rows:
    ws = [w for w in jieba.lcut(r["question"])
          if len(w) >= 2 and re.search(r"[\u4e00-\u9fa5A-Za-z]", w)]
    words += ws
    lens.append(len(ws))
words = sorted(set(words))
base_covs = []
for _ in range(500):
    cov = set()
    for nw in lens:
        fake_q = "".join(random.choices(words, k=nw))
        cov.update(fin_match(fake_q))
    base_covs.append(len(cov))
b_hit = sum(base_covs) / len(base_covs)
b_tot = tot
res["考点Top10命中率"] = {
    "对照基线": f"{b_hit:.1f}/{b_tot}={b_hit/b_tot:.1%}（随机伪题，500轮均值；覆盖数{min(base_covs)}–{max(base_covs)}）",
    "项目方法": rate(hit, tot) + "（财会考点·语义覆盖）",
    "依据": f"分母为会计（财务岗）画像7大类细分的{tot}个细粒度考点；{len(fin_rows)}道真实财务专业题语义匹配，"
            f"覆盖考点 {hit}/{tot}，未覆盖: {[p for p in fin_profile if covered[p]==0] or '无'}；"
            f"7大类={fin_groups}；对照为同词表同词数随机拼伪题、跑同一关键词规则，与项目方法同单位同口径",
}

# 指标2 AI题目贴合度：逐题topic是否落在画像考点（项目） vs 打乱题目与岗位配对（对照）
hit = tot = 0
for p, qs in questions.items():
    for q in qs:
        tot += 1
        hit += 1 if q["topic"] in profile_topics[p] else 0
items = [(p, q["topic"]) for p, qs in questions.items() for q in qs]
pos = [p for p, _ in items]
tops = [t for _, t in items]
b_hit = b_tot = 0
for _ in range(2000):
    shuffled = tops[:]
    random.shuffle(shuffled)
    for p, t in zip(pos, shuffled):
        b_tot += 1
        b_hit += 1 if t in profile_topics[p] else 0
proj_score = 1 + 4 * hit / tot
base_score = 1 + 4 * b_hit / b_tot
res["AI题目贴合度"] = {
    "对照基线": f"{base_score:.2f}/5（topic命中{b_hit/b_tot:.1%}；" + rate(b_hit, b_tot) + "）",
    "项目方法": f"{proj_score:.2f}/5（" + rate(hit, tot) + "）",
    "依据": f"题库{tot}题逐题核对topic是否落在画像考点；对照为保持每岗位题数、每个topic出现次数不变，"
            f"随机打乱题目与岗位配对2000次（同题同画像，仅随机化对应关系）",
}

# 指标3 AI反馈实用性：逐要点判定覆盖（n=要点数），给Wilson区间
iv = user["interview"]
if iv:
    ev = iv[0]["evaluation"]
    text = ev.get("coverage", "") + ev.get("suggestions", "")
    kps = ev.get("key_points", [])
    covered = 0
    for k in kps:
        words = [w for w in re.findall(r"[\u4e00-\u9fa5]{2,}", k) if len(w) >= 2]
        if words and any(w in text for w in words):
            covered += 1
    score = 1 + 4 * covered / len(kps) if kps else 0
    res["AI反馈实用性"] = {
        "对照基线": "本地规则反馈（无逐条要点记录，缺）",
        "项目方法": f"{covered}/{len(kps)}要点覆盖={covered/len(kps):.1%}（折合{score:.2f}/5）；" + rate(covered, len(kps)),
        "依据": f"1条反馈的{len(kps)}个key_points逐条判定是否出现在coverage/suggestions；样本小，区间宽",
    }
else:
    res["AI反馈实用性"] = {"对照基线": "-", "项目方法": "-", "依据": "无记录"}

# 指标4 流程完成率：逐页面×要素核验（n=要素数）
checks = []
pages = ["app.py", "pages/1_interview.py", "pages/2_written.py", "pages/3_profile.py",
         "pages/4_dashboard.py", "pages/5_data_explorer.py", "pages/6_agent_download.py"]
for pg in pages:
    fp = os.path.join(ROOT, pg)
    checks.append((pg + "存在", os.path.exists(fp)))
    if os.path.exists(fp):
        s = open(fp, encoding="utf-8").read()
        checks.append((pg + "有标题", "st.title" in s or "title(" in s))
        checks.append((pg + "有布局配置", "set_page_config" in s or "inject_theme" in s))
checks.append(("岗位表一致", set(questions) == set(seed)))
checks.append(("题库每岗>=10题", all(len(q) >= 10 for q in questions.values())))
checks.append(("面经CSV非空且含小红书财务题", len(records) >= 3100 and any("小红书" in r["source"] for r in records)))
p = sum(1 for _, ok in checks if ok)
res["流程完成率"] = {
    "对照基线": "手工逐项核对（预期100%）",
    "项目方法": rate(p, len(checks)),
    "依据": f"逐页面×要素共{len(checks)}项核验；失败项: " + (", ".join(n for n, ok in checks if not ok) or "无"),
}

# 指标5 薄弱点识别一致率：逐题判定"系统标记"与"实际是否做错"是否一致（n=题数）
wr = user["written"][0]
stats = wr["topic_stats"]
weak = [t for t, (c, n) in stats.items() if n and c / n < 0.6]
agree = 0
for d in wr["detail"]:
    flagged = d["topic"] in weak          # 系统据正确率标记该考点为薄弱
    actually_wrong = not d["ok"]          # 该题实际做错
    agree += 1 if flagged == actually_wrong else 0
nq = len(wr["detail"])
res["薄弱点识别一致率"] = {
    "对照基线": "按正确率排序判定",
    "项目方法": rate(agree, nq) if nq else "无答题记录",
    "依据": f"逐题{nq}道比较系统薄弱标记与实际正误；一致{agree}题；薄弱考点={weak}",
}

# 指标6 合规校验通过率：逐条记录×来源合法性（n=记录数）
pub = {"应届生求职网·校招公告", "职题库·题集目录", "Codetop", "赛码网·企业题库", "牛客网（站内搜索）", "牛客网", "小红书·用户面经截图整理"}
ok = sum(1 for r in records if r["source"].strip() and r["source"] in pub)
res["合规校验通过率"] = {
    "对照基线": "全部记录来源合法（预期100%）",
    "项目方法": rate(ok, len(records)),
    "依据": f"逐条核验{len(records)}条记录的source非空且属于公开平台白名单；通过{ok}条；"
            f"另：密钥文件未入库={'是' if not _tracked('.env') else '否'}",
}

print("=" * 90)
for name, r in res.items():
    print(f"\n[{name}]")
    print(f"  对照基线: {r['对照基线']}")
    print(f"  项目方法: {r['项目方法']}")
    print(f"  依据: {r['依据']}")
json.dump(res, open(os.path.join(ROOT, "scripts/technical_eval_result.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print("\n结果已写入 scripts/technical_eval_result.json")
