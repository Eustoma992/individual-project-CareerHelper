# -*- coding: utf-8 -*-
"""页面公共组件：全局样式与侧边栏状态提示。"""
import streamlit as st

from config import (DEEPSEEK_API_KEY, clear_user_api_key, get_user_api_key,
                    set_user_api_key)

_CSS = """
<style>
:root { --primary: #1F4E79; }
h1, h2, h3 { color: #1F4E79 !important; }
[data-testid="stSidebar"] { background: linear-gradient(180deg,#0F2C4C,#1F4E79); }
[data-testid="stSidebar"] * { color: #EAF2FA !important; }
[data-testid="stSidebar"] input { background:#F4F8FC !important; color:#0F2C4C !important; }
[data-testid="stSidebar"] input::placeholder { color:#5A6B7B !important; }
[data-testid="stSidebar"] button[aria-pressed] [data-testid="stIconMaterial"] {
    color:#1F4E79 !important;
}
[data-testid="stSidebar"] button svg,
[data-testid="stSidebar"] button svg * {
    color:#FFFFFF !important;
    fill:none !important;
    stroke:#FFFFFF !important;
}
.stButton > button[kind="primary"] { background:#1F4E79; border-color:#1F4E79; }
.st-key-save_user_api_key button,
.st-key-save_user_api_key button:disabled,
[data-testid="stSidebar"] .stButton button,
[data-testid="stSidebar"] .stButton button:disabled,
[data-testid="stSidebar"] .stButton button p,
[data-testid="stSidebar"] .stButton button span,
[data-testid="stSidebar"] .stButton button div {
    color:#1F4E79 !important;
    -webkit-text-fill-color:#1F4E79 !important;
}
[data-testid="stSidebar"] .stButton button:hover p,
[data-testid="stSidebar"] .stButton button:hover span,
[data-testid="stSidebar"] .stButton button:hover div {
    color:#FFFFFF !important;
    -webkit-text-fill-color:#FFFFFF !important;
}
</style>
"""


def inject_theme():
    """注入蓝色系全局样式（每个页面调用一次）。"""
    st.markdown(_CSS, unsafe_allow_html=True)


def _save_api_key():
    """按钮回调：在控件实例化前保存并清空输入，避免修改已实例化控件的状态。"""
    key = str(st.session_state.get("api_key_input", "") or "").strip()
    if key:
        set_user_api_key(key)
        st.session_state["api_key_input"] = ""
        st.session_state.pop("_api_key_error", None)
    else:
        st.session_state["_api_key_error"] = True


def _clear_api_key():
    clear_user_api_key()
    st.session_state["api_key_input"] = ""
    st.session_state.pop("_api_key_error", None)


def sidebar_status():
    """侧边栏填写/清除 DeepSeek Key；仅保存在当前 Streamlit 会话。"""
    with st.sidebar:
        st.markdown("---")
        st.markdown("**🔑 DeepSeek API**")
        if st.session_state.pop("_api_key_error", False):
            st.warning("请先输入 API Key。")
        st.text_input(
            "输入你的 API Key", type="password", key="api_key_input",
            placeholder="sk-...", help="填写后解锁 AI 出题、评分、追问与解析助手")
        st.button("保存 Key", key="save_user_api_key", use_container_width=True,
                  on_click=_save_api_key)

        if get_user_api_key():
            st.caption("✅ 已填写，仅当前会话有效")
            st.button("清除 Key", key="clear_user_api_key", use_container_width=True,
                      on_click=_clear_api_key)
        elif DEEPSEEK_API_KEY:
            st.caption("当前使用本地环境变量中的 Key；填写上方输入框可临时覆盖。")
        else:
            st.caption("未填写时仅影响 AI 功能，看板与历史记录仍可使用。")
        st.caption("Key 不写入项目文件或云端 Secrets 配置。")
        st.caption("📄 使用说明与部署文档见仓库 README")
