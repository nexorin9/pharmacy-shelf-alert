"""药品数据模型"""
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Drug:
    """药品数据模型

    属性:
        id: 药品唯一标识
        name: 药品名称
        spec: 药品规格
        shelf_position: 货架位置，格式 "shelf_id:row:col"，如 "A1:2:3"
        barcode: 药品条码
    """
    id: str
    name: str
    spec: str
    shelf_position: str
    barcode: str

    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Drug":
        """从字典创建 Drug 实例"""
        return cls(
            id=data["id"],
            name=data["name"],
            spec=data["spec"],
            shelf_position=data["shelf_position"],
            barcode=data["barcode"],
        )

    def parse_shelf_position(self) -> tuple[str, int, int]:
        """解析货架位置为 (shelf_id, row, col)

        Returns:
            tuple: (shelf_id, row, col)，row和col从1开始
        """
        parts = self.shelf_position.split(":")
        if len(parts) != 3:
            raise ValueError(f"无效的货架位置格式: {self.shelf_position}，期望格式: shelf_id:row:col")
        shelf_id, row_str, col_str = parts
        return shelf_id, int(row_str), int(col_str)
