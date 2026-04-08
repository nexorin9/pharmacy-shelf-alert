"""货架状态页面包装器 - Streamlit 页面发现"""
import sys
from pathlib import Path

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.web.pages.shelf_status import main

if __name__ == "__main__":
    main()