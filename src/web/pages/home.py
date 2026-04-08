"""Streamlit Web 应用主页 - 组件和辅助函数"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
from src.comparison.alert_store import AlertStore
from src.models.shelf import load_shelf_layout
from src.cli.config import get_config_manager


def get_alert_store() -> AlertStore:
    """获取 AlertStore 实例"""
    if "alert_store" not in st.session_state:
        config = get_config_manager()
        db_path = project_root / config.get_alert_db_path()
        st.session_state.alert_store = AlertStore(str(db_path))
    return st.session_state.alert_store


def get_shelf_layouts() -> list:
    """获取所有货架布局"""
    if "shelf_layouts" not in st.session_state:
        config = get_config_manager()
        layout_dir = project_root / config.get_shelf_layout_dir()
        layouts = []
        if layout_dir.exists():
            for yaml_file in layout_dir.glob("*.yaml"):
                try:
                    shelf = load_shelf_layout(str(yaml_file))
                    layouts.append(shelf)
                except Exception:
                    pass
        st.session_state.shelf_layouts = layouts
    return st.session_state.shelf_layouts


def render_kpi_cards():
    """渲染关键指标卡片"""
    alert_store = get_alert_store()

    today = datetime.now()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)

    # 今日统计
    today_alerts = alert_store.get_alert_stats(
        start_date=datetime(today.year, today.month, today.day),
        end_date=today,
    )

    # 本周统计
    week_stats = alert_store.get_alert_stats(start_date=week_ago, end_date=today)

    # 本月统计
    month_stats = alert_store.get_alert_stats(start_date=month_ago, end_date=today)

    # 全部时间统计
    all_time_stats = alert_store.get_alert_stats()

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="今日告警",
            value=today_alerts.get("total_count", 0),
            delta=None,
        )
        st.caption("📅 今日累计")

    with col2:
        critical = today_alerts.get("critical_count", 0)
        warning = today_alerts.get("warning_count", 0)
        st.metric(
            label="紧急告警",
            value=critical,
            delta=None,
        )
        st.caption(f"⚠️ 警告: {warning}")

    with col3:
        st.metric(
            label="本周告警",
            value=week_stats.get("total_count", 0),
            delta=None,
        )
        missing = week_stats.get("missing_count", 0)
        misplaced = week_stats.get("misplaced_count", 0)
        st.caption(f"缺失: {missing} | 错位: {misplaced}")

    with col4:
        st.metric(
            label="总告警数",
            value=all_time_stats.get("total_count", 0),
            delta=None,
        )
        st.caption(f"涉及 {all_time_stats.get('unique_drugs', 0)} 种药品")

    return all_time_stats


def render_shelf_status_summary():
    """渲染货架状态摘要"""
    layouts = get_shelf_layouts()
    alert_store = get_alert_store()

    st.subheader("📦 货架状态概览")

    if not layouts:
        st.info("暂无货架布局数据，请先在配置管理中添加货架布局。")
        return

    cols = st.columns(min(len(layouts), 3))
    for idx, shelf in enumerate(layouts):
        col = cols[idx % len(cols)]

        with col:
            # 获取该货架的告警数
            shelf_alerts = alert_store.get_alerts_by_shelf(shelf.id)
            today = datetime.now()
            today_start = datetime(today.year, today.month, today.day)

            # 统计今日告警
            today_shelf_alerts = [
                a for a in shelf_alerts
                if a.timestamp >= today_start
            ]

            total_drugs = len(shelf.get_all_drugs())
            today_count = len(today_shelf_alerts)

            # 状态判断
            if today_count == 0:
                status_icon = "✅"
                status_color = "正常"
            elif today_count <= 2:
                status_icon = "⚠️"
                status_color = "可疑"
            else:
                status_icon = "🔴"
                status_color = "异常"

            with st.container():
                st.markdown(
                    f"""
                    <div style="
                        border: 1px solid #ddd;
                        border-radius: 8px;
                        padding: 16px;
                        margin: 4px;
                        background: #fafafa;
                    ">
                        <h4>{status_icon} {shelf.name} ({shelf.id})</h4>
                        <p>📐 {shelf.rows}行 × {shelf.cols}列 | 💊 {total_drugs} 种药品</p>
                        <p>📊 今日告警: <strong>{today_count}</strong> 条</p>
                        <p>状态: <strong>{status_color}</strong></p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if st.button(f"查看详情 →", key=f"shelf_{shelf.id}"):
                    st.info(f"货架 {shelf.id} 详情页面开发中...")


def render_recent_alerts():
    """渲染最近告警列表"""
    alert_store = get_alert_store()

    st.subheader("🚨 最近告警")

    today = datetime.now()
    week_ago = today - timedelta(days=7)

    recent_alerts = alert_store.get_alerts_by_date(start_date=week_ago, end_date=today)
    recent_alerts = recent_alerts[:10]  # 只显示最近10条

    if not recent_alerts:
        st.success("✅ 近7天无告警记录，系统运行正常！")
        return

    # 按告警类型分组统计
    type_counts = {}
    for alert in recent_alerts:
        alert_type = alert.alert_type.value
        type_counts[alert_type] = type_counts.get(alert_type, 0) + 1

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("缺失告警", type_counts.get("MISSING", 0))
    with col2:
        st.metric("多余告警", type_counts.get("EXTRA", 0))
    with col3:
        st.metric("错位告警", type_counts.get("MISPLACED", 0))

    st.markdown("---")

    # 显示告警列表
    for alert in recent_alerts:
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
            f"[{alert.timestamp.strftime('%m-%d %H:%M')}]"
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


def render_daily_trend():
    """渲染每日告警趋势"""
    alert_store = get_alert_store()

    st.subheader("📈 近30天告警趋势")

    daily_stats = alert_store.get_daily_stats(days=30)

    if not daily_stats:
        st.info("暂无告警趋势数据")
        return

    # 准备图表数据
    import pandas as pd

    df = pd.DataFrame(daily_stats)
    df["date"] = pd.to_datetime(df["date"])

    chart_data = df[["date", "count"]].set_index("date")
    st.line_chart(chart_data, use_container_width=True)

    # 显示每日详情
    with st.expander("查看每日详情"):
        st.dataframe(
            df[["date", "count", "missing", "extra", "misplaced"]],
            use_container_width=True,
        )


def main():
    """主页主函数"""
    # 主内容区
    st.title("🏥 药房货架预警系统")
    st.markdown(
        """
        欢迎使用药房货架预警系统。本系统通过 YOLOv8 目标检测技术，
        自动识别药房货架上的药品摆放情况，及时发现缺失、错位等异常。
        """
    )

    st.markdown("---")

    # 关键指标
    render_kpi_cards()

    st.markdown("---")

    # 两列布局
    col_left, col_right = st.columns([1, 1])

    with col_left:
        render_shelf_status_summary()

    with col_right:
        render_recent_alerts()

    st.markdown("---")

    # 趋势分析
    render_daily_trend()


if __name__ == "__main__":
    main()
