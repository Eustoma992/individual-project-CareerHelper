# CareerHelper 求职备考多智能体团队

这是 CareerHelper 项目的 opencode 智能体团队：1 位首席教练 + 6 位专员 + 1 个拼装脚本，覆盖「面经核验 → 考情画像 → 出题 → 备考诊断 → 报告生成 → 质量审查」的完整链路。

## 一、它是什么

这不是网页里直接运行的功能，而是 **opencode 的本地智能体配置**。每个 `.md` 文件定义一个角色的提示词、工具权限和委派关系；`build_report.py` 是一个无第三方依赖的确定性脚本，负责把报告片段拼成单文件 HTML。

真正让它们工作的是 opencode CLI（一个能读写文件、执行命令、调用大模型的运行时）。所以这套文件需要用 opencode 载入，不能在浏览器里直接跑。

## 二、怎么安装

1. 安装 opencode（https://opencode.ai），确保它能访问大模型。
2. 下载本页面提供的 ZIP，解压。
3. 把解压出的文件放到你的 CareerHelper 项目根目录下的这个位置：

   ```
   <你的项目>/.opencode/agents/career-prep/
   ```

   目录名必须是 `career-prep`，不能改——首席教练的委派路径（`career-prep/data-scout` 等）和权限规则都绑定了这个名字。放好后应能看到：

   ```
   .opencode/agents/career-prep/
   ├── chief-coach.md
   ├── data-scout.md
   ├── job-profiler.md
   ├── question-designer.md
   ├── diagnostician.md
   ├── report-writer.md
   ├── quality-reviewer.md
   └── build_report.py
   ```

4. 项目还需要这些数据文件（团队会读取，但不会改动）：

   - `data/面经数据/records_full.csv`（面经库）
   - `data/seed_data.json`（岗位考情基线）
   - `data/questions.json`（题库样例）
   - `skills/career-prep-diagnostic/`（诊断 skill，供诊断师调用）

   这些文件在本项目仓库里都有，clone 下来即可。

## 三、怎么用

在项目根目录打开 opencode，按 `Shift+Tab` 切换到 `career-prep/chief-coach`，然后直接说需求，例如：

- `分析数据分析师岗位的考情，输出报告`
- `给后端开发工程师出 30 道笔试题，按考情配比`
- `用我的练习记录做备考诊断，岗位是审计师`

首席教练会先复述计划等你确认，再委派专员干活。产物在 `reports/<岗位>/report.html`，单文件、图片内联。

## 四、团队分工

| 文件 | 角色 | 职责 |
|---|---|---|
| `chief-coach.md` | 首席教练（入口） | 解析需求、向你确认、委派、汇总、交付 |
| `data-scout.md` | 数据核验员 | 核验面经库条数、来源、时间跨度、可溯源性 |
| `job-profiler.md` | 考情画像师 | 统计考点分布、题型配比、高频题、关键词 |
| `question-designer.md` | 出题官 | 按考情权重出题并校验配比 |
| `diagnostician.md` | 备考诊断师 | 调用诊断 skill，守 30/100 样本门槛 |
| `report-writer.md` | 报告主笔 | 写摘要卡片、运行拼装脚本出单文件报告 |
| `quality-reviewer.md` | 质量审查员 | 核查数字真实性、口径一致、诚实声明 |
| `build_report.py` | 拼装脚本 | 图片内联 base64、拼接片段、生成 HTML |

## 五、注意

- 专员只写 `reports/**`，不碰基线数据；首席不写文件、不跑命令。
- 没有逐题作答记录时，诊断师不会报任何掌握度百分比——这是刻意设计的诚实约束。
- AI 辅助生成，仅供学习备考，不构成任何承诺。
