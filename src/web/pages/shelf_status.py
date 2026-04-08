"""货架状态可视化页面"""
import sys
from pathlib import Path
from datetime import datetime

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import Rectangle
from io import BytesIO

from src.comparison.alert_store import AlertStore
from src.models.shelf import Shelf, load_shelf_layout
from src.models.alert import Alert, AlertType, AlertSeverity
from src.cli.config import get_config_manager


def get_alert_store() -> AlertStore:
    """获取 AlertStore 实例"""
    if "alert_store" not in st.session_state:
        config = get_config_manager()
        db_path = project_root / config.get_alert_db_path()
        st.session_state.alert_store = AlertStore(str(db_path))
    return st.session_state.alert_store


def get_shelf_layouts() -> list[Shelf]:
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


def calculate_shelf_health(shelf: Shelf, alerts: list[Alert]) -> dict:
    """计算货架健康度评分

    Args:
        shelf: 货架对象
        alerts: 告警列表

    Returns:
        包含健康度评分的字典
    """
    total_positions = shelf.rows * shelf.cols
    total_drugs = len(shelf.get_all_drugs())

    if total_positions == 0:
        return {"health_score": 0, "status": "异常", "color": "red"}

    # 计算健康度：基础分100，扣除各类型告警
    health_score = 100.0

    # 缺失告警扣分最多（药品缺失是严重问题）
    missing_count = sum(1 for a in alerts if a.alert_type == AlertType.MISSING)
    misplaced_count = sum(1 for a in alerts if a.alert_type == AlertType.MISPLACED)
    extra_count = sum(1 for a in alerts if a.alert_type == AlertType.EXTRA)

    # 按类型扣分
    health_score -= missing_count * 15
    health_score -= misplaced_count * 8
    health_score -= extra_count * 5

    # 确保评分在0-100之间
    health_score = max(0, min(100, health_score))

    # 确定状态
    if health_score >= 90:
        status = "正常"
        color = "green"
    elif health_score >= 70:
        status = "可疑"
        color = "yellow"
    else:
        status = "异常"
        color = "red"

    return {
        "health_score": health_score,
        "status": status,
        "color": color,
        "missing_count": missing_count,
        "misplaced_count": misplaced_count,
        "extra_count": extra_count,
    }


def get_cell_color(shelf: Shelf, row: int, col: int, alerts: list[Alert]) -> tuple[str, str]:
    """获取货架格子的颜色

    Args:
        shelf: 货架对象
        row: 行号
        col: 列号
        alerts: 告警列表

    Returns:
        (背景色, 边框色)
    """
    position = shelf.get_position(row, col)

    if position is None or position.is_empty():
        return "#e0e0e0", "#999999"  # 灰色空位

    # 检查该位置是否有告警
    for alert in alerts:
        if (alert.expected_position.row == row and
            alert.expected_position.col == col):
            if alert.alert_type == AlertType.MISSING:
                return "#ffcccc", "#ff6666"  # 浅红色（缺失）
            elif alert.alert_type == AlertType.MISPLACED:
                return "#fff3cd", "#ffc107"  # 浅黄色（错位）
            elif alert.alert_type == AlertType.EXTRA:
                return "#ffe6cc", "#ff9933"  # 橙色（多余）

    return "#ccffcc", "#66cc66"  # 浅绿色（正常）


def render_shelf_grid(shelf: Shelf, alerts: list[Alert], figsize: tuple = (10, 8)):
    """渲染货架网格可视化

    Args:
        shelf: 货架对象
        alerts: 告警列表
        figsize: 图形大小

    Returns:
        BytesIO 对象
    """
    fig, ax = plt.subplots(figsize=figsize)

    # 计算每个格子的大小
    cell_width = 1.0
    cell_height = 1.0

    # 绘制网格
    for row in range(1, shelf.rows + 1):
        for col in range(1, shelf.cols + 1):
            bg_color, border_color = get_cell_color(shelf, row, col, alerts)

            # 绘制格子背景
            rect = Rectangle(
                (col - 1, shelf.rows - row),
                cell_width,
                cell_height,
                facecolor=bg_color,
                edgecolor=border_color,
                linewidth=2
            )
            ax.add_patch(rect)

            # 添加药品ID标签
            position = shelf.get_position(row, col)
            if position and position.drug_id:
                ax.text(
                    col - 0.5,
                    shelf.rows - row + 0.5,
                    position.drug_id[:8],  # 最多显示8个字符
                    ha='center',
                    va='center',
                    fontsize=8,
                    fontweight='bold',
                )

            # 添加行列号
            if col == 1:
                ax.text(
                    col - 0.3,
                    shelf.rows - row + 0.5,
                    f"{row}",
                    ha='center',
                    va='center',
                    fontsize=7,
                    color='gray'
                )
            if row == shelf.rows:
                ax.text(
                    col - 0.5,
                    shelf.rows - row + 0.3,
                    f"{col}",
                    ha='center',
                    va='center',
                    fontsize=7,
                    color='gray'
                )

    # 设置坐标轴
    ax.set_xlim(-0.5, shelf.cols + 0.5)
    ax.set_ylim(-0.5, shelf.rows + 0.5)
    ax.set_aspect('equal')
    ax.axis('off')

    # 添加标题
    ax.set_title(f"{shelf.name} ({shelf.id}) - {shelf.rows}行×{shelf.cols}列",
                 fontsize=14, fontweight='bold', pad=20)

    # 添加图例
    legend_elements = [
        patches.Patch(facecolor='#ccffcc', edgecolor='#66cc66', label='正常'),
        patches.Patch(facecolor='#ffcccc', edgecolor='#ff6666', label='缺失'),
        patches.Patch(facecolor='#fff3cd', edgecolor='#ffc107', label='错位'),
        patches.Patch(facecolor='#ffe6cc', edgecolor='#ff9933', label='多余'),
        patches.Patch(facecolor='#e0e0e0', edgecolor='#999999', label='空位'),
    ]
    ax.legend(handles=legend_elements, loc='upper left', bbox_to_anchor=(1.02, 1),
              fontsize=9, framealpha=0.9)

    plt.tight_layout()

    # 转换为 BytesIO
    buf = BytesIO()
    plt.savefig(buf, format='png', dpi=100, bbox_inches='tight',
                facecolor='white', edgecolor='none')
    buf.seek(0)
    plt.close(fig)

    return buf


def render_shelf_health_card(shelf: Shelf, alerts: list[Alert]):
    """渲染货架健康度卡片"""
    health = calculate_shelf_health(shelf, alerts)

    color_map = {
        "green": ("#ccffcc", "#2e7d32"),
        "yellow": ("#fff3cd", "#f57c00"),
        "red": ("#ffcccc", "#c62828"),
    }

    bg_color, text_color = color_map.get(health["color"], ("#e0e0e0", "#424242"))

    st.markdown(
        f"""
        <div style="
            background: {bg_color};
            border-radius: 8px;
            padding: 16px;
            margin: 8px 0;
            border-left: 4px solid {text_color};
        ">
            <h4 style="color: {text_color}; margin: 0 0 8px 0;">
                {shelf.name} ({shelf.id})
            </h4>
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <span style="font-size: 36px; font-weight: bold; color: {text_color};">
                        {health["health_score"]:.0f}
                    </span>
                    <span style="font-size: 14px; color: #666;"> / 100</span>
                </div>
                <div style="text-align: right;">
                    <div style="font-size: 18px; font-weight: bold; color: {text_color};">
                        {health["status"]}
                    </div>
                    <div style="font-size: 12px; color: #666;">
                        {shelf.rows}行 × {shelf.cols}列
                    </div>
                </div>
            </div>
            <div style="margin-top: 12px; display: flex; gap: 16px; font-size: 13px;">
                <span>❌ 缺失: {health["missing_count"]}</span>
                <span>📍 错位: {health["misplaced_count"]}</span>
                <span>➕ 多余: {health["extra_count"]}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def render_shelf_detail(shelf: Shelf, alerts: list[Alert]):
    """渲染货架详情"""
    health = calculate_shelf_health(shelf, alerts)

    st.subheader(f"📦 {shelf.name} 详情")

    col1, col2 = st.columns([1, 1])

    with col1:
        # 显示货架网格图
        buf = render_shelf_grid(shelf, alerts, figsize=(8, 6))
        st.image(buf, use_container_width=True)

    with col2:
        # 健康度评分
        render_shelf_health_card(shelf, alerts)

        # 告警统计
        st.markdown("### 🚨 告警详情")

        if not alerts:
            st.success("✅ 该货架暂无告警记录")
        else:
            for alert in alerts:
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

                with st.expander(
                    f"{severity_icon} {type_icon} {alert.drug_name} "
                    f"[{alert.timestamp.strftime('%m-%d %H:%M')}]"
                ):
                    col_a, col_b = st.columns([2, 1])
                    with col_a:
                        st.write(f"**药品ID:** {alert.drug_id}")
                        st.write(f"**告警类型:** {alert.alert_type.value}")
                        st.write(f"**严重等级:** {alert.severity.value}")
                        st.write(f"**预期位置:** 第{alert.expected_position.row}行 第{alert.expected_position.col}列")
                        if alert.actual_position:
                            st.write(f"**实际位置:** 第{alert.actual_position.row}行 第{alert.actual_position.col}列")
                        if alert.description:
                            st.write(f"**描述:** {alert.description}")
                    with col_b:
                        st.caption(alert.timestamp.strftime("%Y-%m-%d %H:%M:%S"))

    # 显示货架上的药品列表
    st.markdown("### 💊 货架药品清单")
    drugs = shelf.get_all_drugs()

    if drugs:
        # 按位置排序显示
        drug_list = []
        for (row, col), pos in sorted(shelf.positions.items()):
            if pos.drug_id:
                # 检查是否有告警
                has_alert = any(
                    a.expected_position.row == row and
                    a.expected_position.col == col
                    for a in alerts
                )
                status = "⚠️ 异常" if has_alert else "✅ 正常"
                drug_list.append({
                    "行": row,
                    "列": col,
                    "药品ID": pos.drug_id,
                    "状态": status
                })

        if drug_list:
            df = pd.DataFrame(drug_list)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("货架上暂无药品")
    else:
        st.info("货架上暂无药品")


def main():
    """货架状态页面主函数"""
    st.title("📦 货架状态可视化")
    st.markdown("---")

    alert_store = get_alert_store()
    layouts = get_shelf_layouts()

    if not layouts:
        st.warning("⚠️ 暂无货架布局数据，请先在配置管理中添加货架布局。")
        return

    # 货架选择器
    col_select_1, col_select_2 = st.columns([2, 1])
    with col_select_1:
        selected_shelf_id = st.selectbox(
            "选择货架",
            options=[s.id for s in layouts],
            format_func=lambda x: next((s.name for s in layouts if s.id == x), x),
            index=0
        )

    with col_select_2:
        # 获取该货架的健康度
        selected_shelf = next((s for s in layouts if s.id == selected_shelf_id), None)
        if selected_shelf:
            today = datetime.now()
            today_start = datetime(today.year, today.month, today.day)
            shelf_alerts = alert_store.get_alerts_by_shelf(selected_shelf_id)
            today_alerts = [a for a in shelf_alerts if a.timestamp >= today_start]
            health = calculate_shelf_health(selected_shelf, today_alerts)

            health_color = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(health["color"], "⚪")
            st.markdown(f"### 健康度: {health_color} {health['health_score']:.0f}/100")

    # 获取货架对象
    selected_shelf = next((s for s in layouts if s.id == selected_shelf_id), None)
    if not selected_shelf:
        st.error("货架不存在")
        return

    # 获取今日告警
    today = datetime.now()
    today_start = datetime(today.year, today.month, today.day)
    shelf_alerts = alert_store.get_alerts_by_shelf(selected_shelf_id)
    today_alerts = [a for a in shelf_alerts if a.timestamp >= today_start]

    # 渲染货架详情
    render_shelf_detail(selected_shelf, today_alerts)

    st.markdown("---")

    # 所有货架健康度总览
    st.subheader("📊 所有货架健康度总览")

    health_data = []
    for shelf in layouts:
        shelf_alerts = alert_store.get_alerts_by_shelf(shelf.id)
        today_alerts = [a for a in shelf_alerts if a.timestamp >= today_start]
        health = calculate_shelf_health(shelf, today_alerts)

        health_data.append({
            "货架ID": shelf.id,
            "货架名称": shelf.name,
            "健康度": health["health_score"],
            "状态": health["status"],
            "缺失": health["missing_count"],
            "错位": health["misplaced_count"],
            "多余": health["extra_count"],
        })

    if health_data:
        df_health = pd.DataFrame(health_data)
        df_health = df_health.sort_values("健康度", ascending=True)

        # 颜色映射
        def status_color(val):
            if val >= 90:
                return "background-color: #ccffcc; color: #2e7d32"
            elif val >= 70:
                return "background-color: #fff3cd; color: #f57c00"
            else:
                return "background-color: #ffcccc; color: #c62828"

        st.dataframe(
            df_health.style.map(status_color, subset=["健康度"]),
            use_container_width=True,
            hide_index=True
        )

        # 健康度柱状图
        fig, ax = plt.subplots(figsize=(10, 4))

        colors = []
        for health_score in df_health["健康度"]:
            if health_score >= 90:
                colors.append("#4caf50")  # 绿色
            elif health_score >= 70:
                colors.append("#ff9800")  # 橙色
            else:
                colors.append("#f44336")  # 红色

        bars = ax.barh(df_health["货架名称"], df_health["健康度"], color=colors)

        # 添加数值标签
        for bar, score in zip(bars, df_health["健康度"]):
            ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                    f'{score:.0f}', va='center', fontsize=10)

        ax.set_xlim(0, 110)
        ax.set_xlabel('健康度评分', fontsize=11)
        ax.set_title('货架健康度对比', fontsize=13, fontweight='bold')
        ax.axvline(x=90, color='#4caf50', linestyle='--', alpha=0.5, label='正常阈值(90)')
        ax.axvline(x=70, color='#ff9800', linestyle='--', alpha=0.5, label='警告阈值(70)')

        plt.tight_layout()
        st.pyplot(fig)


if __name__ == "__main__":
    main()