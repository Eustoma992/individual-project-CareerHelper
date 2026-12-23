# -*- coding: utf-8 -*-
"""应用入口：全局主题与侧边栏中英对照导航"""
import streamlit as st

# 云端增量部署时若旧版 data_service 仍留在进程缓存中，主动重载以匹配最新页面代码
import importlib
from modules import data_service as _ds

if not hasattr(_ds, "append_simulation_session"):
    import config

    importlib.reload(config)
    importlib.reload(_ds)

from modules.ui import inject_theme, sidebar_status

APP_TITLE = "大学生实习&校招笔面试数据分析辅导工具"

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 蓝色系全局主题
inject_theme()
sidebar_status()

pg = st.navigation([
    st.Page("home.py", title="app/首页", icon="🎓", default=True),
    st.Page("pages/1_interview.py", title="interview/面试练习", icon="🎤"),
    st.Page("pages/2_written.py", title="written/笔试模拟", icon="✍️"),
    st.Page("pages/3_profile.py", title="profile/个人档案", icon="📈"),
    st.Page("pages/4_dashboard.py", title="dashboard/岗位考情", icon="📊"),
    st.Page("pages/5_data_explorer.py", title="data explorer/数据库", icon="🗂"),
    st.Page("pages/6_agent_download.py", title="agent download/智能体下载", icon="🤖"),
])
pg.run()
