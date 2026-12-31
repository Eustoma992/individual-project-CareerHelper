# -*- coding: utf-8 -*-
"""全局配置：API 凭据、模型与数据路径。

网页端由用户在侧边栏自行填写 DeepSeek API Key，Key 只保存在当前 Streamlit 会话中。
本地开发可选使用环境变量 ``DEEPSEEK_API_KEY`` 作为回退（可写在项目根目录的 ``.env``）；
Streamlit Secrets 中的 ``DEEPSEEK_API_KEY`` 不再被网页读取，避免部署后显示为“已配置”。

仓库中不保存任何真实密钥，请勿把 ``.env`` / secrets.toml 提交到版本库。
"""
import os
import pathlib

BASE_DIR = pathlib.Path(__file__).resolve().parent

# 从项目根目录的 .env 载入凭据；文件不存在或未安装 python-dotenv 时静默跳过。
# override=False：已存在的环境变量优先，方便命令行临时覆盖。
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env", override=False)
except Exception:
    pass


def _read_secret(name, default=""):
    """按「环境变量 → st.secrets」的顺序读取非敏感配置，任何异常都安全降级。"""
    if name in os.environ:
        return os.environ[name].strip()
    try:
        import streamlit as st

        value = st.secrets.get(name)
        if value:
            return str(value).strip()
    except Exception:
        pass
    return default


# ---------- DeepSeek API ----------
# 网页端不读取 st.secrets 中的 Key；这里只保留本地 .env / 环境变量作为开发回退。
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = _read_secret("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = _read_secret("DEEPSEEK_MODEL", "deepseek-chat")

USER_API_KEY_STATE = "user_deepseek_api_key"


def get_user_api_key():
    """读取当前会话中用户填写的 Key；非 Streamlit 运行时返回空字符串。"""
    try:
        import streamlit as st

        return str(st.session_state.get(USER_API_KEY_STATE, "") or "").strip()
    except Exception:
        return ""


def set_user_api_key(key):
    """把 Key 保存到当前会话，不写入磁盘或云端 Secrets。"""
    try:
        import streamlit as st

        st.session_state[USER_API_KEY_STATE] = (key or "").strip()
    except Exception:
        pass


def clear_user_api_key():
    """清除当前会话中的 Key。"""
    try:
        import streamlit as st

        st.session_state.pop(USER_API_KEY_STATE, None)
    except Exception:
        pass


def get_api_key():
    """实际使用的 Key：当前会话填写值优先，本地环境变量作为回退。"""
    return get_user_api_key() or DEEPSEEK_API_KEY


def has_api_key():
    """是否已有可用的 API Key（页面层据此提示用户）。"""
    return bool(get_api_key())


# ---------- 数据文件 ----------
# 可用 JOBPREP_DATA_DIR 指向可写目录（容器/云端持久化卷）
DATA_DIR = pathlib.Path(_read_secret("JOBPREP_DATA_DIR", str(BASE_DIR / "data")))
SEED_DATA_PATH = DATA_DIR / "seed_data.json"
USER_RECORDS_PATH = DATA_DIR / "user_records.json"
SESSION_RECORDS_PATH = DATA_DIR / "simulation_sessions.json"
