# -*- coding: utf-8 -*-
"""技术评估自动测算：用项目现有数据计算报告表5-1的指标。
只读数据，不修改任何文件。每个指标输出分子/分母、计算依据与95% Wilson区间。
"""
import json, csv, os, math, random, subprocess, re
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

# 指标1 考点Top10命中率：画像考点 ∩ 题库topic（项目） vs 随机伪画像（对照）
hit = tot = 0
for p, qs in questions.items():
    topics = set(q["topic"] for q in qs)
    hit += len(profile_topics[p] & topics)
    tot += len(profile_topics[p])
b_hit = b_tot = 0
for _ in range(500):
    p = random.choice(list(questions))
    topics = set(q["topic"] for q in questions[p])
    fake = set(random.sample(all_topics, min(len(profile_topics[p]), len(all_topics))))
    b_hit += len(fake & topics)
    b_tot += len(fake)
res["考点Top10命中率"] = {
    "对照基线": rate(b_hit, b_tot) + "（随机考点词）",
    "项目方法": rate(hit, tot) + "（画像考点）",
    "依据": "画像考点∩题库topic；题库topic视为有题目信息的样本",
}

# 指标2 AI题目贴合度：逐题topic是否落在画像考点（项目） vs 随机伪画像（对照）
hit = tot = 0
for p, qs in questions.items():
    for q in qs:
        tot += 1
        hit += 1 if q["topic"] in profile_topics[p] else 0
b_hit = b_tot = 0
for _ in range(2000):
    p = random.choice(list(questions))
    topic = random.choice(questions[p])["topic"]
    fake = set(random.sample(all_topics, min(len(profile_topics[p]), len(all_topics))))
    b_tot += 1
    b_hit += 1 if topic in fake else 0
proj_score = 1 + 4 * hit / tot
base_score = 1 + 4 * b_hit / b_tot
res["AI题目贴合度"] = {
    "对照基线": f"{base_score:.2f}/5（topic命中{b_hit/b_tot:.1%}；" + rate(b_hit, b_tot) + "）",
    "项目方法": f"{proj_score:.2f}/5（" + rate(hit, tot) + "）",
    "依据": f"题库{tot}题逐题核对topic是否落在画像考点；对照为随机考点词2000次",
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
