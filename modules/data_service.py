# -*- coding: utf-8 -*-
"""数据服务：种子考情数据加载 + 用户作答记录的持久化与统计。"""
import json
import os
import time
from datetime import datetime

import pandas as pd
import streamlit as st

from config import SEED_DATA_PATH, SESSION_RECORDS_PATH, USER_RECORDS_PATH


@st.cache_data
def load_seed_data():
    with open(SEED_DATA_PATH, encoding="utf-8") as f:
        return json.load(f)["positions"]


def load_records():
    """读取用户作答记录（笔试会话 + 面试会话）。文件损坏时降级为空记录。"""
    if USER_RECORDS_PATH.exists():
        try:
            with open(USER_RECORDS_PATH, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return {"written": data.get("written", []),
                        "interview": data.get("interview", [])}
        except (json.JSONDecodeError, OSError, ValueError):
            pass
    return {"written": [], "interview": []}


def _json_safe(obj):
    """持久化前清洗数据，避免 set / numpy 标量等类型导致 json.dump 失败。"""
    if isinstance(obj, (set, frozenset, tuple, list)):
        return [_json_safe(x) for x in obj]
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if hasattr(obj, "item"):
        try:
            return _json_safe(obj.item())
        except Exception:
            pass
    return str(obj)


def _atomic_write_json(path, data):
    """先写临时文件再替换，避免序列化失败或中断导致原文件被截断成半截 JSON。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(_json_safe(data), ensure_ascii=False, indent=2)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(payload)
    os.replace(tmp, path)


def save_records(records):
    _atomic_write_json(USER_RECORDS_PATH, records)


def append_written_record(position, total, correct_count, accuracy,
                          topic_stats, question_results):
    """记录一次笔试模拟。topic_stats: {考点: [对数, 总数]}"""
    records = load_records()
    records["written"].append({
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "ts": time.time(),
        "position": position,
        "total": total,
        "correct": correct_count,
        "accuracy": round(accuracy, 1),
        "topic_stats": topic_stats,
        "detail": question_results,
    })
    save_records(records)


def append_interview_record(position, round_name, question, answer,
                            evaluation, is_followup=False, audio_bytes=None,
                            audio_suffix="wav"):
    """追加一条面试记录。audio_bytes 为录音原始字节，存为 base64 供回放。

    录音仅落本地 user_records.json（该文件已在 .gitignore），不上传任何服务。
    单段超过 400KB 时丢弃音频但保留文字记录，避免本地 JSON 膨胀失控。
    """
    records = load_records()
    entry = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "ts": time.time(),
        "position": position,
        "round": round_name,
        "question": question,
        "answer": answer,
        "score": evaluation.get("score"),
        "is_followup": is_followup,
        "evaluation": evaluation,
    }
    if audio_bytes:
        if len(audio_bytes) <= 400 * 1024:
            import base64
            mime = {"wav": "audio/wav", "mp3": "audio/mp3", "webm": "audio/webm",
                    "ogg": "audio/ogg", "m4a": "audio/mp4"}.get(audio_suffix.lower(), "audio/wav")
            entry["audio"] = "data:%s;base64,%s" % (
                mime, base64.b64encode(audio_bytes).decode("ascii"))
        else:
            entry["audio_skipped"] = "录音超过 400KB，未保存"
    records["interview"].append(entry)
    save_records(records)


def build_topic_mastery(position=None):
    """聚合所有笔试记录，输出 {考点: 正确率}，用于雷达图。"""
    records = load_records()["written"]
    agg = {}
    for r in records:
        if position and r["position"] != position:
            continue
        for topic, (c, t) in r.get("topic_stats", {}).items():
            a = agg.setdefault(topic, [0, 0])
            a[0] += c
            a[1] += t
    return {k: round(v[0] / v[1] * 100, 1) for k, v in agg.items() if v[1] > 0}


def written_history_df(position=None):
    records = load_records()["written"]
    if position:
        records = [r for r in records if r["position"] == position]
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    df["序号"] = range(1, len(df) + 1)
    return df[["序号", "time", "position", "total", "correct", "accuracy"]]


# ---------- 整次模拟存档（题干 + 作答 + AI 反馈建议） ----------
def load_sessions():
    """读取已保存的完整模拟会话，返回 {'written': [], 'interview': []}。"""
    if SESSION_RECORDS_PATH.exists():
        try:
            with open(SESSION_RECORDS_PATH, encoding="utf-8") as f:
                data = json.load(f)
            return {"written": data.get("written", []),
                    "interview": data.get("interview", [])}
        except Exception:
            pass
    return {"written": [], "interview": []}


def save_sessions(sessions):
    _atomic_write_json(SESSION_RECORDS_PATH, sessions)


def append_simulation_session(kind, position, round_name, items, summary=None):
    """保存一次完整模拟会话。

    kind: 'written' 或 'interview'
    items: [{'question', 'answer', 'feedback', 'score', 'topic'(可选)}]
    summary: 会话级汇总指标字典
    返回本次会话记录，供即时下载导出。
    """
    sessions = load_sessions()
    entry = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "ts": time.time(),
        "position": position,
        "round": round_name,
        "count": len(items),
        "summary": summary or {},
        "items": items,
    }
    sessions.setdefault(kind, []).append(entry)
    save_sessions(sessions)
    return entry


def session_to_markdown(entry, kind):
    """把一次模拟会话导出为 Markdown，便于本地留存与复盘。"""
    title = "笔试模拟" if kind == "written" else "面试模拟"
    lines = [f"# {title}记录", "",
             f"- 时间：{entry['time']}",
             f"- 岗位：{entry['position']}",
             f"- 轮次：{entry.get('round') or '—'}",
             f"- 题数：{entry.get('count', len(entry.get('items', [])))}"]
    for k, v in (entry.get("summary") or {}).items():
        lines.append(f"- {k}：{v}")
    lines.append("")
    for i, it in enumerate(entry.get("items", []), 1):
        lines.append(f"## 第{i}题" + (f"（{it['topic']}）" if it.get("topic") else ""))
        lines.append(f"**题干：** {it.get('question', '')}")
        lines.append("")
        lines.append(f"**作答：** {it.get('answer', '') or '（未作答）'}")
        lines.append("")
        lines.append(f"**AI 反馈建议：** {it.get('feedback', '') or '—'}")
        if it.get("score") is not None:
            lines.append(f"**得分：** {it['score']}")
        lines.append("")
    return "\n".join(lines)
