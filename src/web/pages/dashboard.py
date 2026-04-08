"""Streamlit 仪表盘页面 - 全局仪表盘视图"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import pandas as pd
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


def calculate_shelf_health(shelf_id: str, alert_store: AlertStore) -> float:
    """计算货架健康度评分

    Args:
        shelf_id: 货架ID
        alert_store: AlertStore 实例

    Returns:
        健康度评分 (0-100)
    """
    today = datetime.now()
    today_start = datetime(today.year, today.month, today.day)

    # 获取该货架今日告警
    shelf_alerts = alert_store.get_alerts_by_shelf(shelf_id)
    today_alerts = [a for a in shelf_alerts if a.timestamp >= today_start]

    if not today_alerts:
        return 100.0

    # 获取货架信息
    layouts = get_shelf_layouts()
    shelf = None
    for s in layouts:
        if s.id == shelf_id:
            shelf = s
            break

    if shelf is None:
        return 0.0

    total_drugs = len(shelf.get_all_drugs())
    if total_drugs == 0:
        return 100.0

    # 计算扣分
    # MISSING: 每个扣 15 分
    # EXTRA: 每个扣 5 分
    # MISPLACED: 每个扣 10 分
    missing_count = sum(1 for a in today_alerts if a.alert_type.value == "MISSING")
    extra_count = sum(1 for a in today_alerts if a.alert_type.value == "EXTRA")
    misplaced_count = sum(1 for a in today_alerts if a.alert_type.value == "MISPLACED")

    penalty = missing_count * 15 + extra_count * 5 + misplaced_count * 10
    health = max(0.0, 100.0 - penalty)

    return health


def render_refresh_settings():
    """渲染刷新间隔设置"""
    st.subheader("⚙️ 仪表盘设置")

    col1, col2 = st.columns([1, 3])
    with col1:
        refresh_interval = st.selectbox(
            "刷新间隔",
            options=[0, 30, 60, 120, 300],
            format_func=lambda x: "手动刷新" if x == 0 else f"{x} 秒",
            index=0,
            key="refresh_interval",
        )

    with col2:
        st.write("")
        st.write("")
        if refresh_interval > 0:
            st.info(f"页面将在 {refresh_interval} 秒后自动刷新")
            # 使用 meta 标签实现自动刷新
            st.markdown(
                f"""
                <meta http-equiv="refresh" content="{refresh_interval}">
                """,
                unsafe_allow_html=True,
            )

    return refresh_interval


def render_kpi_cards():
    """渲染关键指标卡片"""
    alert_store = get_alert_store()

    today = datetime.now()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)

    # 今日统计
    today_stats = alert_store.get_alert_stats(
        start_date=datetime(today.year, today.month, today.day),
        end_date=today,
    )

    # 本周统计
    week_stats = alert_store.get_alert_stats(start_date=week_ago, end_date=today)

    # 本月统计
    month_stats = alert_store.get_alert_stats(start_date=month_ago, end_date=today)

    # 计算全局货架健康度
    layouts = get_shelf_layouts()
    total_health = 0.0
    if layouts:
        for shelf in layouts:
            total_health += calculate_shelf_health(shelf.id, alert_store)
        total_health = total_health / len(layouts)

    st.subheader("📊 关键指标")

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            label="今日告警",
            value=today_stats.get("total_count", 0),
        )
        st.caption("📅 今日")

    with col2:
        critical = today_stats.get("critical_count", 0)
        warning = today_stats.get("warning_count", 0)
        st.metric(
            label="紧急告警",
            value=critical,
        )
        st.caption(f"⚠️ 警告: {warning}")

    with col3:
        st.metric(
            label="本周告警",
            value=week_stats.get("total_count", 0),
        )
        st.caption("📆 近7天")

    with col4:
        st.metric(
            label="本月告警",
            value=month_stats.get("total_count", 0),
        )
        st.caption("📆 近30天")

    with col5:
        st.metric(
            label="货架健康度",
            value=f"{total_health:.1f}%",
        )
        st.caption("🏥 全局")

    return today_stats


def render_alert_trend_chart(days: int = 7):
    """渲染告警趋势折线图

    Args:
        days: 统计天数
    """
    alert_store = get_alert_store()

    daily_stats = alert_store.get_daily_stats(days=days)

    if not daily_stats:
        st.info(f"暂无 {days} 天内的告警趋势数据")
        return

    df = pd.DataFrame(daily_stats)
    df["date"] = pd.to_datetime(df["date"])

    # 图表
    st.subheader(f"📈 告警趋势（近{days}天）")

    col_view1, col_view2 = st.columns([1, 4])
    with col_view1:
        view_days = st.selectbox(
            "查看",
            options=[7, 30],
            index=0 if days == 7 else 1,
            key=f"trend_days_{days}",
        )

    if view_days != days:
        st.rerun()

    # 绘制图表
    chart_data = df[["date", "count"]].set_index("date")
    st.line_chart(chart_data, use_container_width=True)

    # 统计信息
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        total = df["count"].sum()
        st.metric("总告警数", total)
    with col2:
        avg_daily = df["count"].mean() if len(df) > 0 else 0
        st.metric("日均告警", f"{avg_daily:.1f}")
    with col3:
        max_day = df.loc[df["count"].idxmax()] if len(df) > 0 else None
        if max_day is not None:
            st.metric("峰值", max_day["count"])
            st.caption(f"峰值日期: {max_day['date'].strftime('%m-%d')}")
    with col4:
        min_day = df.loc[df["count"].idxmin()] if len(df) > 0 else None
        if min_day is not None:
            st.metric("最低", min_day["count"])
            st.caption(f"最低日期: {min_day['date'].strftime('%m-%d')}")

    # 显示每日详情
    with st.expander("查看每日详情"):
        st.dataframe(
            df[["date", "count", "missing", "extra", "misplaced"]],
            use_container_width=True,
        )


def render_shelf_health_ranking():
    """渲染货架健康度排行榜"""
    alert_store = get_alert_store()
    layouts = get_shelf_layouts()

    st.subheader("🏆 货架健康度排行")

    if not layouts:
        st.info("暂无货架布局数据")
        return

    # 计算每个货架的健康度
    health_data = []
    for shelf in layouts:
        health = calculate_shelf_health(shelf.id, alert_store)

        # 获取今日告警详情
        today = datetime.now()
        today_start = datetime(today.year, today.month, today.day)
        shelf_alerts = alert_store.get_alerts_by_shelf(shelf.id)
        today_alerts = [a for a in shelf_alerts if a.timestamp >= today_start]

        missing = sum(1 for a in today_alerts if a.alert_type.value == "MISSING")
        extra = sum(1 for a in today_alerts if a.alert_type.value == "EXTRA")
        misplaced = sum(1 for a in today_alerts if a.alert_type.value == "MISPLACED")

        health_data.append({
            "货架ID": shelf.id,
            "货架名称": shelf.name,
            "健康度": health,
            "今日告警": len(today_alerts),
            "缺失": missing,
            "多余": extra,
            "错位": misplaced,
        })

    # 按健康度排序
    df = pd.DataFrame(health_data)
    df = df.sort_values("健康度", ascending=True)

    # 显示排行榜
    for idx, row in df.iterrows():
        health = row["健康度"]
        if health >= 90:
            color = "green"
            icon = "✅"
        elif health >= 70:
            color = "orange"
            icon = "⚠️"
        else:
            color = "red"
            icon = "🔴"

        with st.container():
            col1, col2, col3, col4, col5 = st.columns([2, 1, 1, 1, 1])
            with col1:
                st.write(f"{icon} **{row['货架名称']}** ({row['货架ID']})")
            with col2:
                st.metric("健康度", f"{health:.1f}%")
            with col3:
                st.write(f"📊 告警: {row['今日告警']}")
            with col4:
                st.write(f"❌ 缺失: {row['缺失']}")
            with col5:
                st.write(f"📍 错位: {row['错位']}")
            st.markdown("---")


def render_recent_alerts_realtime():
    """渲染最近告警实时列表"""
    alert_store = get_alert_store()

    st.subheader("🚨 最近告警实时列表")

    today = datetime.now()
    week_ago = today - timedelta(days=7)

    # 获取最近告警
    recent_alerts = alert_store.get_alerts_by_date(start_date=week_ago, end_date=today)
    recent_alerts = recent_alerts[:20]  # 显示最近20条

    if not recent_alerts:
        st.success("✅ 近7天无告警记录，系统运行正常！")
        return

    # 按时间倒序
    recent_alerts = sorted(recent_alerts, key=lambda x: x.timestamp, reverse=True)

    # 分页
    page_size = 10
    total_pages = (len(recent_alerts) + page_size - 1) // page_size

    if "alert_page" not in st.session_state:
        st.session_state.alert_page = 0

    col_prev, col_info, col_next = st.columns([1, 2, 1])
    with col_prev:
        if st.button("◀ 上一页", key="prev_alert") and st.session_state.alert_page > 0:
            st.session_state.alert_page -= 1
    with col_info:
        st.write(f"第 {st.session_state.alert_page + 1} / {total_pages} 页")
    with col_next:
        if st.button("下一页 ▶", key="next_alert") and st.session_state.alert_page < total_pages - 1:
            st.session_state.alert_page += 1

    # 显示当前页告警
    start_idx = st.session_state.alert_page * page_size
    end_idx = start_idx + page_size
    page_alerts = recent_alerts[start_idx:end_idx]

    for alert in page_alerts:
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


def render_hotspot_analysis():
    """渲染热点分析 - 高频告警药品和货架"""
    alert_store = get_alert_store()

    st.subheader("🔥 热点分析")

    today = datetime.now()
    month_ago = today - timedelta(days=30)

    # 获取本月所有告警
    month_alerts = alert_store.get_alerts_by_date(start_date=month_ago, end_date=today)

    if not month_alerts:
        st.info("暂无本月告警数据")
        return

    # 分析高频告警药品
    drug_counts = {}
    shelf_counts = {}
    type_counts = {"MISSING": 0, "EXTRA": 0, "MISPLACED": 0}

    for alert in month_alerts:
        drug_counts[alert.drug_id] = drug_counts.get(alert.drug_id, 0) + 1
        if alert.expected_position:
            shelf_counts[alert.expected_position.shelf_id] = \
                shelf_counts.get(alert.expected_position.shelf_id, 0) + 1
        type_counts[alert.alert_type.value] = type_counts.get(alert.alert_type.value, 0) + 1

    col1, col2 = st.columns(2)

    with col1:
        st.write("**💊 高频告警药品 TOP 5**")
        sorted_drugs = sorted(drug_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        for drug_id, count in sorted_drugs:
            st.write(f"  - {drug_id}: {count} 次")

    with col2:
        st.write("**📦 高频告警货架 TOP 5**")
        sorted_shelves = sorted(shelf_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        for shelf_id, count in sorted_shelves:
            st.write(f"  - {shelf_id}: {count} 次")

    # 告警类型分布
    st.write("**📊 告警类型分布**")
    col_t1, col_t2, col_t3 = st.columns(3)
    with col_t1:
        st.metric("缺失告警", type_counts.get("MISSING", 0))
    with col_t2:
        st.metric("多余告警", type_counts.get("EXTRA", 0))
    with col_t3:
        st.metric("错位告警", type_counts.get("MISPLACED", 0))


def main():
    """仪表盘主页"""
    st.title("📊 全局仪表盘")
    st.markdown(
        """
        本页面展示药房货架预警系统的全局运营状态，包括关键指标、告警趋势、
        货架健康度排行和热点分析。
        """
    )

    st.markdown("---")

    # 刷新设置
    render_refresh_settings()

    st.markdown("---")

    # 关键指标
    render_kpi_cards()

    st.markdown("---")

    # 告警趋势
    render_alert_trend_chart(days=7)

    st.markdown("---")

    # 货架健康度排行
    render_shelf_health_ranking()

    st.markdown("---")

    # 最近告警实时列表
    render_recent_alerts_realtime()

    st.markdown("---")

    # 热点分析
    render_hotspot_analysis()


if __name__ == "__main__":
    main()
