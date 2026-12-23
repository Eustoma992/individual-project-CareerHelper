# -*- coding: utf-8 -*-
"""页面4：个人备考数据仪表盘 —— 正确率趋势、考点掌握度雷达、作答历史"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import streamlit as st

from modules import visual
from modules.data_service import (build_topic_mastery, load_records,
                                   load_sessions, session_to_markdown,
                                   written_history_df)
from modules.ui import inject_theme

st.set_page_config(page_title="个人备考仪表盘", page_icon="📈", layout="wide")
inject_theme()
st.title("📈 个人备考数据仪表盘")
st.caption("所有笔试/面试模拟记录自动同步至此，量化呈现你的备考进步")

records = load_records()
if not records["written"] and not records["interview"]:
    st.info("暂无练习记录。请先前往「✍️ AI笔试模拟」或「🎤 AI面试模拟」完成一次练习。")
    st.stop()

all_positions = sorted({r["position"] for r in records["written"]}
                       | {r["position"] for r in records["interview"]})
pos_filter = st.selectbox("筛选岗位（全部=汇总）", ["全部"] + all_positions)
pf = None if pos_filter == "全部" else pos_filter

c1, c2, c3, c4 = st.columns(4)
c1.metric("笔试模拟次数", len(records["written"]) if not pf else
          sum(1 for r in records["written"] if r["position"] == pf))
c2.metric("面试答题数", len(records["interview"]) if not pf else
          sum(1 for r in records["interview"] if r["position"] == pf))
avg_acc = (sum(r["accuracy"] for r in records["written"] if not pf or r["position"] == pf)
           / max(1, len([r for r in records["written"] if not pf or r["position"] == pf])))
c3.metric("平均笔试正确率", f"{avg_acc:.1f}%")
iv_scores = [r["score"] for r in records["interview"] if r.get("score") is not None
             and (not pf or r["position"] == pf)]
c4.metric("面试平均得分", f"{sum(iv_scores) / len(iv_scores):.0f}" if iv_scores else "—")

st.divider()
col1, col2 = st.columns(2)
with col1:
    df = written_history_df(pf)
    if not df.empty:
        st.plotly_chart(visual.accuracy_line(df), use_container_width=True)
    else:
        st.info("暂无笔试记录")
with col2:
    mastery = build_topic_mastery(pf)
    if mastery:
        st.plotly_chart(visual.mastery_radar(mastery), use_container_width=True)
        weakest = min(mastery, key=mastery.get)
        st.warning(f"🎯 当前最薄弱考点：**{weakest}**（正确率 {mastery[weakest]}%），建议前往笔试模拟专项加练。")
    else:
        st.info("暂无考点数据")

st.markdown("##### 笔试模拟历史")
df = written_history_df(pf)
if not df.empty:
    st.dataframe(df, use_container_width=True, hide_index=True)

st.markdown("##### 面试模拟记录")
ivs = [r for r in records["interview"] if not pf or r["position"] == pf]
if ivs:
    for r in reversed(ivs[-8:]):
        score = r.get("score")
        icon = "🟢" if (score or 0) >= 80 else "🟡" if (score or 0) >= 60 else "🔴"
        with st.expander(f"{icon} [{r['time']}] {r['position']} · {r['round']}"
                         f"{'（追问）' if r.get('is_followup') else ''} · 得分 {score if score is not None else '—'}"):
            st.markdown(f"**❓ {r['question']}**")
            st.markdown(f"**你的回答：** {r['answer']}")
            if r.get("audio"):
                st.markdown("**🔊 回放我的回答**")
                st.audio(r["audio"], format="audio/" + r["audio"].split(";")[0].replace("data:", ""))
            elif r.get("audio_skipped"):
                st.caption(r["audio_skipped"])
            ev = r.get("evaluation", {})
            if ev.get("logic"):
                st.markdown(f"- **逻辑框架：** {ev['logic']}")
            if ev.get("coverage"):
                st.markdown(f"- **信息覆盖：** {ev['coverage']}")
            if ev.get("suggestions"):
                st.markdown(f"- **优化建议：** {ev['suggestions']}")
            if ev.get("key_points"):
                st.markdown("- **高分要点：** " + "；".join(ev["key_points"]))
else:
    st.info("暂无面试记录")

st.divider()
st.markdown("##### 💾 已保存的完整模拟存档")
sessions = load_sessions()
saved_list = ([("written", s) for s in sessions["written"]]
              + [("interview", s) for s in sessions["interview"]])
saved_list.sort(key=lambda x: x[1].get("ts", 0), reverse=True)
if pf:
    saved_list = [(k, s) for k, s in saved_list if s.get("position") == pf]
if saved_list:
    for j, (kind, s) in enumerate(saved_list):
        label = "笔试" if kind == "written" else "面试"
        cnt = s.get("count", len(s.get("items", [])))
        summary = " · ".join(f"{k} {v}" for k, v in (s.get("summary") or {}).items())
        with st.expander(f"💾 [{s['time']}] {label} · {s['position']} · {cnt}题"
                         + (f" · {summary}" if summary else "")):
            for i, it in enumerate(s.get("items", []), 1):
                st.markdown(f"**第{i}题**" + (f"（{it['topic']}）" if it.get("topic") else "")
                            + (f" · 得分 {it['score']}" if it.get("score") is not None else ""))
                st.markdown(f"**题干：** {it.get('question', '')}")
                st.markdown(f"**作答：** {it.get('answer', '') or '（未作答）'}")
                st.markdown(f"**AI 反馈建议：** {it.get('feedback', '') or '—'}")
                st.divider()
            fname = (f"{label}模拟_{s['position']}_"
                     f"{s['time'].replace('-', '').replace(':', '').replace(' ', '_')}.md")
            st.download_button("⬇️ 下载该次存档（Markdown）",
                               data=session_to_markdown(s, kind).encode("utf-8"),
                               file_name=fname, key=f"dl_saved_{j}", type="secondary")
else:
    st.info("暂无存档。完成模拟后点击「💾 保存本次题干、作答与 AI 反馈建议」即可留存完整记录。")
