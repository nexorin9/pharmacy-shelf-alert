"""API数据模型 - Pydantic请求/响应模型"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# ============ 请求模型 ============

class DetectRequest(BaseModel):
    """单图检测请求"""
    image_path: Optional[str] = Field(None, description="图片路径（与 image_base64 二选一）")
    shelf_id: Optional[str] = Field(None, description="货架ID，不传则自动推断")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="检测置信度阈值")
    save_alerts: bool = Field(True, description="是否保存告警")


class BatchDetectRequest(BaseModel):
    """批量检测请求"""
    image_dir: str = Field(..., description="图片目录路径")
    shelf_id: Optional[str] = Field(None, description="货架ID")
    skip_processed: bool = Field(True, description="是否跳过已处理图片")


# ============ 响应模型 ============

class DetectedBoxResponse(BaseModel):
    """检测框响应"""
    drug_id: Optional[str]
    x: float
    y: float
    w: float
    h: float
    confidence: float


class PositionResponse(BaseModel):
    """位置响应"""
    shelf_id: str
    row: int
    col: int


class AlertResponse(BaseModel):
    """告警响应"""
    id: str
    drug_id: str
    drug_name: str
    expected_position: Optional[PositionResponse]
    actual_position: Optional[PositionResponse]
    alert_type: str
    severity: str
    timestamp: str
    description: Optional[str]

    class Config:
        from_attributes = True


class DetectResponse(BaseModel):
    """单图检测响应"""
    success: bool
    image_path: str
    alert_count: int
    alerts: List[AlertResponse]
    message: str


class BatchDetectResponse(BaseModel):
    """批量检测响应"""
    success: bool
    total_images: int
    processed_images: int
    total_alerts: int
    alerts: List[AlertResponse]
    message: str


class AlertListResponse(BaseModel):
    """告警列表响应"""
    success: bool
    total: int
    alerts: List[AlertResponse]


class StatsResponse(BaseModel):
    """统计信息响应"""
    success: bool
    total: int
    missing_count: int
    extra_count: int
    misplaced_count: int
    critical_count: int
    warning_count: int
    info_count: int
    by_shelf: dict
    by_drug: dict
    start_date: Optional[str]
    end_date: Optional[str]


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    timestamp: str
