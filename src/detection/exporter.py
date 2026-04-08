"""检测结果导出模块 - 支持 JSON、CSV、PDF 格式导出"""
import csv
import json
from pathlib import Path
from typing import List, Optional, Union
from datetime import datetime

from ..models import DetectionResult, Alert, AlertType, AlertSeverity
from ..models.shelf import Shelf


def export_to_json(
    detection_results: List[DetectionResult],
    alerts: Optional[List[Alert]],
    output_path: Union[str, Path],
    include_detection_details: bool = True,
) -> None:
    """导出检测结果到 JSON 文件

    Args:
        detection_results: 检测结果列表
        alerts: 告警列表
        output_path: 输出文件路径
        include_detection_details: 是否包含检测详细信息（检测框坐标等）
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "export_time": datetime.now().isoformat(),
        "total_detections": len(detection_results),
        "total_alerts": len(alerts) if alerts else 0,
        "detections": [],
        "alerts": [],
    }

    # 导出检测结果
    for result in detection_results:
        if include_detection_details:
            detection_data = result.to_dict()
        else:
            detection_data = {
                "image_path": result.image_path,
                "timestamp": result.timestamp.isoformat(),
                "detected_drug_count": len(result.get_identified_drugs()),
            }
        data["detections"].append(detection_data)

    # 导出告警
    if alerts:
        for alert in alerts:
            data["alerts"].append(alert.to_dict())

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def export_to_csv(
    detection_results: List[DetectionResult],
    alerts: Optional[List[Alert]],
    output_path: Union[str, Path],
) -> None:
    """导出检测结果到 CSV 文件

    Args:
        detection_results: 检测结果列表
        alerts: 告警列表
        output_path: 输出文件路径
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # CSV 列定义
    fieldnames = [
        "image_path",
        "timestamp",
        "drug_id",
        "confidence",
        "box_x",
        "box_y",
        "box_w",
        "box_h",
        "alert_id",
        "alert_type",
        "severity",
        "drug_name",
        "expected_position",
        "actual_position",
        "description",
    ]

    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        # 建立检测结果到告警的映射
        alert_map = {}
        if alerts:
            for alert in alerts:
                alert_map[alert.drug_id] = alert

        # 遍历每个检测结果
        for result in detection_results:
            timestamp = result.timestamp.isoformat()

            # 如果没有检测到药品，写入一行空记录
            if not result.detected_boxes:
                writer.writerow({
                    "image_path": result.image_path,
                    "timestamp": timestamp,
                    "drug_id": "",
                    "confidence": "",
                    "box_x": "",
                    "box_y": "",
                    "box_w": "",
                    "box_h": "",
                })
                continue

            # 每个检测框一行
            for box in result.detected_boxes:
                row = {
                    "image_path": result.image_path,
                    "timestamp": timestamp,
                    "drug_id": box.drug_id or "",
                    "confidence": f"{box.confidence:.4f}",
                    "box_x": f"{box.x:.2f}",
                    "box_y": f"{box.y:.2f}",
                    "box_w": f"{box.w:.2f}",
                    "box_h": f"{box.h:.2f}",
                }

                # 关联告警信息
                if box.drug_id and alerts:
                    for alert in alerts:
                        if alert.drug_id == box.drug_id:
                            row.update({
                                "alert_id": alert.id,
                                "alert_type": alert.alert_type.value,
                                "severity": alert.severity.value,
                                "drug_name": alert.drug_name,
                                "expected_position": str(alert.expected_position),
                                "actual_position": str(alert.actual_position) if alert.actual_position else "",
                                "description": alert.description or "",
                            })
                            break

                writer.writerow(row)


def export_to_pdf(
    detection_results: List[DetectionResult],
    alerts: Optional[List[Alert]],
    output_path: Union[str, Path],
    title: str = "药房货架检测报告",
    include_summary: bool = True,
) -> None:
    """导出检测结果到 PDF 文件（不使用图片）

    Args:
        detection_results: 检测结果列表
        alerts: 告警列表
        output_path: 输出文件路径
        title: 报告标题
        include_summary: 是否包含统计摘要
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.enums import TA_LEFT, TA_CENTER
    except ImportError:
        raise ImportError("reportlab 未安装，请运行: pip install reportlab")

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ChineseTitle",
        parent=styles["Heading1"],
        fontName="Helvetica",
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20,
    ))
    styles.add(ParagraphStyle(
        name="ChineseBody",
        fontName="Helvetica",
        fontSize=10,
        leading=14,
    ))

    story = []

    # 标题
    story.append(Paragraph(title, styles["ChineseTitle"]))
    story.append(Spacer(1, 10 * mm))

    # 导出时间
    export_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    story.append(Paragraph(f"导出时间: {export_time}", styles["ChineseBody"]))
    story.append(Spacer(1, 5 * mm))

    # 统计摘要
    if include_summary:
        total_detections = len(detection_results)
        total_drugs = sum(len(r.detected_boxes) for r in detection_results)
        total_identified = sum(len(r.get_identified_drugs()) for r in detection_results)

        missing_count = 0
        extra_count = 0
        misplaced_count = 0
        if alerts:
            for alert in alerts:
                if alert.alert_type == AlertType.MISSING:
                    missing_count += 1
                elif alert.alert_type == AlertType.EXTRA:
                    extra_count += 1
                elif alert.alert_type == AlertType.MISPLACED:
                    misplaced_count += 1

        summary_data = [
            ["统计项", "数值"],
            ["检测次数", str(total_detections)],
            ["检测到药盒总数", str(total_drugs)],
            ["成功识别药品数", str(total_identified)],
            ["告警总数", str(len(alerts)) if alerts else "0"],
            ["  - 缺失告警", str(missing_count)],
            ["  - 多余告警", str(extra_count)],
            ["  - 错位告警", str(misplaced_count)],
        ]

        summary_table = Table(summary_data, colWidths=[80 * mm, 50 * mm])
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 10 * mm))

    # 告警详情
    if alerts and len(alerts) > 0:
        story.append(Paragraph("告警详情", styles["Heading2"]))
        story.append(Spacer(1, 5 * mm))

        alert_data = [["告警ID", "药品", "类型", "严重等级", "描述"]]
        for alert in alerts[:50]:  # 限制最多50条
            alert_data.append([
                alert.id[:8],
                f"{alert.drug_name}({alert.drug_id})",
                alert.alert_type.value,
                alert.severity.value,
                alert.get_message()[:30],
            ])

        if len(alerts) > 50:
            alert_data.append(["...", "...", "...", "...", "..."])

        alert_table = Table(alert_data, colWidths=[25 * mm, 35 * mm, 20 * mm, 20 * mm, 50 * mm])
        alert_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgreen),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(alert_table)

    doc.build(story)


def export_to_pdf_with_image(
    detection_result: DetectionResult,
    alerts: Optional[List[Alert]],
    output_path: Union[str, Path],
    image_path: Optional[str] = None,
    shelf: Optional[Shelf] = None,
    title: str = "药房货架检测报告（附图像）",
) -> None:
    """导出带图像标注的 PDF 报告

    Args:
        detection_result: 检测结果
        alerts: 告警列表
        output_path: 输出文件路径
        image_path: 原始图像路径（用于标注）
        shelf: 货架布局（用于确定标注颜色）
        title: 报告标题
    """
    try:
        import cv2
        import numpy as np
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
        from reportlab.lib.enums import TA_LEFT, TA_CENTER
    except ImportError as e:
        raise ImportError(f"缺少依赖库: {e}，请运行: pip install reportlab opencv-python")

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # 颜色定义
    COLOR_MAP = {
        "MISSING": (0, 0, 255),      # 红色 - 缺失
        "EXTRA": (0, 165, 255),      # 橙色 - 多余
        "MISPLACED": (0, 255, 255),  # 黄色 - 错位
        "NORMAL": (0, 255, 0),       # 绿色 - 正常
    }

    annotated_image_path = path.parent / f"{path.stem}_annotated.jpg"

    # 如果提供了原始图像，进行标注
    if image_path and Path(image_path).exists():
        img = cv2.imread(str(image_path))
        if img is not None:
            # 创建告警位置映射
            alert_positions = {}
            if alerts:
                for alert in alerts:
                    if alert.actual_position and shelf:
                        px, py = shelf.to_pixel_coords(
                            alert.actual_position.row,
                            alert.actual_position.col
                        )
                        alert_positions[(alert.actual_position.row, alert.actual_position.col)] = alert

            # 绘制检测框
            for box in detection_result.detected_boxes:
                x, y = int(box.x), int(box.y)
                w, h = int(box.w), int(box.h)

                # 根据告警类型选择颜色
                color = COLOR_MAP["NORMAL"]
                label = box.drug_id or "Unknown"

                # 检查是否有告警
                if alerts:
                    for alert in alerts:
                        if alert.drug_id == box.drug_id:
                            color = COLOR_MAP.get(alert.alert_type.value, COLOR_MAP["NORMAL"])
                            label = f"{box.drug_id}: {alert.alert_type.value}"
                            break

                # 绘制边界框
                cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)
                # 添加标签
                cv2.putText(img, label, (x, y - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

            # 保存标注后的图像
            cv2.imwrite(str(annotated_image_path), img)

    # 创建 PDF
    page_size = landscape(A4) if image_path else A4

    doc = SimpleDocTemplate(
        str(path),
        pagesize=page_size,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ChineseTitle",
        parent=styles["Heading1"],
        fontName="Helvetica",
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=15,
    ))

    story = []

    # 标题
    story.append(Paragraph(title, styles["ChineseTitle"]))

    # 基本信息
    info_text = f"""
    图片路径: {detection_result.image_path}<br/>
    检测时间: {detection_result.timestamp.strftime("%Y-%m-%d %H:%M:%S")}<br/>
    检测到药盒: {len(detection_result.detected_boxes)} 个
    """
    story.append(Paragraph(info_text, styles["Normal"]))
    story.append(Spacer(1, 10 * mm))

    # 插入标注图像
    if annotated_image_path.exists():
        img = RLImage(str(annotated_image_path), width=150 * mm, height=100 * mm)
        story.append(img)
        story.append(Spacer(1, 10 * mm))

    # 告警列表
    if alerts:
        alert_data = [["序号", "药品ID", "药品名称", "告警类型", "严重等级", "告警描述"]]
        for i, alert in enumerate(alerts, 1):
            alert_data.append([
                str(i),
                alert.drug_id,
                alert.drug_name,
                alert.alert_type.value,
                alert.severity.value,
                alert.get_message()[:50],
            ])

        alert_table = Table(alert_data, colWidths=[15 * mm, 25 * mm, 35 * mm, 25 * mm, 25 * mm, 80 * mm])
        alert_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(alert_table)

    doc.build(story)
