"""API路由 - FastAPI接口定义"""
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.api.models import (
    DetectRequest,
    BatchDetectRequest,
    DetectResponse,
    BatchDetectResponse,
    AlertResponse,
    AlertListResponse,
    StatsResponse,
    HealthResponse,
    PositionResponse,
)
from src.models import Alert, AlertType, AlertSeverity, Position
from src.comparison import AlertStore
from src.detection import DetectionPipeline

# 创建 FastAPI 应用
app = FastAPI(
    title="Pharmacy Shelf Alert API",
    description="药房错位视觉预警系统 - HTTP API 接口",
    version="1.0.0",
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局组件实例（懒加载）
_alert_store: Optional[AlertStore] = None
_pipeline: Optional[DetectionPipeline] = None


def get_alert_store() -> AlertStore:
    """获取 AlertStore 实例"""
    global _alert_store
    if _alert_store is None:
        db_path = os.environ.get("ALERT_DB_PATH", "data/alerts.db")
        _alert_store = AlertStore(db_path)
    return _alert_store


def get_pipeline() -> DetectionPipeline:
    """获取 DetectionPipeline 实例"""
    global _pipeline
    if _pipeline is None:
        model_path = os.environ.get("MODEL_PATH", None)
        drug_dir = os.environ.get("DRUG_DATA_DIR", "data/drugs")
        shelf_dir = os.environ.get("SHELF_LAYOUT_DIR", "data/shelf_layouts")
        db_path = os.environ.get("ALERT_DB_PATH", "data/alerts.db")
        confidence = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.25"))
        tolerance = float(os.environ.get("POSITION_TOLERANCE", "0.3"))

        _pipeline = DetectionPipeline(
            model_path=model_path,
            drug_data_dir=drug_dir,
            shelf_layout_dir=shelf_dir,
            alert_db_path=db_path,
            confidence_threshold=confidence,
            position_tolerance=tolerance,
        )
    return _pipeline


def _alert_to_response(alert: Alert) -> AlertResponse:
    """将 Alert 转换为响应模型"""
    expected_pos = None
    if alert.expected_position:
        expected_pos = PositionResponse(
            shelf_id=alert.expected_position.shelf_id,
            row=alert.expected_position.row,
            col=alert.expected_position.col,
        )

    actual_pos = None
    if alert.actual_position:
        actual_pos = PositionResponse(
            shelf_id=alert.actual_position.shelf_id,
            row=alert.actual_position.row,
            col=alert.actual_position.col,
        )

    return AlertResponse(
        id=alert.id,
        drug_id=alert.drug_id,
        drug_name=alert.drug_name,
        expected_position=expected_pos,
        actual_position=actual_pos,
        alert_type=alert.alert_type.value,
        severity=alert.severity.value,
        timestamp=alert.timestamp.isoformat(),
        description=alert.description,
    )


# ============ 健康检查 ============

@app.get("/health", response_model=HealthResponse, tags=["系统"])
async def health_check():
    """健康检查接口"""
    return HealthResponse(
        status="ok",
        version="1.0.0",
        timestamp=datetime.now().isoformat(),
    )


# ============ 检测接口 ============

@app.post("/detect", response_model=DetectResponse, tags=["检测"])
async def detect_image(request: DetectRequest):
    """单图检测接口

    Args:
        request: 检测请求参数

    Returns:
        检测结果和告警列表
    """
    if not request.image_path:
        raise HTTPException(status_code=400, detail="image_path 或 image_base64 至少需要提供一个")

    image_path = request.image_path
    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail=f"图片文件不存在: {image_path}")

    try:
        pipeline = get_pipeline()

        # 临时覆盖置信度阈值
        original_confidence = pipeline.confidence_threshold
        if request.confidence is not None:
            pipeline.confidence_threshold = request.confidence

        # 执行检测
        alerts = pipeline.run_single_image(
            image_path=image_path,
            shelf_id=request.shelf_id,
            save_alerts=request.save_alerts,
        )

        # 恢复置信度阈值
        pipeline.confidence_threshold = original_confidence

        return DetectResponse(
            success=True,
            image_path=image_path,
            alert_count=len(alerts),
            alerts=[_alert_to_response(a) for a in alerts],
            message=f"检测完成，发现 {len(alerts)} 条告警",
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检测失败: {str(e)}")


@app.post("/detect/batch", response_model=BatchDetectResponse, tags=["检测"])
async def detect_batch(request: BatchDetectRequest):
    """批量检测接口

    Args:
        request: 批量检测请求参数

    Returns:
        批量检测结果和告警列表
    """
    if not os.path.exists(request.image_dir):
        raise HTTPException(status_code=404, detail=f"图片目录不存在: {request.image_dir}")

    try:
        pipeline = get_pipeline()

        # 执行批量检测
        all_alerts = pipeline.run_batch(
            image_dir=request.image_dir,
            shelf_id=request.shelf_id,
            save_alerts=True,
            skip_processed=request.skip_processed,
        )

        # 统计处理图片数
        from src.detection import ImageCapture
        capture = ImageCapture()
        images = capture.from_directory(request.image_dir)
        total = len(images)

        # 实际处理数
        processed = sum(1 for img in images if not (request.skip_processed and pipeline.is_processed(img.path)))

        return BatchDetectResponse(
            success=True,
            total_images=total,
            processed_images=processed,
            total_alerts=len(all_alerts),
            alerts=[_alert_to_response(a) for a in all_alerts],
            message=f"批量检测完成，处理 {processed}/{total} 张图片，发现 {len(all_alerts)} 条告警",
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批量检测失败: {str(e)}")


# ============ 告警查询接口 ============

@app.get("/alerts", response_model=AlertListResponse, tags=["告警"])
async def get_alerts(
    start_date: Optional[str] = Query(None, description="开始日期 (ISO格式)"),
    end_date: Optional[str] = Query(None, description="结束日期 (ISO格式)"),
    shelf_id: Optional[str] = Query(None, description="货架ID"),
    drug_id: Optional[str] = Query(None, description="药品ID"),
    alert_type: Optional[str] = Query(None, description="告警类型: MISSING/EXTRA/MISPLACED"),
    severity: Optional[str] = Query(None, description="严重等级: INFO/WARNING/CRITICAL"),
    limit: int = Query(100, ge=1, le=1000, description="返回结果数量限制"),
):
    """查询告警列表

    Args:
        start_date: 开始日期
        end_date: 结束日期
        shelf_id: 货架ID
        drug_id: 药品ID
        alert_type: 告警类型
        severity: 严重等级
        limit: 返回数量限制

    Returns:
        告警列表
    """
    try:
        store = get_alert_store()

        # 解析日期
        start_dt = None
        end_dt = None
        if start_date:
            start_dt = datetime.fromisoformat(start_date)
        if end_date:
            end_dt = datetime.fromisoformat(end_date)

        # 按日期范围查询
        if start_dt or end_dt:
            alerts = store.get_alerts_by_date(start_dt, end_dt)
        elif shelf_id:
            alerts = store.get_alerts_by_shelf(shelf_id)
        elif drug_id:
            alerts = store.get_alerts_by_drug(drug_id)
        elif alert_type:
            alerts = store.get_alerts_by_type(AlertType(alert_type))
        elif severity:
            alerts = store.get_alerts_by_severity(AlertSeverity(severity))
        else:
            alerts = store.get_all_alerts(limit=limit)

        return AlertListResponse(
            success=True,
            total=len(alerts),
            alerts=[_alert_to_response(a) for a in alerts[:limit]],
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.get("/alerts/{alert_id}", response_model=AlertResponse, tags=["告警"])
async def get_alert(alert_id: str):
    """获取单个告警详情

    Args:
        alert_id: 告警ID

    Returns:
        告警详情
    """
    try:
        store = get_alert_store()
        alerts = store.get_alerts_by_date()

        for alert in alerts:
            if alert.id == alert_id:
                return _alert_to_response(alert)

        raise HTTPException(status_code=404, detail=f"告警不存在: {alert_id}")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


# ============ 统计接口 ============

@app.get("/stats", response_model=StatsResponse, tags=["统计"])
async def get_stats(
    start_date: Optional[str] = Query(None, description="开始日期 (ISO格式)"),
    end_date: Optional[str] = Query(None, description="结束日期 (ISO格式)"),
):
    """获取告警统计信息

    Args:
        start_date: 开始日期
        end_date: 结束日期

    Returns:
        统计信息
    """
    try:
        store = get_alert_store()

        # 解析日期
        start_dt = None
        end_dt = None
        if start_date:
            start_dt = datetime.fromisoformat(start_date)
        if end_date:
            end_dt = datetime.fromisoformat(end_date)

        stats = store.get_alert_stats(start_dt, end_dt)

        return StatsResponse(
            success=True,
            total=stats.get("total_count", 0),
            missing_count=stats.get("missing_count", 0),
            extra_count=stats.get("extra_count", 0),
            misplaced_count=stats.get("misplaced_count", 0),
            critical_count=stats.get("critical_count", 0),
            warning_count=stats.get("warning_count", 0),
            info_count=stats.get("info_count", 0),
            by_shelf=stats.get("by_shelf", {}),
            by_drug=stats.get("by_drug", {}),
            start_date=start_date,
            end_date=end_date,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"统计失败: {str(e)}")


# ============ 货架状态接口 ============

@app.get("/shelves", tags=["货架"])
async def list_shelves():
    """获取所有货架布局列表

    Returns:
        货架列表
    """
    try:
        from src.models import load_shelf_layout
        from src.cli.config import get_config_manager

        config = get_config_manager()
        layout_dir = config.get("shelf_layout_dir", "data/shelf_layouts")

        layout_path = Path(layout_dir)
        if not layout_path.exists():
            return {"success": True, "shelves": []}

        shelves = []
        for yaml_file in layout_path.glob("*.yaml"):
            shelf_id = yaml_file.stem  # 文件名作为 shelf_id
            shelves.append({
                "shelf_id": shelf_id,
                "file": str(yaml_file),
            })

        return {"success": True, "shelves": shelves}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取货架列表失败: {str(e)}")


@app.get("/shelves/{shelf_id}", tags=["货架"])
async def get_shelf(shelf_id: str):
    """获取货架详情

    Args:
        shelf_id: 货架ID

    Returns:
        货架布局详情
    """
    try:
        from src.models import load_shelf_layout

        shelf = load_shelf_layout(shelf_id)

        return {
            "success": True,
            "shelf": {
                "id": shelf.id,
                "name": shelf.name,
                "rows": shelf.rows,
                "cols": shelf.cols,
                "cell_width": shelf.cell_width,
                "cell_height": shelf.cell_height,
                "positions": {
                    f"{r},{c}": pos.drug_id
                    for (r, c), pos in shelf.positions.items()
                    if pos and pos.drug_id
                },
            },
        }

    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"货架不存在: {shelf_id}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取货架失败: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
