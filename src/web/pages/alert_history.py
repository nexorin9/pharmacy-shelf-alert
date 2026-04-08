"""告警历史页面"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import pandas as pd

from src.comparison.alert_store import AlertStore
from src.models.alert import AlertType, AlertSeverity
from src.cli.config import get_config_manager


def get_alert_store() -> AlertStore:
    """获取 AlertStore 实例"""
    if "alert_store" not in st.session_state:
        config = get_config_manager()
        db_path = project_root / config.get_alert_db_path()
        st.session_state.alert_store = AlertStore(str(db_path))
    return st.session_state.alert_store


def get_shelf_ids() -> list[str]:
    """获取所有货架ID列表"""
    if "shelf_ids" not in st.session_state:
        alert_store = get_alert_store()
        # 从告警记录中提取所有货架ID
        all_alerts = alert_store.get_all_alerts(limit=10000)
        shelf_ids = set()
        for alert in all_alerts:
            if alert.expected_position:
                shelf_ids.add(alert.expected_position.shelf_id)
        st.session_state.shelf_ids = sorted(list(shelf_ids))
    return st.session_state.shelf_ids


def alerts_to_dataframe(alerts: list) -> pd.DataFrame:
    """将告警列表转换为 DataFrame

    Args:
        alerts: Alert 列表

    Returns:
        pd.DataFrame
    """
    if not alerts:
        return pd.DataFrame(columns=[
            "ID", "药品ID", "药品名称", "告警类型", "严重等级",
            "预期货架", "预期行", "预期列",
            "实际货架", "实际行", "实际列",
            "时间", "描述"
        ])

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
            "时间": alert.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "描述": alert.description or "",
        })
    return pd.DataFrame(data)


def render_alert_type_badge(alert_type: str) -> str:
    """渲染告警类型标签"""
    colors = {
        "MISSING": ("#ffcccc", "#c62828"),    # 红色
        "EXTRA": ("#ffe6cc", "#e65100"),      # 橙色
        "MISPLACED": ("#fff3cd", "#f57c00"),  # 黄色
    }
    bg_color, text_color = colors.get(alert_type, ("#e0e0e0", "#424242"))
    return f'<span style="background-color: {bg_color}; color: {text_color}; padding: 2px 8px; border-radius: 4px; font-size: 12px;">{alert_type}</span>'


def render_severity_badge(severity: str) -> str:
    """渲染严重等级标签"""
    colors = {
        "CRITICAL": ("#ffcdd2", "#c62828"),    # 红色
        "WARNING": ("#fff9c4", "#f57c00"),     # 橙色
        "INFO": ("#e3f2fd", "#1565c0"),        # 蓝色
    }
    bg_color, text_color = colors.get(severity, ("#e0e0e0", "#424242"))
    return f'<span style="background-color: {bg_color}; color: {text_color}; padding: 2px 8px; border-radius: 4px; font-size: 12px;">{severity}</span>'


def main():
    """告警历史页面主函数"""
    st.title("🚨 告警历史")
    st.markdown("---")

    alert_store = get_alert_store()

    # ===== 筛选器区域 =====
    st.subheader("🔍 筛选条件")

    col_filter1, col_filter2, col_filter3, col_filter4 = st.columns([2, 2, 2, 1])

    with col_filter1:
        # 日期范围筛选
        today = datetime.now()
        default_start = today - timedelta(days=7)
        date_range = st.date_input(
            "日期范围",
            value=(default_start.date(), today.date()),
            help="选择告警日期范围"
        )

    with col_filter2:
        # 货架筛选
        shelf_ids = get_shelf_ids()
        shelf_options = ["全部"] + shelf_ids
        selected_shelf = st.selectbox(
            "货架",
            options=shelf_options,
            help="按货架ID筛选"
        )

    with col_filter3:
        # 告警类型筛选
        type_options = ["全部", "MISSING", "EXTRA", "MISPLACED"]
        selected_type = st.selectbox(
            "告警类型",
            options=type_options,
            help="按告警类型筛选"
        )

    with col_filter4:
        # 严重等级筛选
        severity_options = ["全部", "CRITICAL", "WARNING", "INFO"]
        selected_severity = st.selectbox(
            "严重等级",
            options=severity_options,
            help="按严重等级筛选"
        )

    # ===== 查询告警 =====
    # 处理日期范围
    start_date = None
    end_date = None
    if date_range and len(date_range) == 2:
        start_date = datetime.combine(date_range[0], datetime.min.time())
        end_date = datetime.combine(date_range[1], datetime.max.time())

    # 执行查询
    alerts = alert_store.get_alerts_by_date(start_date=start_date, end_date=end_date)

    # 按货架筛选
    if selected_shelf != "全部":
        alerts = [a for a in alerts if a.expected_position and a.expected_position.shelf_id == selected_shelf]

    # 按类型筛选
    if selected_type != "全部":
        alerts = [a for a in alerts if a.alert_type.value == selected_type]

    # 按严重等级筛选
    if selected_severity != "全部":
        alerts = [a for a in alerts if a.severity.value == selected_severity]

    # ===== 统计信息 =====
    st.subheader("📊 统计概览")

    col_stat1, col_stat2, col_stat3, col_stat4, col_stat5 = st.columns(5)

    total_count = len(alerts)
    missing_count = sum(1 for a in alerts if a.alert_type == AlertType.MISSING)
    extra_count = sum(1 for a in alerts if a.alert_type == AlertType.EXTRA)
    misplaced_count = sum(1 for a in alerts if a.alert_type == AlertType.MISPLACED)
    critical_count = sum(1 for a in alerts if a.severity == AlertSeverity.CRITICAL)

    with col_stat1:
        st.metric("总告警数", total_count)
    with col_stat2:
        st.metric("缺失告警", missing_count)
    with col_stat3:
        st.metric("多余告警", extra_count)
    with col_stat4:
        st.metric("错位告警", misplaced_count)
    with col_stat5:
        st.metric("严重告警", critical_count)

    st.markdown("---")

    # ===== 告警列表 =====
    st.subheader("📋 告警列表")

    if not alerts:
        st.info("当前筛选条件下无告警记录")
        return

    # 转换为 DataFrame
    df = alerts_to_dataframe(alerts)

    # 显示告警数量
    st.caption(f"共找到 {len(alerts)} 条告警记录")

    # ===== 操作按钮区域 =====
    col_export1, col_export2, col_export3 = st.columns([1, 1, 4])

    with col_export1:
        # 导出 CSV
        csv_data = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 导出 CSV",
            data=csv_data,
            file_name=f"alerts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            help="导出当前筛选结果为 CSV 文件"
        )

    with col_export2:
        # 导出 JSON
        import json
        json_data = df.to_json(orient="records", force_ascii=False, indent=2)
        st.download_button(
            label="📥 导出 JSON",
            data=json_data,
            file_name=f"alerts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            help="导出当前筛选结果为 JSON 文件"
        )

    # ===== DataFrame 展示 =====
    st.markdown("#### 告警详情列表")

    # 使用 expander 展示每条告警
    page_size = 50
    total_pages = (len(alerts) + page_size - 1) // page_size

    if total_pages > 1:
        page_num = st.number_input(
            "页码",
            min_value=1,
            max_value=total_pages,
            value=1,
            help=f"共 {total_pages} 页"
        )
        start_idx = (page_num - 1) * page_size
        end_idx = min(start_idx + page_size, len(alerts))
        page_alerts = alerts[start_idx:end_idx]
    else:
        page_alerts = alerts

    # 展示当前页告警
    for alert in page_alerts:
        severity_icon = {
            AlertSeverity.CRITICAL: "🔴",
            AlertSeverity.WARNING: "⚠️",
            AlertSeverity.INFO: "ℹ️",
        }.get(alert.severity, "ℹ️")

        type_icon = {
            AlertType.MISSING: "❌",
            AlertType.EXTRA: "➕",
            AlertType.MISPLACED: "📍",
        }.get(alert.alert_type, "❓")

        type_badge = render_alert_type_badge(alert.alert_type.value)
        severity_badge = render_severity_badge(alert.severity.value)

        expected_pos = ""
        if alert.expected_position:
            expected_pos = f"{alert.expected_position.shelf_id} 第{alert.expected_position.row}行 第{alert.expected_position.col}列"

        actual_pos = ""
        if alert.actual_position:
            actual_pos = f"{alert.actual_position.shelf_id} 第{alert.actual_position.row}行 第{alert.actual_position.col}列"

        with st.expander(
            f"{severity_icon} {type_icon} {alert.drug_name} - {alert.alert_type.value} "
            f"[{alert.timestamp.strftime('%Y-%m-%d %H:%M')}]"
        ):
            col_a, col_b = st.columns([3, 1])

            with col_a:
                st.markdown(f"**药品ID:** {alert.drug_id}")
                st.markdown(f"**告警类型:** {type_badge} {alert.alert_type.value}")
                st.markdown(f"**严重等级:** {severity_badge} {alert.severity.value}")
                st.markdown(f"**预期位置:** {expected_pos}")
                if alert.actual_position:
                    st.markdown(f"**实际位置:** {actual_pos}")
                if alert.description:
                    st.markdown(f"**描述:** {alert.description}")

            with col_b:
                st.markdown("**时间:**")
                st.caption(alert.timestamp.strftime("%Y-%m-%d %H:%M:%S"))

                # 删除按钮
                if st.button(f"🗑️ 删除", key=f"delete_{alert.id}"):
                    if alert_store.delete_alert(alert.id):
                        st.success("告警已删除")
                        st.rerun()
                    else:
                        st.error("删除失败")

    # ===== 分页信息 =====
    if total_pages > 1:
        st.markdown(f"---")
        st.caption(f"第 {page_num} 页 / 共 {total_pages} 页，每页 {page_size} 条记录")

    # ===== 每日趋势图 =====
    st.markdown("---")
    st.subheader("📈 每日告警趋势")

    if len(alerts) > 0:
        # 按日期分组统计
        daily_data = {}
        for alert in alerts:
            date_key = alert.timestamp.strftime("%Y-%m-%d")
            if date_key not in daily_data:
                daily_data[date_key] = {"total": 0, "MISSING": 0, "EXTRA": 0, "MISPLACED": 0}
            daily_data[date_key]["total"] += 1
            daily_data[date_key][alert.alert_type.value] += 1

        # 转换为 DataFrame
        daily_list = []
        for date_key in sorted(daily_data.keys()):
            daily_list.append({
                "日期": date_key,
                "总数": daily_data[date_key]["total"],
                "缺失": daily_data[date_key]["MISSING"],
                "多余": daily_data[date_key]["EXTRA"],
                "错位": daily_data[date_key]["MISPLACED"],
            })

        if daily_list:
            df_daily = pd.DataFrame(daily_list)
            df_daily = df_daily.set_index("日期")

            # 绘制趋势图
            st.line_chart(df_daily, use_container_width=True)

            # 显示每日详情表格
            with st.expander("查看每日详情"):
                st.dataframe(df_daily, use_container_width=True)
    else:
        st.info("暂无数据可显示趋势图")


if __name__ == "__main__":
    main()