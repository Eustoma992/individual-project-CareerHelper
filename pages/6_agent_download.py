# -*- coding: utf-8 -*-
"""页面：智能体团队下载 —— 让用户确认后把 agent 配置下载到本地。"""
import io
import pathlib
import sys
import zipfile

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.ui import inject_theme, sidebar_status

st.set_page_config(page_title="智能体团队下载", page_icon="🤖", layout="wide")
inject_theme()
sidebar_status()

AGENTS_DIR = ROOT / "agents"

# 展示顺序与说明：README 在最前，其后是首席 + 6 专员 + 拼装脚本
FILE_INFO = [
    ("README.md", "安装与使用说明", "先读这个，告诉你下载后放到哪里、怎么召唤团队"),
    ("chief-coach.md", "首席教练 · 入口", "解析需求、向你确认、委派专员、汇总交付"),
    ("data-scout.md", "数据核验员", "核验面经库条数、来源、时间跨度与可溯源性"),
    ("job-profiler.md", "考情画像师", "统计考点分布、题型配比、高频题与关键词"),
    ("question-designer.md", "出题官", "按考情权重出题并校验配比"),
    ("diagnostician.md", "备考诊断师", "调用诊断 skill，守 30/100 样本门槛"),
    ("report-writer.md", "报告主笔", "写摘要卡片、运行拼装脚本出单文件报告"),
    ("quality-reviewer.md", "质量审查员", "核查数字真实性、口径一致与诚实声明"),
    ("build_report.py", "拼装脚本", "图片内联、拼接片段、生成单文件 HTML（无依赖）"),
]


def _read(fname: str) -> bytes:
    return (AGENTS_DIR / fname).read_bytes()


def _mime(fname: str) -> str:
    if fname.endswith(".py"):
        return "text/x-python"
    if fname.endswith(".md"):
        return "text/markdown"
    return "application/octet-stream"


def _make_zip() -> bytes:
    """把 agents/ 下全部文本文件打包成 ZIP（内存中完成，不落盘）。"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname, _, _ in FILE_INFO:
            path = AGENTS_DIR / fname
            if path.exists():
                zf.write(path, arcname=f"career-prep/{fname}")
    return buf.getvalue()


st.title("🤖 多智能体团队下载")
st.caption(
    "一套用于求职备考的 opencode 智能体配置：1 位首席 + 6 位专员 + 1 个拼装脚本。"
    "确认下载后保存到本地，按说明安装到自己的项目即可使用。"
)

if not AGENTS_DIR.is_dir() or not any((AGENTS_DIR / f).exists() for f, _, _ in FILE_INFO):
    st.warning("未找到 `agents/` 目录，下载功能暂不可用。请在项目根目录放置 agent 文件后刷新。")
    st.stop()

# ---------- 这是什么 / 不是什么 ----------
st.markdown(
    """
    <div style="background:linear-gradient(135deg,#0F2C4C,#1F4E79 55%,#2E75B6);border-radius:14px;
    padding:18px 24px;margin:10px 0 20px;">
    <p style="font-size:16px;color:white;margin:0 0 8px;"><b>下载前请了解</b></p>
    <p style="color:#DCE9F5;font-size:14px;margin:0;line-height:1.8;">
    这套文件是 <b style="color:#9DC3E6">opencode 的智能体配置</b>，不是能在浏览器直接运行的网页。
    它需要一个能读写文件、执行命令、调用大模型的运行时（opencode CLI）来驱动。
    下载到本地后，放进你的 CareerHelper 项目，用 opencode 打开即可召唤整套团队。</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- 一键打包下载 ----------
st.subheader("一键下载全部")
st.markdown("点击下方按钮确认下载，整套配置会以 ZIP 压缩包保存到你的本地下载目录。")

col_zip, col_note = st.columns([1, 2], gap="medium")
with col_zip:
    st.download_button(
        label="⬇️ 确认下载全部（ZIP）",
        data=_make_zip(),
        file_name="career-prep-agents.zip",
        mime="application/zip",
        type="primary",
        use_container_width=True,
    )
with col_note:
    st.caption(
        f"共 {len(FILE_INFO)} 个文件 · 含 README 安装说明 · 解压后目录名为 `career-prep`"
    )

st.divider()

# ---------- 逐文件下载 ----------
st.subheader("单独下载某个文件")
st.caption("只需要其中几个角色时，可按需单独下载。")

for fname, role, desc in FILE_INFO:
    path = AGENTS_DIR / fname
    c1, c2, c3 = st.columns([2, 5, 2], gap="small")
    with c1:
        st.markdown(f"**{fname}**  \n{role}")
    with c2:
        st.caption(desc)
    with c3:
        if path.exists():
            st.download_button(
                label="下载",
                data=_read(fname),
                file_name=fname,
                mime=_mime(fname),
                key=f"dl_{fname}",
                use_container_width=True,
            )
        else:
            st.caption("文件缺失")

st.divider()

# ---------- 安装步骤 ----------
with st.expander("📦 下载后怎么安装？（展开查看）", expanded=False):
    st.markdown(
        """
        1. 安装 [opencode](https://opencode.ai)，并配置好可访问的大模型。
        2. 解压 ZIP，把整个 `career-prep` 文件夹放到你的项目根目录的 `.opencode/agents/` 下，
           最终路径为 `<项目>/.opencode/agents/career-prep/`。目录名不能改。
        3. 确保项目里已有这些数据：`data/面经数据/records_full.csv`、
           `data/seed_data.json`、`data/questions.json`，以及 `skills/career-prep-diagnostic/`。
        4. 在项目根目录打开 opencode，按 `Shift+Tab` 切换到 `career-prep/chief-coach`，
           直接说需求，例如「分析数据分析师岗位的考情，输出报告」。
        5. 首席会先复述计划等你确认，再委派专员；产物在 `reports/<岗位>/report.html`。
        """
    )
    st.info("AI 辅助生成，仅供学习备考，不构成任何承诺。")
