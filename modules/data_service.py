# -*- coding: utf-8 -*-
"""数据服务：种子考情数据加载 + 用户作答记录的持久化与统计。"""
import json
import time
from datetime import datetime

import pandas as pd
import streamlit as st

from config import SEED_DATA_PATH, USER_RECORDS_PATH


@st.cache_data
def load_seed_data():
    with open(SEED_DATA_PATH, encoding="utf-8") as f:
        return json.load(f)["positions"]


def load_records():
    """读取用户作答记录（笔试会话 + 面试会话）。"""
    if USER_RECORDS_PATH.exists():
        with open(USER_RECORDS_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"written": [], "interview": []}


def save_records(records):
    USER_RECORDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(USER_RECORDS_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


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
