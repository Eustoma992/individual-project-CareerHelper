# Skill Improvement Plan: career-prep-diagnostic

## Priority Summary

- **High Priority**: 2 项
- **Medium Priority**: 2 项
- **Low Priority**: 2 项

按 skill-improver 的冲突检测规则，这 6 项分别落在 4 个不同文件上，无重叠编辑，可按 High → Medium → Low 顺序直接执行。

---

## High Priority

### 1. 补「无个人练习数据」的第三条路径

**File**: `SKILL.md` 第 0 步表格与工作流入口
**Dimension**: Content Organization（逻辑组织）
**Impact**: 评分 +0（不在此rubric的计分项），可用性显著提升——`evals.json` 第 3 个用例当前无对应处理分支

**Current**:
第 0 步只有三行数据形态：仅口述 / ≥100 条逐题记录 / 多次记录带时间戳。全是"有个人作答数据"的前提。

**Suggested**:
在表格中补一行"有面经或真题数据、无个人作答记录"，并把第 0 步改造成两条分支：

- **路径 A（有个人记录）**：走第 1~5 步的完整诊断
- **路径 B（无个人记录）**：跳过基线、混淆矩阵与阈值三档（没有标签就没有模型），只做「考点频次 × 岗位分布」的启发式排序，并强制标注"这是考情推断，不是掌握度评估"；此时读 `references/job-signals.md`

**Reason**: 学生最常见的输入是一堆面经而不是逐题记录。当前正文会让模型硬套建模流程，或在没有标签的情况下编造"掌握度 72%"这类数字——这正是 skill 自己列出的「常见错误」第一条。

### 2. description 补反向边界

**File**: `SKILL.md` 第 3 行（frontmatter description）
**Dimension**: Description Quality（具体场景，20/25 → 25/25）
**Impact**: +5 分，总分 +1.25

**Current**:
> …Converts practice records into a baseline comparison, false-safety matrix, tri-level threshold decision, and a prioritized review plan.（263 字符）

**Suggested**（295 字符，仍在 150~300 最优区间）:
> …Converts practice records into a baseline comparison, false-safety matrix, tri-level threshold decision, and a prioritized review plan. NOT for 简历修改、面试话术打磨、职业规划建议.

**Reason**: 这三类请求与"备考诊断"共享"求职"语义，是最容易误触发的近邻；写清边界比事后纠正便宜。

---

## Medium Priority

### 3. 拆分模板与示例，新增 examples/

**File**: `references/report-template.md` → `examples/backend-diagnostic.md`
**Dimension**: Structural Integrity（目录结构，25/30 → 30/30）
**Impact**: +5 分，总分 +1.25

**Current**:
`report-template.md` 共 131 行，前半是空白骨架，后半是「填写示例（后端开发岗，模拟数据）」。一个文件两个用途。

**Suggested**:
- `report-template.md` 只留骨架与填写规则
- 新建 `examples/backend-diagnostic.md`：完整填写示例，数字取 `diagnose.py` 在实测数据上的真实输出（模型 68.1% / 多数类 66.3% / 只按难度 63.6% / 假安全 145 题 / 分层首尾差 44.4 点）
- `SKILL.md` 参考文件列表补一行指向 examples/

**Reason**: reviewer 的结构项明确要求 examples 与 references 分离；同时真实数字的示例比虚构示例更能校准输出格式。

### 4. 脚本加自检入口

**File**: `scripts/diagnose.py`
**Dimension**: Structural Integrity（资源引用）
**Impact**: 评分不变，回归成本从"手工造数据"降到一条命令

**Current**:
只有 `--csv` / `--records` 两种输入，改完参数需要另写生成脚本才能验证。

**Suggested**:
加 `--selftest`：内置一份固定种子的 IRT 合成数据，跑完整流程并断言四条不变量（概率跨过 0.5、分层首尾差 > 20 点、阈值单调、三档 FP 递减），最后打印 PASS/FAIL。同时用于验证退化路径（概率全落一侧）能正确切到分位阈值。

**Reason**: skill 的脚本要能被反复改。没有自检的脚本，第二次修改就会引入无人发现的回归——本次开发过程中已经出现过一次（梯度下降欠拟合导致阈值 0.5 全落空）。

---

## Low Priority

### 5. 正文补一段操作清单

**File**: `SKILL.md`，放在「数据纪律」之前
**Dimension**: Writing Style（祈使句 30/40 → 35/40）
**Impact**: +1 分

**Suggested**:
```
## 五分钟版
1. 看数据形态，定路径 A 或 B
2. 跑 scripts/diagnose.py，拿到基线差
3. 基线差 ≤ 1 点 → 停，改数据，不调参
4. 假安全题数 > 10% → 直接建议保守阈值
5. 分层首尾差 > 20 点 → 用档 1 排复习顺序
6. 补写四条诚实声明
```

**Reason**: 前四条步骤是长解释，赶时间的使用者需要一个可跳读的入口；同时提升祈使句占比。

### 6. 标注运行环境差异

**File**: `SKILL.md` 脚本小节
**Dimension**: Structural Integrity
**Impact**: 0 分

**Suggested**: 补一句「Windows 下用 `python scripts/diagnose.py`，无需 chmod；脚本为纯标准库，Python 3.8+ 均可」。

**Reason**: 参考实现来自 macOS/Linux 习惯，`chmod +x` 在 Windows 环境会直接报错。

---

## Quick Wins（十分钟内可做）

1. description 追加 `NOT for` 边界（一处字符串替换）
2. 示例段落整段剪切到 `examples/backend-diagnostic.md`
3. 正文补「五分钟版」清单

## Estimated Time to Complete

- High Priority: 20 分钟
- Medium Priority: 25 分钟
- Low Priority: 10 分钟
- **Total**: 约 55 分钟

## Expected Score Improvement

- Current: 93/100（A）
- After High Priority: 94.3/100（A）
- After All: **95.5/100（A）**，四维全部进入 Certified 区间

分数上限受"祈使句占比"限制——中文说明文里保留"为什么"的段落会天然拉低这一项，这是有意的取舍：把理由删干净能拿满分，但 skill 的可迁移性会下降。
