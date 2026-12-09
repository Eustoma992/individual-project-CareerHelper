#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""备考诊断计算器：基线 / 混淆矩阵 / 阈值三档 / 分层增益。

纯标准库实现，不依赖 numpy 与 pandas —— 训练环境里这类依赖经常缺失，
诊断脚本必须能裸跑。样本量较小时的降级规则见 references/evaluation-protocol.md。

用法：
    python diagnose.py --csv practice.csv --out report.md
    python diagnose.py --records <CareerHelper项目>/data/user_records.json --out report.md
    python diagnose.py --csv practice.csv --json result.json
"""

import argparse
import csv
import json
import math
import random
import sys
from collections import Counter, defaultdict

DIFF_MAP = {"易": 1.0, "简单": 1.0, "中": 3.0, "中等": 3.0, "难": 5.0, "困难": 5.0}


# ---------------------------------------------------------------- 数据加载
def parse_difficulty(v):
    if v is None or v == "":
        return 3.0
    s = str(v).strip()
    if s in DIFF_MAP:
        return DIFF_MAP[s]
    try:
        return float(s)
    except ValueError:
        return 3.0


def parse_label(v):
    s = str(v).strip().lower()
    if s in ("1", "true", "yes", "y", "对", "正确", "会"):
        return 1
    if s in ("0", "false", "no", "n", "错", "错误", "不会"):
        return 0
    raise ValueError("correct 列无法解析：%r（支持 1/0、对/错、true/false）" % v)


def load_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit("CSV 为空")
    need = {"examinee", "topic", "difficulty", "correct"}
    if not need.issubset(rows[0].keys()):
        sys.exit("CSV 缺少必需列：需要 %s，实际 %s" % (sorted(need), sorted(rows[0].keys())))
    out = []
    for i, r in enumerate(rows):
        out.append({
            "examinee": r["examinee"].strip() or ("anon-%d" % i),
            "topic": r["topic"].strip() or "未分类",
            "difficulty": parse_difficulty(r["difficulty"]),
            "correct": parse_label(r["correct"]),
            "question": (r.get("question") or "").strip(),
        })
    return out


def load_records(path):
    """读取 CareerHelper 的 user_records.json（嵌套 detail 结构）。"""
    data = json.load(open(path, encoding="utf-8"))
    blocks = data.get("written", []) if isinstance(data, dict) else data
    out = []
    for bi, block in enumerate(blocks):
        who = block.get("examinee") or ("session-%d" % bi)
        for d in block.get("detail", []):
            if "ok" not in d:
                continue
            out.append({
                "examinee": who,
                "topic": d.get("topic", "未分类"),
                "difficulty": parse_difficulty(d.get("difficulty", 3)),
                "correct": 1 if d["ok"] else 0,
                "question": (d.get("question") or "").strip(),
            })
    if not out:
        sys.exit("records 文件里没有可用的作答明细（需要 detail[].ok 字段）")
    return out


# ---------------------------------------------------------------- 特征与切分
def build_matrix(rows):
    topics = sorted({r["topic"] for r in rows})
    tindex = {t: i for i, t in enumerate(topics)}
    X, y, groups, diff = [], [], [], []
    for r in rows:
        vec = [0.0] * len(topics)
        vec[tindex[r["topic"]]] = 1.0
        vec.append(r["difficulty"])
        X.append(vec)
        y.append(r["correct"])
        groups.append(r["examinee"])
        diff.append(r["difficulty"])
    return X, y, groups, diff, topics


def split_by_group(groups, ratio=0.25):
    uniq = sorted(set(groups))
    step = max(1, int(round(1 / ratio)))
    test_groups = set(uniq[::step])
    if not test_groups or len(test_groups) == len(uniq):
        test_groups = set(uniq[-max(1, len(uniq) // 4):])
    tr = [i for i, g in enumerate(groups) if g not in test_groups]
    te = [i for i, g in enumerate(groups) if g in test_groups]
    return tr, te


def split_random(n, ratio=0.25, seed=7):
    idx = list(range(n))
    random.Random(seed).shuffle(idx)
    k = max(1, int(n * ratio))
    return idx[k:], idx[:k]


# ---------------------------------------------------------------- 模型
def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def solve_linear(A, b):
    """高斯-约当消元解 A x = b（A 为方阵，规模 <= 20，直接裸算）。"""
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-12:
            return None
        M[col], M[piv] = M[piv], M[col]
        pv = M[col][col]
        M[col] = [v / pv for v in M[col]]
        for r in range(n):
            if r != col and M[r][col] != 0.0:
                f = M[r][col]
                M[r] = [a - f * c for a, c in zip(M[r], M[col])]
    return [M[i][n] for i in range(n)]


def fit_logistic(X, y, ridge=1e-4, iters=25):
    """IRLS（牛顿法）拟合逻辑回归。

    梯度下降在本类数据上容易欠拟合——概率被压在 0.0~0.5 之间，
    阈值 0.5 直接失效，看起来像「模型等于多数类基线」。牛顿法 8~12 步收敛，
    参数规模只有十几个，用不上任何线性代数库。
    """
    d = len(X[0]) + 1
    A = [[1.0] + row for row in X]
    w = [0.0] * d
    w[0] = math.log(max(1e-6, sum(y) / max(1, len(y) - sum(y))))
    for _ in range(iters):
        p = [sigmoid(sum(wj * xj for wj, xj in zip(w, row))) for row in A]
        grad = [sum((yi - pi) * row[j] for yi, pi, row in zip(y, p, A)) for j in range(d)]
        if max(abs(g) for g in grad) < 1e-6:
            break
        H = [[0.0] * d for _ in range(d)]
        for pi, row in zip(p, A):
            wt = max(pi * (1 - pi), 1e-8)
            for j in range(d):
                rj = row[j] * wt
                for k in range(j, d):
                    H[j][k] += rj * row[k]
        for j in range(d):
            for k in range(j):
                H[j][k] = H[k][j]
            H[j][j] += ridge
        step = solve_linear(H, grad)
        if step is None:
            break
        w = [wj + sj for wj, sj in zip(w, step)]
    return w[1:], w[0]


def predict(X, w, b):
    return [sigmoid(b + sum(wj * xj for wj, xj in zip(w, xi))) for xi in X]


def standardize(Xtr, Xte):
    d = len(Xtr[0])
    mu = [sum(row[j] for row in Xtr) / len(Xtr) for j in range(d)]
    sd = []
    for j in range(d):
        var = sum((row[j] - mu[j]) ** 2 for row in Xtr) / max(1, len(Xtr) - 1)
        sd.append(math.sqrt(var) or 1.0)
    norm = lambda X: [[(row[j] - mu[j]) / sd[j] for j in range(d)] for row in X]
    return norm(Xtr), norm(Xte)


# ---------------------------------------------------------------- 指标
def accuracy(y, pred):
    return sum(1 for a, b in zip(y, pred) if a == b) / len(y)


def baselines(ytr, yte, diff_tr, diff_te):
    p_tr = sum(ytr) / len(ytr)
    maj_label = 1 if p_tr >= 0.5 else 0
    acc_maj = accuracy(yte, [maj_label] * len(yte))
    p_te = sum(yte) / len(yte)
    acc_rand = p_tr * p_te + (1 - p_tr) * (1 - p_te)
    # 「只按难度判」的切点取训练集上最优的那个难度值，
    # 直接拿中位数当切点在难度只分三档时会把所有题判成同一个答案。
    best = None
    for cut in sorted(set(diff_tr)):
        acc_tr = accuracy(ytr, [1 if d <= cut else 0 for d in diff_tr])
        if best is None or acc_tr > best[0]:
            best = (acc_tr, cut)
    cut = best[1]
    acc_diff = accuracy(yte, [1 if d <= cut else 0 for d in diff_te])
    return {"majority": acc_maj, "random": acc_rand, "difficulty": acc_diff,
            "p_tr": p_tr, "cut": cut}


def choose_thresholds(proba):
    """固定阈值在概率分布退化时会被整体越过，此时改用分位阈值并如实标注。"""
    s = sorted(proba)
    n = len(s)
    above = sum(1 for p in proba if p >= 0.5) / n
    if 0.02 <= above <= 0.98:
        return [0.3, 0.5, 0.8], False
    q = lambda f: s[min(n - 1, int(f * n))]
    return [q(0.3), q(0.5), q(0.7)], True


def threshold_metrics(y, proba, thr):
    tp = fp = fn = tn = 0
    for yi, p in zip(y, proba):
        pred = 1 if p >= thr else 0
        if pred == 1 and yi == 1:
            tp += 1
        elif pred == 1 and yi == 0:
            fp += 1
        elif pred == 0 and yi == 1:
            fn += 1
        else:
            tn += 1
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    n = tp + fp + fn + tn
    return {"thr": thr, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": prec, "recall": rec, "f1": f1,
            "acc": (tp + tn) / n if n else 0.0}


def lift_table(y, proba, bins=5):
    pairs = sorted(zip(proba, y), key=lambda t: t[0])
    size = max(1, len(pairs) // bins)
    rows = []
    for b in range(bins):
        chunk = pairs[b * size:(b + 1) * size] if b < bins - 1 else pairs[b * size:]
        if not chunk:
            continue
        err = 1 - sum(yy for _, yy in chunk) / len(chunk)
        rows.append({"bin": b + 1, "n": len(chunk),
                     "mean_p": sum(p for p, _ in chunk) / len(chunk),
                     "err": err})
    return rows


def lift_quality(rows):
    """判读分层信号。允许相邻档 3 个点以内的倒挂——概率只有三四个取值时，
    尾部两档的错误率差本来就在抽样噪声范围内，按严格单调判会误杀有效信号。"""
    errs = [r["err"] for r in rows]
    if len(errs) < 2:
        return "样本不足，无法判断", 0.0
    gap = errs[0] - errs[-1]
    mono = all(errs[i] >= errs[i + 1] - 0.03 for i in range(len(errs) - 1))
    if mono and gap > 0.20:
        verdict = "首尾差 > 20 点且无实质倒挂：排序能力可靠，可直接排复习优先级"
    elif mono and gap > 0.10:
        verdict = "首尾差 10~20 点：排序能力弱，只用于粗排（重点区 / 一般区）"
    elif gap > 0.20:
        verdict = "首尾差足够但中间档倒挂明显：可用首尾两端做「必须补 / 可跳过」，中间档不下结论"
    else:
        verdict = "首尾差 < 10 点：无排序能力，退回「考点频次 × 个人错题率」启发式排序"
    return verdict, gap


# ---------------------------------------------------------------- 报告
def pct(x):
    return "%.1f%%" % (x * 100)


def render(rows, res):
    L = []
    L.append("# 备考诊断计算输出\n")
    L.append("样本 %d 条作答，%d 名考生，%d 个考点。\n" % (
        res["n"], res["n_examinee"], res["n_topic"]))

    L.append("## 一、基线对比（测试集）\n")
    L.append("| 方法 | 准确率 | 与模型差 |")
    L.append("|---|---|---|")
    L.append("| 多数类（全判%s） | %s | %+.1f 点 |" % (
        "会" if res["base"]["p_tr"] >= 0.5 else "不会",
        pct(res["base"]["majority"]),
        (res["base"]["majority"] - res["acc"]) * 100))
    L.append("| 随机猜 | %s | %+.1f 点 |" % (pct(res["base"]["random"]),
                                          (res["base"]["random"] - res["acc"]) * 100))
    L.append("| 只按难度判（切点 %.1f） | %s | %+.1f 点 |" % (
        res["base"]["cut"], pct(res["base"]["difficulty"]),
        (res["base"]["difficulty"] - res["acc"]) * 100))
    L.append("| **本模型（逻辑回归）** | **%s** | — |\n" % pct(res["acc"]))

    gap_d = res["acc"] - res["base"]["difficulty"]
    if gap_d <= 0.01:
        L.append("> 模型相对「只按难度判」仅 %+.1f 点增量：信号几乎全部集中在难度里，"
                 "应优先补数据（个人历史正确率）而非换算法。\n" % (gap_d * 100))
    else:
        L.append("> 模型相对「只按难度判」有 %+.1f 点增量，题型特征提供了额外信息。\n" % (gap_d * 100))

    L.append("## 二、混淆矩阵（标准档阈值 %.3f）\n" % res["thresholds"][1]["thr"])
    m50 = res["thresholds"][1]
    L.append("| 格位 | 题数 | 占比 |")
    L.append("|---|---|---|")
    L.append("| 真掌握（预测会/实际会） | %d | %s |" % (m50["tp"], pct(m50["tp"] / res["n_te"])))
    L.append("| **假安全（预测会/实际不会）** | **%d** | **%s** |" % (m50["fp"], pct(m50["fp"] / res["n_te"])))
    L.append("| 白复习（预测不会/实际会） | %d | %s |" % (m50["fn"], pct(m50["fn"] / res["n_te"])))
    L.append("| 真漏洞（预测不会/实际不会） | %d | %s |\n" % (m50["tn"], pct(m50["tn"] / res["n_te"])))

    L.append("## 三、阈值三档\n")
    if res["thr_fallback"]:
        L.append("> 注意：模型预测概率分布在 0/1 两侧退化（几乎没有样本跨过 0.50），"
                 "固定阈值 0.3/0.5/0.8 全部落在同一个区间，此时改用预测概率的分位阈值。"
                 "这通常意味着特征对「答对」的解释力弱，先看第一节的基线差再决定阈值。\n")
    L.append("| 档位 | 阈值 | 精确率 | 召回率 | F1 | 误放行 | 误拦 | 准确率 |")
    L.append("|---|---|---|---|---|---|---|---|")
    labels = {0.3: "激进", 0.5: "标准", 0.8: "保守"}
    for i, r in enumerate(res["thresholds"]):
        name = ["激进", "标准", "保守"][i] if res["thr_fallback"] else labels.get(r["thr"], "-")
        L.append("| %s | %.3f | %s | %s | %s | %d 题 | %d 题 | %s |" % (
            name, r["thr"], pct(r["precision"]), pct(r["recall"]),
            pct(r["f1"]), r["fp"], r["fn"], pct(r["acc"])))
    L.append("")

    L.append("## 四、分层增益\n")
    L.append("| 档位 | 样本 | 平均预测 | 实际错误率 |")
    L.append("|---|---|---|---|")
    for r in res["lift"]:
        L.append("| 档 %d | %d | %.3f | %s |" % (r["bin"], r["n"], r["mean_p"], pct(r["err"])))
    L.append("")
    L.append("> 首尾差 %.1f 个百分点。%s\n" % (res["lift_gap"] * 100, res["lift_verdict"]))

    L.append("## 五、切分对照（数据纪律）\n")
    L.append("| 切分方式 | 准确率 |")
    L.append("|---|---|")
    L.append("| 按考生分组切分 | %s |" % pct(res["acc"]))
    L.append("| 随机切分 | %s |" % pct(res["acc_rand"]))
    L.append("")
    L.append("> 差值 %+.1f 点。差值超过 1 点说明存在个体泄漏（同一人多条记录跨集）；"
             "不超过 0.5 点说明当前特征不含个体身份信息。\n" % ((res["acc_rand"] - res["acc"]) * 100))

    L.append("## 六、诚实声明（需人工补齐口径）\n")
    L.append("- 样本：%d 条，%d 名考生，%d 个考点" % (res["n"], res["n_examinee"], res["n_topic"]))
    L.append("- 口径：待填（真实记录 / 模拟扩样 / 自评）")
    L.append("- 自证风险：待填（若样本由难度规则生成，模型高分是必然结果）")
    L.append("- 适用边界：待填（岗位、科目、时间段）")
    return "\n".join(L)


# ---------------------------------------------------------------- 主流程
SMALL_LIST = 30     # 低于此只列错题清单
MODEL_MIN = 100     # 低于此只做描述统计，不训练模型


def describe_report(rows, list_only):
    """样本不足时的降级输出：<30 条列错题清单，30~99 条做描述统计。两种都不建模。"""
    n = len(rows)
    who = len({r["examinee"] for r in rows})
    by_topic = {}
    for r in rows:
        s = by_topic.setdefault(r["topic"], {"n": 0, "wrong": 0})
        s["n"] += 1
        if not r["correct"]:
            s["wrong"] += 1
    ranked = sorted(by_topic.items(), key=lambda kv: (-kv[1]["wrong"], kv[0]))
    total_wrong = sum(v["wrong"] for v in by_topic.values())

    # 节序号由计数器生成：条件分支跳过某节时，后面的编号仍然连续
    CN = ["一", "二", "三", "四", "五", "六"]
    seq = [0]

    def head(title):
        s = "## %s、%s\n" % (CN[seq[0]], title)
        seq[0] += 1
        return s

    L = ["# 备考诊断（%s）" % ("仅错题清单" if list_only else "描述统计 · 未建模"), ""]
    L.append("样本 %d 条作答，%d 名考生，%d 个考点。**低于 %d 条建模门槛，"
             "按协议不训练模型、不输出掌握度百分比。**" % (n, who, len(by_topic), MODEL_MIN))
    L.append("")

    L.append(head("各考点错题分布"))
    L.append("| 考点 | 题数 | 错题 | 错误率 | 占全部错题 |")
    L.append("|---|---|---|---|---|")
    for t, v in ranked:
        share = v["wrong"] / total_wrong if total_wrong else 0.0
        L.append("| %s | %d | %d | %s | %s |" % (
            t, v["n"], v["wrong"], pct(v["wrong"] / v["n"]), pct(share)))
    L.append("")

    if total_wrong and not list_only:
        top = [t for t, v in ranked[:2] if v["wrong"]]
        top_wrong = sum(by_topic[t]["wrong"] for t in top)
        L.append(head("错误集中度"))
        L.append("%d 道错题中，%d 道集中在「%s」——占 %s。"
                 "复习时间有限时先动这几个考点，比平均分配有效。\n" % (
                     total_wrong, top_wrong, "」「".join(top),
                     pct(top_wrong / total_wrong)))
        if len(by_topic) >= 3:
            thin = [t for t, v in ranked if v["n"] <= 1]
            if thin:
                L.append("「%s」每题只出现一次，样本太薄，无法判断是薄弱还是偶发，"
                         "**不要据此砍掉考点**。\n" % "」「".join(thin[:4]))

    L.append(head("错题清单"))
    wrongs = [r for r in rows if not r["correct"]]
    if wrongs:
        has_q = any(r.get("question") for r in wrongs)
        if has_q:
            L.append("| # | 考点 | 难度 | 题干 |")
            L.append("|---|---|---|---|")
            for i, r in enumerate(wrongs, 1):
                q = r.get("question") or "—"
                if len(q) > 42:
                    q = q[:42] + "…"
                L.append("| %d | %s | %.1f | %s |" % (i, r["topic"], r["difficulty"], q))
        else:
            L.append("| # | 考点 | 难度 |")
            L.append("|---|---|---|")
            for i, r in enumerate(wrongs, 1):
                L.append("| %d | %s | %.1f |" % (i, r["topic"], r["difficulty"]))
        L.append("")

    L.append(head("这条数据能支撑什么"))
    L.append("- 能：错题分布、复习先后顺序、需要重点补的考点")
    L.append("- 不能：混淆矩阵、阈值三档、分层增益、任何「掌握度 xx%」——样本量不足，"
             "这些数字会过拟合且不可复现")
    L.append("- 想走完整体检，需要累计到 **%d 条以上逐题对错记录**（含难度标签）" % MODEL_MIN)
    L.append("")
    L.append(head("诚实声明"))
    L.append("- 样本：%d 条，%d 名考生" % (n, who))
    L.append("- 口径：真实作答记录，未扩样")
    L.append("- 自证风险：不适用（未建模，不存在模型自证问题）")
    L.append("- 适用边界：仅对该岗位、该时段有效；跨岗位的数据不可合并统计")
    return "\n".join(L)


def diagnose(rows):
    if len(rows) < MODEL_MIN:
        text = describe_report(rows, list_only=len(rows) < SMALL_LIST)
        return text

    X, y, groups, diff, topics = build_matrix(rows)
    tr, te = split_by_group(groups)
    Xtr, Xte = [X[i] for i in tr], [X[i] for i in te]
    ytr, yte = [y[i] for i in tr], [y[i] for i in te]
    dtr, dte = [diff[i] for i in tr], [diff[i] for i in te]

    if len(set(ytr)) < 2 or len(set(yte)) < 2:
        sys.exit("训练集或测试集只有单一类别，无法评估。请检查 correct 列分布或减少分组切分比例。")

    Xtr_n, Xte_n = standardize(Xtr, Xte)
    w, b = fit_logistic(Xtr_n, ytr)
    proba = predict(Xte_n, w, b)

    # 随机切分对照
    tr2, te2 = split_random(len(rows))
    Xtr2, Xte2 = [X[i] for i in tr2], [X[i] for i in te2]
    ytr2, yte2 = [y[i] for i in tr2], [y[i] for i in te2]
    Xtr2_n, Xte2_n = standardize(Xtr2, Xte2)
    w2, b2 = fit_logistic(Xtr2_n, ytr2)
    acc_rand = accuracy(yte2, [1 if p >= 0.5 else 0 for p in predict(Xte2_n, w2, b2)])

    base = baselines(ytr, yte, dtr, dte)
    acc = accuracy(yte, [1 if p >= 0.5 else 0 for p in proba])
    thr_list, fallback = choose_thresholds(proba)
    thresholds = [threshold_metrics(yte, proba, t) for t in thr_list]
    lift = lift_table(yte, proba, 5)
    verdict, gap = lift_quality(lift)

    return {
        "n": len(rows), "n_examinee": len(set(groups)), "n_topic": len(topics),
        "n_te": len(yte), "acc": acc, "acc_rand": acc_rand, "base": base,
        "thresholds": thresholds, "thr_fallback": fallback,
        "lift": lift, "lift_verdict": verdict, "lift_gap": gap,
        "proba_min": min(proba), "proba_max": max(proba),
        "topics": topics,
        "test_topics_top": Counter(r["topic"] for r in rows if r["correct"] == 0).most_common(5),
    }


# ---------------------------------------------------------------- 自检
def synthetic(seed=42, n_examinees=200, per_examinee=20):
    """固定种子合成数据：IRT 2PL 简化版，题目难度 1~5，考点循环分配。"""
    rnd = random.Random(seed)
    topics = ["数据库与SQL", "数据结构与算法", "操作系统与网络", "中间件与分布式", "设计模式"]
    rows = []
    for e in range(n_examinees):
        theta = rnd.gauss(0, 1)
        for k in range(per_examinee):
            d = rnd.choice([1, 2, 3, 4, 5])
            p = sigmoid(1.4 * (theta - (d - 3)))
            rows.append({
                "examinee": "E%03d" % e,
                "topic": topics[k % len(topics)],
                "difficulty": float(d),
                "correct": 1 if rnd.random() < p else 0,
            })
    return rows


def selftest():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(("PASS  " if cond else "FAIL  ") + name + (("  " + detail) if detail else ""))
        ok = ok and cond

    res = diagnose(synthetic())
    print("— 常规路径（%d 条，%d 名考生）—" % (res["n"], res["n_examinee"]))
    check("概率分布跨过 0.50", res["proba_min"] < 0.5 < res["proba_max"],
          "[%.2f, %.2f]" % (res["proba_min"], res["proba_max"]))
    check("分层首尾差 > 15 点", res["lift_gap"] > 0.15, "%.1f 点" % (res["lift_gap"] * 100))
    fps = [t["fp"] for t in res["thresholds"]]
    check("误放行随阈值递减", fps[0] >= fps[1] >= fps[2], str(fps))
    check("模型不低于多数类基线", res["acc"] >= res["base"]["majority"] - 0.02,
          "%.3f vs %.3f" % (res["acc"], res["base"]["majority"]))
    check("未误用分位阈值", not res["thr_fallback"])
    check("三档阈值齐全", len(res["thresholds"]) == 3)

    print("— 退化路径（正类占比 1%，概率应整体落在 0.5 以下）—")
    rnd = random.Random(7)
    deg = [{"examinee": "D%03d" % (i // 20), "topic": "T%d" % (i % 4),
            "difficulty": float(1 + i % 5), "correct": 1 if rnd.random() < 0.01 else 0}
           for i in range(1600)]
    deg_res = diagnose(deg)
    check("概率不在 0.5 两侧展开", deg_res["proba_max"] < 0.5, "max=%.3f" % deg_res["proba_max"])
    check("自动切换为分位阈值", deg_res["thr_fallback"])

    print()
    print("SELFTEST " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="备考诊断：基线 / 混淆矩阵 / 阈值三档 / 分层增益")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--csv", help="CSV 路径，列：examinee,topic,difficulty,correct")
    g.add_argument("--records", help="CareerHelper user_records.json 路径")
    g.add_argument("--selftest", action="store_true", help="用合成数据跑回归自检")
    ap.add_argument("--out", help="Markdown 输出路径，默认 stdout")
    ap.add_argument("--json", dest="json_out", help="JSON 结果输出路径")
    a = ap.parse_args()

    if a.selftest:
        sys.exit(selftest())
    if not (a.csv or a.records):
        ap.error("需要 --csv、--records 或 --selftest 之一")

    rows = load_csv(a.csv) if a.csv else load_records(a.records)
    out = diagnose(rows)

    # 样本不足时 diagnose 直接返回 Markdown 文本，没有模型结果可出
    if isinstance(out, str):
        md, res = out, None
    else:
        md, res = render(rows, out), out

    if a.out:
        open(a.out, "w", encoding="utf-8").write(md)
        print("已写入 %s" % a.out)
    else:
        print(md)

    if a.json_out:
        if res is None:
            print("样本不足，未生成 JSON（无模型指标可输出）")
        else:
            json.dump(res, open(a.json_out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print("已写入 %s" % a.json_out)


if __name__ == "__main__":
    main()
