# Update Report: career-prep-diagnostic

- **执行时间**: 2026-12-09 13:10
- **依据**: `docs/skill-review/improvement-plan-career-prep-diagnostic.md`
- **备份**: `docs/skill-review/backup-20261209-131050/career-prep-diagnostic/`

## Summary

| 项 | 数量 |
|---|---|
| 修改文件 | 3（SKILL.md、references/report-template.md、scripts/diagnose.py） |
| 新建文件 | 1（examples/backend-diagnostic.md） |
| 总计变更 | 6 项（High 2 / Medium 2 / Low 2） |

## Changes Applied

### High-1 · 补「无个人练习数据」路径（SKILL.md）

工作流开头新增路径选择表：

| 路径 | 判断条件 | 做什么 |
|---|---|---|
| A 完整体检 | 有逐题对错记录（≥100 条） | 第 1~5 步全流程 |
| B 考情推断 | 只有面经/真题，无个人记录 | 跳过建模，只做考点频次排序，读 job-signals.md，全部标注「考情推断」 |

第 0 步表格同步补一行「只有面经/真题，无个人记录 → 禁止输出混淆矩阵、阈值、掌握度百分比」。

**验证**：`evals.json` 第 3 个用例（3,113 条面经、无个人记录）现在有明确分支，不再是空白。

### High-2 · description 补反向边界（SKILL.md）

`NOT for 简历修改、面试话术打磨、职业规划建议.` 追加在末尾，长度 263 → 291 字符，仍在 150~300 最优区间。

### Medium-3 · 拆分模板与示例（references + examples）

- `references/report-template.md` 131 行 → 88 行，只留骨架与 6 条填写规则
- 新建 `examples/backend-diagnostic.md`，数字全部取自 `diagnose.py` 实测输出（模型 68.1% / 多数类 66.3% / 只按难度 63.6% / 假安全 145 题 / 分层首尾差 44.4 点 / 保守档少放行 92 题多拦 133 题），末尾附「这份样例示范了什么」对照表
- SKILL.md 参考文件列表补第 4 条；输出格式段落改为「骨架见 template，样例见 examples」

### Medium-4 · 脚本自检（scripts/diagnose.py）

新增 `--selftest`：固定种子合成 4,000 条数据跑完整流程，断言 8 条不变量；另覆盖「正类占比 1%」的退化路径，验证自动切换分位阈值。实测 0.5 秒，输出：

```
PASS  概率分布跨过 0.50  [0.10, 0.91]
PASS  分层首尾差 > 15 点  83.0 点
PASS  误放行随阈值递减  [153, 138, 16]
PASS  模型不低于多数类基线  0.769 vs 0.500
PASS  未误用分位阈值
PASS  三档阈值齐全
PASS  概率不在 0.5 两侧展开  max=0.043
PASS  自动切换为分位阈值
SELFTEST PASS
```

同时把 `--selftest` 与 `--csv`/`--records` 改为互斥非必填，缺参数时报错信息更清楚。

### Low-5 · 「五分钟版」清单（SKILL.md）

新增 6 条祈使句清单，放在数据纪律之前：定路径 → 跑脚本 → 基线差 ≤1 点就停手 → 假安全 >10% 直接保守档 → 首尾差 >20 点才用档位排序 → 声明缺一条不交付。

### Low-6 · 运行环境说明（SKILL.md）

补「Windows 下直接 `python scripts/diagnose.py`，不需要 chmod；纯标准库，Python 3.8+」。

## Verification

| 检查 | 结果 |
|---|---|
| YAML 可解析，name/description/version 齐全 | 通过 |
| 5 个引用路径全部存在 | 通过（0 缺失） |
| 第二人称命中 | 0 |
| `--selftest` | PASS（8/8） |
| `--csv` 路径 | 正常（3,600 条，68.1%） |
| `--records` 真实数据 | 正常降级（8 条 → 拒绝建模，提示只列错题清单） |
| 目录结构 | SKILL.md / references / scripts / examples / evals |

## Quality Improvement

| 维度 | 改前 | 改后 | 变化 |
|---|---|---|---|
| Description | 95 | 100 | +5（补反向边界） |
| Organization | 95 | 100 | +5（补路径 B，正文进入 1,500~2,000 词最优区间） |
| Style | 85 | 85 | 0（补清单提升祈使句占比，但客观语言项仍扣修辞） |
| Structure | 95 | 100 | +5（examples/ 独立，模板与示例职责分离） |
| **Overall** | **93.0（A）** | **97.0（A+）** | **+4.0** |

正文词数 1,332 → 1,698，description 263 → 291 字符，均仍在最优区间内。

## 未解决项（评分表测不到）

1. **没有真实作答数据验证**。样例与自检全部基于合成数据，68.1% 这类数字不能外推到真实学生
2. **无多模型对照**。协议明确说几百条样本下换算法无意义，因此有意不做——但需要在报告里持续声明
3. **路径 B 的启发式排序没有代码支撑**，目前靠人工按「考点频次 × 错题率」手算，`job-signals.md` 只给了频次

第 3 条建议作为下一轮改进：给 `diagnose.py` 加 `--prior` 模式，输入岗位考点权重与个人错题数，直接输出排序表。
