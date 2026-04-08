"""测试CLI命令解析和执行"""
import sys
import os
from unittest.mock import MagicMock, patch
from io import StringIO

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.cli.main import (
    create_parser,
    parse_date,
    handle_scan,
    handle_list_alerts,
    handle_config,
    handle_stats,
    main,
    print_scan_results,
)
from src.models.alert import Alert, AlertType, AlertSeverity, Position
from src.models.detection import DetectionResult, DetectedBox
from datetime import datetime


class TestArgParser:
    """测试命令行参数解析器"""

    def test_parser_creation(self):
        """测试解析器创建"""
        parser = create_parser()
        assert parser is not None
        assert parser.prog == "pharmacy-shelf-alert"

    def test_scan_command_help(self):
        """测试 scan 命令帮助"""
        parser = create_parser()
        # 捕获帮助输出
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            try:
                parser.parse_args(['scan', '--help'])
            except SystemExit:
                pass
        # 验证 --help 被接受（不会抛出其他错误）

    def test_list_alerts_command_help(self):
        """测试 list-alerts 命令帮助"""
        parser = create_parser()
        with patch('sys.stdout', new_callable=StringIO):
            try:
                parser.parse_args(['list-alerts', '--help'])
            except SystemExit:
                pass

    def test_stats_command_help(self):
        """测试 stats 命令帮助"""
        parser = create_parser()
        with patch('sys.stdout', new_callable=StringIO):
            try:
                parser.parse_args(['stats', '--help'])
            except SystemExit:
                pass

    def test_config_command_help(self):
        """测试 config 命令帮助"""
        parser = create_parser()
        with patch('sys.stdout', new_callable=StringIO):
            try:
                parser.parse_args(['config', '--help'])
            except SystemExit:
                pass

    def test_scan_image_args(self):
        """测试 scan --image 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['scan', '--image', '/path/to/image.jpg'])
        assert args.command == 'scan'
        assert args.image == '/path/to/image.jpg'
        assert args.batch is None
        assert args.camera is False

    def test_scan_batch_args(self):
        """测试 scan --batch 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['scan', '--batch', '/path/to/batch'])
        assert args.command == 'scan'
        assert args.image is None
        assert args.batch == '/path/to/batch'
        assert args.camera is False

    def test_scan_camera_args(self):
        """测试 scan --camera 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['scan', '--camera'])
        assert args.command == 'scan'
        assert args.camera is True

    def test_scan_camera_with_id(self):
        """测试 scan --camera --camera-id 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['scan', '--camera', '--camera-id', '1'])
        assert args.camera is True
        assert args.camera_id == 1

    def test_scan_with_shelf_id(self):
        """测试 scan --shelf-id 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['scan', '--image', '/path/to/img.jpg', '--shelf-id', 'A1'])
        assert args.shelf_id == 'A1'

    def test_scan_with_confidence(self):
        """测试 scan --confidence 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['scan', '--image', '/path/to/img.jpg', '--confidence', '0.5'])
        assert args.confidence == 0.5

    def test_scan_no_save(self):
        """测试 scan --no-save 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['scan', '--image', '/path/to/img.jpg', '--no-save'])
        assert args.no_save is True

    def test_list_alerts_date_args(self):
        """测试 list-alerts --date 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['list-alerts', '--date', '2024-01-15'])
        assert args.command == 'list-alerts'
        assert args.date == '2024-01-15'

    def test_list_alerts_date_range(self):
        """测试 list-alerts 日期范围参数解析"""
        parser = create_parser()
        args = parser.parse_args([
            'list-alerts',
            '--start-date', '2024-01-01',
            '--end-date', '2024-01-31'
        ])
        assert args.start_date == '2024-01-01'
        assert args.end_date == '2024-01-31'

    def test_list_alerts_shelf_filter(self):
        """测试 list-alerts --shelf 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['list-alerts', '--shelf', 'A1'])
        assert args.shelf == 'A1'

    def test_list_alerts_type_filter(self):
        """测试 list-alerts --type 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['list-alerts', '--type', 'MISSING'])
        assert args.type == 'MISSING'

    def test_list_alerts_severity_filter(self):
        """测试 list-alerts --severity 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['list-alerts', '--severity', 'CRITICAL'])
        assert args.severity == 'CRITICAL'

    def test_list_alerts_format_json(self):
        """测试 list-alerts --format json 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['list-alerts', '--format', 'json'])
        assert args.format == 'json'

    def test_list_alerts_format_csv(self):
        """测试 list-alerts --format csv 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['list-alerts', '--format', 'csv'])
        assert args.format == 'csv'

    def test_stats_days_args(self):
        """测试 stats --days 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['stats', '--days', '30'])
        assert args.command == 'stats'
        assert args.days == 30

    def test_stats_date_range(self):
        """测试 stats 日期范围参数解析"""
        parser = create_parser()
        args = parser.parse_args([
            'stats',
            '--start-date', '2024-01-01',
            '--end-date', '2024-01-31'
        ])
        assert args.start_date == '2024-01-01'
        assert args.end_date == '2024-01-31'

    def test_config_show(self):
        """测试 config --show 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['config', '--show'])
        assert args.command == 'config'
        assert args.show is True

    def test_config_list(self):
        """测试 config --list 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['config', '--list'])
        assert args.list is True

    def test_config_set(self):
        """测试 config --set 参数解析"""
        parser = create_parser()
        args = parser.parse_args(['config', '--set', 'model_path', '/custom/model'])
        assert args.set == ['model_path', '/custom/model']


class TestParseDate:
    """测试日期解析函数"""

    def test_parse_valid_date(self):
        """测试解析有效日期"""
        result = parse_date('2024-01-15')
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_parse_none(self):
        """测试解析 None"""
        result = parse_date(None)
        assert result is None

    def test_parse_empty_string(self):
        """测试解析空字符串"""
        result = parse_date('')
        assert result is None

    def test_parse_invalid_format(self):
        """测试解析无效格式"""
        result = parse_date('2024/01/15')
        assert result is None

    def test_parse_invalid_date(self):
        """测试解析无效日期"""
        result = parse_date('2024-02-30')
        assert result is None


class TestPrintScanResults:
    """测试检测结果打印函数"""

    def test_print_empty_alerts(self):
        """测试打印空告警列表"""
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            print_scan_results([])
            output = mock_stdout.getvalue()
            assert '未检测到告警' in output

    def test_print_alerts_summary(self):
        """测试打印告警摘要"""
        alerts = [
            Alert(
                id="ALERT001",
                drug_id="D001",
                drug_name="阿莫西林",
                expected_position=Position(shelf_id="A1", row=1, col=1),
                actual_position=None,
                alert_type=AlertType.MISSING,
                severity=AlertSeverity.CRITICAL,
                timestamp=datetime.now()
            ),
            Alert(
                id="ALERT002",
                drug_id="D002",
                drug_name="布洛芬",
                expected_position=Position(shelf_id="A1", row=1, col=2),
                actual_position=None,
                alert_type=AlertType.EXTRA,
                severity=AlertSeverity.WARNING,
                timestamp=datetime.now()
            ),
        ]
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            print_scan_results(alerts)
            output = mock_stdout.getvalue()
            assert '2 条告警' in output
            assert '缺失' in output
            assert '多余' in output


class TestHandleListAlerts:
    """测试 list-alerts 命令处理"""

    def test_list_alerts_empty(self):
        """测试查询空结果"""
        with patch('src.cli.main.AlertStore') as mock_store_class:
            mock_store = MagicMock()
            mock_store.get_all_alerts.return_value = []
            mock_store_class.return_value = mock_store

            args = MagicMock()
            args.format = 'table'
            args.limit = 100
            args.shelf = None
            args.type = None
            args.severity = None
            args.start_date = None
            args.end_date = None
            args.date = None

            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                result = handle_list_alerts(args)
                assert result == 0

    def test_list_alerts_with_shelf_filter(self):
        """测试按货架ID查询"""
        with patch('src.cli.main.AlertStore') as mock_store_class:
            mock_store = MagicMock()
            mock_store.get_alerts_by_shelf.return_value = []
            mock_store_class.return_value = mock_store

            args = MagicMock()
            args.format = 'table'
            args.limit = 100
            args.shelf = 'A1'
            args.type = None
            args.severity = None
            args.start_date = None
            args.end_date = None
            args.date = None

            result = handle_list_alerts(args)
            assert result == 0
            mock_store.get_alerts_by_shelf.assert_called_once_with('A1')

    def test_list_alerts_with_type_filter(self):
        """测试按告警类型查询"""
        with patch('src.cli.main.AlertStore') as mock_store_class:
            mock_store = MagicMock()
            mock_store.get_alerts_by_type.return_value = []
            mock_store_class.return_value = mock_store

            args = MagicMock()
            args.format = 'table'
            args.limit = 100
            args.shelf = None
            args.type = 'MISSING'
            args.severity = None
            args.start_date = None
            args.end_date = None
            args.date = None

            result = handle_list_alerts(args)
            assert result == 0
            mock_store.get_alerts_by_type.assert_called_once()


class TestHandleConfig:
    """测试 config 命令处理"""

    def test_config_show_empty(self):
        """测试显示空配置"""
        with patch('pathlib.Path.exists', return_value=False):
            args = MagicMock()
            args.show = True
            args.list = False
            args.set = None

            with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
                result = handle_config(args)
                assert result == 0

    def test_config_list(self):
        """测试列出配置项"""
        args = MagicMock()
        args.show = False
        args.list = True
        args.set = None

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = handle_config(args)
            assert result == 0
            output = mock_stdout.getvalue()
            assert 'model_path' in output

    def test_config_set_float_value(self):
        """测试设置浮点配置"""
        with patch('pathlib.Path.exists', return_value=True):
            with patch('builtins.open', MagicMock()):
                with patch('yaml.safe_load', return_value={}):
                    with patch('yaml.dump', MagicMock()):
                        args = MagicMock()
                        args.show = False
                        args.list = False
                        args.set = ['confidence_threshold', '0.5']

                        result = handle_config(args)
                        assert result == 0

    def test_config_no_args(self):
        """测试无参数时显示错误"""
        args = MagicMock()
        args.show = False
        args.list = False
        args.set = None

        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = handle_config(args)
            assert result == 1


class TestMain:
    """测试CLI主入口"""

    def test_main_no_args(self):
        """测试无参数时显示帮助"""
        with patch('sys.stdout', new_callable=StringIO):
            with patch('sys.argv', ['pharmacy-shelf-alert']):
                result = main()
                assert result == 0

    def test_main_unknown_command(self):
        """测试未知命令"""
        with patch('sys.stdout', new_callable=StringIO):
            with patch('sys.argv', ['pharmacy-shelf-alert', 'unknown_cmd']):
                try:
                    result = main()
                    assert result == 1
                except SystemExit as e:
                    # argparse returns exit code 2 for invalid arguments
                    assert e.code == 2


def run_tests():
    """运行所有测试"""
    test_classes = [
        TestArgParser,
        TestParseDate,
        TestPrintScanResults,
        TestHandleListAlerts,
        TestHandleConfig,
        TestMain,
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
                import traceback
                traceback.print_exc()
                failed += 1

    print(f"\n{'='*60}")
    print(f"测试结果: {passed} 通过, {failed} 失败")
    print(f"{'='*60}")

    return failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
