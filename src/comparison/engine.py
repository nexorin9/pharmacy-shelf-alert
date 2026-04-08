"""货架比对引擎 - 核心比对逻辑"""
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..models import (
    Alert,
    AlertType,
    AlertSeverity,
    DetectionResult,
    DrugRepository,
    Position,
    Shelf,
    load_shelf_layout,
)
from ..models.alert import get_severity_from_alert_type


class ShelfComparisonEngine:
    """货架比对引擎

    核心功能：
    1. 加载预期货架布局
    2. 将检测结果与预期布局比对
    3. 生成 MISSING/EXTRA/MISPLACED 三种告警
    """

    def __init__(
        self,
        shelf_layout_dir: str = "data/shelf_layouts",
        drug_data_dir: str = "data/drugs",
        position_tolerance: float = 0.3,
    ):
        """初始化货架比对引擎

        Args:
            shelf_layout_dir: 货架布局文件目录
            drug_data_dir: 药品数据目录
            position_tolerance: 位置容差（相对于单元格大小的比例）
        """
        self.shelf_layout_dir = Path(shelf_layout_dir)
        self.drug_data_dir = Path(drug_data_dir)
        self.position_tolerance = position_tolerance

        # 缓存已加载的货架布局
        self._shelf_cache: dict[str, Shelf] = {}

        # 药品仓库
        self._drug_repository = DrugRepository(str(self.drug_data_dir))
        self._drugs_cache: Optional[list] = None

    def _load_drugs(self) -> list:
        """加载药品数据（带缓存）"""
        if self._drugs_cache is None:
            self._drugs_cache = self._drug_repository.load_all()
        return self._drugs_cache

    def _get_drug_name(self, drug_id: str) -> str:
        """根据药品ID获取药品名称"""
        drugs = self._load_drugs()
        drug = self._drug_repository.find_by_id(drug_id, drugs)
        if drug:
            return drug.name
        return drug_id

    def load_expected_layout(self, shelf_id: str) -> Shelf:
        """加载预期货架布局

        Args:
            shelf_id: 货架ID

        Returns:
            Shelf 实例

        Raises:
            FileNotFoundError: 货架布局文件不存在
        """
        # 检查缓存
        if shelf_id in self._shelf_cache:
            return self._shelf_cache[shelf_id]

        # 查找布局文件
        yaml_path = self.shelf_layout_dir / f"shelf_{shelf_id}.yaml"

        # 如果没找到，尝试直接使用路径
        if not yaml_path.exists():
            # 可能是完整路径传入
            yaml_path = Path(shelf_id)
            if not yaml_path.exists():
                raise FileNotFoundError(f"货架布局文件不存在: {shelf_id}")

        # 加载布局
        shelf = load_shelf_layout(yaml_path)
        self._shelf_cache[shelf_id] = shelf
        return shelf

    def _is_position_match(
        self,
        shelf: Shelf,
        detected_row: int,
        detected_col: int,
        expected_drug_id: str,
        tolerance: float = None,
    ) -> bool:
        """检查检测位置是否与预期药品匹配

        Args:
            shelf: 货架布局
            detected_row: 检测到的行号
            detected_col: 检测到的列号
            expected_drug_id: 预期药品ID
            tolerance: 位置容差，如果为None则使用默认容差

        Returns:
            bool: 是否匹配（精确匹配或在使用容差的邻近位置）
        """
        if tolerance is None:
            tolerance = self.position_tolerance

        # 首先检查检测位置是否精确匹配
        detected_pos = shelf.get_position(detected_row, detected_col)
        if detected_pos and detected_pos.drug_id == expected_drug_id:
            return True

        # 如果检测位置为空或药品不匹配，使用容差进行模糊匹配
        # 这处理检测框偏移导致的坐标误差
        cell_tolerance = max(1, int(tolerance * max(shelf.rows, shelf.cols)))

        for dr in range(-cell_tolerance, cell_tolerance + 1):
            for dc in range(-cell_tolerance, cell_tolerance + 1):
                if dr == 0 and dc == 0:
                    continue  # 已检查过精确位置
                r = detected_row + dr
                c = detected_col + dc
                if 1 <= r <= shelf.rows and 1 <= c <= shelf.cols:
                    pos = shelf.get_position(r, c)
                    if pos and pos.drug_id == expected_drug_id:
                        # 找到匹配，但只有当检测位置本身不包含药品时才接受
                        # 如果检测位置有其他药品，说明确实放错了
                        if detected_pos and detected_pos.drug_id is not None:
                            continue  # 检测位置有药，但不是预期的，算错位
                        return True

        return False

    def _find_drug_on_shelf(self, shelf: Shelf, drug_id: str) -> Optional[tuple[int, int]]:
        """查找药品在货架上的位置

        Args:
            shelf: 货架布局
            drug_id: 药品ID

        Returns:
            (row, col) 或 None
        """
        return shelf.get_drug_position(drug_id)

    def compare(
        self,
        detection_result: DetectionResult,
        shelf_id: str = None,
        shelf: Shelf = None,
    ) -> list[Alert]:
        """比对检测结果与预期货架布局

        Args:
            detection_result: 检测结果
            shelf_id: 货架ID（如果为None，尝试从检测结果推断）
            shelf: 货架布局对象（如果提供，直接使用而不从文件加载）

        Returns:
            list[Alert]: 告警列表
        """
        # 确定货架
        if shelf is None:
            # 确定货架ID
            if shelf_id is None:
                # 尝试从检测结果推断
                # 从检测到的第一个药品获取货架信息
                for box in detection_result.detected_boxes:
                    if box.drug_id:
                        drugs = self._load_drugs()
                        drug = self._drug_repository.find_by_id(box.drug_id, drugs)
                        if drug:
                            try:
                                shelf_id, _, _ = drug.parse_shelf_position()
                                break
                            except ValueError:
                                continue

                if shelf_id is None:
                    return []

            # 加载预期布局
            try:
                shelf = self.load_expected_layout(shelf_id)
            except FileNotFoundError:
                return []

        # 获取货架ID
        if shelf_id is None:
            shelf_id = shelf.id

        # 获取预期药品列表
        expected_drugs = set(shelf.get_all_drugs())

        # 获取检测到的已识别药品
        detected_drugs = set(detection_result.get_identified_drugs())

        alerts: list[Alert] = []
        timestamp = detection_result.timestamp or datetime.now()

        # 1. 检测 MISSING（应有但未检测到）
        missing_drugs = expected_drugs - detected_drugs
        for drug_id in missing_drugs:
            drug_name = self._get_drug_name(drug_id)
            expected_pos = self._find_drug_on_shelf(shelf, drug_id)

            if expected_pos:
                expected_position = Position(
                    shelf_id=shelf_id,
                    row=expected_pos[0],
                    col=expected_pos[1],
                )
            else:
                expected_position = Position(shelf_id=shelf_id, row=0, col=0)

            alert = Alert(
                id=str(uuid.uuid4()),
                drug_id=drug_id,
                drug_name=drug_name,
                expected_position=expected_position,
                actual_position=None,
                alert_type=AlertType.MISSING,
                severity=get_severity_from_alert_type(AlertType.MISSING),
                timestamp=timestamp,
                description=f"药品 {drug_name}（{drug_id}）应在货架 {shelf_id}，但未被检测到",
            )
            alerts.append(alert)

        # 2. 检测 EXTRA（检测到但不应有）
        extra_drugs = detected_drugs - expected_drugs
        for drug_id in extra_drugs:
            drug_name = self._get_drug_name(drug_id)

            # 找到检测到的实际位置
            for box in detection_result.detected_boxes:
                if box.drug_id == drug_id:
                    center_x, center_y = box.get_center()
                    detected_row, detected_col = shelf.from_pixel_coords(center_x, center_y)

                    actual_position = Position(
                        shelf_id=shelf_id,
                        row=detected_row,
                        col=detected_col,
                    )

                    # 找一个空位置作为预期位置参考
                    empty_positions = shelf.get_empty_positions()
                    if empty_positions:
                        expected_row, expected_col = empty_positions[0]
                    else:
                        expected_row, expected_col = detected_row, detected_col

                    expected_position = Position(
                        shelf_id=shelf_id,
                        row=expected_row,
                        col=expected_col,
                    )

                    alert = Alert(
                        id=str(uuid.uuid4()),
                        drug_id=drug_id,
                        drug_name=drug_name,
                        expected_position=expected_position,
                        actual_position=actual_position,
                        alert_type=AlertType.EXTRA,
                        severity=get_severity_from_alert_type(AlertType.EXTRA),
                        timestamp=timestamp,
                        description=f"药品 {drug_name}（{drug_id}）在货架 {shelf_id} 检测到异常",
                    )
                    alerts.append(alert)
                    break

        # 3. 检测 MISPLACED（位置错误）
        # 对于既在预期中又在检测中的药品，检查位置是否正确
        matched_drugs = expected_drugs & detected_drugs

        # 计算位置容差（以格子数为单位）
        cell_tolerance = max(1, int(self.position_tolerance * max(shelf.rows, shelf.cols)))

        for drug_id in matched_drugs:
            # 找到预期位置
            expected_pos = self._find_drug_on_shelf(shelf, drug_id)
            if not expected_pos:
                continue

            # 找到检测到的位置
            detected_pos = None
            for box in detection_result.detected_boxes:
                if box.drug_id == drug_id:
                    center_x, center_y = box.get_center()
                    detected_row, detected_col = shelf.from_pixel_coords(center_x, center_y)
                    detected_pos = (detected_row, detected_col)
                    break

            if not detected_pos:
                continue

            # 计算行列差异
            row_diff = abs(expected_pos[0] - detected_pos[0])
            col_diff = abs(expected_pos[1] - detected_pos[1])
            max_diff = max(row_diff, col_diff)

            # 如果位置差异超过容差，则为错位
            if max_diff > cell_tolerance:
                drug_name = self._get_drug_name(drug_id)

                expected_position = Position(
                    shelf_id=shelf_id,
                    row=expected_pos[0],
                    col=expected_pos[1],
                )
                actual_position = Position(
                    shelf_id=shelf_id,
                    row=detected_pos[0],
                    col=detected_pos[1],
                )

                alert = Alert(
                    id=str(uuid.uuid4()),
                    drug_id=drug_id,
                    drug_name=drug_name,
                    expected_position=expected_position,
                    actual_position=actual_position,
                    alert_type=AlertType.MISPLACED,
                    severity=get_severity_from_alert_type(AlertType.MISPLACED),
                    timestamp=timestamp,
                    description=f"药品 {drug_name}（{drug_id}）应在 {expected_position}，实际在 {actual_position}",
                )
                alerts.append(alert)

        return alerts

    def compare_with_shelf(
        self,
        detection_result: DetectionResult,
        shelf: Shelf,
    ) -> list[Alert]:
        """使用指定的货架布局比对检测结果

        Args:
            detection_result: 检测结果
            shelf: 货架布局

        Returns:
            list[Alert]: 告警列表
        """
        return self.compare(detection_result, shelf=shelf)

    def clear_cache(self) -> None:
        """清除货架布局缓存"""
        self._shelf_cache.clear()
        self._drugs_cache = None
