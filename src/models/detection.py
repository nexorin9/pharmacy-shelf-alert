"""检测结果数据模型"""
from dataclasses import dataclass, asdict
from typing import Optional
from datetime import datetime
from .shelf import Shelf


@dataclass
class DetectedBox:
    """检测到的药盒边界框

    属性:
        drug_id: 药品ID（识别失败时为 None）
        x: 左上角X坐标
        y: 左上角Y坐标
        w: 宽度
        h: 高度
        confidence: 置信度（0-1）
    """
    drug_id: Optional[str]
    x: float
    y: float
    w: float
    h: float
    confidence: float

    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "DetectedBox":
        """从字典创建 DetectedBox 实例"""
        return cls(
            drug_id=data.get("drug_id"),
            x=float(data["x"]),
            y=float(data["y"]),
            w=float(data["w"]),
            h=float(data["h"]),
            confidence=float(data["confidence"]),
        )

    def get_center(self) -> tuple[float, float]:
        """获取边界框中心点坐标

        Returns:
            (center_x, center_y)
        """
        return self.x + self.w / 2, self.y + self.h / 2


@dataclass
class DetectionResult:
    """检测结果模型

    属性:
        image_path: 图片路径
        timestamp: 检测时间
        detected_boxes: 检测到的药盒列表
    """
    image_path: str
    timestamp: datetime
    detected_boxes: list[DetectedBox]

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "image_path": self.image_path,
            "timestamp": self.timestamp.isoformat(),
            "detected_boxes": [box.to_dict() for box in self.detected_boxes],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DetectionResult":
        """从字典创建 DetectionResult 实例"""
        timestamp = data["timestamp"]
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)

        return cls(
            image_path=data["image_path"],
            timestamp=timestamp,
            detected_boxes=[
                DetectedBox.from_dict(box) for box in data.get("detected_boxes", [])
            ],
        )

    def get_drug_ids(self) -> list[Optional[str]]:
        """获取所有检测到的药品ID列表（含None）"""
        return [box.drug_id for box in self.detected_boxes]

    def get_identified_drugs(self) -> list[str]:
        """获取已识别的药品ID列表（排除None）"""
        return [box.drug_id for box in self.detected_boxes if box.drug_id is not None]

    def match_to_shelf(self, shelf: Shelf, tolerance: float = 0.3) -> dict:
        """将检测结果与货架布局进行匹配

        Args:
            shelf: 货架布局
            tolerance: 位置容差（相对于单元格大小的比例）

        Returns:
            dict: {
                "matched": List[tuple[DetectedBox, tuple[int, int]]],  # 匹配成功的
                "unmatched": List[DetectedBox],  # 未匹配的
                "shelf_expected": List[str],  # 货架上应有的药品ID
                "detected_identified": List[str],  # 检测到的已识别药品ID
            }
        """
        matched = []
        unmatched = []

        # 获取货架上应有的药品
        shelf_expected = set(shelf.get_all_drugs())

        # 获取已识别的药品ID
        detected_identified = set(self.get_identified_drugs())

        # 为每个检测到的药盒找匹配位置
        detected_with_position = []

        for box in self.detected_boxes:
            if box.drug_id is None:
                unmatched.append(box)
                continue

            # 获取检测框中心点
            center_x, center_y = box.get_center()

            # 转换为货架逻辑坐标
            row, col = shelf.from_pixel_coords(center_x, center_y)

            # 检查是否在容差范围内
            expected_pos = shelf.get_position(row, col)
            if expected_pos and expected_pos.drug_id == box.drug_id:
                matched.append((box, (row, col)))
            else:
                # 检查是否有更近的匹配位置
                found_match = False
                for r in range(1, shelf.rows + 1):
                    for c in range(1, shelf.cols + 1):
                        pos = shelf.get_position(r, c)
                        if pos and pos.drug_id == box.drug_id:
                            # 计算到期望位置的距离
                            exp_x, exp_y = shelf.to_pixel_coords(r, c)
                            box_x, box_y = box.get_center()

                            # 距离容差
                            dist_tolerance = max(shelf.cell_width, shelf.cell_height) * tolerance

                            # 欧氏距离
                            import math
                            distance = math.sqrt((box_x - exp_x) ** 2 + (box_y - exp_y) ** 2)

                            if distance <= dist_tolerance:
                                matched.append((box, (r, c)))
                                found_match = True
                                break
                    if found_match:
                        break

                if not found_match:
                    unmatched.append(box)

        return {
            "matched": matched,
            "unmatched": unmatched,
            "shelf_expected": list(shelf_expected),
            "detected_identified": list(detected_identified),
        }
