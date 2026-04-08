"""Streamlit Web 应用入口"""
import sys
from pathlib import Path

# 添加项目根目录到 path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import streamlit as st
from src.web.pages.home import main as render_home_page

# 页面配置
st.set_page_config(
    page_title="药房货架预警系统",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 渲染首页内容
render_home_page()
