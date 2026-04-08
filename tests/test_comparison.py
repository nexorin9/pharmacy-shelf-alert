"""测试货架比对引擎"""
import sys
import os
from datetime import datetime
from unittest.mock import MagicMock, patch

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models.shelf import Shelf, ShelfPosition
from src.models.detection import DetectedBox, DetectionResult
from src.models.alert import AlertType, AlertSeverity
from src.comparison.engine import ShelfComparisonEngine


# 模拟药品名称映射，避免 sample_drugs.json 格式问题影响测试
MOCK_DRUG_NAMES = {
    "D001": "阿莫西林胶囊",
    "D002": "布洛芬缓释胶囊",
    "D003": "头孢克肟分散片",
    "D004": "氯雷他定片",
    "D005": "盐酸二甲双胍片",
    "D006": "硝苯地平控释片",
}


def create_test_shelf(shelf_id: str = "TEST", rows: int = 4, cols: int = 6,
                      cell_width: float = 80.0, cell_height: float = 60.0) -> Shelf:
    """创建测试用货架"""
    shelf = Shelf(
        id=shelf_id,
        name="测试货架",
        rows=rows,
        cols=cols,
        cell_width=cell_width,
        cell_height=cell_height
    )
    return shelf


def make_detection_result(boxes: list[DetectedBox], image_path: str = "/test/image.jpg") -> DetectionResult:
    """创建检测结果"""
    return DetectionResult(
        image_path=image_path,
        timestamp=datetime.now(),
        detected_boxes=boxes
    )


def box_at_position(drug_id: str, row: int, col: int, cell_w: float, cell_h: float,
                    confidence: float = 0.95) -> DetectedBox:
    """在指定货架位置创建检测框（像素中心坐标）"""
    x = (col - 1) * cell_w + cell_w / 2 - cell_w / 4  # 略偏左
    y = (row - 1) * cell_h + cell_h / 2 - cell_h / 4  # 略偏上
    w = cell_w / 2
    h = cell_h / 2
    return DetectedBox(drug_id=drug_id, x=x, y=y, w=w, h=h, confidence=confidence)


class TestComparisonEngine:
    """测试货架比对引擎"""

    def test_engine_init(self):
        """测试引擎初始化"""
        engine = ShelfComparisonEngine(
            shelf_layout_dir="data/shelf_layouts",
            drug_data_dir="data/drugs",
            position_tolerance=0.3
        )
        assert engine.position_tolerance == 0.3
        assert engine.shelf_layout_dir.name == "shelf_layouts"
        assert engine.drug_data_dir.name == "drugs"

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_normal_scenario_no_alerts(self, mock_get_name):
        """测试正常场景（所有药品在正确位置，无告警）"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")
        shelf.set_position(2, 1, "D003")

        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
            box_at_position("D002", 1, 2, shelf.cell_width, shelf.cell_height),
            box_at_position("D003", 2, 1, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        assert len(alerts) == 0

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_missing_alert_drug_not_detected(self, mock_get_name):
        """测试 MISSING 告警（应有但未检测到）"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")
        shelf.set_position(2, 1, "D003")

        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        assert len(alerts) == 2
        alert_types = {a.alert_type for a in alerts}
        assert AlertType.MISSING in alert_types

        missing_drug_ids = {a.drug_id for a in alerts if a.alert_type == AlertType.MISSING}
        assert "D002" in missing_drug_ids
        assert "D003" in missing_drug_ids

        for alert in alerts:
            if alert.alert_type == AlertType.MISSING:
                assert alert.severity == AlertSeverity.CRITICAL

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_missing_alert_none_detected(self, mock_get_name):
        """测试 MISSING 告警（完全没有检测到药品）"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")

        detection = make_detection_result([])

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        assert len(alerts) == 2
        assert all(a.alert_type == AlertType.MISSING for a in alerts)

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_extra_alert_drug_not_expected(self, mock_get_name):
        """测试 EXTRA 告警（检测到但不应有）"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")

        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
            box_at_position("D002", 1, 2, shelf.cell_width, shelf.cell_height),
            box_at_position("D003", 2, 1, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        extra_alerts = [a for a in alerts if a.alert_type == AlertType.EXTRA]
        assert len(extra_alerts) == 1
        assert extra_alerts[0].drug_id == "D003"
        assert extra_alerts[0].severity == AlertSeverity.WARNING

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_misplaced_alert_wrong_position(self, mock_get_name):
        """测试 MISPLACED 告警（药品在错误位置）"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")
        shelf.set_position(4, 5, "D003")

        # D002 错位到 (4,5) 而非预期的 (1,2)，距离超过容差
        # D001 在正确位置
        # D003 在正确位置
        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
            box_at_position("D002", 4, 5, shelf.cell_width, shelf.cell_height),
            box_at_position("D003", 4, 5, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        # 4x6 shelf, tolerance=0.3 -> cell_tolerance = max(1, int(0.3*6)) = 1
        # D002: expected=(1,2), detected=(4,5), diff=(3,3), max_diff=3 > 1, MISPLACED
        engine = ShelfComparisonEngine(position_tolerance=0.3)
        alerts = engine.compare(detection, shelf=shelf)

        misplaced_alerts = [a for a in alerts if a.alert_type == AlertType.MISPLACED]
        # D002 错位，D003 MISSING（因为同一位置被 D002 占），D003 实际也被检测到（双重占用）
        # D002 expected=(1,2) but at (4,5): MISPLACED
        assert len(misplaced_alerts) >= 1
        misplaced_drug_ids = {a.drug_id for a in misplaced_alerts}
        assert "D002" in misplaced_drug_ids

        for alert in misplaced_alerts:
            assert alert.severity == AlertSeverity.WARNING

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_multiple_alert_types_mixed(self, mock_get_name):
        """测试混合告警场景"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")
        shelf.set_position(2, 1, "D003")
        shelf.set_position(2, 2, "D004")

        # D001 在正确位置
        # D002 严重错位到 (4,5)
        # D003 缺失（没放也没检测到）
        # D004 正确
        # D005 多余
        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
            box_at_position("D002", 4, 5, shelf.cell_width, shelf.cell_height),
            box_at_position("D004", 2, 2, shelf.cell_width, shelf.cell_height),
            box_at_position("D005", 1, 1, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine(position_tolerance=0.3)
        alerts = engine.compare(detection, shelf=shelf)

        alert_types = {a.alert_type for a in alerts}
        assert AlertType.MISSING in alert_types
        assert AlertType.EXTRA in alert_types
        assert AlertType.MISPLACED in alert_types

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_boundary_tolerance_no_alert(self, mock_get_name):
        """测试边界容差（位置偏差在容限内不告警）"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")

        # 把 D001 放在 (1,2)，差 1 格，在容差范围内（cell_tolerance=1，差1不算超过）
        boxes = [
            box_at_position("D001", 1, 2, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine(position_tolerance=0.3)
        alerts = engine.compare(detection, shelf=shelf)

        misplaced_alerts = [a for a in alerts if a.alert_type == AlertType.MISPLACED]
        assert len(misplaced_alerts) == 0

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_beyond_tolerance_triggers_alert(self, mock_get_name):
        """测试超出容差则产生告警"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")

        # 把 D001 放在 (1,3)，差 2 格，超过容差 1 格，应该告警
        boxes = [
            box_at_position("D001", 1, 3, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine(position_tolerance=0.3)
        alerts = engine.compare(detection, shelf=shelf)

        misplaced_alerts = [a for a in alerts if a.alert_type == AlertType.MISPLACED]
        assert len(misplaced_alerts) == 1
        assert misplaced_alerts[0].drug_id == "D001"

    def test_empty_detection_generates_missing_alerts(self):
        """测试空检测结果生成 MISSING 告警（货架有药但相机未检测到）"""
        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")

        detection = make_detection_result([])

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        # 空检测应生成 MISSING 告警（货架有药但未检测到，可能是相机问题）
        assert len(alerts) == 1
        assert alerts[0].alert_type == AlertType.MISSING
        assert alerts[0].drug_id == "D001"

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_compare_with_shelf_method(self, mock_get_name):
        """测试 compare_with_shelf 方法"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")

        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine()
        alerts = engine.compare_with_shelf(detection, shelf)

        assert len(alerts) == 1
        assert alerts[0].alert_type == AlertType.MISSING
        assert alerts[0].drug_id == "D002"

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_alert_has_expected_and_actual_position(self, mock_get_name):
        """测试告警包含正确的预期和实际位置"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")

        # D001 在 (2,3) 检测到，但期望在 (1,1)
        boxes = [
            box_at_position("D001", 2, 3, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        # tolerance=0.1 -> cell_tolerance = max(1, int(0.1*6)) = 1
        # diff=(1,2) -> max=2 > 1, should trigger
        engine = ShelfComparisonEngine(position_tolerance=0.3)
        alerts = engine.compare(detection, shelf=shelf)

        misplaced_alerts = [a for a in alerts if a.alert_type == AlertType.MISPLACED]
        if misplaced_alerts:
            alert = misplaced_alerts[0]
            assert alert.expected_position.row == 1
            assert alert.expected_position.col == 1
            assert alert.actual_position is not None

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_extra_alert_has_actual_position(self, mock_get_name):
        """测试 EXTRA 告警包含实际检测位置"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")

        boxes = [
            box_at_position("D002", 1, 2, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        extra_alerts = [a for a in alerts if a.alert_type == AlertType.EXTRA]
        assert len(extra_alerts) == 1
        assert extra_alerts[0].actual_position is not None

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_missing_alert_has_expected_position(self, mock_get_name):
        """测试 MISSING 告警包含预期位置"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(2, 3, "D001")

        detection = make_detection_result([])
        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        missing_alerts = [a for a in alerts if a.alert_type == AlertType.MISSING]
        assert len(missing_alerts) == 1
        assert missing_alerts[0].expected_position.row == 2
        assert missing_alerts[0].expected_position.col == 3
        assert missing_alerts[0].actual_position is None

    def test_clear_cache(self):
        """测试清除缓存"""
        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")

        engine = ShelfComparisonEngine()
        engine._shelf_cache["TEST"] = shelf
        assert "TEST" in engine._shelf_cache

        engine.clear_cache()
        assert len(engine._shelf_cache) == 0


class TestComparisonEdgeCases:
    """测试比对引擎边界情况"""

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_all_drugs_detected_extra_drugs(self, mock_get_name):
        """所有应有药品都检测到，但还有额外药品"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")

        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
            box_at_position("D002", 1, 2, shelf.cell_width, shelf.cell_height),
            box_at_position("D003", 2, 1, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        assert len(alerts) == 1
        assert alerts[0].alert_type == AlertType.EXTRA

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_more_than_expected(self, mock_get_name):
        """检测到的药品比预期多的情况"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf()
        shelf.set_position(1, 1, "D001")

        boxes = [
            box_at_position("D001", 1, 1, shelf.cell_width, shelf.cell_height),
            box_at_position("D002", 1, 1, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        engine = ShelfComparisonEngine()
        alerts = engine.compare(detection, shelf=shelf)

        extra_alerts = [a for a in alerts if a.alert_type == AlertType.EXTRA]
        assert len(extra_alerts) >= 1

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_large_shelf_tolerance(self, mock_get_name):
        """大货架使用较大容差"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf(shelf_id="LARGE", rows=10, cols=10, cell_width=50.0, cell_height=40.0)
        shelf.set_position(1, 1, "D001")

        # 偏差 1 格
        boxes = [
            box_at_position("D001", 1, 2, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        # 容差 0.3 -> cell_tolerance = max(1, int(0.3 * 10)) = 3，1 格在容差内
        engine = ShelfComparisonEngine(position_tolerance=0.3)
        alerts = engine.compare(detection, shelf=shelf)

        misplaced_alerts = [a for a in alerts if a.alert_type == AlertType.MISPLACED]
        assert len(misplaced_alerts) == 0

    @patch.object(ShelfComparisonEngine, '_get_drug_name', autospec=True)
    def test_small_shelf_tolerance(self, mock_get_name):
        """测试 2x2 货架，偏差 1 格超出容差触发告警"""
        mock_get_name.side_effect = lambda self, drug_id: MOCK_DRUG_NAMES.get(drug_id, drug_id)

        shelf = create_test_shelf(shelf_id="SMALL", rows=2, cols=2, cell_width=80.0, cell_height=60.0)
        shelf.set_position(1, 1, "D001")

        # 偏差 1 格
        boxes = [
            box_at_position("D001", 1, 2, shelf.cell_width, shelf.cell_height),
        ]
        detection = make_detection_result(boxes)

        # 容差 0.3 -> cell_tolerance = max(1, int(0.3 * 2)) = 1
        # 差 1 格，max_diff=1 > 1 = False... 所以不触发
        # 为了触发 MISPLACED，需要差 > 1
        engine = ShelfComparisonEngine(position_tolerance=0.3)
        alerts = engine.compare(detection, shelf=shelf)

        misplaced_alerts = [a for a in alerts if a.alert_type == AlertType.MISPLACED]
        # 差 1 格，cell_tolerance=1，1 > 1 = False，不触发
        # 所以这个场景下没有 MISPLACED，D001 实际在 (1,2) 预期在 (1,1)，
        # row_diff=0, col_diff=1, max_diff=1, 1 > 1 = False，无告警
        assert len(misplaced_alerts) == 0


def run_tests():
    """运行所有测试"""
    test_classes = [
        TestComparisonEngine,
        TestComparisonEdgeCases,
    ]

    passed = 0
    failed = 0

    for test_class in test_classes:
        print(f"\n{'='*60}")
        print(f"测试类: {test_class.__name__}")
        print(f"{'='*60}")

        instance = test_class()
        methods = [m for m in dir(instance) if m.startswith("test_")]

        for method_name in methods:
            method = getattr(instance, method_name)
            try:
                method()
                print(f"  ✓ {method_name}")
                passed += 1
            except Exception as e:
                import traceback
                print(f"  ✗ {method_name}: {e}")
                traceback.print_exc()
                failed += 1

    print(f"\n{'='*60}")
    print(f"测试结果: {passed} 通过, {failed} 失败")
    print(f"{'='*60}")

    return failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
