"""实时检测页面 - 支持图片上传和摄像头实时检测"""
import sys
from pathlib import Path
from datetime import datetime

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import json
import io

from src.detection.pipeline import DetectionPipeline
from src.cli.config import get_config_manager


# 页面标题
st.set_page_config(page_title="实时检测", page_icon="📷")

# 检测Pipeline实例管理
@st.cache_resource
def get_detection_pipeline():
    """获取检测Pipeline实例（带缓存）"""
    config = get_config_manager()
    return DetectionPipeline(
        model_path=str(project_root / config.get_model_path()),
        drug_data_dir=str(project_root / config.get_drug_data_dir()),
        shelf_layout_dir=str(project_root / config.get_shelf_layout_dir()),
        alert_db_path=str(project_root / config.get_alert_db_path()),
        confidence_threshold=config.get_confidence_threshold(),
        position_tolerance=config.get_position_tolerance(),
    )


def draw_detection_boxes(image: Image.Image, alerts: list) -> Image.Image:
    """在图片上绘制检测结果标注框

    Args:
        image: PIL 图片
        alerts: 告警列表

    Returns:
        标注后的图片
    """
    draw = ImageDraw.Draw(image)

    # 根据告警类型设置颜色
    color_map = {
        "MISSING": (255, 0, 0),      # 红色
        "EXTRA": (255, 165, 0),       # 橙色
        "MISPLACED": (255, 255, 0),   # 黄色
    }

    # 尝试使用默认字体
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except Exception:
        font = ImageFont.load_default()

    for alert in alerts:
        color = color_map.get(alert.alert_type.value, (0, 255, 0))

        # 获取实际位置
        if alert.actual_position:
            row = alert.actual_position.row
            col = alert.actual_position.col

            # 估算框的位置（基于行列和图片尺寸）
            img_width, img_height = image.size
            rows, cols = 6, 6  # 默认网格
            cell_width = img_width / cols
            cell_height = img_height / rows

            # 计算位置
            x1 = col * cell_width
            y1 = row * cell_height
            x2 = x1 + cell_width
            y2 = y1 + cell_height

            # 绘制矩形
            draw.rectangle([x1, y1, x2, y2], outline=color, width=3)

            # 添加标签
            label = f"{alert.drug_name} ({alert.alert_type.value})"
            draw.text((x1 + 5, y1 + 5), label, fill=color, font=font)

    return image


def render_alert_list(alerts: list):
    """渲染告警列表

    Args:
        alerts: 告警列表
    """
    if not alerts:
        st.success("✅ 未检测到异常")
        return

    st.warning(f"⚠️ 检测到 {len(alerts)} 条告警")

    # 按类型分组
    type_counts = {}
    for alert in alerts:
        alert_type = alert.alert_type.value
        type_counts[alert_type] = type_counts.get(alert_type, 0) + 1

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("缺失", type_counts.get("MISSING", 0))
    with col2:
        st.metric("多余", type_counts.get("EXTRA", 0))
    with col3:
        st.metric("错位", type_counts.get("MISPLACED", 0))

    st.markdown("---")

    # 告警详情列表
    for idx, alert in enumerate(alerts):
        severity_icon = {
            "CRITICAL": "🔴",
            "WARNING": "⚠️",
            "INFO": "ℹ️",
        }.get(alert.severity.value, "ℹ️")

        type_icon = {
            "MISSING": "❌",
            "EXTRA": "➕",
            "MISPLACED": "📍",
        }.get(alert.alert_type.value, "❓")

        with st.expander(
            f"{severity_icon} {type_icon} {alert.drug_name} - {alert.alert_type.value} "
            f"[{alert.timestamp.strftime('%m-%d %H:%M:%S')}]"
        ):
            col_a, col_b = st.columns([2, 1])
            with col_a:
                st.write(f"**药品ID:** {alert.drug_id}")
                st.write(f"**告警类型:** {alert.alert_type.value}")
                st.write(f"**严重等级:** {alert.severity.value}")
                st.write(f"**预期位置:** {alert.expected_position}")
                if alert.actual_position:
                    st.write(f"**实际位置:** {alert.actual_position}")
                if alert.description:
                    st.write(f"**描述:** {alert.description}")

            with col_b:
                st.write(f"**时间:**")
                st.caption(alert.timestamp.strftime("%Y-%m-%d %H:%M:%S"))


def export_to_json(alerts: list) -> str:
    """导出告警为JSON格式

    Args:
        alerts: 告警列表

    Returns:
        JSON字符串
    """
    data = {
        "export_time": datetime.now().isoformat(),
        "total_count": len(alerts),
        "alerts": [alert.to_dict() for alert in alerts]
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def export_to_csv(alerts: list) -> str:
    """导出告警为CSV格式

    Args:
        alerts: 告警列表

    Returns:
        CSV字符串
    """
    if not alerts:
        return ""

    data = []
    for alert in alerts:
        data.append({
            "ID": alert.id,
            "药品ID": alert.drug_id,
            "药品名称": alert.drug_name,
            "告警类型": alert.alert_type.value,
            "严重等级": alert.severity.value,
            "预期货架": alert.expected_position.shelf_id if alert.expected_position else "",
            "预期行": alert.expected_position.row if alert.expected_position else "",
            "预期列": alert.expected_position.col if alert.expected_position else "",
            "实际货架": alert.actual_position.shelf_id if alert.actual_position else "",
            "实际行": alert.actual_position.row if alert.actual_position else "",
            "实际列": alert.actual_position.col if alert.actual_position else "",
            "时间": alert.timestamp.isoformat(),
            "描述": alert.description or "",
        })

    df = pd.DataFrame(data)
    return df.to_csv(index=False, encoding="utf-8-sig")


def main():
    """实时检测页面主函数"""
    st.title("📷 实时检测")
    st.markdown("上传图片或使用摄像头进行药品货架检测")

    # 标签页：图片上传 和 摄像头
    tab1, tab2 = st.tabs(["📤 图片上传", "📹 摄像头检测"])

    current_alerts = []
    current_image = None

    with tab1:
        st.subheader("上传货架图片进行检测")

        # 图片上传
        uploaded_file = st.file_uploader(
            "选择图片文件",
            type=["jpg", "jpeg", "png", "bmp"],
            help="支持 JPG、PNG、BMP 格式"
        )

        # 货架选择
        config = get_config_manager()
        shelf_id = st.text_input(
            "货架ID（可选）",
            value="",
            help="留空则自动推断货架"
        )

        # 检测按钮
        if uploaded_file is not None:
            col1, col2 = st.columns([1, 3])

            with col1:
                detect_btn = st.button("🔍 开始检测", type="primary")

            with col2:
                # 显示上传的图片预览
                image = Image.open(uploaded_file)
                st.image(image, caption="待检测图片", width=300)

            if detect_btn:
                with st.spinner("正在检测..."):
                    # 保存上传的图片到临时文件
                    temp_dir = project_root / "data" / "temp"
                    temp_dir.mkdir(parents=True, exist_ok=True)

                    temp_image_path = temp_dir / f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"

                    # 重置文件指针并保存
                    uploaded_file.seek(0)
                    with open(temp_image_path, "wb") as f:
                        f.write(uploaded_file.read())

                    # 执行检测
                    pipeline = get_detection_pipeline()
                    shelf_id_param = shelf_id if shelf_id else None

                    try:
                        alerts = pipeline.run_single_image(
                            str(temp_image_path),
                            shelf_id=shelf_id_param,
                            save_alerts=True
                        )
                        current_alerts = alerts

                        # 加载图片用于绘制
                        current_image = Image.open(temp_image_path)

                        # 绘制标注
                        if alerts:
                            current_image = draw_detection_boxes(current_image, alerts)

                    except Exception as e:
                        st.error(f"检测失败: {e}")
                    finally:
                        # 清理临时文件
                        if temp_image_path.exists():
                            temp_image_path.unlink()

        # 检测结果展示
        if current_alerts or current_image:
            st.markdown("---")
            st.subheader("检测结果")

            if current_image:
                st.image(current_image, caption="检测结果（红色=缺失，橙色=多余，黄色=错位）", width=500)

            render_alert_list(current_alerts)

            # 导出功能
            if current_alerts:
                st.markdown("---")
                st.subheader("导出检测结果")

                col1, col2, col3 = st.columns(3)

                with col1:
                    json_str = export_to_json(current_alerts)
                    st.download_button(
                        "📥 导出 JSON",
                        data=json_str,
                        file_name=f"detection_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                        mime="application/json"
                    )

                with col2:
                    csv_str = export_to_csv(current_alerts)
                    st.download_button(
                        "📥 导出 CSV",
                        data=csv_str,
                        file_name=f"detection_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        mime="text/csv"
                    )

    with tab2:
        st.subheader("摄像头实时检测")

        st.info("⚠️ 摄像头检测功能需要在终端运行 CLI 命令启用")

        # 显示CLI命令
        st.code(
            f"# 在项目根目录运行以下命令启动摄像头实时检测\n"
            f"cd {project_root}\n"
            f"python -m src.cli.main scan --camera --interval 5",
            language="bash"
        )

        # 参数配置
        st.markdown("**参数配置：**")
        col1, col2 = st.columns(2)

        with col1:
            camera_id = st.number_input("摄像头ID", value=0, min_value=0)
            interval = st.number_input("检测间隔（秒）", value=5.0, min_value=1.0, max_value=60.0)

        with col2:
            shelf_id_cam = st.text_input("货架ID（可选）", value="", help="留空则自动推断")
            max_frames = st.number_input("最大帧数（0=无限）", value=0, min_value=0)

        # 显示最近告警
        st.markdown("---")
        st.subheader("最近检测记录")

        from src.comparison.alert_store import AlertStore
        alert_store = AlertStore(str(project_root / config.get_alert_db_path()))

        today = datetime.now()
        today_start = datetime(today.year, today.month, today.day)

        recent_alerts = alert_store.get_alerts_by_date(start_date=today_start, end_date=today)
        recent_alerts = recent_alerts[:20]

        if recent_alerts:
            render_alert_list(recent_alerts)
        else:
            st.info("今日暂无检测记录")


if __name__ == "__main__":
    main()
