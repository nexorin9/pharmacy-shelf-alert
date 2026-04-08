"""Streamlit Web 应用通用工具函数"""
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
from src.models.alert import Alert, AlertSeverity


def render_alert_card(alert: Alert) -> None:
    """渲染单个告警卡片

    Args:
        alert: Alert 实例
    """
    severity_icon = {
        AlertSeverity.CRITICAL: "🔴",
        AlertSeverity.WARNING: "⚠️",
        AlertSeverity.INFO: "ℹ️",
    }.get(alert.severity, "ℹ️")

    type_icon = {
        "MISSING": "❌",
        "EXTRA": "➕",
        "MISPLACED": "📍",
    }.get(alert.alert_type.value, "❓")

    severity_color = get_alert_color(alert.severity)

    st.markdown(
        f"""
        <div style="
            border-left: 4px solid {severity_color};
            background: #f8f9fa;
            border-radius: 4px;
            padding: 12px;
            margin: 8px 0;
        ">
            <h4 style="margin: 0 0 8px 0;">
                {severity_icon} {type_icon} {alert.drug_name}
            </h4>
            <p style="margin: 4px 0; color: #666;">
                <strong>药品ID:</strong> {alert.drug_id} |
                <strong>类型:</strong> {alert.alert_type.value} |
                <strong>等级:</strong> {alert.severity.value}
            </p>
            <p style="margin: 4px 0; color: #666;">
                <strong>预期位置:</strong> {alert.expected_position}
                {f'| <strong>实际位置:</strong> {alert.actual_position}' if alert.actual_position else ''}
            </p>
            <p style="margin: 4px 0; color: #888; font-size: 0.85em;">
                {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}
            </p>
            {f'<p style="margin: 4px 0; color: #555;">{alert.description}</p>' if alert.description else ''}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_shelf_grid(shelf, alerts: Optional[list[Alert]] = None) -> None:
    """渲染货架网格可视化

    Args:
        shelf: Shelf 实例
        alerts: 关联的告警列表（可选）
    """
    if alerts is None:
        alerts = []

    # 按位置建立告警索引
    alert_map = {}
    for alert in alerts:
        key = (
            alert.expected_position.row,
            alert.expected_position.col,
        )
        alert_map[key] = alert

    # 构建网格数据
    cols = st.columns(shelf.cols)

    for row in range(1, shelf.rows + 1):
        for col in range(1, shelf.cols + 1):
            position = shelf.get_position(row, col)
            cell_alert = alert_map.get((row, col))

            with cols[col - 1]:
                # 确定格子颜色
                if cell_alert:
                    color = get_alert_color(cell_alert.severity)
                    st.markdown(
                        f"""
                        <div style="
                            background: {color};
                            border: 1px solid #ccc;
                            border-radius: 4px;
                            padding: 8px;
                            text-align: center;
                            margin: 2px;
                            min-height: 60px;
                        ">
                            <div style="color: white; font-size: 0.75em;">
                                {position.drug_id or '(空)' if position else '(空)'}
                            </div>
                            <div style="color: white; font-size: 0.65em;">
                                {cell_alert.alert_type.value}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    if position and position.drug_id:
                        # 正常位置
                        st.markdown(
                            """
                            <div style="
                                background: #28a745;
                                border: 1px solid #ccc;
                                border-radius: 4px;
                                padding: 8px;
                                text-align: center;
                                margin: 2px;
                                min-height: 60px;
                            ">
                                <div style="color: white; font-size: 0.75em;">
                                    {}（正常）
                                </div>
                            </div>
                            """.format(position.drug_id),
                            unsafe_allow_html=True,
                        )
                    else:
                        # 空位
                        st.markdown(
                            """
                            <div style="
                                background: #e9ecef;
                                border: 1px dashed #ccc;
                                border-radius: 4px;
                                padding: 8px;
                                text-align: center;
                                margin: 2px;
                                min-height: 60px;
                            ">
                                <div style="color: #adb5bd; font-size: 0.75em;">
                                    (空)
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

    # 显示图例
    st.markdown(
        """
        <div style="margin-top: 16px; font-size: 0.85em;">
            <strong>图例:</strong>
            <span style="background: #28a745; color: white; padding: 2px 8px; border-radius: 4px; margin-left: 8px;">正常</span>
            <span style="background: #dc3545; color: white; padding: 2px 8px; border-radius: 4px; margin-left: 4px;">严重</span>
            <span style="background: #ffc107; color: black; padding: 2px 8px; border-radius: 4px; margin-left: 4px;">警告</span>
            <span style="background: #17a2b8; color: white; padding: 2px 8px; border-radius: 4px; margin-left: 4px;">信息</span>
            <span style="background: #e9ecef; color: #6c757d; padding: 2px 8px; border-radius: 4px; margin-left: 4px;">空位</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def format_timestamp(ts: datetime) -> str:
    """格式化时间戳为可读字符串

    Args:
        ts: datetime 对象

    Returns:
        格式化的时间字符串，如 "2024-01-15 14:30:00"
    """
    if ts is None:
        return "-"
    return ts.strftime("%Y-%m-%d %H:%M:%S")


def get_alert_color(severity: AlertSeverity) -> str:
    """根据告警严重等级获取颜色

    Args:
        severity: AlertSeverity 枚举值

    Returns:
        颜色代码（HEX格式）
    """
    color_map = {
        AlertSeverity.CRITICAL: "#dc3545",  # 红色
        AlertSeverity.WARNING: "#ffc107",   # 黄色
        AlertSeverity.INFO: "#17a2b8",     # 青色
    }
    return color_map.get(severity, "#6c757d")  # 默认灰色


def download_button(data: str, filename: str, label: str = "下载") -> None:
    """创建下载按钮

    Args:
        data: 下载的数据内容（字符串）
        filename: 下载文件名
        label: 按钮标签
    """
    st.download_button(
        label=label,
        data=data,
        file_name=filename,
        mime="text/plain",
    )
