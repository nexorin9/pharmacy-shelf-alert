"""货架布局数据模型"""
from dataclasses import dataclass, asdict, field
from typing import Optional
import yaml
from pathlib import Path


@dataclass
class ShelfPosition:
    """货架位置模型

    属性:
        row: 行号（从1开始）
        col: 列号（从1开始）
        drug_id: 该位置存放的药品ID，为空则表示空位
    """
    row: int
    col: int
    drug_id: Optional[str] = None

    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ShelfPosition":
        """从字典创建 ShelfPosition 实例"""
        return cls(
            row=int(data["row"]),
            col=int(data["col"]),
            drug_id=data.get("drug_id"),
        )

    def is_empty(self) -> bool:
        """判断位置是否为空"""
        return self.drug_id is None


@dataclass
class Shelf:
    """货架布局数据模型

    属性:
        id: 货架唯一标识
        name: 货架名称
        rows: 行数
        cols: 列数
        cell_width: 单个格子宽度（毫米）
        cell_height: 单个格子高度（毫米）
        positions: 位置映射 {(row, col): ShelfPosition}
    """
    id: str
    name: str
    rows: int
    cols: int
    cell_width: float
    cell_height: float
    positions: dict[tuple[int, int], ShelfPosition] = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转换为字典"""
        result = {
            "id": self.id,
            "name": self.name,
            "rows": self.rows,
            "cols": self.cols,
            "cell_width": self.cell_width,
            "cell_height": self.cell_height,
            "positions": [
                {"row": row, "col": col, "drug_id": pos.drug_id}
                for (row, col), pos in self.positions.items()
            ],
        }
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "Shelf":
        """从字典创建 Shelf 实例"""
        positions = {}
        for pos_data in data.get("positions", []):
            pos = ShelfPosition.from_dict(pos_data)
            positions[(pos.row, pos.col)] = pos
        return cls(
            id=data["id"],
            name=data["name"],
            rows=int(data["rows"]),
            cols=int(data["cols"]),
            cell_width=float(data.get("cell_width", 100.0)),
            cell_height=float(data.get("cell_height", 50.0)),
            positions=positions,
        )

    def get_position(self, row: int, col: int) -> Optional[ShelfPosition]:
        """获取指定位置

        Args:
            row: 行号（从1开始）
            col: 列号（从1开始）

        Returns:
            ShelfPosition 或 None（位置超出范围）
        """
        if 1 <= row <= self.rows and 1 <= col <= self.cols:
            return self.positions.get((row, col))
        return None

    def set_position(self, row: int, col: int, drug_id: Optional[str]) -> None:
        """设置指定位置

        Args:
            row: 行号（从1开始）
            col: 列号（从1开始）
            drug_id: 药品ID，None表示清空位置
        """
        if 1 <= row <= self.rows and 1 <= col <= self.cols:
            self.positions[(row, col)] = ShelfPosition(row=row, col=col, drug_id=drug_id)

    def get_drug_position(self, drug_id: str) -> Optional[tuple[int, int]]:
        """查找药品所在位置

        Args:
            drug_id: 药品ID

        Returns:
            (row, col) 或 None（药品不在货架上）
        """
        for (row, col), pos in self.positions.items():
            if pos.drug_id == drug_id:
                return row, col
        return None

    def get_all_drugs(self) -> list[str]:
        """获取货架上所有药品ID列表"""
        return [pos.drug_id for pos in self.positions.values() if pos.drug_id is not None]

    def get_empty_positions(self) -> list[tuple[int, int]]:
        """获取所有空位置列表"""
        return [(row, col) for (row, col), pos in self.positions.items() if pos.is_empty()]

    def to_pixel_coords(self, row: int, col: int) -> tuple[float, float]:
        """将货架逻辑坐标转换为像素坐标

        Args:
            row: 行号（从1开始）
            col: 列号（从1开始）

        Returns:
            (x, y) 像素坐标，货架左上角为原点
        """
        x = (col - 1) * self.cell_width + self.cell_width / 2
        y = (row - 1) * self.cell_height + self.cell_height / 2
        return x, y

    def from_pixel_coords(self, x: float, y: float) -> tuple[int, int]:
        """将像素坐标转换为货架逻辑坐标

        Args:
            x: 像素X坐标
            y: 像素Y坐标

        Returns:
            (row, col)，从1开始，超出范围则返回边界值
        """
        col = min(max(1, int(x / self.cell_width) + 1), self.cols)
        row = min(max(1, int(y / self.cell_height) + 1), self.rows)
        return row, col


def load_shelf_layout(yaml_path: str | Path) -> Shelf:
    """从YAML文件加载货架布局

    Args:
        yaml_path: YAML文件路径

    Returns:
        Shelf 实例

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 格式错误
    """
    path = Path(yaml_path)
    if not path.exists():
        raise FileNotFoundError(f"货架布局文件不存在: {yaml_path}")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not data:
        raise ValueError(f"货架布局文件为空: {yaml_path}")

    return Shelf.from_dict(data)


def save_shelf_layout(shelf: Shelf, yaml_path: str | Path) -> None:
    """保存货架布局到YAML文件

    Args:
        shelf: Shelf 实例
        yaml_path: 保存路径
    """
    path = Path(yaml_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(shelf.to_dict(), f, allow_unicode=True, sort_keys=False)
