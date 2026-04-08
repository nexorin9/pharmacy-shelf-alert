"""测试数据模型：药品、货架、检测结果、告警"""
import sys
import os
from datetime import datetime
import json
import tempfile
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models.drug import Drug
from src.models.shelf import Shelf, ShelfPosition, load_shelf_layout, save_shelf_layout
from src.models.detection import DetectedBox, DetectionResult
from src.models.alert import Alert, AlertType, AlertSeverity, Position, save_alerts_to_json, load_alerts_from_json


class TestDrug:
    """测试 Drug 数据模型"""

    def test_drug_creation(self):
        """测试创建 Drug 实例"""
        drug = Drug(
            id="D001",
            name="阿莫西林胶囊",
            spec="0.25g×24粒",
            shelf_position="A1:1:1",
            barcode="6901234567890"
        )
        assert drug.id == "D001"
        assert drug.name == "阿莫西林胶囊"
        assert drug.spec == "0.25g×24粒"
        assert drug.shelf_position == "A1:1:1"
        assert drug.barcode == "6901234567890"

    def test_drug_to_dict(self):
        """测试 Drug 序列化为字典"""
        drug = Drug(
            id="D001",
            name="阿莫西林胶囊",
            spec="0.25g×24粒",
            shelf_position="A1:1:1",
            barcode="6901234567890"
        )
        d = drug.to_dict()
        assert d["id"] == "D001"
        assert d["name"] == "阿莫西林胶囊"
        assert d["spec"] == "0.25g×24粒"
        assert d["shelf_position"] == "A1:1:1"
        assert d["barcode"] == "6901234567890"

    def test_drug_from_dict(self):
        """测试从字典创建 Drug 实例"""
        data = {
            "id": "D002",
            "name": "布洛芬缓释胶囊",
            "spec": "0.3g×20粒",
            "shelf_position": "A1:1:2",
            "barcode": "6901234567891"
        }
        drug = Drug.from_dict(data)
        assert drug.id == "D002"
        assert drug.name == "布洛芬缓释胶囊"
        assert drug.spec == "0.3g×20粒"
        assert drug.shelf_position == "A1:1:2"
        assert drug.barcode == "6901234567891"

    def test_drug_serialization_roundtrip(self):
        """测试 Drug 序列化/反序列化往返"""
        drug = Drug(
            id="D003",
            name="头孢克肟分散片",
            spec="0.1g×6片",
            shelf_position="A1:1:3",
            barcode="6901234567892"
        )
        d = drug.to_dict()
        drug2 = Drug.from_dict(d)
        assert drug.id == drug2.id
        assert drug.name == drug2.name
        assert drug.spec == drug2.spec
        assert drug.shelf_position == drug2.shelf_position
        assert drug.barcode == drug2.barcode

    def test_parse_shelf_position(self):
        """测试解析货架位置"""
        drug = Drug(
            id="D001",
            name="测试药品",
            spec="10mg×10片",
            shelf_position="A1:2:3",
            barcode="123456"
        )
        shelf_id, row, col = drug.parse_shelf_position()
        assert shelf_id == "A1"
        assert row == 2
        assert col == 3

    def test_parse_shelf_position_invalid_format(self):
        """测试解析无效货架位置格式"""
        drug = Drug(
            id="D001",
            name="测试药品",
            spec="10mg×10片",
            shelf_position="invalid",
            barcode="123456"
        )
        try:
            drug.parse_shelf_position()
            assert False, "应该抛出 ValueError"
        except ValueError as e:
            assert "无效的货架位置格式" in str(e)


class TestShelf:
    """测试 Shelf 货架布局数据模型"""

    def test_shelf_position_creation(self):
        """测试创建 ShelfPosition"""
        pos = ShelfPosition(row=1, col=2, drug_id="D001")
        assert pos.row == 1
        assert pos.col == 2
        assert pos.drug_id == "D001"

    def test_shelf_position_empty(self):
        """测试空位置判断"""
        pos_empty = ShelfPosition(row=1, col=1, drug_id=None)
        assert pos_empty.is_empty() is True

        pos_filled = ShelfPosition(row=1, col=1, drug_id="D001")
        assert pos_filled.is_empty() is False

    def test_shelf_creation(self):
        """测试创建 Shelf 实例"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=4,
            cols=6,
            cell_width=80.0,
            cell_height=60.0
        )
        assert shelf.id == "A1"
        assert shelf.name == "主货架"
        assert shelf.rows == 4
        assert shelf.cols == 6

    def test_shelf_set_position(self):
        """测试设置货架位置"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=4,
            cols=6,
            cell_width=80.0,
            cell_height=60.0
        )
        shelf.set_position(1, 1, "D001")
        pos = shelf.get_position(1, 1)
        assert pos is not None
        assert pos.drug_id == "D001"

    def test_shelf_get_drug_position(self):
        """测试查找药品位置"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=4,
            cols=6,
            cell_width=80.0,
            cell_height=60.0
        )
        shelf.set_position(2, 3, "D005")
        row, col = shelf.get_drug_position("D005")
        assert row == 2
        assert col == 3

    def test_shelf_get_all_drugs(self):
        """测试获取货架上所有药品"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=4,
            cols=6,
            cell_width=80.0,
            cell_height=60.0
        )
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")
        shelf.set_position(2, 1, "D003")
        drugs = shelf.get_all_drugs()
        assert len(drugs) == 3
        assert "D001" in drugs
        assert "D002" in drugs
        assert "D003" in drugs

    def test_shelf_get_empty_positions(self):
        """测试获取空位置列表"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=2,
            cols=2,
            cell_width=80.0,
            cell_height=60.0
        )
        # 显式设置所有位置
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, None)  # 空位
        shelf.set_position(2, 1, None)  # 空位
        shelf.set_position(2, 2, None)  # 空位
        # 位置 (1,2), (2,1), (2,2) 为空
        empty = shelf.get_empty_positions()
        assert len(empty) == 3
        assert (1, 2) in empty
        assert (2, 1) in empty
        assert (2, 2) in empty

    def test_shelf_pixel_coords_conversion(self):
        """测试货架坐标与像素坐标转换"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=4,
            cols=6,
            cell_width=80.0,
            cell_height=60.0
        )
        # 货架原点 (1,1) 转换为像素 (40, 30)
        x, y = shelf.to_pixel_coords(1, 1)
        assert x == 40.0
        assert y == 30.0

        # 像素坐标转货架坐标
        row, col = shelf.from_pixel_coords(40.0, 30.0)
        assert row == 1
        assert col == 1

    def test_shelf_to_dict(self):
        """测试 Shelf 序列化为字典"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=2,
            cols=2,
            cell_width=80.0,
            cell_height=60.0
        )
        shelf.set_position(1, 1, "D001")
        d = shelf.to_dict()
        assert d["id"] == "A1"
        assert d["name"] == "主货架"
        assert d["rows"] == 2
        assert d["cols"] == 2
        assert len(d["positions"]) == 1

    def test_load_shelf_layout_from_file(self):
        """测试从 YAML 文件加载货架布局"""
        # 使用项目中已有的示例文件
        yaml_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "shelf_layouts", "shelf_A1.yaml"
        )
        if os.path.exists(yaml_path):
            shelf = load_shelf_layout(yaml_path)
            assert shelf.id == "A1"
            assert shelf.name == "主货架A1"
            assert shelf.rows == 4
            assert shelf.cols == 6
            # 检查是否有药品位置
            drugs = shelf.get_all_drugs()
            assert len(drugs) > 0
            assert "D001" in drugs

    def test_save_and_load_shelf_layout(self):
        """测试保存和加载货架布局"""
        shelf = Shelf(
            id="TEST",
            name="测试货架",
            rows=2,
            cols=3,
            cell_width=100.0,
            cell_height=80.0
        )
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            save_shelf_layout(shelf, temp_path)
            loaded = load_shelf_layout(temp_path)
            assert loaded.id == "TEST"
            assert loaded.name == "测试货架"
            assert loaded.rows == 2
            assert loaded.cols == 3
            assert loaded.get_drug_position("D001") == (1, 1)
            assert loaded.get_drug_position("D002") == (1, 2)
        finally:
            os.unlink(temp_path)


class TestDetectionResult:
    """测试 DetectionResult 检测结果数据模型"""

    def test_detected_box_creation(self):
        """测试创建 DetectedBox"""
        box = DetectedBox(
            drug_id="D001",
            x=10.0,
            y=20.0,
            w=100.0,
            h=80.0,
            confidence=0.95
        )
        assert box.drug_id == "D001"
        assert box.x == 10.0
        assert box.y == 20.0
        assert box.w == 100.0
        assert box.h == 80.0
        assert box.confidence == 0.95

    def test_detected_box_center(self):
        """测试获取边界框中心点"""
        box = DetectedBox(
            drug_id="D001",
            x=10.0,
            y=20.0,
            w=100.0,
            h=80.0,
            confidence=0.95
        )
        cx, cy = box.get_center()
        assert cx == 60.0  # 10 + 100/2
        assert cy == 60.0  # 20 + 80/2

    def test_detected_box_serialization(self):
        """测试 DetectedBox 序列化"""
        box = DetectedBox(
            drug_id="D001",
            x=10.0,
            y=20.0,
            w=100.0,
            h=80.0,
            confidence=0.95
        )
        d = box.to_dict()
        box2 = DetectedBox.from_dict(d)
        assert box.drug_id == box2.drug_id
        assert box.x == box2.x
        assert box.y == box2.y

    def test_detection_result_creation(self):
        """测试创建 DetectionResult"""
        boxes = [
            DetectedBox(drug_id="D001", x=10, y=20, w=100, h=80, confidence=0.95),
            DetectedBox(drug_id=None, x=200, y=30, w=50, h=40, confidence=0.70),
        ]
        result = DetectionResult(
            image_path="/path/to/image.jpg",
            timestamp=datetime.now(),
            detected_boxes=boxes
        )
        assert result.image_path == "/path/to/image.jpg"
        assert len(result.detected_boxes) == 2

    def test_detection_result_get_drug_ids(self):
        """测试获取检测到的药品ID列表"""
        boxes = [
            DetectedBox(drug_id="D001", x=10, y=20, w=100, h=80, confidence=0.95),
            DetectedBox(drug_id=None, x=200, y=30, w=50, h=40, confidence=0.70),
            DetectedBox(drug_id="D002", x=300, y=40, w=60, h=50, confidence=0.88),
        ]
        result = DetectionResult(
            image_path="/path/to/image.jpg",
            timestamp=datetime.now(),
            detected_boxes=boxes
        )
        ids = result.get_drug_ids()
        assert ids == ["D001", None, "D002"]

    def test_detection_result_get_identified_drugs(self):
        """测试获取已识别的药品ID列表"""
        boxes = [
            DetectedBox(drug_id="D001", x=10, y=20, w=100, h=80, confidence=0.95),
            DetectedBox(drug_id=None, x=200, y=30, w=50, h=40, confidence=0.70),
            DetectedBox(drug_id="D002", x=300, y=40, w=60, h=50, confidence=0.88),
        ]
        result = DetectionResult(
            image_path="/path/to/image.jpg",
            timestamp=datetime.now(),
            detected_boxes=boxes
        )
        identified = result.get_identified_drugs()
        assert identified == ["D001", "D002"]

    def test_detection_result_match_to_shelf(self):
        """测试检测结果与货架布局匹配"""
        shelf = Shelf(
            id="A1",
            name="主货架",
            rows=4,
            cols=6,
            cell_width=80.0,
            cell_height=60.0
        )
        # 设置货架位置 (1,1) 期望药品 D001
        shelf.set_position(1, 1, "D001")
        shelf.set_position(1, 2, "D002")
        # D003 未在货架上设置

        # 模拟检测到药品在位置 (1,1) 像素坐标中心附近
        # cell_width=80, cell_height=60, 位置(1,1)中心为(40,30)
        boxes = [
            DetectedBox(drug_id="D001", x=20, y=10, w=40, h=40, confidence=0.95),  # 在 D001 位置
            DetectedBox(drug_id="D003", x=180, y=10, w=40, h=40, confidence=0.85),  # 不应存在
        ]
        result = DetectionResult(
            image_path="/path/to/image.jpg",
            timestamp=datetime.now(),
            detected_boxes=boxes
        )

        match_result = result.match_to_shelf(shelf, tolerance=0.3)
        assert "matched" in match_result
        assert "unmatched" in match_result
        assert "shelf_expected" in match_result
        assert "detected_identified" in match_result

        # D001 应该匹配上
        matched_drugs = [box.drug_id for box, pos in match_result["matched"]]
        assert "D001" in matched_drugs


class TestAlert:
    """测试 Alert 告警数据模型"""

    def test_alert_type_enum(self):
        """测试告警类型枚举"""
        assert AlertType.MISSING.value == "MISSING"
        assert AlertType.EXTRA.value == "EXTRA"
        assert AlertType.MISPLACED.value == "MISPLACED"

    def test_alert_severity_enum(self):
        """测试告警严重等级枚举"""
        assert AlertSeverity.INFO.value == "INFO"
        assert AlertSeverity.WARNING.value == "WARNING"
        assert AlertSeverity.CRITICAL.value == "CRITICAL"

    def test_position_creation(self):
        """测试创建 Position"""
        pos = Position(shelf_id="A1", row=2, col=3)
        assert pos.shelf_id == "A1"
        assert pos.row == 2
        assert pos.col == 3

    def test_position_to_tuple(self):
        """测试 Position 转为元组"""
        pos = Position(shelf_id="A1", row=2, col=3)
        t = pos.to_tuple()
        assert t == ("A1", 2, 3)

    def test_position_string(self):
        """测试 Position 字符串表示"""
        pos = Position(shelf_id="A1", row=2, col=3)
        assert "A1" in str(pos)
        assert "2" in str(pos)
        assert "3" in str(pos)

    def test_alert_creation(self):
        """测试创建 Alert"""
        expected_pos = Position(shelf_id="A1", row=1, col=1)
        actual_pos = Position(shelf_id="A1", row=2, col=2)
        alert = Alert(
            id="ALERT001",
            drug_id="D001",
            drug_name="阿莫西林胶囊",
            expected_position=expected_pos,
            actual_position=actual_pos,
            alert_type=AlertType.MISPLACED,
            severity=AlertSeverity.WARNING,
            timestamp=datetime.now(),
            description="药品位置错误"
        )
        assert alert.id == "ALERT001"
        assert alert.drug_id == "D001"
        assert alert.drug_name == "阿莫西林胶囊"
        assert alert.alert_type == AlertType.MISPLACED
        assert alert.severity == AlertSeverity.WARNING

    def test_alert_get_message_missing(self):
        """测试 MISSING 类型告警消息"""
        expected_pos = Position(shelf_id="A1", row=1, col=1)
        alert = Alert(
            id="ALERT001",
            drug_id="D001",
            drug_name="阿莫西林胶囊",
            expected_position=expected_pos,
            actual_position=None,
            alert_type=AlertType.MISSING,
            severity=AlertSeverity.CRITICAL,
            timestamp=datetime.now()
        )
        msg = alert.get_message()
        assert "缺失" in msg or "MISSING" in msg
        assert "D001" in msg

    def test_alert_get_message_extra(self):
        """测试 EXTRA 类型告警消息"""
        expected_pos = Position(shelf_id="A1", row=1, col=1)
        alert = Alert(
            id="ALERT002",
            drug_id="D999",
            drug_name="未知药品",
            expected_position=expected_pos,
            actual_position=None,
            alert_type=AlertType.EXTRA,
            severity=AlertSeverity.WARNING,
            timestamp=datetime.now()
        )
        msg = alert.get_message()
        assert "多余" in msg or "EXTRA" in msg

    def test_alert_get_message_misplaced(self):
        """测试 MISPLACED 类型告警消息"""
        expected_pos = Position(shelf_id="A1", row=1, col=1)
        actual_pos = Position(shelf_id="A1", row=2, col=2)
        alert = Alert(
            id="ALERT003",
            drug_id="D001",
            drug_name="阿莫西林胶囊",
            expected_position=expected_pos,
            actual_position=actual_pos,
            alert_type=AlertType.MISPLACED,
            severity=AlertSeverity.WARNING,
            timestamp=datetime.now()
        )
        msg = alert.get_message()
        assert "错位" in msg or "MISPLACED" in msg

    def test_alert_to_dict(self):
        """测试 Alert 序列化为字典"""
        expected_pos = Position(shelf_id="A1", row=1, col=1)
        alert = Alert(
            id="ALERT001",
            drug_id="D001",
            drug_name="阿莫西林胶囊",
            expected_position=expected_pos,
            actual_position=None,
            alert_type=AlertType.MISSING,
            severity=AlertSeverity.CRITICAL,
            timestamp=datetime(2024, 1, 15, 10, 30, 0)
        )
        d = alert.to_dict()
        assert d["id"] == "ALERT001"
        assert d["drug_id"] == "D001"
        assert d["alert_type"] == "MISSING"
        assert d["severity"] == "CRITICAL"

    def test_alert_from_dict(self):
        """测试从字典创建 Alert"""
        data = {
            "id": "ALERT001",
            "drug_id": "D001",
            "drug_name": "阿莫西林胶囊",
            "expected_position": {"shelf_id": "A1", "row": 1, "col": 1},
            "actual_position": None,
            "alert_type": "MISSING",
            "severity": "CRITICAL",
            "timestamp": "2024-01-15T10:30:00",
            "description": None
        }
        alert = Alert.from_dict(data)
        assert alert.id == "ALERT001"
        assert alert.drug_id == "D001"
        assert alert.expected_position.shelf_id == "A1"
        assert alert.alert_type == AlertType.MISSING

    def test_alert_serialization_roundtrip(self):
        """测试 Alert 序列化/反序列化往返"""
        expected_pos = Position(shelf_id="A1", row=2, col=3)
        actual_pos = Position(shelf_id="A1", row=3, col=4)
        alert = Alert(
            id="ALERT999",
            drug_id="D005",
            drug_name="测试药品",
            expected_position=expected_pos,
            actual_position=actual_pos,
            alert_type=AlertType.MISPLACED,
            severity=AlertSeverity.WARNING,
            timestamp=datetime(2024, 3, 20, 14, 0, 0),
            description="测试描述"
        )
        d = alert.to_dict()
        alert2 = Alert.from_dict(d)
        assert alert.id == alert2.id
        assert alert.drug_id == alert2.drug_id
        assert alert.alert_type == alert2.alert_type

    def test_save_and_load_alerts(self):
        """测试保存和加载告警列表"""
        alerts = [
            Alert(
                id="ALERT001",
                drug_id="D001",
                drug_name="阿莫西林胶囊",
                expected_position=Position(shelf_id="A1", row=1, col=1),
                actual_position=None,
                alert_type=AlertType.MISSING,
                severity=AlertSeverity.CRITICAL,
                timestamp=datetime(2024, 1, 15, 10, 0, 0)
            ),
            Alert(
                id="ALERT002",
                drug_id="D002",
                drug_name="布洛芬",
                expected_position=Position(shelf_id="A1", row=1, col=2),
                actual_position=None,
                alert_type=AlertType.EXTRA,
                severity=AlertSeverity.WARNING,
                timestamp=datetime(2024, 1, 15, 11, 0, 0)
            )
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            save_alerts_to_json(alerts, temp_path)
            loaded = load_alerts_from_json(temp_path)
            assert len(loaded) == 2
            assert loaded[0].id == "ALERT001"
            assert loaded[0].alert_type == AlertType.MISSING
            assert loaded[1].id == "ALERT002"
            assert loaded[1].alert_type == AlertType.EXTRA
        finally:
            os.unlink(temp_path)


def run_tests():
    """运行所有测试"""
    test_classes = [
        TestDrug,
        TestShelf,
        TestDetectionResult,
        TestAlert,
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
                print(f"  ✗ {method_name}: {e}")
                failed += 1

    print(f"\n{'='*60}")
    print(f"测试结果: {passed} 通过, {failed} 失败")
    print(f"{'='*60}")

    return failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
