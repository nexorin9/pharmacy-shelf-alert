"""异常告警数据模型"""
from dataclasses import dataclass, asdict, field
from enum import Enum
from typing import Optional, Tuple
from datetime import datetime
import json
from pathlib import Path


class AlertType(Enum):
    """告警类型枚举"""
    MISSING = "MISSING"       # 缺失：货架上应该有但未检测到
    EXTRA = "EXTRA"           # 多余：检测到但货架上不应有
    MISPLACED = "MISPLACED"   # 错位：药品在错误的位置


class AlertSeverity(Enum):
    """告警严重等级枚举"""
    INFO = "INFO"             # 信息级：轻微异常，需关注
    WARNING = "WARNING"        # 警告级：明显异常，需处理
    CRITICAL = "CRITICAL"     # 严重级：重大异常，需立即处理


@dataclass
class Position:
    """位置信息

    属性:
        shelf_id: 货架ID
        row: 行号（1-indexed）
        col: 列号（1-indexed）
    """
    shelf_id: str
    row: int
    col: int

    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Position":
        """从字典创建 Position 实例"""
        return cls(
            shelf_id=data["shelf_id"],
            row=int(data["row"]),
            col=int(data["col"]),
        )

    def to_tuple(self) -> Tuple[str, int, int]:
        """转换为元组"""
        return (self.shelf_id, self.row, self.col)

    def __str__(self) -> str:
        """字符串表示"""
        return f"{self.shelf_id} 第{self.row}行 第{self.col}列"


@dataclass
class Alert:
    """告警数据模型

    属性:
        id: 告警唯一标识符
        drug_id: 药品ID
        drug_name: 药品名称
        expected_position: 药品预期位置
        actual_position: 药品实际位置（仅 MISPLACED 类型有效）
        alert_type: 告警类型
        severity: 告警严重等级
        timestamp: 告警发生时间
        description: 告警描述（可选）
    """
    id: str
    drug_id: str
    drug_name: str
    expected_position: Position
    actual_position: Optional[Position]
    alert_type: AlertType
    severity: AlertSeverity
    timestamp: datetime
    description: Optional[str] = None

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "drug_id": self.drug_id,
            "drug_name": self.drug_name,
            "expected_position": self.expected_position.to_dict(),
            "actual_position": self.actual_position.to_dict() if self.actual_position else None,
            "alert_type": self.alert_type.value,
            "severity": self.severity.value,
            "timestamp": self.timestamp.isoformat(),
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Alert":
        """从字典创建 Alert 实例"""
        timestamp = data["timestamp"]
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)

        expected_pos = Position.from_dict(data["expected_position"])
        actual_pos = None
        if data.get("actual_position"):
            actual_pos = Position.from_dict(data["actual_position"])

        return cls(
            id=data["id"],
            drug_id=data["drug_id"],
            drug_name=data["drug_name"],
            expected_position=expected_pos,
            actual_position=actual_pos,
            alert_type=AlertType(data["alert_type"]),
            severity=AlertSeverity(data["severity"]),
            timestamp=timestamp,
            description=data.get("description"),
        )

    def get_message(self) -> str:
        """获取告警消息文本"""
        if self.alert_type == AlertType.MISSING:
            return f"【缺失告警】{self.drug_name}（{self.drug_id}）在 {self.expected_position} 未被检测到"
        elif self.alert_type == AlertType.EXTRA:
            return f"【多余告警】{self.drug_name}（{self.drug_id}）在 {self.expected_position} 检测到异常药品"
        elif self.alert_type == AlertType.MISPLACED:
            return f"【错位告警】{self.drug_name}（{self.drug_id}）应在 {self.expected_position}，实际在 {self.actual_position}"
        return f"【未知告警】{self.drug_name}（{self.drug_id}）"

    def to_json_string(self) -> str:
        """序列化为 JSON 字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_json_string(cls, json_str: str) -> "Alert":
        """从 JSON 字符串反序列化"""
        return cls.from_dict(json.loads(json_str))


def save_alerts_to_json(alerts: list[Alert], file_path: str | Path) -> None:
    """保存告警列表到 JSON 文件

    Args:
        alerts: 告警列表
        file_path: 文件路径
    """
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    data = [alert.to_dict() for alert in alerts]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_alerts_from_json(file_path: str | Path) -> list[Alert]:
    """从 JSON 文件加载告警列表

    Args:
        file_path: 文件路径

    Returns:
        告警列表
    """
    path = Path(file_path)
    if not path.exists():
        return []

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return [Alert.from_dict(item) for item in data]


def get_severity_from_alert_type(alert_type: AlertType) -> AlertSeverity:
    """根据告警类型推断严重等级

    Args:
        alert_type: 告警类型

    Returns:
        告警严重等级
    """
    if alert_type == AlertType.MISSING:
        return AlertSeverity.CRITICAL  # 药品缺失属于严重问题
    elif alert_type == AlertType.EXTRA:
        return AlertSeverity.WARNING   # 多余药品属于警告
    elif alert_type == AlertType.MISPLACED:
        return AlertSeverity.WARNING   # 错位属于警告
    return AlertSeverity.INFO
